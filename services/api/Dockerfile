# LungGuard main API image (Master Plan Section 15.4 item 10; decision DEC-02: CI builds and
# smoke-tests it; no hosted server yet). Build from the repository root:
#
#   docker build -f services/api/Dockerfile -t lungguard-api .
#
# Base images are pinned by digest. Dependencies come only from the committed uv.lock
# (--locked), without development tools. The app runs as an unprivileged user.

FROM ghcr.io/astral-sh/uv:0.13.7@sha256:96f40d3904aad8d0bd010539001d36c8e2188b981e1334471a90c4a1d93bb490 AS uv

FROM python:3.12.15-slim-bookworm@sha256:6a0e06f5ba0b373d051aabd3fffb9b873f27f9a2a3a14bcbe37dee6f0e3bbc70 AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PYTHON=python3.12 \
    UV_PROJECT_ENVIRONMENT=/app/.venv
WORKDIR /src
# The workspace's manifests first, so the dependency layer is cached until the lock changes.
COPY pyproject.toml uv.lock ./
COPY services/api/pyproject.toml services/api/
COPY services/tb/pyproject.toml services/tb/
COPY ml/pyproject.toml ml/
RUN uv sync --locked --no-dev --package lungguard-api --no-install-workspace
COPY services/api/app services/api/app
RUN uv sync --locked --no-dev --package lungguard-api --no-editable

FROM python:3.12.15-slim-bookworm@sha256:6a0e06f5ba0b373d051aabd3fffb9b873f27f9a2a3a14bcbe37dee6f0e3bbc70 AS runtime
RUN groupadd --system --gid 10001 lungguard \
    && useradd --system --uid 10001 --gid lungguard --no-create-home --shell /usr/sbin/nologin lungguard
COPY --from=build /app/.venv /app/.venv
# Migrations ship with the image so a deployment can run them with the same code.
COPY services/api/alembic.ini /app/alembic.ini
COPY services/api/alembic /app/alembic
ENV PATH=/app/.venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4)"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]
