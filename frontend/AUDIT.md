# Frontend audit — 2026-12-20

Repository base: `b442fe12e08a9beb1b276736e81b1f440647cba3`.

## Findings corrected

- Removed invented production totals, exposure counts, completeness percentages, relative risks, confidence intervals, sensor series, defect rates, what-if outputs, and quantitative copilot replies.
- Removed decorative statistic sparklines that could be mistaken for measured trends.
- Disconnected/unavailable operational views now show empty states. A failed API request never substitutes example results.
- Historical benchmark numbers are loaded from an exact, commit-pinned snapshot of the repository artifact and are explicitly separated from current operational data.
- The quality API exposes integration counters, not per-system completeness percentages. The frontend now shows those counters without inventing percentages or denominators.
- The impact API exposes aggregate inspection states, not per-batch defect counts. Tables and CSV exports now use only actual returned aggregates and batch identifiers.
- Sensor charts plot returned samples with returned operating bands and contextual medians; valid zero-valued samples and references are preserved.
- Dataset/API/batch/defect changes invalidate dependent results. Selected-hypothesis changes clear prior sensor, impact, and what-if data. Scoped computed views survive separate-page navigation through session storage.
- Backend health is checked before stored results are restored. Connection failure clears operational caches. Investigation responses with mismatched batch, defect, or dataset are rejected.
- Copilot answers quote the selected backend evidence or computed exposure; they do not use predetermined risk ratios or product counts.
- Reports require actual investigation data, include provenance, and reject exposure export before impact is computed.
- The landing model and animation are identified as conceptual production illustrations, not a live twin, measured telemetry, or an actual cause attribution. Removed the unsubstantiated registered-trademark symbol.
- Preserved the explicit local-only profile flow. It does not create accounts or provide authentication, and passwords are never stored or transmitted.
- Added same-origin static frontend serving after API routes, included frontend files in Docker, corrected API examples/configuration/documentation links, and removed an unsupported Docker image-size claim.

## Verification performed

- `node --check frontend/assets/app.js`: PASS.
- `node --test frontend/tests/*.test.cjs`: **17 passed, 0 failed, 0 skipped**.
- `python3 -m compileall -q backend tests`: PASS.
- Historical benchmark snapshot equality against `benchmarks/results.json`: PASS (included in Node tests).
- All 17 page render functions, internal page targets, and unique element IDs: PASS (code-level tests).
- Tests cover disconnected states, exact backend field mapping, true zeros, insufficient evidence, cache invalidation/restoration, request schema, mismatched-response rejection, evidence-only narration, report prerequisites, password handling, and scene draw-path logic.

The JavaScript tests use a lightweight VM/DOM and WebGL-command harness. They verify data flow and finite geometry calculations, **not browser layout, GPU rendering, accessibility conformance, or frame rate**.

## Verification unavailable

- `python3 -m pytest -q`: BLOCKED during collection, exit 2: `ModuleNotFoundError: No module named 'duckdb'`. Local package inspection also found `polars` unavailable. Dependency installation cannot run with this session's restricted command networking. No backend test is counted as passing.
- The new real FastAPI static-route test is present in `tests/test_engine.py` but could not execute for the same dependency reason.
- Browser visual, responsive, keyboard, and live-backend end-to-end verification: NOT RUN. The session blocks local server binding and browser access to local files.
- Benchmark reproduction, Docker build, hosted deployment, production authentication, and real-plant validation: NOT RUN / NOT IMPLEMENTED as applicable. No success claim is made for them.

## Remaining product limitations

The factory backend is synthetic. Statistical association is not causal proof; what-if results use a simplified estimator without uncertainty intervals. Production access control is absent. The 3D landing is conceptual; actual lineage is shown in 2D. The backend's existing dataset replacement path is not concurrency-hardened. Operational deployment requires testing with the full dependencies and an appropriate identity/access design for private data.

## GitHub delivery status

Pushing the audited change set through the connected GitHub app was attempted. GitHub rejected `POST /repos/AshwinKirbaa/TraceForge/git/trees` with HTTP 403, `Resource not accessible by integration`. No tree, commit, or branch update was created by that attempt. `main` was rechecked and remained at the audit base commit. The connector must be granted repository write access before publication can resume.
