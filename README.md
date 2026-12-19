# TraceForge

Cross-System Root-Cause Analysis for Multi-Stage Production Defects (IND06).

## Setup

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

## Execution

Run automated tests:
```powershell
.venv\Scripts\python -m pytest -v
```

Run benchmark suite (outputs `benchmarks/results.json` and `benchmarks/report.md`):
```powershell
.venv\Scripts\python -m benchmarks.run
```

Start the FastAPI backend:
```powershell
.venv\Scripts\python -m uvicorn backend.main:app --reload
```

## Architecture

- `backend/simulation.py`: Reproducible multi-stage manufacturing simulator (ERP, MES, SCADA, QMS) with 5 fault types, harmless anomalies, batch splits/merges, delayed defects, and data quality issues.
- `backend/storage.py`: Data normalization, unit conversion, deduplication, DuckDB + Parquet analytical store, and NetworkX production lineage graph.
- `backend/analysis.py`: Contextual anomaly detection (median/MAD with zero-MAD fallback, trend slope, excursions) and cluster-aware (batch-level) matched-cohort root-cause investigation with Benjamini-Hochberg correction and upstream/downstream symptom distinction.
- `backend/impact.py`: Lineage-based downstream impact analysis and structural counterfactual simulation.
- `backend/main.py`: Typed FastAPI endpoints for factory overview, data quality, batches, lineage, investigations, evidence, impact, and counterfactuals.
