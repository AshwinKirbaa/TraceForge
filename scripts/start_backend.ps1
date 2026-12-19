# Docker-independent startup script for TraceForge backend
$ErrorActionPreference = "Stop"
if (-not $env:TRACEFORGE_HOST) { $env:TRACEFORGE_HOST = "0.0.0.0" }
if (-not $env:TRACEFORGE_PORT) { $env:TRACEFORGE_PORT = "8012" }
if (-not $env:TRACEFORGE_DB_PATH) { $env:TRACEFORGE_DB_PATH = "data/traceforge.duckdb" }
if (-not $env:TRACEFORGE_CORS_ORIGINS) { $env:TRACEFORGE_CORS_ORIGINS = "*" }

New-Item -ItemType Directory -Force -Path (Split-Path $env:TRACEFORGE_DB_PATH) | Out-Null
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host $env:TRACEFORGE_HOST --port $env:TRACEFORGE_PORT --workers 1
