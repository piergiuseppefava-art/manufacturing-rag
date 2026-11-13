# API Request and Response Models
# Pydantic models for input validation and response structure.

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """Incoming chat request."""

    message: str = Field(
        min_length=1,
        max_length=10000,
        description="The user's message to the agent",
    )
    thread_id: str = Field(
        default="default",
        description="Conversation thread ID",
    )


class Source(BaseModel):
    """A document passage the answer cites as [number]."""

    number: int
    title: str
    doc_code: str | None
    revision: str | None
    section: str | None
    page_start: int | None
    page_end: int | None
    file: str  # file name only: server paths are not exposed
    url: str | None


class ChatResponse(BaseModel):
    """Chat response returned to the client."""

    response: str
    # answered: verified answer with sources; not_found: the documents the
    # user may read do not contain it (sources, if any, back what the text
    # says they do contain); unverified: withheld, check `sources`;
    # refused / failed: no answer could be produced.
    status: Literal["answered", "not_found", "unverified", "refused", "failed"]
    sources: list[Source] = Field(default_factory=list)
    thread_id: str
    model_used: str | None = None
    cached: bool = False
    reference: str  # quote it when reporting a wrong answer: finds it in the audit log
    processing_time_ms: float
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class MeResponse(BaseModel):
    """Who the login token belongs to and what they may read."""

    email: str | None
    level: int


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = "healthy"
    environment: str
    version: str = "1.0.0"
    checks: dict = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    """Standard error response."""

    error: str
    detail: str | None = None
    request_id: str | None = None
