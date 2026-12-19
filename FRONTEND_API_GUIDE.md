# TraceForge Frontend API Integration Guide

Base URL (local): `http://localhost:8000`  
OpenAPI Schema: `http://localhost:8000/openapi.json`  
Interactive Docs: `http://localhost:8000/docs`

## CORS & Proxy Configuration
- Backend enables CORS via `TRACEFORGE_CORS_ORIGINS` (defaults to `*` for local development).
- Frontend environment variables:
  - Local: `VITE_API_BASE_URL=http://localhost:8000`
  - Deployed: `VITE_API_BASE_URL=<actual deployed backend URL>`
- Vite local dev proxy (`vite.config.ts`):
```ts
server: {
  proxy: {
    "/api": "http://localhost:8000",
    "/health": "http://localhost:8000",
  },
}
```

## Error Format
All `4xx` errors return JSON:
```json
{ "detail": "Human-readable error message" }
```
- `400`: Invalid parameter or unknown batch/intervention
- `404`: Resource not found (investigation, operation, benchmark results)
- `422`: Pydantic validation failure (e.g. invalid `defect` value)

---

## Endpoints

### 1. Health & Factory Overview
- `GET /health` -> `{ status: "ok", db_connected: boolean, dataset_version: string }`
- `GET /api/factory/overview` -> `{ total_batches, total_products, dataset_version, data_quality }`
- `GET /api/factory/analytics` -> Aggregate production volume, inspection summary, defect breakdown (`crack`, `joint`), recent batch defect rates, stage operation counts, and `data_provenance: "observed_synthetic"`.
- `GET /api/data-quality` -> `{ summary, issues, temporal_violations }`

### 2. Batches & Lineage Graph (Cytoscape.js)
- `GET /api/batches?limit=50&offset=0` -> `{ batches: [{ batch, grade, operations }], limit, offset }`
- `GET /api/batches/{batch}/lineage` -> Focused Cytoscape.js subgraph for `batch`:
```ts
interface LineageGraphResponse {
  batch: string;
  node_count: number;
  edge_count: number;
  nodes: Array<{
    data: {
      id: string;
      label: string;
      kind: "material_lot" | "operation" | "batch";
      stage: string | null;
      start_epoch: number | null;
      end_epoch: number | null;
      is_suspected_root_cause: boolean;
      is_downstream_symptom: boolean;
    };
  }>;
  edges: Array<{
    data: {
      id: string;
      source: string;
      target: string;
      relation: string;
      in_evidence_path: boolean;
    };
  }>;
  evidence_paths: string[][];
}
```
- `GET /api/investigations/{investigation_id}/lineage` -> Same Cytoscape.js structure, with `is_suspected_root_cause`, `is_downstream_symptom`, and `in_evidence_path` populated from the investigation.

### 3. Sensor Evidence (Charts)
- `GET /api/operations/{operation_id}/sensors?limit=200&downsample=true`
```ts
interface SensorEvidenceResponse {
  operation_id: string;
  batch: string;
  stage: string;
  grade: string;
  machine_id: string;
  unit: string | null;
  measurement_window: { start_epoch: number; end_epoch: number };
  operation_median: number | null;
  contextual_baseline: { median: number | null; mad: number | null };
  operating_limits: { low: number | null; high: number | null };
  total_points: number;
  returned_points: number;
  downsampled: boolean;
  measurements: Array<{ ts_epoch: number; value: number; unit: string }>;
}
```

### 4. Root-Cause Investigations
- `POST /api/investigations` with `{ "batch": "B0000", "defect": "crack" | "joint" }`
- `GET /api/investigations/{investigation_id}` -> Full persisted investigation result.
- `GET /api/investigations/{investigation_id}/evidence` -> Supporting/conflicting evidence and paths per hypothesis.
- `GET /api/batches/{batch}/investigation?defect=crack` -> Stateless investigation shortcut.

### 5. Impact Analysis & Counterfactuals
- `POST /api/impact` with `{ "exposed_batches": ["B0000", "B0001"], "defect": "crack" }`
- `POST /api/counterfactuals` with `{ "exposed_batches": ["B0000"], "intervention": "correct_furnace_temperature" | "replace_machining_tool" | "correct_assembly_torque" }` (returns `synthetic: true` and `assumptions`).

### 6. Benchmarks
- `GET /api/benchmarks` -> Returns measured `results.json` (`scenarios_evaluated`, `methods`, `performance`).

### 7. Interactive Demo Workflow
1. `GET /api/demo/scenarios` -> List available fault scenarios.
2. `POST /api/demo/generate` with `{ scenario, seed, batches, products_per_batch }` -> Activates new synthetic dataset.
3. `GET /api/demo/active` -> Active dataset metadata (no ground truth).
4. Run `POST /api/investigations` against the active dataset.
5. `GET /api/demo/evaluation` -> Reveals injected ground truth (`synthetic: true`) for live comparison.
6. `POST /api/demo/reset` -> Resets to default `furnace_overheating` (seed 42).
