# TraceForge Product Requirements Document

## Document Control

| Field | Value |
|---|---|
| Product | TraceForge |
| Full title | Cross-System Root-Cause Analysis for Multi-Stage Production Defects |
| Challenge reference | IND06, Industry 4.0 and Manufacturing |
| Document version | 2.0 |
| Document status | Draft for review |
| Product stage | Prototype. Backend implemented, frontend in development |
| Owner | Project lead |
| Related documents | [Architecture](ARCHITECTURE.md), [Design System](DESIGN_SYSTEM.md), [AI Agents](AI_AGENTS.md), [Workflow](WORKFLOW.md), [Evaluation](JUDGE_EVALUATION.md) |

### Revision History

| Version | Change |
|---|---|
| 1.0 | Initial requirements |
| 2.0 | Added measurable objectives, acceptance criteria, data requirements, release plan, traceability matrix and open questions |

### Requirement Status Conventions

| Status | Meaning |
|---|---|
| Implemented | Present in the backend, per the project explanation. Verify against the repository |
| Partial | Present in reduced form |
| Planned | Not yet started |

| Priority | Meaning |
|---|---|
| P0 | Required for the demonstration release |
| P1 | Important. Included if schedule allows |
| P2 | Desirable. Deferred without impact on core value |

---

## 1. Executive Summary

When a defect is detected at final inspection, its origin may lie several operations upstream. The evidence required to find it is distributed across ERP, MES, SCADA and QMS systems that use different identifiers, units and time references. Manual reconciliation takes days and frequently leads engineers to correct a downstream symptom instead of the upstream cause.

TraceForge integrates these systems, reconstructs the production lineage of a defective product, identifies abnormal process conditions relative to comparable production, ranks candidate root causes with quantified statistical evidence, determines which other products share the exposure, and estimates the effect of hypothetical corrective actions.

The product is positioned as decision support. Every output is an evidence-backed hypothesis, with supporting and conflicting evidence, that a qualified engineer confirms.

### Value Proposition

| Stakeholder | Value |
|---|---|
| Quality engineering | Shorter time from defect to a verified, ranked list of probable causes |
| Process engineering | Distinction between initiating events and downstream symptoms |
| Production management | Prioritised containment of exposed, uninspected product |
| Data and IT | Transparent integration with a measurable data-quality report |

---

## 2. Background and Problem Statement

### 2.1 Current State

Investigations typically proceed through manual exports and spreadsheet joins across four systems. Identifier formats differ (for example `L0042` and `LOT-0042`), temperatures are recorded in different units, and timestamps are not aligned. Defect detection may occur hours or days after the causal event.

### 2.2 Problems to Solve

| ID | Problem | Consequence |
|---|---|---|
| PR-1 | Heterogeneous identifiers, units and timestamps across systems | Slow, error-prone reconstruction of product history |
| PR-2 | Delay and distance between cause and detection | Incorrect station is investigated |
| PR-3 | Downstream anomalies resemble causes | Symptoms are corrected, defects persist |
| PR-4 | Product grades legitimately operate at different settings | Global thresholds produce false alarms |
| PR-5 | Batches are split and merged | Scope of affected product is unclear |
| PR-6 | Multiple concurrent faults | Single-cause assumptions give wrong answers |
| PR-7 | Lack of quantified exposure | Over-containment or defect escape |
| PR-8 | Black-box tools cannot be audited | Engineers do not trust or act on results |

### 2.3 Opportunity

Automating evidence gathering, alignment and comparison allows engineers to spend their time on judgement and verification rather than data preparation.

---

## 3. Objectives and Key Results

| Objective | Measurable target | Measurement method |
|---|---|---|
| O1. Identify the true root cause accurately | Top-1 and Top-3 accuracy reported with 95% confidence intervals across a difficulty sweep | Benchmark suite with seeded scenarios |
| O2. Avoid false attribution | Zero attributed causes in at least 50 healthy scenarios | Benchmark healthy set |
| O3. Separate cause from symptom | Downstream symptom ranked above its initiating event in fewer than 5% of adversarial scenarios | Adversarial benchmark set |
| O4. Contain exposure accurately | At least 99% recall of products truly exposed | Ground-truth comparison |
| O5. Deliver fast insight | Backend median investigation under 100 ms. User-visible results within 10 s of request | Latency benchmark, UI timing |
| O6. Be auditable | 100% of ranked hypotheses carry an evidence path and evidence identifiers | Automated check |
| O7. Be reproducible | Identical output for identical seed, scenario and configuration | Determinism test |
| O8. Be understood quickly | At least 4 of 5 new viewers can state the root cause after a three-minute demonstration | Usability session |

Current measured baseline: median investigation latency 29.85 ms, P95 39.88 ms, Top-1 100% on 45 fault scenarios, 0 of 10 healthy false attributions (synthetic data).

---

## 4. Scope

### 4.1 In Scope

- Seeded synthetic factory simulation covering ERP, MES, SCADA and QMS data
- Integration, normalisation, deduplication and data-quality reporting
- Lineage graph with upstream and downstream traversal
- Contextual anomaly detection and matched-cohort statistical analysis
- Hypothesis ranking with supporting and conflicting evidence
- Downstream impact analysis and what-if estimation
- REST API with streaming progress
- Web-based 3D investigation console with a 2D fallback
- Grounded natural-language copilot
- Investigation report export

### 4.2 Out of Scope

| Item | Rationale |
|---|---|
| Closed-loop control or machine configuration changes | Safety. TraceForge is read-only |
| Proof of causation | Requires controlled production experiments |
| Replacement of ERP, MES, SCADA or QMS | TraceForge consumes data from these systems |
| Real-time streaming at plant scale | Deferred to a later phase |
| Regulatory or safety sign-off | Remains with qualified personnel |
| Predictive forecasting of future defects | Different problem class |

---

## 5. Stakeholders and Users

### 5.1 Stakeholders

| Stakeholder | Interest |
|---|---|
| Quality assurance | Fast, defensible root-cause evidence |
| Process engineering | Accurate attribution of process conditions |
| Production management | Containment and cost control |
| Data and IT | Integration feasibility and data quality |
| Hackathon evaluators | Technical depth, correctness and demonstrability |

### 5.2 User Personas

| Persona | Role | Primary goal | Key capabilities used |
|---|---|---|---|
| QA Engineer | Investigates quality escapes | Determine why a batch is defective | Investigation, evidence, lineage |
| Process Engineer | Owns process parameters | Decide whether an excursion is a genuine fault | Anomaly timeline, evidence, conflicts |
| Production Supervisor | Controls shop-floor decisions | Decide which products to re-inspect | Impact analysis |
| Data Analyst | Validates data and methods | Confirm data integrity and reproduce results | Data quality, API, reports |
| Engineering Manager | Approves corrective action | Compare corrective options | What-if, reports |

---

## 6. Use Cases

| ID | Use case | Actor | Outcome |
|---|---|---|---|
| UC-1 | Investigate a defective batch | QA Engineer | Ranked hypotheses with evidence |
| UC-2 | Assess whether an anomaly is a real fault | Process Engineer | Evidence classifying it as initiating, symptom or harmless |
| UC-3 | Identify product requiring re-inspection | Production Supervisor | Prioritised list of exposed, uninspected product |
| UC-4 | Evaluate data reliability | Data Analyst | Data-quality report with unresolved references |
| UC-5 | Compare corrective actions | Engineering Manager | Estimated defects prevented with range and assumptions |
| UC-6 | Query results in natural language | Any user | Grounded answer citing evidence identifiers |
| UC-7 | Reproduce a result | Data Analyst, evaluator | Identical result from seed and configuration |
| UC-8 | Share findings | Any user | Exported report |

---

## 7. Functional Requirements

### 7.1 Data Foundation

| ID | Requirement | Priority | Status |
|---|---|---|---|
| FR-1 | The system shall generate a seeded synthetic factory dataset spanning ERP, MES, SCADA and QMS with at least five injected fault types, nuisance anomalies, delayed defects, missing data, and batch splits and merges | P0 | Implemented |
| FR-2 | The system shall normalise identifiers, timestamps and units and remove duplicate records | P0 | Implemented |
| FR-3 | The system shall produce a data-quality report listing unresolved references, duplicates and per-system completeness | P0 | Implemented |
| FR-4 | The system shall support a file-backed persistent analytical store | P1 | Partial |
| FR-5 | The system shall provide a scenario library including a hero case, multi-fault case, healthy case and hard-noise case, loadable on demand | P0 | Planned |
| FR-6 | The system shall retain source system and source record identifier for every canonical record | P1 | Planned |
| FR-7 | The system shall provide a connector interface allowing file or database sources to replace the simulator | P2 | Planned |

### 7.2 Investigation Engine

| ID | Requirement | Priority | Status |
|---|---|---|---|
| FR-8 | The system shall build a lineage graph and support upstream and downstream traversal for any batch or product | P0 | Implemented |
| FR-9 | The system shall compute contextual anomaly scores against comparable cohorts using robust statistics | P0 | Implemented |
| FR-10 | The system shall form exposed and control cohorts and report relative risk, absolute risk difference, confidence interval and effect size | P0 | Implemented |
| FR-11 | The system shall use batch-level inference and apply multiple-comparison correction | P0 | Implemented |
| FR-12 | The system shall rank hypotheses and attach supporting and conflicting evidence to each | P0 | Implemented |
| FR-13 | The system shall distinguish probable initiating events from downstream symptoms | P0 | Implemented |
| FR-14 | The system shall return an explicit insufficient-evidence status when minimum evidence thresholds are not met | P0 | Implemented |
| FR-15 | The system shall provide robustness evidence per hypothesis: E-value, negative-control test, dose-response trend, temporal-lag check and bootstrap ranking stability | P1 | Planned |
| FR-16 | The system shall assign a confidence tier (Strong, Plausible, Weak, Insufficient) according to documented rules | P1 | Planned |
| FR-17 | The system shall apply a documented confidence penalty for incomplete data | P1 | Planned |

### 7.3 Impact and What-If

| ID | Requirement | Priority | Status |
|---|---|---|---|
| FR-18 | The system shall list products exposed to a selected hypothesis, deduplicated and grouped by inspection status | P0 | Implemented |
| FR-19 | The system shall estimate defects prevented for furnace temperature correction, tool replacement and torque correction, and state assumptions | P0 | Implemented |
| FR-20 | The system shall report an uncertainty range with what-if estimates and indicate when an intervention is unsupported by data | P1 | Planned |

### 7.4 Interface Layer

| ID | Requirement | Priority | Status |
|---|---|---|---|
| FR-21 | The system shall expose REST endpoints for overview, data quality, batches, lineage, investigations, evidence, impact and counterfactuals | P0 | Implemented |
| FR-22 | The system shall expose graph data (nodes, edges, timestamps, anomaly scores) for a batch | P0 | Planned |
| FR-23 | The system shall expose windowed sensor series with reference bands | P0 | Planned |
| FR-24 | The system shall stream investigation progress events | P1 | Planned |
| FR-25 | The system shall export investigation reports in JSON and PDF | P1 | Planned |
| FR-26 | The system shall expose benchmark results | P1 | Planned |
| FR-27 | The system shall publish an OpenAPI specification from which client types are generated | P1 | Partial |

### 7.5 Investigation Console

| ID | Requirement | Priority | Status |
|---|---|---|---|
| FR-28 | The console shall provide a factory overview with data-quality indicators | P0 | Planned |
| FR-29 | The console shall allow selection of a batch and defect type and starting an investigation | P0 | Planned |
| FR-30 | The console shall display ranked hypotheses with tier, relative risk, interval and exposure counts | P0 | Planned |
| FR-31 | The console shall render the lineage in 3D and animate a camera traversal from the defect to the selected root-cause node | P0 | Planned |
| FR-32 | The console shall provide an evidence panel with statistics, sensor chart, supporting items and conflicting items | P0 | Planned |
| FR-33 | The console shall provide an impact view and a what-if view | P0 / P1 | Planned |
| FR-34 | The console shall present benchmark and limitations information | P1 | Planned |
| FR-35 | The console shall provide a 2D fallback, reduced-motion mode and keyboard operation | P0 | Planned |
| FR-36 | The console shall display a persistent statement that findings are hypotheses requiring confirmation | P0 | Planned |

### 7.6 Copilot

| ID | Requirement | Priority | Status |
|---|---|---|---|
| FR-37 | The copilot shall obtain every factual statement from read-only tools and cite evidence identifiers | P1 | Planned |
| FR-38 | A validator shall reject narrated numbers not present in tool output | P1 | Planned |
| FR-39 | The copilot shall fall back to templated narration when the language model is unavailable or validation fails | P1 | Planned |
| FR-40 | The copilot shall decline requests outside its tool scope, including machine control and safety sign-off | P1 | Planned |

---

## 8. Acceptance Criteria for P0 Capabilities

| ID | Scenario | Given | When | Then |
|---|---|---|---|---|
| AC-1 | Integration | Raw systems with mixed identifier formats and units | The data are loaded | Identifiers resolve to canonical keys, units are consistent, and unresolved references appear in the data-quality report |
| AC-2 | Root cause identified | The hero scenario with a furnace fault and a downstream vibration anomaly | An investigation runs for a defective batch | The furnace operation ranks first and the vibration anomaly is labelled a probable symptom |
| AC-3 | Healthy production | A scenario with only harmless excursions | An investigation runs | No cause is attributed and the status explains normal variation |
| AC-4 | Insufficient evidence | A scenario with too few exposed batches | An investigation runs | The status is insufficient evidence, and no ranking is presented as confident |
| AC-5 | Evidence traceability | Any ranked hypothesis | The evidence is requested | Statistics, supporting items, conflicting items and a lineage path are returned, each with an identifier |
| AC-6 | Impact | A selected hypothesis | Impact analysis runs | Exposed products are listed once each, grouped by defective, passed and awaiting inspection |
| AC-7 | What-if | A selected intervention | The estimate is requested | An estimate and assumptions are returned, with a range once FR-20 is delivered |
| AC-8 | Determinism | Identical seed, scenario and configuration | The investigation is run twice | Analytical outputs are identical |
| AC-9 | Console rewind | A completed investigation | The user selects the top hypothesis | The camera travels the lineage to the root-cause node and the evidence panel opens |
| AC-10 | Fallback | WebGL unavailable or reduced motion requested | The console loads | The 2D view provides the same investigation functions |
| AC-11 | Transparency | Any evidence screen | The screen is displayed | The hypothesis-not-proof statement is visible |

---

## 9. Non-Functional Requirements

| ID | Category | Requirement | Target |
|---|---|---|---|
| NFR-1 | Performance | Backend investigation latency at demonstration scale | Median under 100 ms, P95 under 250 ms |
| NFR-2 | Performance | End-to-end time to ranked results in the console | Under 10 s |
| NFR-3 | Performance | Console frame rate | At least 55 FPS on a mid-range laptop GPU, 30 FPS on mobile |
| NFR-4 | Performance | Initial console load | Under 3 s on broadband, under 400 kB gzipped JavaScript on the first route |
| NFR-5 | Reproducibility | Deterministic analytics | 100% identical outputs for identical inputs |
| NFR-6 | Reliability | Behaviour under missing or inconsistent data | No unhandled failure. Return warnings or insufficient-evidence status |
| NFR-7 | Explainability | Evidence coverage | 100% of ranked hypotheses have an evidence path |
| NFR-8 | Security | Input validation, restricted origins, read-only analytic access | Required |
| NFR-9 | Security | Language-model access limited to defined tools. Source free text treated as data | Required |
| NFR-10 | Accessibility | WCAG 2.2 AA contrast, keyboard operation, reduced-motion support | Required |
| NFR-11 | Portability | Single-command local start | `docker compose up` |
| NFR-12 | Maintainability | Automated tests and continuous integration | Tests pass on every change |
| NFR-13 | Observability | Structured logs with investigation identifier and per-stage timing | Required |
| NFR-14 | Scalability | Documented scaling curve and growth path | Published |

---

## 10. Data Requirements

### 10.1 Input Data

| Source | Entities | Minimum fields |
|---|---|---|
| ERP | Material lot, supplier | lot_id, supplier, grade, purity |
| MES | Batch, operation, machine | batch_id, operation_id, machine_id, start and end time, parent and child batch |
| SCADA | Sensor reading | machine_id, signal, value, unit, timestamp |
| QMS | Inspection | product_id, batch_id, defect_type, status, timestamp |

### 10.2 Data Handling Rules

- Original values and units are retained alongside normalised values.
- Records that cannot be linked are reported, not discarded silently.
- Defect labels may arrive late. Analyses state the inspection cut-off used.
- Simulator ground truth is stored separately and is never read by the investigation engine.

### 10.3 Data Quality Indicators

Unresolved reference count, duplicate count, missing-reading rate, per-system completeness score, and timestamp-skew estimate.

---

## 11. Success Metrics

| Metric | Definition | Target |
|---|---|---|
| Root-cause accuracy | Top-1 and Top-3 on fault scenarios | Reported with 95% CI across difficulty levels |
| False attribution rate | Healthy scenarios with an attributed cause | 0 across at least 50 scenarios |
| Symptom discrimination | Adversarial cases where a symptom outranks its cause | Under 5% |
| Exposure recall | Truly exposed products found | At least 99% |
| Faithfulness of narration | Narrated numbers that match tool output | At least 99% |
| Time to insight | Request to ranked result in console | Under 10 s |
| Demonstration comprehension | Viewers able to state the root cause | At least 4 of 5 |

---

## 12. Assumptions, Dependencies and Constraints

### Assumptions

- Material lot, batch, operation and product records are linkable, possibly with identifier normalisation.
- Defect labels originate from QMS and may be delayed.
- Synthetic data is representative enough for prototype evaluation. This is not established for real plants.

### Dependencies

- DuckDB, Polars, NetworkX, SciPy and FastAPI for the backend
- React, TypeScript and Three.js via React Three Fiber for the console
- An optional language-model provider for the copilot

### Constraints

- Prototype runs on a single workstation.
- Analytical outputs must be explainable and reproducible.
- No write access to production systems.

---

## 13. Release Plan

| Milestone | Content | Exit criterion |
|---|---|---|
| M0 Foundation | Simulator, integration, lineage, analysis, impact, what-if, API, tests, benchmark | Complete |
| M1 Interface readiness | Graph and sensor endpoints, scenario library, persistent store, streaming progress | AC-1 to AC-8 verified through the API |
| M2 Console vertical slice | Overview, investigate, ranked hypotheses, 3D lineage rewind, evidence panel | AC-9 to AC-11 |
| M3 Decision support | Impact, what-if with ranges, benchmark page, report export | AC-6, AC-7 in the console |
| M4 Assurance | Difficulty sweep, ablations, robustness checks, copilot, container and CI | O1 to O3 and O6 evidenced |
| M5 Submission | Demonstration script, recorded backup, documentation freeze | Demonstration rehearsed end to end |
| Future | Public-data validation, incremental ingestion, persistent graph store, calibrated uncertainty | Out of current scope |

---

## 14. Risks and Mitigations

| ID | Risk | Likelihood | Impact | Mitigation | Owner |
|---|---|---|---|---|---|
| R1 | Console development exceeds schedule | High | High | Build a vertical slice first. Keep the 2D layer functional independently of 3D | Frontend lead |
| R2 | Benchmark perceived as self-serving because data are self-generated | High | Medium | Difficulty sweep, held-out generator settings, confidence intervals, ablations | Analytics lead |
| R3 | Language-model output contains incorrect figures | Medium | High | Read-only tools, validator, templated fallback | AI lead |
| R4 | Over-interpretation as proven causation | Medium | High | Persistent hypothesis labelling, robustness evidence, limitations section | Product owner |
| R5 | Weak graphics hardware at the evaluation venue | Medium | Medium | Adaptive quality tiers, 2D fallback, recorded backup | Frontend lead |
| R6 | Results do not transfer to real data | Certain | Medium | State limitation clearly. Add public-dataset validation | Analytics lead |
| R7 | Schedule pressure reduces test coverage | Medium | Medium | Continuous integration and benchmark smoke run on every change | Engineering lead |

---

## 15. Open Questions

| ID | Question | Decision needed by |
|---|---|---|
| Q1 | Which public dataset (Bosch Production Line Performance or SECOM) will be used for external validation? | M4 |
| Q2 | Which language-model provider and model will the copilot use? | M4 |
| Q3 | Is a PDF report required for submission, or is JSON sufficient? | M3 |
| Q4 | What minimum number of exposed batches defines insufficient evidence? Calibrate on the benchmark | M1 |
| Q5 | Should the demonstration run entirely offline? | M5 |

---

## 16. Traceability Matrix

| Objective | Requirements | Verification |
|---|---|---|
| O1 Accuracy | FR-8 to FR-14 | Benchmark suite, AC-2 |
| O2 False attribution | FR-14, FR-15, FR-16 | AC-3, healthy benchmark |
| O3 Cause vs symptom | FR-13 | AC-2, adversarial benchmark |
| O4 Exposure | FR-18 | AC-6 |
| O5 Speed | NFR-1, NFR-2, FR-24 | Latency benchmark, console timing |
| O6 Auditability | FR-12, FR-6, NFR-7 | AC-5 |
| O7 Reproducibility | FR-1, NFR-5 | AC-8 |
| O8 Comprehension | FR-28 to FR-36 | Usability session, AC-9 to AC-11 |

---

## 17. Glossary

| Term | Definition |
|---|---|
| ERP | Enterprise Resource Planning system holding material and supplier records |
| MES | Manufacturing Execution System holding batches, operations and machines |
| SCADA | Supervisory Control and Data Acquisition system holding process signals |
| QMS | Quality Management System holding inspection results |
| Lineage | Directed relationships linking material lots, operations, batches and products |
| Exposure | Product passing through an operation or batch with an identified abnormal condition |
| Relative risk (RR) | Defect rate in the exposed cohort divided by the rate in the control cohort |
| MAD | Median absolute deviation, a robust measure of dispersion |
| Benjamini-Hochberg | Procedure controlling the false discovery rate across multiple tests |
| E-value | Minimum strength of an unmeasured confounder required to explain away an observed association |
| Initiating event | Process condition that begins a causal chain |
| Downstream symptom | Anomaly that follows and is likely produced by an initiating event |
| Insufficient evidence | Status returned when data do not support any ranked hypothesis |
