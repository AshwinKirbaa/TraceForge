# TraceForge: Project Explanation and Technical Approach

**Hackathon challenge:** IND06 — Cross-System Root-Cause Analysis for Multi-Stage Production Defects

**Domain:** Industry 4.0 and Manufacturing

**Repository:** https://github.com/AshwinKirbaa/TraceForge

## 1. What is TraceForge?

TraceForge is an industrial defect investigation platform. It helps manufacturing engineers understand why products become defective by integrating fragmented factory records, tracing production history, detecting abnormal operating conditions, comparing defect outcomes and ranking plausible root causes with supporting evidence.

Consider a factory producing automobile components. A product travels through raw material selection, furnace processing, machining, assembly and quality inspection. If a crack is discovered during final inspection, the initiating problem could have occurred several operations earlier. Excessive furnace temperature might alter material properties, and the material could then cause increased vibration during machining. Investigating the machining operation alone may overlook the upstream event.

TraceForge reconstructs the product's manufacturing history, examines relevant abnormal conditions and identifies other products exposed to suspected faults. Engineers can use its results to prioritize their investigation and inspection decisions.

The current implementation runs on reproducible synthetic factory data. It is an industrial investigation and decision-support prototype. Its findings are evidence-backed hypotheses requiring engineering confirmation before real production changes.

## 2. Why is this problem important?

Manufacturing information is often distributed among systems that record different aspects of production. Engineers need to connect these records to understand what happened to a defective product.

| System | Purpose | Example information |
|---|---|---|
| ERP — Enterprise Resource Planning | Material procurement and inventory | Supplier, material lot, purity, grade |
| MES — Manufacturing Execution System | Tracking production operations | Batch, machine, operation and timestamp |
| SCADA — Supervisory Control and Data Acquisition | Monitoring industrial processes | Temperature, vibration, torque |
| QMS — Quality Management System | Product inspection and quality | Product ID, crack, joint failure, inspection status |

The engineering challenges include fragmented identifiers, inconsistent measurement units, delayed defects, batch splitting and merging, multiple simultaneous faults, misleading downstream anomalies and incomplete records.

TraceForge automates the gathering and comparison of evidence needed for investigation.

## 3. Who uses it and for what purpose?

| User | Application |
|---|---|
| Quality assurance engineer | Investigate failed products and identify related batches |
| Process engineer | Examine unusual furnace, machining or assembly conditions |
| Production supervisor | Prioritize potentially exposed products for inspection |
| Industrial data analyst | Analyze associations between manufacturing conditions and defects |
| Engineering manager | Review evidence and compare hypothetical corrective actions |

A typical engineer starts by selecting a defective batch and defect type. The application produces a ranked investigation, supporting and conflicting evidence, manufacturing lineage, downstream exposure estimates and what-if results.

## 4. Example investigation

Suppose a factory produces 1,000 components and surface cracks appear during final inspection. The following is an illustrative example.

| Comparable group | Inspected products | Defective products | Defect rate |
|---|---:|---:|---:|
| Exposed to excessive furnace temperature | 200 | 60 | 30% |
| Normal furnace conditions | 800 | 16 | 2% |

The observed relative risk is 30% / 2% = 15. In this example, the exposed group has fifteen times the observed defect risk of the comparison group. The strength of this evidence depends on the quality of the comparisons, the number of independent production batches and other possible contributing factors.

Production lineage also shows that some affected furnace runs precede abnormal machining vibration. TraceForge considers whether that vibration is a downstream symptom of the earlier thermal condition.

```mermaid
flowchart LR
    A[Raw Material] --> B[Furnace Overheating]
    B --> C[Altered Material Properties]
    C --> D[Increased Machining Vibration]
    D --> E[Surface Cracks]
    style B fill:#b91c1c,color:#fff
    style D fill:#d97706,color:#fff
    style E fill:#b91c1c,color:#fff
```

## 5. System architecture

```mermaid
flowchart TD
    A[ERP Material Records] --> E[Data Integration]
    B[MES Operations] --> E
    C[SCADA Sensors] --> E
    D[QMS Inspections] --> E
    E --> F[(DuckDB Analytical Store)]
    E --> G[Production Lineage Graph]
    F --> H[Contextual Anomaly Analysis]
    G --> I[Upstream Candidate Discovery]
    H --> J[Matched-Cohort Statistics]
    I --> J
    J --> K[Ranked Hypotheses]
    K --> L[Evidence and Uncertainty]
    K --> M[Downstream Impact Analysis]
    K --> N[What-If Estimation]
    L --> O[FastAPI]
    M --> O
    N --> O
    O --> P[Planned Frontend Investigation Dashboard]
```

The backend uses a modular Python architecture. The analytical database stores manufacturing records and measurements, while a compact graph represents production relationships. FastAPI provides the interface used by the frontend.

## 6. Technical approach

### 6.1 Reproducible factory simulation

The simulator generates independent synthetic ERP, MES, SCADA and QMS records. It supports furnace overheating, progressive tool wear, material contamination, assembly torque abnormalities and calibration drift, along with harmless anomalies, delayed defects, missing readings, product-specific operating conditions, batch splits and merges.

A seeded random generator makes scenarios reproducible. Injected fault information is retained as evaluation ground truth, while investigation uses ordinary manufacturing observations. This makes experimentation possible without industrial hardware or confidential records.

### 6.2 Cross-system integration

The warehouse normalizes identifiers such as L0042 and LOT-0042, reconciles ISO timestamps, converts Fahrenheit readings to Celsius, deduplicates records and reports unresolved references.

It connects material lots, production operations, sensor measurements and inspection outcomes. Data quality reporting helps engineers assess how reliable the reconstructed production relationships are.

### 6.3 Production lineage graph

TraceForge represents manufacturing dependencies as a directed graph using NetworkX. Nodes represent entities such as material lots, operations, batches and products. Edges describe manufacturing relationships.

```mermaid
flowchart LR
    A[Material Lot] --> B[Furnace Run]
    B --> C[Batch A]
    B --> D[Batch B]
    C --> E[Product 1]
    C --> F[Product 2]
    D --> G[Product 3]
```

Backward traversal identifies relevant upstream events. Forward traversal identifies potentially exposed batches and products. Evidence paths connect a candidate operation to the affected batch.

A graph traversal has O(V + E) complexity over the visited graph, where V is the number of vertices and E the number of edges. High-frequency sensor readings stay in the analytical store, reducing graph size.

### 6.4 Contextual anomaly detection

Different product grades can legitimately require different operating temperatures, vibration ranges and torque settings. The analysis compares conditions with contextual reference cohorts rather than relying on one factory-wide operating baseline.

Operation features include central measurements, trend slopes and operating-limit excursions. Robust standardized deviations use the median and median absolute deviation (MAD):

    Robust z = 0.6745 × (measurement - median) / MAD

The median and MAD reduce the effect of extreme observations. The implementation has fallback dispersion measures for zero-MAD cases. Combining multiple feature deviations enables investigation of sustained shifts, trends and excursions.

Detected anomalies become candidates for further investigation.

### 6.5 Matched-cohort statistical analysis

For relevant anomalous operations, TraceForge compares exposed and control groups within comparable material grades. This reduces differences caused by distinct operating conditions. Other confounding factors may remain.

Relative risk is calculated as:

    RR = P(defect | exposed) / P(defect | unexposed)

The engine also computes an absolute risk difference, effect size, confidence interval, significance measurement and sample counts.

Products from the same manufacturing batch may share exposure and correlated outcomes. The implementation uses batch-level rates in a Mann-Whitney U test and incorporates between-batch rate variation when estimating uncertainty. Benjamini-Hochberg adjustment accounts for multiple hypothesis tests.

These techniques support evidence-based prioritization. The approximate confidence interval and cohort method would require independent statistical validation before use in production decisions.

### 6.6 Hypothesis generation and ranking

Each candidate contains its suspected production stage, machine, operation, anomaly score, relative risk, confidence interval, source lot, measurement time window, exposed batches, supporting evidence and conflicting evidence.

Ranking prioritizes statistically supported candidates, those classified as plausible initiating events, lower confidence bounds of relative risk and absolute risk differences.

The engine considers stage ordering and overlap among exposed batches when identifying possible downstream symptoms. This helps explain why one abnormal event may be secondary to an earlier event.

If adequate supporting evidence is unavailable, the backend returns an insufficient-evidence status. Statistical association and chronological ordering support investigation but cannot independently establish causation.

### 6.7 Downstream impact analysis

Given the exposed batches of a suspected hypothesis, the backend traverses relevant downstream relationships and deduplicates product IDs.

Results include:

- Total products exposed.
- Confirmed defective products for the selected defect type.
- Products that passed inspection for that defect.
- Products awaiting inspection.
- Related downstream batches.

This functionality helps engineers prioritize further quality checks and understand the potential scope of an incident.

### 6.8 What-if corrective analysis

The backend supports hypothetical interventions for furnace temperature, machining tool replacement and assembly torque correction. It compares the observed defect rate in exposed batches with an observed baseline from unexposed batches and uses the lower rate to estimate a corrected outcome.

The response includes estimated defects prevented, intervention description and underlying assumptions.

This is a simplified scenario estimator that assumes removal of the abnormal condition and an achievable control-group baseline. It does not execute a complete structural causal simulation of physical downstream variables. A controlled production experiment would be needed to validate an estimated improvement.

## 7. Why TraceForge is useful

| Capability | Practical benefit |
|---|---|
| Integration | Reduces time spent manually locating and joining records |
| Production lineage | Helps identify relevant earlier operations |
| Contextual anomalies | Accounts for legitimate differences in operation conditions |
| Statistical comparisons | Provides evidence for prioritizing hypotheses |
| Evidence paths | Makes investigations traceable and reviewable |
| Impact analysis | Helps determine which additional products need attention |
| What-if analysis | Lets engineers compare candidate corrective actions |

Potential industrial benefits include reduced investigation effort, more targeted inspection, lower scrap and rework, improved traceability and fewer unnecessary production interruptions. The prototype has not yet measured real factory cost savings or downtime reductions.

## 8. Why the architecture is efficient

| Optimization | Benefit |
|---|---|
| DuckDB and Parquet | Efficient column-oriented analytics and storage |
| Polars | Vectorized data transformations |
| Entity-level lineage graph | Avoids storing millions of measurements as graph nodes |
| Upstream traversal | Restricts candidate discovery to relevant operations |
| Operation-level feature computation | Reduces repeated processing of raw measurements |
| Contextual cohorts | Focuses comparisons on comparable production runs |
| Modular monolith | Reduces service communication and deployment overhead |
| Deduplicated impact traversal | Prevents repeated exposure counts |

This architecture supports analytical processing on a single workstation. Larger industrial deployment would require scale, concurrency, persistence and incremental-ingestion testing.

## 9. Measured benchmark results

The repository's recorded benchmark report evaluates 55 synthetic scenarios, including 45 fault scenarios and 10 healthy scenarios.

| Approach | Top-1 accuracy | Top-3 recall | Healthy-scenario false attribution rate |
|---|---:|---:|---:|
| Global association | 95.56% | 100% | 100% |
| Contextual anomaly only | 95.56% | 100% | 0% |
| TraceForge | 100% | 100% | 0% |

TraceForge correctly identified the top-ranked cause in 45 out of 45 evaluated fault scenarios, compared with 43 out of 45 for each baseline. All three approaches achieved 100% reported Top-3 recall. TraceForge and the contextual anomaly baseline had no false attributions among ten healthy scenarios, while the global association baseline flagged all ten.

| Performance metric | Recorded result |
|---|---:|
| Median investigation latency | 29.85 ms |
| P95 investigation latency | 39.88 ms |
| Median SCADA ingestion throughput | 49,638.3 records/sec |
| Reported peak memory, 100-batch scenario | 7.2 MB |

The measurements are recorded in the repository. Native and process-wide allocation measurements may differ from the reported memory figure. These results indicate prototype performance on controlled synthetic data. The small healthy-scenario sample limits estimation of field false attribution rates, and real industrial data would be required for external validation.

Sources: [Benchmark report](benchmarks/report.md) and [machine-readable results](benchmarks/results.json). Existing recorded measurements were used for this document without rerunning them.

## 10. Technology stack

| Technology | Purpose |
|---|---|
| Python | Simulation and investigation algorithms |
| NumPy | Numerical calculations and reproducibility |
| Polars | Data transformation |
| DuckDB | Analytical queries and investigation storage |
| Apache Parquet | Columnar data interchange |
| NetworkX | Production graph and traversal |
| SciPy | Statistical analysis |
| Pydantic | Request validation |
| FastAPI | API layer |
| Pytest | Automated tests |
| React and TypeScript | Planned user interface |

## 11. API and user workflow

| Endpoint | Purpose |
|---|---|
| GET /api/factory/overview | View factory summary |
| GET /api/data-quality | Review integration issues |
| GET /api/batches | List production batches |
| GET /api/batches/{batch}/lineage | Retrieve upstream and downstream identifiers |
| POST /api/investigations | Run an investigation |
| GET /api/investigations/{id} | Retrieve an investigation |
| GET /api/investigations/{id}/evidence | Review hypothesis evidence |
| POST /api/impact | Analyze product exposure |
| POST /api/counterfactuals | Estimate hypothetical corrections |

The planned frontend will let engineers select a batch and defect, inspect ranked hypotheses, visualize evidence paths, examine downstream exposure and compare simulations.

The current lineage API provides ancestor and descendant identifier lists. Complete graph nodes and edges and raw sensor windows would improve frontend visualization. The warehouse supports file-backed DuckDB when configured with a database path; the default API factory currently creates an in-memory warehouse.

## 12. What differentiates TraceForge?

The project combines production lineage, contextual anomaly analysis and comparative statistical investigation. Lineage establishes which operations relate to an affected batch. The statistical analysis evaluates how product outcomes differ between exposed and control cohorts. The resulting investigation provides ranked hypotheses, evidence paths, uncertainty and an exposure assessment.

This is especially useful for incidents involving misleading downstream anomalies, harmless operating excursions and product-specific conditions. The recorded benchmark demonstrates modestly improved top-ranked fault recovery across the evaluated synthetic scenarios. Further external validation is required to establish its generalization to industrial environments.

## 13. Current status and future scope

The backend includes the simulator, integration and lineage, contextual anomaly analysis, statistical investigation, impact and hypothetical-intervention modules, API endpoints, automated tests and benchmark artifacts.

Frontend integration is the next project phase.

Future enhancements could include validated real industrial datasets, incremental streaming ingestion, stronger causal models, external evaluation, calibrated uncertainty, production-grade graph and database scaling, and integration with manufacturing quality workflows.

## 14. How to explain this project in a hackathon or interview

TraceForge is an intelligent industrial defect investigation platform. When a defective product is discovered, it connects material, machine, sensor and inspection records to reconstruct the product's manufacturing history. Graph traversal identifies relevant upstream operations, contextual anomaly detection identifies unusual operating conditions, and matched-cohort statistical comparisons rank plausible causes. The system presents supporting evidence, uncertainty, downstream exposure and simulated corrective scenarios.

Its engineering contribution is converting fragmented manufacturing information into traceable, prioritized investigation results using efficient analytical processing and graph algorithms.

## 15. Implementation references

- [Factory simulator](backend/simulation.py)
- [Data integration and lineage](backend/storage.py)
- [Investigation engine](backend/analysis.py)
- [Impact and what-if analysis](backend/impact.py)
- [API interface](backend/main.py)
- [Test suite](tests/test_engine.py)
- [Benchmark runner](benchmarks/run.py)
- [Setup instructions](README.md)
