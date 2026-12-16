FROM python:3.13-slim

ARG APP_VERSION=0.9.0
LABEL org.opencontainers.image.title="Incident Reporting Guide API" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.description="Local research prototype API"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY requirements-runtime.lock ./
RUN python -m pip install --no-cache-dir --no-compile -r requirements-runtime.lock \
    && adduser --disabled-password --gecos "" --uid 10001 appuser \
    && mkdir -p /data \
    && chown appuser:appuser /data

COPY app ./app
ENV APP_VERSION=${APP_VERSION}
USER appuser
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
