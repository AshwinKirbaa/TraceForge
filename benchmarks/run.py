"""Adversarial benchmark suite comparing Baseline A, Baseline B, and TraceForge across 50+ scenarios."""
from __future__ import annotations

import json
import tracemalloc
from pathlib import Path
from time import perf_counter
import numpy as np

from backend.simulation import generate, STAGE_DEFECTS
from backend.storage import Warehouse
from backend.analysis import investigate, _robust_z


def _baseline_a_global(warehouse: Warehouse, batch: str, defect: str) -> list[str]:
    """Baseline A: Global statistical association without contextual matching or lineage."""
    rows = warehouse.db.execute(
        f"SELECT f.stage, avg(f.value), corr(f.value, CASE WHEN i.{defect} THEN 1.0 ELSE 0.0 END) AS c "
        f"FROM features f JOIN inspections i ON f.batch = i.batch "
        f"WHERE i.status = 'completed' GROUP BY f.stage"
    ).fetchall()
    scored = [(r[0], abs(r[2] or 0.0)) for r in rows if STAGE_DEFECTS.get(r[0]) == defect]
    scored.sort(key=lambda x: x[1], reverse=True)
    return [s[0] for s in scored]


def _baseline_b_anomaly_only(warehouse: Warehouse, batch: str, defect: str) -> list[str]:
    """Baseline B: Contextual anomaly score alone without statistical outcome association."""
    rows = warehouse.db.execute(
        "SELECT batch, stage, grade, value FROM features WHERE value IS NOT NULL"
    ).fetchall()
    by_cohort: dict[tuple[str, str], list[tuple[str, float]]] = {}
    for b, s, g, v in rows:
        by_cohort.setdefault((s, g), []).append((b, float(v)))
    scored = []
    for (s, g), items in by_cohort.items():
        if STAGE_DEFECTS.get(s) != defect:
            continue
        target_v = next((v for b, v in items if b == batch), None)
        if target_v is None:
            continue
        z = _robust_z(np.array([v for _, v in items]), target_v)
        if z > 3.0:
            scored.append((s, z))
    scored.sort(key=lambda x: x[1], reverse=True)
    return [s[0] for s in scored]


def _expected_stage(fault: str) -> str:
    if fault in {"furnace_overheating", "material_contamination"}:
        return "furnace"
    if fault in {"tool_wear", "calibration_drift"}:
        return "machining"
    return "assembly"


def run() -> None:
    # Build 55 reproducible scenarios: 45 fault scenarios (including adversarial) + 10 healthy
    fault_scenarios = []
    single_faults = ["furnace_overheating", "tool_wear", "material_contamination", "assembly_torque", "calibration_drift"]
    for i in range(45):
        seed = 4000 + i
        batches = 60 if i % 3 == 0 else (80 if i % 3 == 1 else 100)
        f = single_faults[i % len(single_faults)]
        defect = "joint" if f == "assembly_torque" else "crack"
        kwargs = {
            "seed": seed,
            "batches": batches,
            "products_per_batch": 25,
            "faults": (f,),
            "amplified_downstream": (i % 4 == 1 and f == "furnace_overheating"),
            "severe_harmless": (i % 4 == 2),
            "confounded_grade": (i % 3 == 0),
            "missing_sensor_rate": 0.12 if (i % 5 == 0) else 0.0,
        }
        fault_scenarios.append((_expected_stage(f), defect, kwargs))

    healthy_scenarios = [
        {"seed": 5000 + i, "batches": 60, "products_per_batch": 20, "faults": (), "severe_harmless": (i % 2 == 0), "confounded_grade": True}
        for i in range(10)
    ]

    metrics = {
        "baseline_a": {"top1": 0, "top3": 0, "false_attr": 0},
        "baseline_b": {"top1": 0, "top3": 0, "false_attr": 0},
        "traceforge": {"top1": 0, "top3": 0, "false_attr": 0},
    }
    latencies_ms: list[float] = []
    ingest_rates: list[float] = []

    # Measure latency & throughput WITHOUT tracemalloc overhead
    for expected_stage, defect, kwargs in fault_scenarios:
        factory = generate(**kwargs)
        t0 = perf_counter()
        w = Warehouse(factory)
        ingest_s = perf_counter() - t0
        ingest_rates.append(len(factory.scada) / max(ingest_s, 1e-6))
        try:
            a_ranks = _baseline_a_global(w, "B0000", defect)
            b_ranks = _baseline_b_anomaly_only(w, "B0000", defect)

            t1 = perf_counter()
            tf_res = investigate(w, "B0000", defect)
            latencies_ms.append((perf_counter() - t1) * 1000.0)
            tf_ranks = [h["stage"] for h in tf_res["hypotheses"] if h["supported"]]

            for name, ranks in [("baseline_a", a_ranks), ("baseline_b", b_ranks), ("traceforge", tf_ranks)]:
                if ranks and ranks[0] == expected_stage:
                    metrics[name]["top1"] += 1
                if expected_stage in ranks[:3]:
                    metrics[name]["top3"] += 1
        finally:
            w.close()

    for kwargs in healthy_scenarios:
        w = Warehouse(generate(**kwargs))
        try:
            if _baseline_a_global(w, "B0000", "crack"):
                metrics["baseline_a"]["false_attr"] += 1
            if _baseline_b_anomaly_only(w, "B0000", "crack"):
                metrics["baseline_b"]["false_attr"] += 1
            tf_res = investigate(w, "B0000", "crack")
            if tf_res["status"] == "supported_hypothesis":
                metrics["traceforge"]["false_attr"] += 1
        finally:
            w.close()

    # Measure peak memory separately on a representative 100-batch scenario
    tracemalloc.start()
    w_mem = Warehouse(generate(seed=9999, batches=100, products_per_batch=30, faults=("furnace_overheating",)))
    _ = investigate(w_mem, "B0000", "crack")
    w_mem.close()
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    n_scen = len(fault_scenarios)
    n_healthy = len(healthy_scenarios)
    results = {
        "scenarios_evaluated": n_scen,
        "healthy_scenarios_evaluated": n_healthy,
        "total_scenarios": n_scen + n_healthy,
        "methods": {
            k: {
                "top1_accuracy": round(v["top1"] / n_scen, 4),
                "top3_recall": round(v["top3"] / n_scen, 4),
                "false_attribution_rate": round(v["false_attr"] / n_healthy, 4),
            }
            for k, v in metrics.items()
        },
        "performance": {
            "median_investigation_latency_ms": round(float(np.median(latencies_ms)), 2),
            "p95_investigation_latency_ms": round(float(np.percentile(latencies_ms, 95)), 2),
            "median_ingestion_records_per_sec": round(float(np.median(ingest_rates)), 1),
            "peak_memory_mb": round(peak_bytes / (1024 * 1024), 2),
        },
    }

    out_dir = Path("benchmarks")
    (out_dir / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

    md_lines = [
        "# TraceForge Adversarial Benchmark Report",
        "",
        f"- **Fault Scenarios Evaluated**: {n_scen}",
        f"- **Healthy Scenarios Evaluated**: {n_healthy}",
        f"- **Total Scenarios**: {n_scen + n_healthy}",
        "",
        "## Accuracy Comparison",
        "",
        "| Method | Top-1 Accuracy | Top-3 Recall | False Attribution Rate |",
        "|---|---:|---:|---:|",
    ]
    for m_name, m_vals in results["methods"].items():
        md_lines.append(
            f"| {m_name} | {m_vals['top1_accuracy']:.2%} | {m_vals['top3_recall']:.2%} | {m_vals['false_attribution_rate']:.2%} |"
        )
    md_lines.extend([
        "",
        "## Performance (Measured Without Memory-Profiling Overhead)",
        "",
        f"- **Median Investigation Latency**: {results['performance']['median_investigation_latency_ms']} ms",
        f"- **P95 Investigation Latency**: {results['performance']['p95_investigation_latency_ms']} ms",
        f"- **Median Ingestion Throughput**: {results['performance']['median_ingestion_records_per_sec']} SCADA records/sec",
        f"- **Peak Memory Consumption (100-batch scenario)**: {results['performance']['peak_memory_mb']} MB",
    ])
    (out_dir / "report.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    run()
