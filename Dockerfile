# syntax=docker/dockerfile:1
#
# Single-image build for one-service hosting (used by render.yaml): the FastAPI app
# serves both the API and the built React client from the same origin.
# Local development still uses docker-compose.yml (separate backend and nginx containers).

# ---- build the React client ----
FROM node:22-alpine AS client
WORKDIR /client
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ .
ENV VITE_API_URL=/api/v1
RUN npm run build

# ---- compile Python wheels ----
FROM python:3.13-slim AS wheels
WORKDIR /build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
COPY backend/requirements.txt .
RUN pip wheel --wheel-dir /wheels -r requirements.txt

# ---- runtime ----
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    FRONTEND_DIST=/app/static \
    PORT=8000

WORKDIR /app
RUN groupadd --system app && useradd --system --gid app --home /app app

COPY --from=wheels /wheels /wheels
RUN pip install /wheels/* && rm -rf /wheels

COPY --chown=app:app backend/ .
COPY --from=client --chown=app:app /client/dist /app/static
RUN sed -i 's/\r$//' docker-entrypoint.sh && chmod +x docker-entrypoint.sh

USER app
EXPOSE 8000

ENTRYPOINT ["./docker-entrypoint.sh"]
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips '*'"]
