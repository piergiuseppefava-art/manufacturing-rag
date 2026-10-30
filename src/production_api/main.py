import asyncio
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from production_api.answering.generator import Citation
from production_api.cache import ResponseCache
from production_api.config import Settings, configure_langsmith, get_settings
from production_api.models import (
    ChatRequest,
    ChatResponse,
    ErrorResponse,
    HealthResponse,
    MetricsResponse,
    Source,
)
from production_api.monitoring import MetricsCollector, setup_logging
from production_api.rag import RagService
from production_api.security import GuardUnavailable


settings = get_settings()
configure_langsmith(settings)
logger = setup_logging()
metrics = MetricsCollector()
cache = ResponseCache(ttl_seconds=settings.cache_ttl_seconds)
limiter = Limiter(key_func=get_remote_address)

rag: RagService | None = None

# Only complete outcomes are cached; failures are retried on the next request.
CACHEABLE = ("answered", "not_found")


def build_rag_service(settings: Settings) -> RagService | None:
    """None without a database: /chat then answers 503."""
    if settings.supabase_db_url is None:
        return None
    return RagService.from_settings(settings)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global rag
    # Loads the embedding model (seconds): off the event loop.
    rag = await asyncio.to_thread(build_rag_service, settings)
    logger.info("Application started")
    yield
    if rag is not None:
        rag.close()
    logger.info("Application shutting down")


app = FastAPI(title="Production API", version="1.0.0", lifespan=lifespan)
app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    body = ErrorResponse(error="rate_limit_exceeded", detail=str(exc.detail))
    return JSONResponse(status_code=429, content=body.model_dump())


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    request_id = str(uuid.uuid4())
    logger.error(f"Unhandled error [{request_id}]: {exc}")
    body = ErrorResponse(
        error="internal_error",
        detail=None if settings.is_production else str(exc),
        request_id=request_id,
    )
    return JSONResponse(status_code=500, content=body.model_dump())


def get_user_level() -> int:
    """Access level of the caller.

    Placeholder until authentication exists: a fixed level in development,
    and every request refused in production, so the app can never run there
    with an access control that trusts nobody's identity.
    """
    if settings.is_production:
        raise HTTPException(status_code=503, detail="Authentication is not configured")
    if settings.dev_user_level is None:
        raise HTTPException(status_code=503, detail="DEV_USER_LEVEL is not set")
    return settings.dev_user_level


def _source(citation: Citation) -> Source:
    p = citation.passage
    return Source(
        number=citation.number,
        title=p.title,
        doc_code=p.doc_code,
        revision=p.revision,
        section=p.section,
        page_start=p.page_start,
        page_end=p.page_end,
        file=Path(p.source_id).name,
        url=p.source_url,
    )


@app.get("/health", response_model=HealthResponse)
async def health():
    checks = {"rag": "ready" if rag else "not_configured"}
    if rag is not None:
        try:
            await rag.ping()
            checks["database"] = "ok"
        except Exception:
            checks["database"] = "unreachable"
    healthy = rag is not None and checks.get("database") == "ok"
    return HealthResponse(
        status="healthy" if healthy else "degraded",
        environment=settings.app_env,
        checks=checks,
    )


@app.get("/metrics", response_model=MetricsResponse)
async def get_metrics():
    return MetricsResponse(**metrics.get_summary())


@app.post("/chat", response_model=ChatResponse)
@limiter.limit(settings.rate_limit)
async def chat(request: Request, body: ChatRequest, user_level: int = Depends(get_user_level)):
    if rag is None:
        raise HTTPException(status_code=503, detail="Document search is not configured")
    start = time.perf_counter()

    # Per access level and index version: an answer built from documents one
    # level may read is never served to another, nor after documents change.
    key = f"{user_level}|{await rag.index_version()}|{body.message}"
    cached = cache.get(key)
    if cached is not None:
        elapsed_ms = (time.perf_counter() - start) * 1000
        metrics.record_request(elapsed_ms, 0, 0, cache_hit=True)
        return ChatResponse(
            **cached,
            thread_id=body.thread_id,
            cached=True,
            processing_time_ms=round(elapsed_ms, 2),
        )

    try:
        result = await rag.ask(body.message, user_level)
    except GuardUnavailable as exc:
        metrics.record_request((time.perf_counter() - start) * 1000, 0, 0, error=True)
        logger.error(f"Security check unavailable: {exc}")
        raise HTTPException(status_code=503, detail="Security check unavailable, retry shortly")
    except Exception:
        metrics.record_request((time.perf_counter() - start) * 1000, 0, 0, error=True)
        raise

    elapsed_ms = (time.perf_counter() - start) * 1000

    if result.blocked:
        metrics.record_request(elapsed_ms, 0, 0, error=True)
        raise HTTPException(
            status_code=400,
            detail="; ".join(result.notes) or "Request blocked",
        )

    answer = result.answer
    if answer.detail:
        logger.info(f"Answer {answer.status}: {answer.detail}")
    metrics.record_request(elapsed_ms, 0, 0, error=answer.status == "failed")
    content = {
        "response": answer.text,
        "status": answer.status,
        "sources": [_source(c) for c in answer.citations],
        "model_used": answer.model_used,
    }
    if answer.status in CACHEABLE:
        cache.set(key, content)
    return ChatResponse(
        **content,
        thread_id=body.thread_id,
        processing_time_ms=round(elapsed_ms, 2),
    )


def run() -> None:
    """Entry point for the `production-api` script."""
    import uvicorn

    uvicorn.run("production_api.main:app", host=settings.host, port=settings.port)
