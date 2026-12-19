# TraceForge Live Demonstration Guide

## Recommended Primary Demo Scenario
**Scenario**: `furnace_overheating` (Seed `42`, `60` batches, `25` products/batch)  
**Why**: Demonstrates TraceForge distinguishing a subtle upstream `furnace` overheating fault from an amplified downstream `machining` vibration symptom.

## Step-by-Step Live Workflow
1. **Health & Overview**: `GET /health` and `GET /api/factory/analytics` to show production volume, defect rates, and data quality.
2. **Generate Scenario**: `POST /api/demo/generate` with `{"scenario": "furnace_overheating", "seed": 42, "batches": 60, "products_per_batch": 25}`.
3. **Run Investigation**: `POST /api/investigations` with `{"batch": "B0000", "defect": "crack"}`.
   - Highlight `hypotheses[0].stage == "furnace"`, `is_downstream_symptom == false`, and `machining` flagged as `is_downstream_symptom == true`.
4. **Lineage Graph**: `GET /api/investigations/{investigation_id}/lineage` to render the Cytoscape.js graph with highlighted root-cause node and evidence paths.
5. **Sensor Evidence**: `GET /api/operations/{operation_id}/sensors` to show the temperature excursion against contextual baseline and operating limits.
6. **Impact & Counterfactual**: `POST /api/impact` and `POST /api/counterfactuals` (`correct_furnace_temperature`) to show affected batches and estimated defects prevented.
7. **Reveal Ground Truth**: `GET /api/demo/evaluation` to confirm the engine's finding matches the injected fault.

## Backup Procedure
If live execution is unavailable, present the pre-measured benchmark results in [benchmarks/report.md](benchmarks/report.md) and [benchmarks/results.json](benchmarks/results.json), and run `.venv\Scripts\python.exe -m pytest -v` locally.
