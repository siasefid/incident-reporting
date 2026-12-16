FROM --platform=$BUILDPLATFORM node:22-alpine AS frontend-build

WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/index.html ./index.html
COPY frontend/public ./public
COPY frontend/vite.config.js ./vite.config.js
COPY frontend/src ./src
RUN npm run build

FROM python:3.13-slim AS runtime

ARG APP_VERSION=0.9.0
LABEL org.opencontainers.image.title="Interactive Information Security Incident Reporting Guide" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.description="Local research prototype incident reporting guide"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    APP_ENV=participant \
    APP_VERSION=${APP_VERSION} \
    DATABASE_PATH=/data/incident_reports.sqlite3 \
    FRONTEND_DIST_PATH=/app/frontend

WORKDIR /app
COPY backend/requirements-runtime.lock ./requirements-runtime.lock
RUN python -m pip install --no-cache-dir --no-compile -r requirements-runtime.lock \
    && adduser --disabled-password --gecos "" --uid 10001 appuser \
    && mkdir -p /data \
    && chown appuser:appuser /data

COPY backend/app ./app
COPY --from=frontend-build /build/frontend/dist ./frontend

USER appuser
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=5 \
    CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:8080/api/v1/health', timeout=2)"
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080", "--no-server-header"]
