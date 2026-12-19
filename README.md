# TraceForge

Cross-System Root-Cause Analysis for Multi-Stage Production Defects (IND06).

## Overview
TraceForge integrates independent ERP, MES, SCADA, and QMS data into a DuckDB/Parquet analytical store and NetworkX production lineage graph, then performs contextual anomaly detection and cluster-robust (batch-aware) matched-cohort statistical analysis to rank root-cause hypotheses.

## Tech Stack
- **Backend**: Python 3.11+, FastAPI, Uvicorn, Pydantic
- **Analytics & Storage**: DuckDB, Apache Parquet, Polars, NumPy, SciPy
- **Graph**: NetworkX
- **Testing & Benchmarking**: Pytest, HTTPX

## Setup & Execution
```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

Start the backend:
```powershell
.venv\Scripts\python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

Run tests:
```powershell
.venv\Scripts\python -m pytest -v
```

Run adversarial benchmarks:
```powershell
.venv\Scripts\python -m benchmarks.run
```

## Docker Deployment
```bash
docker build -t traceforge-backend .
docker run -p 8000:8000 -e TRACEFORGE_CORS_ORIGINS="*" traceforge-backend
```

## Documentation
- [FRONTEND_API_GUIDE.md](FRONTEND_API_GUIDE.md): Complete API contract, TypeScript types, and Cytoscape.js/chart formats.
- [DEMO_GUIDE.md](DEMO_GUIDE.md): Live demonstration workflow and backup procedure.
- [benchmarks/report.md](benchmarks/report.md): Adversarial benchmark methodology and measured results.

## Known Limitations
- Synthetic manufacturing simulator is used for evaluation and demo scenarios.
- `create_app()` defaults to in-memory DuckDB unless `TRACEFORGE_DB_PATH` is configured.
