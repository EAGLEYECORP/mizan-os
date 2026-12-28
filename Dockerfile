# Multi-stage build: React/TS workbench is compiled, then served by the API.
# All base images and apt packages must be mirrored internally for offline installs.
FROM node:20-alpine AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.12-slim AS api
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
# OCR engines and language data are local; stage these packages from the
# internal offline mirror in a sovereign deployment.
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-fra tesseract-ocr-ara curl sqlite3 \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt ./
RUN pip install --no-cache-dir --require-hashes -r requirements.txt || pip install --no-cache-dir -r requirements.txt
COPY src/ ./src/
COPY migrations/ ./migrations/
COPY scripts/ ./scripts/
COPY --from=web /web/dist ./web/dist
RUN chmod +x scripts/*.sh
ENV PYTHONPATH=/app/src
ENV MIZAN_DB_URL=postgresql+psycopg://mizan@db:5432/mizan
ENV MIZAN_AUTH_MODE=oidc
ENV MIZAN_SOVEREIGN=1
ENV MIZAN_OCR_BACKEND=tesseract
ENV MIZAN_OCR_LANGS=fra,ara
ENV MIZAN_UPLOAD_DIR=/var/lib/mizan/uploads
ENV MIZAN_AUDIT_ANCHOR=/var/lib/mizan/audit-anchor.json
ENV MIZAN_WEB_DIST=/app/web/dist
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8000/api/health || exit 1
CMD ["python", "scripts/serve.py", "--host", "0.0.0.0", "--port", "8000"]
