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

# Pango/HarfBuzz for WeasyPrint (PDF generation) and readable fonts for printed books.
RUN apt-get update && apt-get install -y --no-install-recommends \
        libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fontconfig \
        fonts-dejavu-core fonts-liberation2 \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir uv==0.5.11

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen && rm -rf /tmp/uv-cache && chmod -R a+rX /opt/venv

COPY . .
EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

# Production image for container hosts (Fly.io, Render, a VPS...): runtime dependencies only,
# static files collected at build time, gunicorn, and a non-root user.
#   docker build --target production -t everybranch .
#   docker run -e DJANGO_SETTINGS_MODULE=config.settings.production -e SECRET_KEY=... everybranch
# Run the PDF worker from the same image with: python manage.py run_worker
FROM python:3.12-slim-bookworm AS production
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PATH=/opt/venv/bin:$PATH \
    DJANGO_SETTINGS_MODULE=config.settings.production
RUN apt-get update && apt-get install -y --no-install-recommends \
        libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fontconfig \
        fonts-dejavu-core fonts-liberation2 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --uid 10001 --home-dir /app everybranch
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN pip install --no-cache-dir uv==0.5.11 \
    && uv sync --frozen --no-dev --no-cache \
    && pip uninstall -y uv
COPY --chown=everybranch:everybranch . .
# collectstatic needs settings but no secrets or database; a throwaway key satisfies the
# production guard for this one build step only.
RUN SECRET_KEY=build-only-collectstatic-key-not-used-at-runtime-000000 \
    EMAIL_HOST=x EMAIL_HOST_USER=x EMAIL_HOST_PASSWORD=x CSRF_TRUSTED_ORIGINS=https://x \
    DATABASE_URL=postgres://x@localhost/x \
    python manage.py collectstatic --noinput \
    && rm -rf /app/tests /app/seed/assets/*.tmp
USER everybranch
EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "60", "--access-logfile", "-"]

# Adds a headless Chromium for Playwright end-to-end tests.
FROM base AS e2e
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 \
    && playwright install --with-deps chromium && chmod -R a+rX /opt/ms-playwright \
    && rm -rf /var/lib/apt/lists/*
