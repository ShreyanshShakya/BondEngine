# syntax=docker/dockerfile:1

FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install only the runtime package and API extra. QuantLib and development
# dependencies are intentionally excluded from the production image.
COPY pyproject.toml README.md requirements-runtime.lock ./
COPY src ./src
RUN python -m pip install --upgrade "pip==26.3" \
    && python -m pip install -r requirements-runtime.lock \
    && python -m pip install --no-deps ".[api]"

# Run as an unprivileged identity; the app does not need a writable workdir.
RUN groupadd --system --gid 10001 bondforge \
    && useradd --system --uid 10001 --gid bondforge --no-create-home bondforge

USER 10001:10001

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).read()" || exit 1

# One worker is deliberate: curve/calendar registries are process-local memory.
# Scale horizontally only after defining shared registry/state semantics.
CMD ["uvicorn", "bondforge.api.app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
