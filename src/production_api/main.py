import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from production_api.cache import ResponseCache
from production_api.config import configure_langsmith, get_settings
from production_api.models import (
    ChatRequest,
    ChatResponse,
    ErrorResponse,
    HealthResponse,
    MetricsResponse,
)
from production_api.monitoring import MetricsCollector, setup_logging
from production_api.security import SecurePipeline


settings = get_settings()
configure_langsmith(settings)
logger = setup_logging()
metrics = MetricsCollector()
cache = ResponseCache(ttl_seconds=settings.cache_ttl_seconds)
limiter = Limiter(key_func=get_remote_address)

pipeline: SecurePipeline | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global pipeline
    pipeline = SecurePipeline(settings)
    logger.info("Application started")
    yield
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


@app.get("/health", response_model=HealthResponse)
async def health():
    return HealthResponse(
        environment=settings.app_env,
        checks={"pipeline": "ready" if pipeline else "not_initialized"},
    )


@app.get("/metrics", response_model=MetricsResponse)
async def get_metrics():
    return MetricsResponse(**metrics.get_summary())


@app.post("/chat", response_model=ChatResponse)
@limiter.limit(settings.rate_limit)
async def chat(request: Request, body: ChatRequest):
    start = time.perf_counter()

    cached = cache.get(body.message)
    if cached is not None:
        elapsed_ms = (time.perf_counter() - start) * 1000
        metrics.record_request(elapsed_ms, 0, 0, cache_hit=True)
        return ChatResponse(
            response=cached,
            thread_id=body.thread_id,
            model_used="cache",
            cached=True,
            processing_time_ms=round(elapsed_ms, 2),
        )

    try:
        result = await pipeline.process(body.message)
    except Exception:
        elapsed_ms = (time.perf_counter() - start) * 1000
        metrics.record_request(elapsed_ms, 0, 0, error=True)
        raise

    elapsed_ms = (time.perf_counter() - start) * 1000

    if result["blocked"]:
        metrics.record_request(elapsed_ms, 0, 0, error=True)
        raise HTTPException(
            status_code=400,
            detail="; ".join(result["security_notes"]) or "Request blocked",
        )

    metrics.record_request(elapsed_ms, 0, 0)
    cache.set(body.message, result["output"])
    return ChatResponse(
        response=result["output"],
        thread_id=body.thread_id,
        model_used=result["model_used"] or "unknown",
        processing_time_ms=round(elapsed_ms, 2),
    )


def run() -> None:
    """Entry point for the `production-api` script."""
    import uvicorn

    uvicorn.run("production_api.main:app", host=settings.host, port=settings.port)
