# TraceForge — Workflows & Navigation

How each feature behaves, what the user sees, and what happens behind the scenes. Diagrams use Mermaid and render on GitHub.

---

## 1. Site map and navigation

```mermaid
flowchart TD
    LAND["/ Landing: cinematic intro"] -->|"Enter the Forge"| FAC
    LAND -->|"Skip intro"| FAC
    FAC["/factory Overview + Data Quality"] --> INV
    FAC --> BEN["/benchmarks Trust and metrics"]
    FAC --> SCN["Scenario picker (modal)"]
    SCN --> FAC
    INV["/investigate Select batch + defect"] --> RUN["Running: pipeline stepper"]
    RUN --> RES["/investigate/:id Ranked hypotheses"]
    RES --> EVD["Evidence drawer"]
    RES --> LIN["/investigate/:id/lineage 3D lineage + rewind"]
    RES --> IMP["/investigate/:id/impact Exposure"]
    RES --> WIF["/investigate/:id/what-if Simulation"]
    RES --> REP["Export report"]
    LIN <--> EVD
    IMP --> WIF
    CPL["Copilot panel (global)"] -.-> RES
    CMD["Command bar Ctrl/Cmd+K (global)"] -.-> FAC
    CMD -.-> RES
```

### Global controls
| Control | Where | Action |
|---|---|---|
| Command bar | `Ctrl/Cmd+K` | Jump to a batch, hypothesis or view |
| Copilot | Right-side toggle | Open grounded chat |
| Quality toggle | Top bar | High / Medium / Low / 2D, reduced motion |
| Scenario | Top bar | Switch the loaded factory scenario |
| Esc | Anywhere | Reset camera to overview |

### Route table
| Route | Primary API calls | Camera shot |
|---|---|---|
| `/` | none | `intro-dolly` |
| `/factory` | `GET /api/factory/overview`, `GET /api/data-quality` | `overview-orbit` |
| `/investigate` | `GET /api/batches` | `focus-batch` |
| `/investigate/:id` | `GET /api/investigations/{id}` | stays |
| `/investigate/:id/lineage` | `GET /api/batches/{b}/graph`, evidence | `rewind-to-root` |
| `/investigate/:id/impact` | `POST /api/impact` | `impact-follow` |
| `/investigate/:id/what-if` | `POST /api/counterfactuals` | stays |
| `/benchmarks` | `GET /api/benchmarks` | idle |

---

## 2. Feature workflow: Landing and entry

```mermaid
flowchart LR
    A["Open site"] --> B{"WebGL available and motion allowed?"}
    B -->|"Yes"| C["Play 6s cinematic dolly"]
    B -->|"No or reduced motion"| D["Static hero + 2D mode"]
    C --> E["Title resolves, CTA: Enter the Forge"]
    D --> E
    E --> F{"Backend reachable?"}
    F -->|"Yes"| G["Go to /factory"]
    F -->|"No"| H["Banner: start API + retry"]
```

---

## 3. Feature workflow: Factory overview and data quality

```mermaid
sequenceDiagram
    actor U as User
    participant UI as Frontend
    participant API as API
    U->>UI: Open /factory
    UI->>API: GET /api/factory/overview
    UI->>API: GET /api/data-quality
    API-->>UI: counts, date range, scenario
    API-->>UI: unresolved refs, duplicates, completeness per system
    UI-->>U: 3D line with data-quality ring per station
    U->>UI: Click a station ring
    UI-->>U: Panel lists issues (e.g. 14 unresolved lot IDs in MES)
    U->>UI: Click "Investigate a defect"
    UI-->>U: Navigate to /investigate
```

**Why it matters:** it shows reliability *before* conclusions. Issues relevant to a later hypothesis are linked from its evidence.

---

## 4. Feature workflow: Scenario selection

```mermaid
flowchart TD
    A["Open Scenario picker"] --> B["Hero: furnace fault with downstream vibration"]
    A --> C["Multi-fault: furnace + tool wear"]
    A --> D["Healthy: harmless excursions only"]
    A --> E["Hard: noise + missing data"]
    B --> F["POST /api/scenarios/name/load"]
    C --> F
    D --> F
    E --> F
    F --> G["Rebuild warehouse + graph with seed"]
    G --> H["Refresh overview"]
```

---

## 5. Feature workflow: Run an investigation (core)

```mermaid
flowchart TD
    S["User selects defective batch + defect type"] --> V{"Valid selection?"}
    V -->|"No"| X["Inline validation message"]
    V -->|"Yes"| P["POST /api/investigations -> id"]
    P --> SSE["Open SSE stream"]
    SSE --> T1["1 Backward traversal"]
    T1 --> T2["2 Operation features"]
    T2 --> T3["3 Contextual anomaly scores"]
    T3 --> T4["4 Cohorts + statistics"]
    T4 --> T5["5 Skeptic checks"]
    T5 --> T6["6 Ranking"]
    T6 --> D{"Any hypothesis meets minimum evidence?"}
    D -->|"No"| I["Status: insufficient evidence"]
    D -->|"Yes"| R["Ranked hypotheses"]
    R --> IM["7 Impact + what-if precompute"]
    IM --> DONE["complete event"]
    I --> DONE
    DONE --> UIU["UI shows results, camera moves to top hypothesis"]
```

### Investigation lifecycle states
```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Running: Investigate clicked
    Running --> Complete: result ready
    Running --> InsufficientEvidence: none pass minimum
    Running --> Error: backend failure
    Error --> Running: retry
    Complete --> Idle: new selection
    InsufficientEvidence --> Idle: new selection
```

### What the user sees at each step
| Stage | 3D scene | HUD |
|---|---|---|
| 1 Backward traversal | Upstream path lights up from the batch | "Tracing 38 upstream operations" |
| 2–3 Features and anomalies | Operation blocks glow by anomaly score | Counter of anomalies found |
| 4 Cohorts and statistics | Exposed vs control clusters separate | "Comparing 14 vs 52 batches" |
| 5 Skeptic | Brief shield pulse on survivors | "Negative control passed" |
| 6 Ranking | Candidate nodes rank-labelled | Cards slide in |

*(Example text; counts depend on scenario.)*

---

## 6. Feature workflow: Ranked hypotheses

```mermaid
flowchart LR
    L["Hypothesis list"] --> H["Hover card"]
    H --> HP["Highlight evidence path in 3D"]
    L --> C["Click card"]
    C --> RW["Camera: rewind-to-root"]
    C --> ED["Evidence drawer opens"]
    L --> F["Filter by tier or stage"]
    L --> CMP["Compare two hypotheses side by side"]
```

Ordering: statistically supported, plausible initiating event, higher lower-CI-bound of RR, larger absolute risk difference. Downstream symptoms are labelled and visually linked to their suspected initiator.

---

## 7. Feature workflow: Evidence drawer

```mermaid
flowchart TD
    A["Select hypothesis"] --> B["GET /investigations/id/evidence"]
    B --> C["Summary tiles: RR, CI, adj p, risk difference, E-value, stability"]
    B --> D["Supporting evidence list EV-xx"]
    B --> E["Conflicting evidence list CX-xx"]
    B --> F["GET /operations/id/sensors"]
    F --> G["Sensor chart with reference band + excursion shading"]
    D --> H["Click item"]
    H --> I["3D highlights the related node or batch"]
    C --> J["Skeptic badge: checks passed"]
    E --> K["Click conflict -> jump to that hypothesis or cohort"]
```

Always visible at the bottom: **"Hypothesis, not proof. Confirm with an engineering trial."**

---

## 8. Feature workflow: Lineage 3D and "rewind"

```mermaid
sequenceDiagram
    actor U as User
    participant UI as Frontend
    participant API as API
    participant CAM as CameraDirector
    U->>UI: Open lineage view
    UI->>API: GET /batches/B-217/graph
    API-->>UI: nodes + edges + timestamps
    UI-->>U: Layered graph, defective batch highlighted
    U->>UI: Press "Rewind to origin"
    UI->>CAM: shot rewind-to-root(path)
    CAM-->>U: Camera retraces path against flow, particles reverse
    CAM-->>UI: arrived at root node
    UI-->>U: Root node flares amber, evidence drawer opens
    U->>UI: Toggle "Show downstream"
    UI-->>U: Forward flow to exposed batches
```

Interactions: click node → details panel (ID, type, timestamps, source system), `←/→` steps along the path, time scrubber filters by production time.

---

## 9. Feature workflow: Impact analysis

```mermaid
flowchart TD
    A["Select hypothesis"] --> B["POST /api/impact"]
    B --> C["Forward traversal from exposed batches"]
    C --> D["Deduplicate product IDs"]
    D --> E{"Group by status for selected defect"}
    E --> F["Defective"]
    E --> G["Passed inspection"]
    E --> H["Awaiting inspection"]
    E --> I["Related downstream batches"]
    F --> J["Sankey + table"]
    G --> J
    H --> J
    I --> J
    J --> K["Action: Export priority inspection list"]
```

The supervisor's key view is the **awaiting inspection** group. It is sorted by exposure strength and downstream proximity.

---

## 10. Feature workflow: What-if

```mermaid
flowchart TD
    A["Open what-if"] --> B["Choose intervention: furnace temp / tool replacement / torque"]
    B --> C["Adjust strength slider"]
    C --> D["POST /api/counterfactuals"]
    D --> E{"Control group large enough?"}
    E -->|"No"| F["Show: intervention not supported by data"]
    E -->|"Yes"| G["Estimate defects prevented + range"]
    G --> H["3D: exposed nodes fade as slider increases"]
    G --> I["Assumptions list"]
    I --> J["Note: simplified rate-substitution estimate, needs a controlled trial"]
```

---

## 11. Feature workflow: Copilot

```mermaid
sequenceDiagram
    actor U as User
    participant UI as Copilot panel
    participant COP as Copilot Agent
    participant T as Tools (read-only)
    participant V as Narrative Validator
    U->>UI: "Why do B-217 parts crack?"
    UI->>COP: message + current selection context
    COP->>T: run_investigation / get_evidence
    T-->>COP: results with evidence IDs
    COP-->>V: draft answer
    V->>V: check numbers and causal wording
    alt valid
        V-->>UI: answer with evidence chips
    else invalid
        V-->>COP: regenerate once
        COP-->>V: new draft
        V-->>UI: answer or templated fallback
    end
    U->>UI: Click chip EV-03
    UI-->>U: Evidence drawer + 3D highlight
```

---

## 12. Feature workflow: Report export

```mermaid
flowchart LR
    A["Click Export"] --> B["Choose JSON or PDF"]
    B --> C["GET /investigations/id/report"]
    C --> D["Includes: scenario, seed, config hash, data-quality summary"]
    D --> E["Ranked hypotheses + evidence + conflicts"]
    E --> F["Impact list + what-if with assumptions"]
    F --> G["Limitations section"]
    G --> H["Download"]
```

---

## 13. Feature workflow: Benchmarks and trust

```mermaid
flowchart TD
    A["Open /benchmarks"] --> B["GET /api/benchmarks"]
    B --> C["Method comparison table: global, contextual, TraceForge"]
    B --> D["Difficulty sweep chart"]
    B --> E["Ablation chart"]
    B --> F["Latency + scaling curve"]
    B --> G["Healthy-scenario false attribution"]
    C --> H["95% CIs shown"]
    D --> H
    A --> I["Limitations panel"]
    A --> J["Reproduce: make bench, with seed"]
```

---

## 14. Data pipeline workflow (backend)

```mermaid
flowchart LR
    SIM["Simulator seed + scenario"] --> RAW["Raw ERP / MES / SCADA / QMS tables"]
    RAW --> N1["Normalise IDs"]
    N1 --> N2["Align timestamps"]
    N2 --> N3["Convert units"]
    N3 --> N4["Deduplicate"]
    N4 --> DQ["Data-quality report"]
    N4 --> DB[("DuckDB + Parquet")]
    N4 --> GR["Lineage graph"]
    DB --> FE["Operation features"]
    FE --> READY["Ready for investigation"]
    GR --> READY
```

---

## 15. Error and edge-case handling

| Situation | System behaviour | User sees |
|---|---|---|
| API unreachable | Retry with backoff, keep last good state | Banner with retry |
| WebGL unsupported or context lost | Switch to 2D fallback | Toast: "Using 2D view" |
| Low FPS | Auto-lower quality tier | Subtle quality indicator |
| No hypothesis passes minimum evidence | Status `insufficient_evidence` | Explanatory empty state |
| Healthy scenario | No attributed cause | "Operating conditions consistent with normal variation" |
| Unresolved IDs affecting a hypothesis | Completeness penalty | Warning chip on card |
| Two overlapping faults | Present both, show overlap | "Two initiating events overlap on B-211…B-220" |
| LLM unavailable or answer fails validation | Templated narration | Copilot labelled "basic mode" |
| SSE connection drops | Poll `GET /investigations/{id}` | Stepper resumes |

---

## 16. End-to-end journey (hero scenario)

```mermaid
journey
    title QA engineer investigates cracked parts
    section Orient
      Open overview and check data quality: 4: Engineer
      Select defective batch B-217, defect "surface crack": 5: Engineer
    section Investigate
      Watch pipeline run: 5: Engineer
      Read ranked hypotheses: 5: Engineer
      Rewind to furnace origin: 5: Engineer
    section Verify
      Inspect sensor window and conflicts: 4: Engineer
      Review Skeptic checks: 4: Engineer
    section Act
      Open impact view, list uninspected products: 5: Engineer, Supervisor
      Try furnace what-if: 4: Manager
      Export report: 4: Engineer
```
