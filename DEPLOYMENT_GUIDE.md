# TraceForge Deployment Guide

## Docker-Independent Deployment (Recommended when Docker VM disk is constrained)
Start directly with the project virtual environment and persistent DuckDB storage:
```powershell
.\scripts\start_backend.ps1
```
Or manually:
```powershell
$env:TRACEFORGE_DB_PATH="data/traceforge.duckdb"
$env:TRACEFORGE_CORS_ORIGINS="*"
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --workers 1
```

For Render/Railway native Python deployment (without Docker):
- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT --workers 1`
- **Note**: The Render free-tier Blueprint (`render.yaml`) uses temporary DuckDB storage (`/tmp/traceforge.duckdb`); investigations reset on free-tier container spin-down unless a paid persistent disk is attached.

## Docker Build & Local Container Run
Image size depends on dependency versions and architecture; measure the image produced by your build. No audited image-size artifact is available.

```bash
docker build -t traceforge-backend .
docker run -d \
  --name traceforge-backend \
  -p 8000:8000 \
  -v traceforge_data:/app/data \
  -e TRACEFORGE_DB_PATH=/app/data/traceforge.duckdb \
  -e TRACEFORGE_CORS_ORIGINS="*" \
  traceforge-backend
```

Verify health:
```bash
curl http://localhost:8000/health
```

## Environment Variables
| Variable | Default | Description |
|---|---|---|
| `TRACEFORGE_HOST` | `0.0.0.0` | Bind host |
| `TRACEFORGE_PORT` | `8000` | Bind port (set to `$PORT` on Render/Railway) |
| `TRACEFORGE_DB_PATH` | (in-memory) | Path to persistent DuckDB file |
| `TRACEFORGE_CORS_ORIGINS` | `*` | Comma-separated allowed frontend origins |

## Recommended Hosting (Hackathon)
- **Render Web Service (Docker)** or **Railway**:
  - Mount a persistent disk at `/app/data` and set `TRACEFORGE_DB_PATH=/app/data/traceforge.duckdb`.
  - Keep `--workers 1` (already configured in `Dockerfile`) for single-process DuckDB write safety.
  - Configure health check path `/health`.


## Frontend

The FastAPI service now serves the 17-page frontend at `/` after registering API routes. Docker includes `frontend/`; native Python deployments serve it from the checked-out repository. Open the service origin in a browser. The default API base is the same origin. Operational values remain empty if API requests fail.

Login/register are explicitly local profile demonstrations, not production authentication. Do not expose private production records without adding real authentication and authorization.
