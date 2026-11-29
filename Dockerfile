# Development and test image. A hardened production image is part of slice 7.
FROM python:3.12-slim-bookworm AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    UV_CACHE_DIR=/tmp/uv-cache \
    UV_PYTHON_DOWNLOADS=never \
    PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright \
    HOME=/tmp \
    PATH=/opt/venv/bin:$PATH

RUN pip install --no-cache-dir uv==0.5.11

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen && rm -rf /tmp/uv-cache && chmod -R a+rX /opt/venv

COPY . .
EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

# Adds a headless Chromium for Playwright end-to-end tests.
FROM base AS e2e
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 \
    && playwright install --with-deps chromium && chmod -R a+rX /opt/ms-playwright \
    && rm -rf /var/lib/apt/lists/*
