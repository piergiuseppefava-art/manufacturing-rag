import asyncio
import hmac
import time
import uuid
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

import jwt
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from langchain_core.callbacks import get_usage_metadata_callback
from prometheus_client import CONTENT_TYPE_LATEST
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from starlette.routing import Mount

from manufacturing_rag.answering.generator import Citation
from manufacturing_rag.audit import AuditEntry, AuditLog
from manufacturing_rag.auth import AccessLevels, Authenticator, TokenVerifier, User, supabase_url
from manufacturing_rag.cache import build_cache
from manufacturing_rag.config import Settings, configure_langsmith, get_settings
from manufacturing_rag.db.connection import excess_privileges
from manufacturing_rag.models import (
    ChatRequest,
    ChatResponse,
    ErrorResponse,
    HealthResponse,
    MeResponse,
    Source,
)
from manufacturing_rag.monitoring import MetricsCollector, request_context, setup_logging
from manufacturing_rag.rag import RagService, ServiceBusy
from manufacturing_rag.security import GuardUnavailable

settings = get_settings()
configure_langsmith(settings)
logger = setup_logging(settings.log_level)
metrics = MetricsCollector(settings.model_prices)
# With REDIS_URL, the answer cache and the rate limits are shared by every
# process and instance; without it, each process keeps its own.
_redis_url = settings.redis_url.get_secret_value() if settings.redis_url else None
cache = build_cache(_redis_url, settings.cache_ttl_seconds, settings.cache_max_entries)


def _rate_limit_key(request: Request) -> str:
    # Per user: behind the company network everyone shares one IP address.
    return getattr(request.state, "user_id", None) or get_remote_address(request)


# If Redis cannot be reached, each process counts in memory until it is back.
limiter = Limiter(
    key_func=_rate_limit_key,
    storage_uri=_redis_url or "memory://",
    in_memory_fallback_enabled=_redis_url is not None,
)
bearer = HTTPBearer(auto_error=False)

# Only complete outcomes are cached; failures are retried on the next request.
CACHEABLE = ("answered", "not_found")


class UnsafeDatabaseRole(RuntimeError):
    """In production the API refuses a database role that can change
    documents or access levels (0012_api_role.sql)."""


ROLE_HELP = "docs/operations.md, 'Database role of the API'"


def build_rag_service(settings: Settings) -> RagService | None:
    """None without a database: /chat then answers 503.

    In production, raises UnsafeDatabaseRole without API_DB_URL, or when its
    role could change documents, access levels or logs: the API does not start.
    Elsewhere it starts and logs a warning.
    """
    if settings.supabase_db_url is None and settings.api_db_url is None:
        return None
    if settings.api_db_url is None:
        message = f"API_DB_URL is not set: the API would connect as the owner ({ROLE_HELP})"
        if settings.is_production:
            raise UnsafeDatabaseRole(message)
        logger.warning(message)
    url = settings.api_db_url or settings.supabase_db_url
    service = RagService.from_settings(settings, url.get_secret_value())
    try:
        check_database_role(service.pool, settings)
    except UnsafeDatabaseRole:
        service.close()
        raise
    return service


def check_database_role(pool, settings: Settings) -> None:
    """The API should connect as rag_api, which cannot change documents,
    their tables, access levels or logs (it only adds to the query log).
    Otherwise, or when the check itself fails:
    UnsafeDatabaseRole in production, a warning elsewhere."""
    try:
        with pool.connection() as conn:
            tables = excess_privileges(conn)
    except Exception as exc:
        message = f"could not check the privileges of the database role: {exc}"
        if settings.is_production:
            # Unchecked is not safe: the role might be the owner.
            raise UnsafeDatabaseRole(message) from exc
        logger.warning(message, exc_info=exc)
        return
    if not tables:
        return
    message = (
        f"The API's database role can change {', '.join(tables)}: set API_DB_URL "
        f"to a connection as rag_api ({ROLE_HELP})"
    )
    if settings.is_production:
        raise UnsafeDatabaseRole(message)
    logger.warning(message)


def build_authenticator(settings: Settings, rag: RagService | None) -> Authenticator | None:
    """None without a Supabase project: only development requests get through."""
    url = supabase_url(settings)
    if rag is None or url is None:
        return None
    return Authenticator(
        TokenVerifier(f"{url}/auth/v1"),
        AccessLevels(rag.pool, settings.access_cache_seconds),
    )


def build_audit_log(rag: RagService | None) -> AuditLog | None:
    return AuditLog(rag.pool) if rag is not None else None


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Services live on app.state for the life of the application; endpoints
    # read them from the request (see _services).
    # Loads the embedding model (seconds): off the event loop.
    rag = await asyncio.to_thread(build_rag_service, settings)
    app.state.rag = rag
    app.state.authenticator = build_authenticator(settings, rag)
    app.state.audit = build_audit_log(rag)
    logger.info("Application started")
    yield
    if rag is not None:
        rag.close()
    logger.info("Application shutting down")


def _services(request: Request) -> tuple[RagService | None, AuditLog | None]:
    """The document service and the audit log of this application."""
    state = request.app.state
    return getattr(state, "rag", None), getattr(state, "audit", None)


class ApiPrefix:
    """/api/chat is /chat: the web app calls the API under /api, both from
    the Vite development server and from the page this API serves."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and (
            scope["path"] == "/api" or scope["path"].startswith("/api/")
        ):
            path = scope["path"][4:] or "/"
            scope = {**scope, "path": path, "raw_path": path.encode()}
        await self.app(scope, receive, send)


def content_security_policy(supabase: str | None) -> str:
    """What the page this API serves may load: its own scripts, styles and
    fonts (built by Vite, no inline code) and calls to the API and to
    Supabase for the login. Unknown project: any Supabase project."""
    origins = [supabase] if supabase else ["https://*.supabase.co"]
    sockets = [origin.replace("https://", "wss://", 1) for origin in origins]
    directives = {
        "default-src": ["'self'"],
        "script-src": ["'self'"],
        "style-src": ["'self'"],
        "img-src": ["'self'", "data:"],
        "font-src": ["'self'"],
        "connect-src": ["'self'", *origins, *sockets],
        "frame-ancestors": ["'none'"],
        "object-src": ["'none'"],
        "base-uri": ["'self'"],
        "form-action": ["'self'"],
    }
    return "; ".join(f"{name} {' '.join(values)}" for name, values in directives.items())


# Swagger UI and ReDoc load scripts from a CDN and run an inline one; they
# exist only outside production (DOCUMENTATION_OFF), so they go without the
# policy rather than weaken it for the page.
_WITHOUT_POLICY = ("/docs", "/redoc")


class SecurityHeaders:
    """On every response: no MIME sniffing, no framing, the referrer only to
    this origin, the content security policy, and in production
    Strict-Transport-Security (the API must then be reached over HTTPS,
    see docs/operations.md)."""

    def __init__(self, app, policy: str, hsts: bool):
        self.app = app
        self.headers = [
            (b"x-content-type-options", b"nosniff"),
            (b"x-frame-options", b"DENY"),
            (b"referrer-policy", b"same-origin"),
        ]
        if hsts:
            self.headers.append(
                (b"strict-transport-security", b"max-age=31536000; includeSubDomains")
            )
        self.policy = (b"content-security-policy", policy.encode())

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope["path"].removeprefix("/api")
        headers = self.headers
        if not path.startswith(_WITHOUT_POLICY):
            headers = [*headers, self.policy]

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                present = {name.lower() for name, _ in message.get("headers", [])}
                extra = [(name, value) for name, value in headers if name not in present]
                message = {**message, "headers": [*message.get("headers", []), *extra]}
            await send(message)

        await self.app(scope, receive, send_with_headers)


def mount_web_app(app: FastAPI, directory: str) -> Mount:
    """Serve the built web app (npm run build, web/dist) at /, after the API
    routes: one origin for page and API, so no cross-origin requests."""
    if not (Path(directory) / "index.html").is_file():
        raise RuntimeError(f"WEB_DIR={directory} has no index.html: build the web app first")
    app.mount("/", StaticFiles(directory=directory, html=True), name="web")
    return app.routes[-1]


# The interactive documentation and the schema describe every endpoint and
# field: useful in development, nothing a user of the deployed API needs.
DOCUMENTATION_OFF = {"docs_url": None, "redoc_url": None, "openapi_url": None}

app = FastAPI(
    title="Manufacturing RAG",
    version="1.0.0",
    lifespan=lifespan,
    **(DOCUMENTATION_OFF if settings.is_production else {}),
)
app.state.limiter = limiter
SECURITY_POLICY = content_security_policy(supabase_url(settings))
app.add_middleware(SecurityHeaders, policy=SECURITY_POLICY, hsts=settings.is_production)
app.add_middleware(ApiPrefix)


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    body = ErrorResponse(error="rate_limit_exceeded", detail=str(exc.detail))
    return JSONResponse(status_code=429, content=body.model_dump())


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    request_id = str(uuid.uuid4())
    # With the traceback: where it failed, not only what.
    logger.error(f"Unhandled error [{request_id}]: {exc}", exc_info=exc)
    body = ErrorResponse(
        error="internal_error",
        detail=None if settings.is_production else str(exc),
        request_id=request_id,
    )
    return JSONResponse(status_code=500, content=body.model_dump())


async def current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> User:
    """The caller, from their Supabase login token.

    Without a token, only APP_ENV=development with DEV_USER_LEVEL set lets a
    request through, to try the API before the web app exists.
    """
    if credentials is None:
        if settings.is_development and settings.dev_user_level is not None:
            user = User("development", None, settings.dev_user_level)
        else:
            raise HTTPException(
                status_code=401,
                detail="Authentication required",
                headers={"WWW-Authenticate": "Bearer"},
            )
    else:
        authenticator: Authenticator | None = getattr(request.app.state, "authenticator", None)
        if authenticator is None:
            raise HTTPException(status_code=503, detail="Authentication is not configured")
        try:
            user = await asyncio.to_thread(authenticator.authenticate, credentials.credentials)
        except jwt.PyJWKClientConnectionError as exc:
            logger.error(f"Cannot fetch login signing keys: {exc}")
            raise HTTPException(
                status_code=503, detail="Authentication unavailable, retry shortly"
            ) from exc
        except jwt.PyJWTError as exc:
            raise HTTPException(
                status_code=401,
                detail="Invalid or expired token",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc
        if user is None:
            raise HTTPException(status_code=403, detail="No access level assigned")
    request.state.user_id = user.id
    return user


def require_metrics_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> None:
    if settings.metrics_token is None:
        raise HTTPException(status_code=404, detail="Not Found")
    expected = settings.metrics_token.get_secret_value()
    if credentials is None or not hmac.compare_digest(credentials.credentials, expected):
        raise HTTPException(status_code=401, detail="Invalid metrics token")


def _record(audit: AuditLog | None, entry: AuditEntry) -> None:
    """Write to the audit log; a failure is logged, never shown to the user."""
    if audit is None:
        return
    try:
        audit.record(entry)
    except Exception as exc:  # noqa: BLE001 - the user still gets the answer
        logger.error(f"Audit log write failed [{entry.reference}]: {exc}")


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
async def health(request: Request):
    rag, _ = _services(request)
    checks = {"rag": "ready" if rag else "not_configured"}
    if rag is not None:
        try:
            await rag.ping()
            checks["database"] = "ok"
        except Exception:  # noqa: BLE001 - any failure means unreachable
            checks["database"] = "unreachable"
    healthy = rag is not None and checks.get("database") == "ok"
    return HealthResponse(
        status="healthy" if healthy else "degraded",
        environment=settings.app_env,
        checks=checks,
    )


@app.get("/metrics", dependencies=[Depends(require_metrics_token)])
async def get_metrics():
    """Prometheus format: outcomes, latency, tokens and estimated cost."""
    return Response(metrics.render(), media_type=CONTENT_TYPE_LATEST)


@app.get("/me", response_model=MeResponse)
@limiter.limit(settings.rate_limit)
async def me(request: Request, user: User = Depends(current_user)):
    """The caller's access level, for the web app to show: clients cannot
    read rag.user_access themselves."""
    return MeResponse(email=user.email, level=user.level)


async def _standalone(
    rag: RagService, audit: AuditLog | None, message: str, thread_id: str | None, user: User
) -> str:
    """The message as it stands on its own, from the user's own earlier turns
    of this conversation (read back from the audit log); the message itself
    without a conversation, or if the earlier turns cannot be read."""
    if not thread_id or audit is None or rag.rewriter is None:
        return message
    try:
        history = await asyncio.to_thread(
            audit.recent_turns, user.id, thread_id, settings.followup_turns
        )
    except Exception:
        logger.exception("conversation not readable: question answered as typed")
        return message
    with get_usage_metadata_callback() as usage:
        question = await rag.standalone_question(message, history)
    metrics.record_usage(usage.usage_metadata)
    return question


@app.post("/chat", response_model=ChatResponse)
@limiter.limit(settings.rate_limit)
async def chat(
    request: Request,
    body: ChatRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(current_user),
):
    rag, audit = _services(request)
    if rag is None:
        raise HTTPException(status_code=503, detail="Document search is not configured")
    start = time.perf_counter()
    reference = uuid.uuid4().hex[:12]
    request_context.set({"reference": reference, "user_id": user.id})

    # A follow-up ("E sul DX600?") is understood from the earlier turns of the
    # same conversation, then answered like any other question.
    question = await _standalone(rag, audit, body.message, body.thread_id, user)
    interpreted_as = question if question != body.message else None

    def audit_entry(status: str, elapsed_ms: float, **fields) -> AuditEntry:
        return AuditEntry(
            reference,
            user.id,
            user.level,
            body.message,
            status,
            latency_ms=elapsed_ms,
            thread_id=body.thread_id,
            interpreted_as=interpreted_as,
            **fields,
        )

    # Per access level, index version and day: an answer built from documents
    # one level may read is never served to another, nor after documents
    # change, nor after midnight, when another version may come into force.
    # On the question as understood: "E sul DX600?" means something else in
    # every conversation.
    key = f"{user.level}|{await rag.index_version()}|{date.today()}|{question}"
    cached = cache.get(key)
    if cached is not None:
        elapsed_ms = (time.perf_counter() - start) * 1000
        metrics.record_request(cached["status"], elapsed_ms / 1000, cached=True)
        # Written after the response is sent: the audit never slows an answer.
        background_tasks.add_task(
            _record,
            audit,
            audit_entry(
                cached["status"],
                elapsed_ms,
                answer=cached["response"],
                sources=cached["sources"],
                model_used=cached["model_used"],
                cached=True,
            ),
        )
        return ChatResponse(
            **cached,
            thread_id=body.thread_id,
            interpreted_as=interpreted_as,
            cached=True,
            processing_time_ms=round(elapsed_ms, 2),
            reference=reference,
        )

    # Collects the tokens of every model call made for this request (guard
    # and answer, also when they run in parallel).
    with get_usage_metadata_callback() as usage:
        try:
            result = await rag.ask(question, user.level, original=body.message)
        except ServiceBusy as exc:
            metrics.record_request("busy", time.perf_counter() - start)
            logger.warning(f"Search capacity exhausted: {exc}")
            raise HTTPException(
                status_code=503,
                detail="Too many questions at once, retry shortly",
                headers={"Retry-After": "5"},
            ) from exc
        except GuardUnavailable as exc:
            metrics.record_request("error", time.perf_counter() - start)
            logger.error(f"Security check unavailable: {exc}")
            raise HTTPException(
                status_code=503, detail="Security check unavailable, retry shortly"
            ) from exc
        except Exception:
            metrics.record_request("error", time.perf_counter() - start)
            raise
        finally:
            metrics.record_usage(usage.usage_metadata)

    elapsed_ms = (time.perf_counter() - start) * 1000

    if result.blocked:
        metrics.record_request("blocked", elapsed_ms / 1000)
        # The reason stays in the logs: telling the caller which rule fired
        # would show them how to rephrase around it.
        reason = "; ".join(result.notes)
        logger.warning(f"Request blocked: {reason}")
        # Background tasks do not run on an error response: write it now.
        await asyncio.to_thread(_record, audit, audit_entry("blocked", elapsed_ms, detail=reason))
        raise HTTPException(
            status_code=400,
            detail=f"Request blocked by security checks (reference {reference})",
        )

    answer = result.answer
    if answer.detail:
        logger.info(f"Answer {answer.status}: {answer.detail}")
    metrics.record_request(answer.status, elapsed_ms / 1000)
    # Plain JSON: the cache may be Redis.
    content = {
        "response": answer.text,
        "status": answer.status,
        "sources": [_source(c).model_dump() for c in answer.citations],
        "model_used": answer.model_used,
    }
    if answer.status in CACHEABLE:
        cache.set(key, content)
    background_tasks.add_task(
        _record,
        audit,
        audit_entry(
            answer.status,
            elapsed_ms,
            answer=answer.text,
            sources=content["sources"],
            model_used=answer.model_used,
            detail=answer.detail,
        ),
    )
    return ChatResponse(
        **content,
        thread_id=body.thread_id,
        interpreted_as=interpreted_as,
        processing_time_ms=round(elapsed_ms, 2),
        reference=reference,
    )


# Last: a mount at / would otherwise answer before the routes below it.
if settings.web_dir:
    mount_web_app(app, settings.web_dir)


def run() -> None:
    """Entry point for the `manufacturing-rag` script."""
    import uvicorn

    uvicorn.run("manufacturing_rag.main:app", host=settings.host, port=settings.port)
