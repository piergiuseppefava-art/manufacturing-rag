# syntax=docker/dockerfile:1
# Production image: the API and the command-line tools, with every model
# inside the image, so the container never downloads anything at runtime.
#
#   docker build --platform linux/amd64 -t manufacturing-rag \
#     --build-arg VITE_SUPABASE_URL=https://<project-ref>.supabase.co \
#     --build-arg VITE_SUPABASE_ANON_KEY=<publishable key> .
#
# Without the reranker (smaller image, worse retrieval): --build-arg RERANKER_MODEL=

# The web app, built once and served by the API at /. Its two values are
# public (they end up in the browser): the Supabase project URL and its
# publishable key. Without them the page says it is not configured.
FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
ARG VITE_SUPABASE_URL=
ARG VITE_SUPABASE_ANON_KEY=
RUN npm run build

FROM python:3.11-slim

# Native libraries used by OCR and image handling.
RUN apt-get update \
 && apt-get install -y --no-install-recommends libglib2.0-0 libgomp1 \
 && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.13.0 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app

# Dependencies first: this layer is reused until uv.lock changes.
COPY pyproject.toml uv.lock README.md ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev
ENV PATH="/app/.venv/bin:$PATH"

# Models, downloaded once at build time. One copy of each: the runtime is
# offline and reads the official weights (verified on macOS with
# HF_HUB_OFFLINE=1).
ENV HF_HOME=/models/huggingface DOCLING_ARTIFACTS_PATH=/models/docling
ARG EMBEDDING_MODEL=BAAI/bge-m3
ARG RERANKER_MODEL=BAAI/bge-reranker-v2-m3
RUN hf download "$EMBEDDING_MODEL" --exclude "onnx/*" --exclude "imgs/*" \
 && if [ -n "$RERANKER_MODEL" ]; then hf download "$RERANKER_MODEL" --exclude "onnx/*"; fi \
 && docling-tools models download layout tableformer rapidocr -o "$DOCLING_ARTIFACTS_PATH" -q

ENV HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
    APP_ENV=production HOST=0.0.0.0 PORT=8000 \
    EMBEDDING_MODEL=$EMBEDDING_MODEL RERANKER_MODEL=$RERANKER_MODEL

COPY --from=web /web/dist /app/web
ENV WEB_DIR=/app/web

# Unprivileged user; models, code and web app are read-only for it.
RUN useradd --system --uid 10001 app
USER app

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"

# One process: each worker would load its own copy of the models (~4 GB).
CMD ["manufacturing-rag"]
