# TraceForge

Cross-system investigation of multi-stage manufacturing defects. TraceForge normalizes synthetic ERP, MES, SCADA, and QMS records, reconstructs production lineage, ranks statistical hypotheses, analyzes exposure, and estimates hypothetical corrective actions.

**Decision support:** statistical association is not causal proof. An engineer must confirm findings before changing production. The current backend uses a seeded synthetic factory, not a connected industrial plant.

## Run the complete application

Requires Python 3.11 or later:

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m uvicorn backend.main:app --reload --port 8000
```

Open `http://localhost:8000/` for the frontend. API documentation is at `/docs`; health is at `/health`. The frontend is buildless HTML/CSS/JavaScript; no Node installation is required to serve it. Node is used only for the frontend audit tests.

Windows startup and hosting options are documented in [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md).

## Interface

The frontend contains separate landing, local profile sign-in/registration, Home, Dashboard, Investigations, Lineage, Sensors, Impact, What-if, Batches, Data Quality, Benchmarks, Scenarios, Copilot, Reports, and Settings pages.

- The cinematic 3D landing is a **conceptual production illustration**, not a live digital twin or an analysis result.
- Operational metrics, graphs, sensor traces, hypotheses, exposure, and estimates come exclusively from API responses. Disconnected and unavailable states display no invented values.
- The 2D lineage explorer uses backend nodes, edges, and hypothesis flags. Sensor views use actual returned measurement windows and operating references.
- The copilot uses deterministic templates over the selected investigation. It does not call a language model or invent supporting evidence.
- Reports export backend results and their dataset provenance. Exposure CSV contains actual aggregate counts, not fabricated per-batch inspection counts.
- Local profile screens demonstrate the frontend flow. They **do not create server accounts, authenticate users, or protect access**. Passwords are never stored or sent. Production identity and server-side authorization are not implemented.

See [frontend/README.md](frontend/README.md) for connection and state details.

## Backend capabilities

- Identifier and unit normalization, deduplication, and integration issue reporting.
- Material/operation/batch lineage, upstream traversal, and downstream exposure.
- Contextual robust anomaly scores and grade-matched comparisons.
- Batch-level inference, relative risk and confidence intervals, and multiple-testing correction.
- Supporting and conflicting evidence, with possible downstream-symptom classification.
- Explicit insufficient-evidence results when support thresholds are not met.
- Deduplicated exposure summaries and simplified rate-substitution what-if estimates.
- Eight seeded synthetic scenarios. Ground truth is available for evaluation separately from investigation.

The analytical store uses DuckDB/Parquet and the lineage graph uses NetworkX. FastAPI serves both API routes and the static frontend on the same origin. Docker includes the frontend.

## API examples

```sh
curl -X POST http://localhost:8000/api/investigations \
  -H 'Content-Type: application/json' \
  -d '{"batch":"B0000","defect":"crack"}'
```

Other endpoints include `/api/factory/overview`, `/api/factory/analytics`, `/api/data-quality`, `/api/batches`, batch and investigation lineage, operation sensor windows, `/api/impact`, `/api/counterfactuals`, `/api/benchmarks`, and `/api/demo/*`. See [FRONTEND_API_GUIDE.md](FRONTEND_API_GUIDE.md) and the generated `/docs` for exact schemas.

Configuration uses `TRACEFORGE_DB_PATH` and `TRACEFORGE_CORS_ORIGINS`. The latter is a comma-separated list of allowed frontend origins. Same-origin serving avoids a separate frontend CORS configuration. Use one backend worker for the prototype's dataset state.

## Evaluation and testing

```sh
python3 -m pytest -q
node --test frontend/tests/*.test.cjs
python3 -m benchmarks.run
```

The checked-in [benchmark artifact](benchmarks/results.json) and [report](benchmarks/report.md) record historical evaluation on 45 fault and 10 healthy synthetic scenarios. Their recorded scores and timings are not live production guarantees and were not reproduced during the frontend audit. The frontend's Benchmarks page identifies the artifact's source commit and does not reuse its values as operational metrics.

Audit results and explicit verification limits are in [frontend/AUDIT.md](frontend/AUDIT.md). Do not interpret a code-level audit as completed browser testing or industrial validation.

## Limitations

No real-plant validation, production authentication, causal proof, machine control, or uncertainty interval for the current what-if estimator is implemented. The 3D model is conceptual; actual data lineage is shown in 2D. The simulator and backend are prototypes, and concurrent dataset replacement is not production-hardened. A controlled trial is required to validate proposed corrective actions.

## Project documentation

- [Architecture.md](Architecture.md)
- [PRD.md](PRD.md)
- [Workflow.md](Workflow.md)
- [PROJECT_EXPLANATION.md](PROJECT_EXPLANATION.md)
- [DEMO_GUIDE.md](DEMO_GUIDE.md)
- [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md)

Planning documents describe intended capabilities as well as implemented ones; consult the source and audited frontend documentation for the delivered behavior. No `LICENSE` file is currently included.
