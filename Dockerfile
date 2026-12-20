FROM python:3.11-slim

WORKDIR /app

RUN useradd --create-home --shell /bin/bash appuser

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./backend/
COPY frontend/ ./frontend/
COPY benchmarks/results.json ./benchmarks/results.json

ENV TRACEFORGE_HOST=0.0.0.0
ENV TRACEFORGE_PORT=8000
ENV TRACEFORGE_DB_PATH=/app/data/traceforge.duckdb
ENV TRACEFORGE_CORS_ORIGINS=*

RUN mkdir -p /app/data && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

CMD ["sh", "-c", "python -m uvicorn backend.main:app --host ${TRACEFORGE_HOST} --port ${TRACEFORGE_PORT} --workers 1"]

