FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.21 /uv /usr/local/bin/uv

# MALLOC_MMAP_THRESHOLD_: Argon2 allocates ~19 MiB per password check; without this glibc keeps
# those blocks in per-thread heaps and memory balloons (40 threads: ~800 MiB vs ~115 MiB).
ENV PYTHONUNBUFFERED=1 \
    MALLOC_MMAP_THRESHOLD_=1048576 \
    UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/app/.venv/bin:$PATH"
WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
COPY scripts ./scripts

RUN useradd --system --uid 10001 app
USER app
EXPOSE 8000

# Migrate, seed (idempotent), then serve. No --proxy-headers on purpose: the app reads
# X-Forwarded-For itself (TRUSTED_PROXY_HOPS) so a client can't forge its IP.
CMD ["sh", "-c", "alembic upgrade head && python -m scripts.seed && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2"]
