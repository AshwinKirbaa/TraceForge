# TraceForge Architecture Description

## Document Control

| Field | Value |
|---|---|
| System | TraceForge |
| Document version | 2.0 |
| Status | Draft for review |
| Audience | Engineers, reviewers, evaluators |
| Related documents | [PRD](PRD.md), [AI Agents](AI_AGENTS.md), [Design System](DESIGN_SYSTEM.md), [Workflow](WORKFLOW.md) |

### Status Conventions

| Label | Meaning |
|---|---|
| Implemented | Present in the backend per the project explanation. Verify against the repository |
| Proposed | Designed but not yet built |

---

## 1. Introduction

### 1.1 Purpose

This document describes the architecture of TraceForge: its structure, the reasons for key decisions, and how it satisfies the quality requirements in the PRD. It is the reference for implementation and review.

### 1.2 System Summary

TraceForge integrates ERP, MES, SCADA and QMS records, reconstructs production lineage for a defective product, ranks candidate root causes with statistical evidence, quantifies downstream exposure, and estimates the effect of hypothetical corrective actions. It is a read-only decision-support system.

### 1.3 Architectural Overview

The system is a modular monolith with five layers: data foundation, investigation core, agent layer, interface layer and experience layer. Entities (lots, operations, batches, products) are held in a compact graph. High-frequency sensor data is held in a columnar store and summarised into per-operation features.

---

## 2. Architectural Drivers

### 2.1 Key Requirements

| Driver | Source | Architectural implication |
|---|---|---|
| Heterogeneous source systems | PR-1 | Canonical model, normalisation stage, provenance on every record |
| Cause is distant from detection | PR-2 | Graph traversal over production lineage |
| Symptoms resemble causes | PR-3 | Ordering and overlap reasoning, robustness checks |
| Legitimate variation between grades | PR-4 | Cohort-relative scoring, no global thresholds |
| Products within a batch are correlated | PR-5 | Batch is the unit of statistical inference |
| Results must be auditable | PR-8, O6 | Evidence model with identifiers and provenance |
| Results must be reproducible | O7 | Seeded simulation, deterministic analytics, recorded configuration |
| Fast interaction | O5 | Entity-level graph, columnar sensor storage, streamed progress |

### 2.2 Quality Attribute Scenarios

| ID | Attribute | Stimulus | Response | Measure |
|---|---|---|---|---|
| QA-1 | Performance | User starts an investigation at demonstration scale | Ranked results returned | Median under 100 ms, P95 under 250 ms (measured 29.85 ms and 39.88 ms) |
| QA-2 | Explainability | User opens any ranked hypothesis | Statistics, supporting and conflicting evidence and lineage path are shown | 100% of hypotheses have evidence identifiers |
| QA-3 | Reproducibility | Same scenario, seed and configuration run twice | Identical analytical output | Zero differences |
| QA-4 | Robustness | Records contain unresolved references or missing readings | Analysis completes with warnings and reduced confidence | No unhandled failure |
| QA-5 | Honesty | Evidence is insufficient | System returns insufficient-evidence status | No ranked claim presented as confident |
| QA-6 | Security | LLM or user input contains hostile instructions | Input treated as data. No write or raw-query path exists | Zero actions outside defined tools |
| QA-7 | Availability of insight | WebGL or LLM unavailable | 2D interface and templated narration provide the same findings | All P0 flows completable |
| QA-8 | Scalability | Data volume grows by 10x | Latency grows sub-linearly and a documented growth path exists | Published scaling curve |
| QA-9 | Testability | A change is committed | Automated tests and benchmark smoke run | Pass before merge |

### 2.3 Constraints

- Single-workstation prototype deployment.
- Read-only access to analytical data. No write-back to production systems.
- Analytical results must be deterministic. Language-model output is limited to narration.

### 2.4 Design Principles

| Principle | Statement |
|---|---|
| Evidence over assertion | Every conclusion links to records, a test and a lineage path |
| Deterministic core | Analytics are reproducible and auditable. Language models only explain |
| Context before thresholds | Compare like with like by grade, machine and operation |
| Entities in the graph, signals in columns | Keeps the graph small and traversal fast |
| Fail honest | Prefer insufficient evidence to an unsupported answer |
| Modular boundaries | Components communicate through explicit interfaces so they can be separated later |

---

## 3. System Context (C4 Level 1)

```mermaid
flowchart LR
    ENG["Quality and process engineers"] --> TF["TraceForge"]
    SUP["Production supervisors"] --> TF
    ANA["Data analysts"] --> TF
    ERP[("ERP")] -.->|"data via connector"| TF
    MES[("MES")] -.->|"data via connector"| TF
    SCADA[("SCADA")] -.->|"data via connector"| TF
    QMS[("QMS")] -.->|"data via connector"| TF
    SIM["Seeded factory simulator"] -->|"prototype data"| TF
    LLM["Language-model provider (optional)"] <-.->|"narration only"| TF
```

| External element | Relationship | Notes |
|---|---|---|
| ERP, MES, SCADA, QMS | Data sources | Replaced by the simulator in the prototype. Connector interface is Proposed |
| Language-model provider | Optional narration service | Receives tool outputs only. Never database access |
| Users | Interactive consumers | Authenticated access is outside prototype scope |

---

## 4. Container View (C4 Level 2)

```mermaid
flowchart TB
    subgraph Client["Browser"]
        WEB["Investigation console: React, TypeScript, Three.js"]
    end
    subgraph Server["TraceForge server"]
        API["API service: FastAPI"]
        CORE["Investigation core"]
        AGENT["Agent layer"]
        STORE[("DuckDB and Parquet")]
        GRAPH["Lineage graph: NetworkX"]
        INV[("Investigation store")]
    end
    WEB -->|"HTTPS JSON and SSE"| API
    API --> AGENT
    AGENT --> CORE
    CORE --> STORE
    CORE --> GRAPH
    CORE --> INV
    AGENT -.-> LLMX["LLM provider"]
```

| Container | Technology | Responsibility | Status |
|---|---|---|---|
| Investigation console | React, TypeScript, React Three Fiber | Visualisation and interaction | Proposed |
| API service | FastAPI, Pydantic, Uvicorn | Request validation, routing, streaming, report export | Implemented (extensions Proposed) |
| Agent layer | Python | Orchestration, robustness checks, copilot, narrative validation | Proposed (wraps existing modules) |
| Investigation core | Python, Polars, SciPy | Anomaly scoring, cohort statistics, ranking, impact, what-if | Implemented |
| Analytical store | DuckDB with Parquet | Tabular data and operation features | Implemented. File-backed default Proposed |
| Lineage graph | NetworkX | Entity relationships and traversal | Implemented |
| Investigation store | DuckDB table or JSON files | Immutable investigation records | Proposed |

---

## 5. Layered Architecture

```mermaid
flowchart TB
    subgraph L5["Experience layer"]
        X1["Console pages"]
        X2["3D scenes"]
        X3["Evidence charts"]
        X4["Copilot panel"]
    end
    subgraph L4["Interface layer"]
        I1["REST endpoints"]
        I2["SSE progress stream"]
        I3["Schemas and validation"]
        I4["Report exporter"]
    end
    subgraph L3["Agent layer"]
        A1["Orchestrator"]
        A2["Analytic agents"]
        A3["Copilot and validator"]
    end
    subgraph L2["Investigation core"]
        C1["Anomaly scoring"]
        C2["Cohort statistics"]
        C3["Hypothesis ranking"]
        C4["Robustness checks"]
        C5["Impact analysis"]
        C6["What-if estimation"]
    end
    subgraph L1["Data foundation"]
        D1["Connectors and simulator"]
        D2["Entity resolution and normalisation"]
        D3["Lineage graph"]
        D4["Analytical store"]
        D5["Investigation store"]
    end
    L5 --> L4 --> L3 --> L2 --> L1
```

Dependency rule: each layer depends only on the layer beneath it. The core has no knowledge of HTTP or user interfaces, which keeps it testable in isolation.

---

## 6. Component View (C4 Level 3)

### 6.1 Data Foundation

| Component | Responsibility | Inputs | Outputs | Status |
|---|---|---|---|---|
| Simulator | Seeded synthetic ERP, MES, SCADA, QMS data with injected faults and ground truth | Scenario, seed | Raw tables, ground truth (stored separately) | Implemented |
| Connector interface | Uniform adapter contract for file or database sources | Source configuration | Raw tables | Proposed |
| Entity resolver | Map identifier variants to canonical keys | Raw identifiers | Canonical keys, unresolved list | Implemented |
| Normaliser | Align timestamps, convert units, remove duplicates | Raw records | Canonical records with provenance | Implemented (provenance Proposed) |
| Quality reporter | Summarise unresolved, duplicate and missing data | Normaliser output | Data-quality report | Implemented |
| Graph builder | Build lineage graph of lots, operations, batches, products | Canonical records | Directed graph | Implemented |
| Feature builder | Summarise sensor series per operation (central value, trend, excursions) | Sensor readings | Operation features | Implemented |

### 6.2 Investigation Core

| Component | Responsibility | Status |
|---|---|---|
| Candidate finder | Backward traversal from the defective batch to upstream operations | Implemented |
| Anomaly scorer | Robust standardised scores against comparable cohorts | Implemented |
| Cohort builder | Form exposed and control cohorts within comparable grades | Implemented |
| Statistician | Relative risk, risk difference, confidence interval, batch-level test, multiple-comparison correction | Implemented |
| Ranker | Order hypotheses, flag probable symptoms, assign tier, return insufficient evidence when warranted | Implemented (tier Proposed) |
| Robustness checker | E-value, negative control, dose-response, temporal lag, bootstrap stability, completeness penalty | Proposed |
| Impact analyser | Forward traversal, deduplicated exposure by inspection status | Implemented |
| What-if estimator | Stratified rate substitution with interval | Implemented (stratification and interval Proposed) |

### 6.3 Agent Layer

| Component | Responsibility | Status |
|---|---|---|
| Orchestrator | Run pipeline stages in order, emit progress events, handle partial failure | Proposed |
| Copilot | Answer natural-language questions through read-only tools | Proposed |
| Narrative validator | Verify narrated numbers and wording against tool output | Proposed |
| Templated narrator | Deterministic fallback narration | Proposed |

See [AI Agents](AI_AGENTS.md) for roles, tool contract and guardrails.

---

## 7. Data Architecture

### 7.1 Source Systems

| System | Entities | Key fields |
|---|---|---|
| ERP | Material lot, supplier | lot_id, supplier, grade, purity |
| MES | Batch, operation, machine | batch_id, operation_id, machine_id, start and end time, parent and child batch |
| SCADA | Sensor reading | machine_id, signal, value, unit, timestamp |
| QMS | Inspection | product_id, batch_id, defect_type, status, timestamp |

### 7.2 Canonical Model

```mermaid
erDiagram
    MATERIAL_LOT ||--o{ OPERATION : feeds
    MACHINE ||--o{ OPERATION : runs
    OPERATION ||--o{ BATCH_OPERATION : processes
    BATCH ||--o{ BATCH_OPERATION : undergoes
    BATCH ||--o{ PRODUCT : contains
    BATCH }o--o{ BATCH : "splits and merges"
    OPERATION ||--o{ SENSOR_READING : "measured by"
    OPERATION ||--o{ OPERATION_FEATURE : summarised
    PRODUCT ||--o{ INSPECTION : "checked by"
```

### 7.3 Integration Pipeline

1. **Identifier resolution.** Variants such as `L0042` and `LOT-0042` map to one canonical key.
2. **Time alignment.** Parse to a common timezone. A skew tolerance window is applied when matching events across systems (Proposed).
3. **Unit conversion.** Convert to canonical units. Retain original value and unit.
4. **Deduplication.** Natural key plus timestamp.
5. **Quality report.** Unresolved references, duplicates, missing-reading rate and per-system completeness.
6. **Provenance.** Each canonical record retains `source_system` and `source_record_id` (Proposed).

### 7.4 Storage Allocation

| Store | Contents | Rationale |
|---|---|---|
| DuckDB with Parquet | All tabular data and operation features | Embedded columnar analytics with no operational overhead |
| NetworkX graph | Lots, operations, batches, products and relations | Small graph, O(V + E) traversal over visited entities |
| Investigation store | Immutable investigation records (Proposed) | Replay, audit and comparison |

Sensor readings are never graph nodes. Only operation-level summaries are linked to the graph.

### 7.5 Data Retention and Integrity

- Simulator ground truth is stored in a separate schema and is not accessible to the investigation core.
- Investigation records are append-only and carry scenario, seed, configuration hash and software version.

---

## 8. Investigation Method

### 8.1 Pipeline

```mermaid
flowchart LR
    S1["1 Select batch and defect"] --> S2["2 Backward traversal"]
    S2 --> S3["3 Operation features"]
    S3 --> S4["4 Contextual anomaly scores"]
    S4 --> S5["5 Exposed and control cohorts"]
    S5 --> S6["6 Statistics and correction"]
    S6 --> S7["7 Initiator vs symptom reasoning"]
    S7 --> S8["8 Robustness checks"]
    S8 --> S9["9 Ranking and tiering"]
    S9 --> S10["10 Impact and what-if"]
```

### 8.2 Contextual Anomaly Score

```
robust_z = 0.6745 * (x - median) / MAD
```

The reference cohort shares material grade, machine and operation. A fallback dispersion estimate is used when MAD is zero.

### 8.3 Cohort Statistics

- Relative risk, absolute risk difference, effect size and confidence interval.
- Batch-level rates feed a Mann-Whitney U test, because batches are the independent units.
- Between-batch variance widens the interval.
- Benjamini-Hochberg correction is applied across hypotheses.

### 8.4 Robustness Checks (Proposed)

| Check | Purpose | Output |
|---|---|---|
| E-value, `RR + sqrt(RR * (RR - 1))` | Strength of unmeasured confounding needed to explain the association | Value and plain-language label |
| Negative control | Run the same test on an operation that cannot plausibly cause the defect | Pass if null |
| Dose-response | Defect rate increases with anomaly severity | Monotonic trend statistic |
| Temporal lag | Effect follows cause by a plausible delay | Lag distribution |
| Ranking stability | Bootstrap batches and re-rank | Share of resamples in which the rank holds |
| Completeness penalty | Missing data reduces confidence | Multiplier displayed with the score |

### 8.5 Confidence Tiers (Proposed)

| Tier | Illustrative rule |
|---|---|
| Strong | Adjusted p below 0.05, lower CI bound for RR above 1, negative control passes, E-value at least 2, stability at least 80% |
| Plausible | Statistically supported but fails one robustness check |
| Weak | Not significant after correction |
| Insufficient evidence | Too few exposed or control batches |

Thresholds are to be calibrated on the benchmark and recorded as configuration.

### 8.6 Impact and What-If

Impact analysis traverses forward from exposed batches and deduplicates by product identifier, grouping results as defective, passed, awaiting inspection and related downstream batches. What-if estimation substitutes the control-group defect rate for exposed batches, stratified by grade, with a bootstrap interval. When the control group is too small, the result is reported as unsupported.

---

## 9. Evidence Model

Each hypothesis owns an evidence set. Every item the user interface or the copilot presents carries an identifier.

```mermaid
flowchart LR
    H["Hypothesis H1"] --> E1["EV-01 Cohort statistics"]
    H --> E2["EV-02 Sensor window"]
    H --> E3["EV-03 Lineage path"]
    H --> E4["EV-04 Negative control"]
    H -.-> C1["CX-01 Weaker effect in one grade"]
    H -.-> C2["CX-02 Downstream anomaly follows"]
```

Evidence item schema:

| Field | Description |
|---|---|
| `id` | `EV-nn` for supporting, `CX-nn` for conflicting |
| `type` | statistic, sensor_window, lineage_path, robustness_check, data_quality |
| `claim` | One-sentence statement |
| `value` | Numeric or structured value |
| `source_refs` | Source system and record identifiers |
| `computed_by` | Component and version |
| `created_at` | Timestamp |

---

## 10. Interface Specification

### 10.1 Conventions

- JSON over HTTPS. Pydantic schemas generate an OpenAPI document. TypeScript client types are generated from it.
- Proposed: prefix routes with `/api/v1` and return RFC 7807 problem details for errors.
- Investigations are created with `202 Accepted` and an identifier, then streamed or polled.

### 10.2 Existing Endpoints (Implemented)

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/factory/overview` | Factory summary |
| GET | `/api/data-quality` | Integration issues |
| GET | `/api/batches` | Batch list |
| GET | `/api/batches/{batch}/lineage` | Upstream and downstream identifiers |
| POST | `/api/investigations` | Run an investigation |
| GET | `/api/investigations/{id}` | Retrieve an investigation |
| GET | `/api/investigations/{id}/evidence` | Evidence |
| POST | `/api/impact` | Exposure analysis |
| POST | `/api/counterfactuals` | What-if estimate |

### 10.3 Proposed Endpoints

| Method | Path | Returns |
|---|---|---|
| GET | `/api/batches/{id}/graph?depth=` | Nodes with type, label, timestamp, stage and anomaly score. Edges with kind |
| GET | `/api/operations/{id}/sensors?signal=&from=&to=` | Windowed series and reference band |
| GET | `/api/investigations/{id}/stream` | Server-sent events |
| GET | `/api/scenarios` | Scenario catalogue |
| POST | `/api/scenarios/{name}/load` | Load a scenario |
| GET | `/api/investigations/{id}/report?format=pdf\|json` | Exported report |
| GET | `/api/benchmarks` | Benchmark results |
| POST | `/api/copilot/chat` | Grounded chat |
| GET | `/api/health` | Liveness and version |

### 10.4 Progress Events

| Event | Payload |
|---|---|
| `stage_started` | stage name, index, total |
| `stage_completed` | stage name, duration, summary counts |
| `hypothesis_found` | hypothesis identifier, stage, tier |
| `completed` | investigation identifier, status |
| `failed` | error code, message |

### 10.5 Example Hypothesis Payload

```json
{
  "id": "H1",
  "stage": "furnace",
  "machine": "FRN-3",
  "operation": "OP-0412",
  "tier": "strong",
  "anomaly_score": 6.8,
  "relative_risk": 15.0,
  "rr_ci95": [8.1, 27.9],
  "risk_difference": 0.28,
  "adjusted_p": 0.0004,
  "e_value": 29.5,
  "stability": 0.93,
  "exposed_batches": ["B-211", "B-214", "B-217"],
  "supporting": ["EV-01", "EV-02", "EV-03", "EV-04"],
  "conflicting": ["CX-01", "CX-02"],
  "status": "ranked"
}
```

Values are illustrative.

---

## 11. Runtime Views

### 11.1 Investigation Request

```mermaid
sequenceDiagram
    actor U as Engineer
    participant UI as Console
    participant API as API service
    participant ORC as Orchestrator
    participant CORE as Investigation core
    participant DB as Stores
    U->>UI: Select batch and defect, start
    UI->>API: POST /api/investigations
    API->>ORC: start(batch, defect)
    API-->>UI: 202 Accepted with investigation id
    UI->>API: GET stream
    ORC->>CORE: traverse, score, compare
    CORE->>DB: read features, graph
    ORC-->>UI: stage_completed events
    ORC->>CORE: robustness checks, ranking
    ORC->>DB: persist immutable record
    ORC-->>UI: completed
    UI->>API: GET evidence, graph, sensors
    API-->>UI: JSON
    UI-->>U: Ranked hypotheses and camera traversal
```

### 11.2 Orchestrator States

```mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Tracing
    Tracing --> Scoring
    Scoring --> Comparing
    Comparing --> Challenging
    Challenging --> Ranking
    Ranking --> Assessing: hypotheses found
    Ranking --> InsufficientEvidence: none meet minimum
    Assessing --> Completed
    InsufficientEvidence --> Completed
    Tracing --> Failed: no linkable records
    Completed --> [*]
    Failed --> [*]
```

### 11.3 Copilot Request

```mermaid
sequenceDiagram
    actor U as User
    participant COP as Copilot
    participant T as Read-only tools
    participant V as Validator
    U->>COP: Question
    COP->>T: Tool calls
    T-->>COP: Results with evidence identifiers
    COP->>V: Draft answer
    alt validation passes
        V-->>U: Answer with evidence references
    else validation fails
        V-->>U: Templated narration from tool results
    end
```

---

## 12. Frontend Architecture

```mermaid
flowchart TB
    subgraph App["Application"]
        R["Router"]
        Q["Server state: TanStack Query"]
        Z["Client state: Zustand"]
    end
    subgraph Scene["Three.js scene via React Three Fiber"]
        W["World: lighting, fog, effects"]
        F["Factory line: instanced stations"]
        G["Lineage graph"]
        M["Anomaly markers"]
        C["Camera director"]
    end
    subgraph Hud["Document-object-model overlay"]
        P1["Hypothesis list"]
        P2["Evidence panel"]
        P3["Impact tables"]
        P4["What-if controls"]
        P5["Copilot"]
    end
    R --> App
    Q --> Scene
    Z --> Scene
    Z --> Hud
    Q --> Hud
```

Rules:

- A single selection store (selected hypothesis, selected node, current view) drives the camera, the panels and the highlighted lineage path.
- The 3D scene conveys relationships. Precise values appear only in the overlay as text.
- A 2D fallback reads the same stores and offers the same functions.
- Visual specifications are defined in the [Design System](DESIGN_SYSTEM.md).

---

## 13. Cross-Cutting Concerns

### 13.1 Security

| Concern | Control |
|---|---|
| Input validation | Pydantic schemas on all inputs |
| Access to data | Read-only analytical access. No write path to source systems |
| Cross-origin access | Explicit origin allow-list |
| Abuse | Rate limiting on the copilot endpoint |
| Language-model exposure | Receives tool outputs only. No raw query capability. Keys held server-side |
| Hostile content in data | Free-text source fields handled as data and never executed or interpreted as instructions |
| Authentication | Out of scope for the prototype. Required before any shared deployment |

### 13.2 Observability

| Area | Practice |
|---|---|
| Logging | Structured logs including investigation identifier |
| Metrics | Per-stage duration, investigation latency, record counts, error counts |
| Tracing | Request identifier propagated through the agent layer |
| Health | Liveness and version endpoint |

### 13.3 Error Handling

| Failure | Handling | User-visible result |
|---|---|---|
| Unresolved identifiers | Counted in the quality report. Completeness penalty applied | Warning on affected hypotheses |
| Too few exposed batches | Insufficient-evidence status | Explanatory message |
| Concurrent overlapping faults | Present both with overlap analysis | Joint presentation |
| Perfectly collinear exposures | Warning that exposures cannot be separated | Warning chip |
| Zero dispersion | Fallback dispersion estimate | None |
| Stream interruption | Client falls back to polling | Progress resumes |
| Language model unavailable | Templated narration | Copilot marked as basic mode |
| WebGL unavailable | 2D interface | Notice |

### 13.4 Configuration

| Variable | Purpose |
|---|---|
| `TF_DB_PATH` | Database file path |
| `TF_SEED` | Simulation seed |
| `TF_SCENARIO` | Default scenario |
| `TF_CORS_ORIGINS` | Allowed origins |
| `TF_LLM_PROVIDER`, `TF_LLM_API_KEY` | Optional copilot provider settings |
| `TF_TIER_THRESHOLDS` | Confidence tier thresholds |

---

## 14. Deployment View

```mermaid
flowchart LR
    subgraph Host["docker compose"]
        WEB["web: static console behind Nginx"]
        API["api: FastAPI with Uvicorn"]
        VOL[("volume: database and Parquet")]
    end
    WEB -->|"reverse proxy /api"| API
    API --> VOL
    API -.->|"optional"| LLM["LLM provider"]
```

Single-command start: `docker compose up --build`. Proposed.

---

## 15. Quality Assurance Strategy

| Level | Practice |
|---|---|
| Unit | Statistics, normalisation, traversal. Property-based tests for identifier and unit conversion (Proposed) |
| Scenario | Fixed seeds with expected top-ranked cause, healthy case and insufficient-evidence case |
| Benchmark | Difficulty sweep over noise, fault strength, concurrent faults and missingness. Ablations. Confidence intervals |
| Contract | OpenAPI schema to TypeScript type generation. Schema compatibility check in continuous integration |
| Agent | Numeric faithfulness, citation coverage, injection resistance (see AI Agents) |
| Interface | Browser tests with screenshots of key scenes and the 2D fallback |
| Continuous integration | Lint, type check, tests and benchmark smoke run on every change |

### Benchmark Design Requirements

- Training or tuning scenarios are separated from held-out scenarios, and tuned parameters are listed.
- Adversarial cases include a symptom with higher statistical significance than its cause, a harmless anomaly larger than the true fault, and a fault confined to one grade.
- Healthy set contains at least 50 scenarios.
- Metrics are reported with 95% confidence intervals.

---

## 16. Scalability and Evolution

| Stage | Limiting factor | Evolution step |
|---|---|---|
| Prototype | Single workstation | Current design |
| Larger data volume | Memory and scan cost | Partition Parquet by day and machine. Query in place with DuckDB |
| More users | Single process | Multiple workers, read-only replicas, result cache keyed by investigation configuration |
| Live data | Batch ingestion | Incremental ingestion with watermarks, event queue |
| Very large graphs | In-memory NetworkX | Persistent graph database behind the same traversal interface |
| Multi-plant | Single tenant | Tenant-scoped stores and access control |

A scaling curve (batches against latency and memory) is to be published with the benchmark report.

---

## 17. Architecture Decision Records

### ADR-1: DuckDB and Parquet for analytical storage
- **Status:** Accepted
- **Context:** Sensor volumes are high, queries are analytical, deployment must be simple.
- **Decision:** Use embedded DuckDB with Parquet interchange.
- **Consequences:** No server to operate and fast columnar scans. Limited concurrent writers. A server database may be needed for multi-user ingestion.

### ADR-2: Entity-level graph, signals in columns
- **Status:** Accepted
- **Context:** Representing every reading as a node would make traversal and memory costs grow with sensor volume.
- **Decision:** Graph holds lots, operations, batches and products. Sensor series are summarised into operation features.
- **Consequences:** Small, fast graph. Raw signal detail is retrieved on demand from the columnar store.

### ADR-3: Robust statistics for anomaly scoring
- **Status:** Accepted
- **Context:** Faults contaminate the mean and standard deviation of a reference population.
- **Decision:** Use median and MAD within comparable cohorts.
- **Consequences:** Stable scoring under contamination. Requires a fallback when dispersion is zero.

### ADR-4: Batch as the unit of inference
- **Status:** Accepted
- **Context:** Products in a batch share conditions, so product-level tests overstate significance.
- **Decision:** Use batch-level rates for hypothesis tests and widen intervals with between-batch variance.
- **Consequences:** More conservative inference. Requires enough batches per cohort, hence the insufficient-evidence state.

### ADR-5: Deterministic analytics, language model for narration only
- **Status:** Accepted
- **Context:** Engineers must be able to audit every figure.
- **Decision:** All numbers come from deterministic modules. The model calls read-only tools and a validator checks its output.
- **Consequences:** Auditable and reproducible. Narration quality depends on the provider, with templated fallback.

### ADR-6: Modular monolith
- **Status:** Accepted
- **Context:** Prototype schedule, single deployment target.
- **Decision:** One deployable with enforced layer boundaries.
- **Consequences:** Low operational cost. Components can be extracted later because dependencies run only downward.

### ADR-7: Server-sent events for progress
- **Status:** Proposed
- **Context:** Progress flows one way from server to client.
- **Decision:** Use SSE with polling fallback.
- **Consequences:** Simpler than WebSocket and works through standard proxies. Not suitable for bidirectional interaction, which is not required.

### ADR-8: React Three Fiber for the 3D console
- **Status:** Proposed
- **Context:** Scene state must follow application state (selection, view, quality tier).
- **Decision:** Use React Three Fiber on top of Three.js, with instanced rendering for high-count objects.
- **Consequences:** Declarative scenes and shared state. Requires care to keep React state out of the per-frame loop.

### ADR-9: Deterministic layout for the lineage scene
- **Status:** Proposed
- **Context:** Force-directed layouts are unstable and make demonstrations non-repeatable.
- **Decision:** Place nodes by stage (horizontal), machine and batch order (depth) and time.
- **Consequences:** Stable, repeatable visuals that encode time. Less compact for very dense graphs.

### ADR-10: Immutable investigation records
- **Status:** Proposed
- **Context:** Findings must be replayable and comparable.
- **Decision:** Persist each investigation with scenario, seed, configuration hash and software version. Do not mutate.
- **Consequences:** Strong auditability. Requires storage growth management.

---

## 18. Technical Debt and Open Items

| Item | Impact | Plan |
|---|---|---|
| Default in-memory database | Data lost on restart | Make file-backed storage default |
| Lineage endpoint returns identifiers only | Console cannot render the graph | Add graph endpoint |
| No streaming progress | Console cannot show pipeline stages | Add SSE |
| Memory figure measured for analysis step only | May be challenged | Report process-level memory as well |
| Tier thresholds not calibrated | Arbitrary cut-offs | Calibrate on held-out benchmark |
| No continuous integration | Regressions undetected | Add pipeline |
| No real-data validation | Unknown external validity | Validate on public datasets |

---

## 19. Target Repository Layout

```
TraceForge/
  backend/
    simulation.py
    storage.py
    analysis.py
    impact.py
    main.py
    robustness.py        (proposed)
    agents/              (proposed)
    connectors/          (proposed)
    schemas/             (proposed)
  frontend/              (proposed)
    src/
      scenes/  hud/  pages/  stores/  api/  design/  fallback2d/
  benchmarks/
    run.py
    sweep.py             (proposed)
    ablation.py          (proposed)
  tests/
  docs/
  docker-compose.yml     (proposed)
  README.md
```

---

## 20. Glossary

| Term | Definition |
|---|---|
| C4 model | Context, container, component, code: a hierarchy of architecture diagrams |
| ADR | Architecture decision record |
| SSE | Server-sent events, a one-way streaming protocol over HTTP |
| MAD | Median absolute deviation |
| RR | Relative risk |
| Lineage | Directed relationships linking lots, operations, batches and products |
| Provenance | Record of the source system and record from which a value was derived |
