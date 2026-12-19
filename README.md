# TraceForge

Cross-system root-cause analysis for multi-stage production defects.

![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Status](https://img.shields.io/badge/status-prototype-orange)

TraceForge is an industrial defect investigation platform. It integrates fragmented ERP, MES, SCADA and QMS records, reconstructs the manufacturing history of a defective product, ranks plausible root causes with statistical evidence, estimates downstream exposure, and evaluates hypothetical corrective actions.

Developed for hackathon challenge IND06 (Industry 4.0 and Manufacturing).

> TraceForge is a decision-support system. Its outputs are evidence-backed hypotheses that require engineering confirmation before any change to production.

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Getting Started](#getting-started)
- [API Reference](#api-reference)
- [Methodology](#methodology)
- [Benchmarks](#benchmarks)
- [Project Structure](#project-structure)
- [Documentation](#documentation)
- [Limitations](#limitations)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

## Overview

A defect found at final inspection often originates several operations upstream. An excessive furnace temperature may alter material properties, which in turn raises machining vibration, which finally produces surface cracks. Investigating the machining step alone would address a symptom rather than the cause.

The evidence needed to reconstruct this chain is spread across four systems that disagree on identifiers, units and timestamps:

| System | Purpose | Example data |
|---|---|---|
| ERP | Material procurement and inventory | Supplier, material lot, purity, grade |
| MES | Production execution | Batch, machine, operation, timestamps |
| SCADA | Process monitoring | Temperature, vibration, torque |
| QMS | Quality management | Product ID, defect type, inspection status |

TraceForge automates the gathering, alignment and comparison of this evidence so engineers can focus on judgement rather than data preparation.

## Features

- **Cross-system integration.** Normalises identifiers (for example `L0042` and `LOT-0042`), reconciles timestamps, converts units, deduplicates records and reports unresolved references.
- **Production lineage graph.** Directed graph of material lots, operations, batches and products. Backward traversal finds upstream candidates, and forward traversal finds exposed products.
- **Contextual anomaly detection.** Robust standardised deviations computed against comparable cohorts, so legitimate differences between product grades do not trigger false alarms.
- **Matched-cohort statistics.** Relative risk, absolute risk difference, confidence intervals, batch-level significance testing and multiple-comparison correction.
- **Ranked hypotheses.** Each candidate includes supporting evidence, conflicting evidence, and an assessment of whether it is an initiating event or a downstream symptom. The engine returns an explicit insufficient-evidence status when warranted.
- **Downstream impact analysis.** Deduplicated list of exposed products grouped by inspection status.
- **What-if analysis.** Estimated defects prevented under hypothetical corrections for furnace temperature, tool replacement and assembly torque.
- **Reproducible simulation.** Seeded synthetic factory with injected faults, nuisance anomalies, delayed defects, missing data, and batch splits and merges. Ground truth is retained for evaluation only.

Planned: a 3D investigation console, robustness checks, and a grounded AI copilot. See [Roadmap](#roadmap).

## Architecture

```mermaid
flowchart TD
    A["ERP"] --> E["Integration and normalisation"]
    B["MES"] --> E
    C["SCADA"] --> E
    D["QMS"] --> E
    E --> F[("DuckDB and Parquet")]
    E --> G["Lineage graph (NetworkX)"]
    F --> H["Contextual anomaly analysis"]
    G --> I["Upstream candidate discovery"]
    H --> J["Matched-cohort statistics"]
    I --> J
    J --> K["Ranked hypotheses"]
    K --> L["Impact analysis"]
    K --> M["What-if estimation"]
    K --> N["FastAPI"]
    L --> N
    M --> N
    N --> O["Investigation console (planned)"]
```

The backend is a modular Python monolith. High-frequency sensor data is held in a columnar analytical store, while a compact entity-level graph represents production relationships. This keeps traversal cost at O(V + E) over visited entities and avoids storing individual measurements as graph nodes.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the layered design, data model, API extensions and architecture decision records.

## Getting Started

### Prerequisites

- Python 3.11 or later
- Node.js 20 or later (frontend, when available)

### Installation

```bash
git clone https://github.com/AshwinKirbaa/TraceForge.git
cd TraceForge

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Run the API

```bash
uvicorn backend.main:app --reload --port 8000
```

Interactive documentation is served at `http://localhost:8000/docs`.

### Run the tests

```bash
pytest -q
```

### Reproduce the benchmark

```bash
python benchmarks/run.py
```

Results are written to `benchmarks/report.md` and `benchmarks/results.json`.

### Configuration

| Variable | Description | Default |
|---|---|---|
| `TF_DB_PATH` | Path to a file-backed DuckDB database | in-memory |
| `TF_SEED` | Simulation seed | fixed default |
| `TF_CORS_ORIGINS` | Allowed frontend origins | local development origins |

The commands and variables above reflect the intended layout. Confirm names against the repository before publishing.

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/factory/overview` | Factory summary |
| GET | `/api/data-quality` | Integration issues and unresolved references |
| GET | `/api/batches` | Production batches |
| GET | `/api/batches/{batch}/lineage` | Upstream and downstream identifiers |
| POST | `/api/investigations` | Run an investigation |
| GET | `/api/investigations/{id}` | Retrieve an investigation |
| GET | `/api/investigations/{id}/evidence` | Evidence for each hypothesis |
| POST | `/api/impact` | Downstream exposure analysis |
| POST | `/api/counterfactuals` | What-if estimate |

Example request:

```bash
curl -X POST http://localhost:8000/api/investigations \
  -H "Content-Type: application/json" \
  -d '{"batch_id": "B-217", "defect_type": "surface_crack"}'
```

Field names are illustrative. Refer to `/docs` for the authoritative schema.

## Methodology

1. **Integrate.** Records from the four systems are mapped to a canonical model.
2. **Trace.** The lineage graph is traversed backward from the affected batch to identify candidate upstream operations.
3. **Contextualise.** Operation features (central value, trend, limit excursions) are compared with a reference cohort using a robust standardised score:

   ```
   robust_z = 0.6745 * (x - median) / MAD
   ```

4. **Compare.** Exposed and control cohorts are formed within comparable material grades. The relative risk is:

   ```
   RR = P(defect | exposed) / P(defect | unexposed)
   ```

   Because products in a batch share exposure, batch-level rates are used in a Mann-Whitney U test, between-batch variation widens the interval, and Benjamini-Hochberg correction is applied across hypotheses.
5. **Rank.** Candidates are ordered by statistical support, plausibility as an initiating event, the lower confidence bound of RR, and absolute risk difference. Stage ordering and batch overlap are used to flag probable downstream symptoms.
6. **Act.** Exposure and what-if estimates are produced for the selected hypothesis.

Worked example: if 60 of 200 exposed products are defective (30%) and 16 of 800 unexposed products are defective (2%), the relative risk is 15.

## Benchmarks

Evaluated on 55 synthetic scenarios (45 fault, 10 healthy). Source: [`benchmarks/report.md`](benchmarks/report.md).

| Approach | Top-1 accuracy | Top-3 recall | Healthy false attribution |
|---|---:|---:|---:|
| Global association | 95.56% | 100% | 100% |
| Contextual anomaly only | 95.56% | 100% | 0% |
| TraceForge | 100% | 100% | 0% |

| Performance metric | Result |
|---|---:|
| Median investigation latency | 29.85 ms |
| P95 investigation latency | 39.88 ms |
| Median SCADA ingestion throughput | 49,638 records/s |

Interpretation notes:

- The data are synthetic and produced by this project's simulator. Results do not establish performance on industrial data.
- With 45 of 45 correct, the 95% Wilson lower bound on Top-1 accuracy is approximately 92%. With 0 of 10 false attributions, the 95% upper bound is approximately 28%.
- A difficulty sweep, component ablations and validation on public manufacturing datasets are planned.

## Project Structure

```
TraceForge/
├── backend/
│   ├── simulation.py      Factory simulator
│   ├── storage.py         Integration and lineage graph
│   ├── analysis.py        Investigation engine
│   ├── impact.py          Impact and what-if analysis
│   └── main.py            FastAPI application
├── frontend/              Investigation console (in progress)
├── benchmarks/            Benchmark runner, report and results
├── tests/                 Automated tests
├── docs/                  Design and planning documents
└── README.md
```

## Documentation

| Document | Description |
|---|---|
| [PRD](docs/PRD.md) | Problem definition, personas, requirements, success metrics, risks |
| [Architecture](docs/ARCHITECTURE.md) | System design, data model, pipeline, API, deployment, decision records |
| [Design System](docs/DESIGN_SYSTEM.md) | Visual tokens, 3D scene specification, components, accessibility |
| [AI Agents](docs/AI_AGENTS.md) | Agent roles, tool contract, guardrails, evaluation |
| [Workflow](docs/WORKFLOW.md) | Navigation and feature flows |
| [Evaluation](docs/JUDGE_EVALUATION.md) | Critical review and improvement plan |

## Limitations

- Evaluation uses synthetic data only. No validation on real factory data has been performed.
- Statistical association and temporal ordering support investigation but cannot establish causation.
- The what-if module is a simplified rate-substitution estimator, not a structural causal simulation. A controlled production trial is required to validate any predicted improvement.
- The healthy-scenario sample is small, so field false-attribution rates are uncertain.
- The reported peak memory figure covers the analysis step and may differ from process-wide usage.
- The prototype targets a single workstation. Scale, concurrency and incremental ingestion have not been tested.

## Roadmap

Completed:

- Simulator, integration, lineage, statistical investigation, impact and what-if modules
- REST API, automated tests and benchmark artifacts

In progress and planned:

- Graph and sensor-window API endpoints
- 3D investigation console
- Robustness checks: E-value, negative control, dose-response, ranking stability
- Difficulty-sweep benchmark with confidence intervals and ablations
- Grounded AI copilot with output validation
- Containerised deployment and continuous integration
- Validation on public datasets (for example Bosch Production Line Performance, SECOM)
- Incremental ingestion and persistent graph storage

## Contributing

Contributions are welcome. Open an issue to discuss significant changes before submitting a pull request. Before submitting, run `pytest` and the benchmark and confirm that results are not degraded.

## License

Released under the MIT License. Add a `LICENSE` file to the repository root.

## Acknowledgements

Developed for hackathon challenge IND06, Cross-System Root-Cause Analysis for Multi-Stage Production Defects.
