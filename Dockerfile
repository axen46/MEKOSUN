# syntax=docker/dockerfile:1

FROM node:22-alpine AS frontend-builder
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci --no-audit --no-fund || npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=7860 \
    PIP_NO_CACHE_DIR=1

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
COPY data/ ./data/
COPY docs/fraud_playbooks.md ./docs/fraud_playbooks.md
COPY ui_server.py run_eval.py mcp_server.py schema.sql README.md ./
COPY --from=frontend-builder /web/dist ./frontend/dist

RUN rm -f /app/data/analyst_adjudications.json \
    && chmod -R a+rwX /app/data

EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python3 -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"7860\")}/api/status', timeout=3)" || exit 1

CMD ["sh", "-c", "python3 ui_server.py --host 0.0.0.0 --port ${PORT:-7860}"]
