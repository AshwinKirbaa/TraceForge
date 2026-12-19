"""Contextual anomaly detection and lineage-aware, cluster-robust root-cause investigation."""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Any
import numpy as np
from scipy.stats import mannwhitneyu
from .simulation import STAGE_DEFECTS, STAGES


def _robust_z(values: np.ndarray, target_val: float) -> float:
    """Compute robust modified z-score with zero-MAD fallback."""
    if len(values) < 3:
        return 0.0
    med = float(np.median(values))
    mad = float(np.median(np.abs(values - med)))
    if mad > 1e-12:
        return abs(0.6745 * (target_val - med) / mad)
    # Fallback to IQR or std if MAD is zero
    q75, q25 = np.percentile(values, [75, 25])
    iqr = float(q75 - q25)
    if iqr > 1e-12:
        return abs((target_val - med) / (iqr / 1.349))
    std = float(np.std(values))
    if std > 1e-12:
        return abs((target_val - med) / std)
    return 0.0


def _adjust_pvalues_bh(p_values: list[float]) -> list[float]:
    """Benjamini-Hochberg FDR adjustment."""
    m = len(p_values)
    if m == 0:
        return []
    indexed = sorted(enumerate(p_values), key=lambda x: x[1])
    adjusted = [1.0] * m
    prev = 1.0
    for rank_rev, (orig_idx, p) in enumerate(reversed(indexed)):
        rank = m - rank_rev
        val = min(prev, p * m / rank)
        adjusted[orig_idx] = min(1.0, val)
        prev = val
    return adjusted


def investigate(warehouse, batch: str, defect: str = "crack") -> dict[str, Any]:
    """Run lineage-aware, cluster-robust root-cause investigation for a batch and defect."""
    if defect not in {"crack", "joint"}:
        raise ValueError(f"Unknown defect type: {defect}")
    if not warehouse.graph.has_node(batch):
        raise ValueError(f"Unknown batch: {batch}")

    # 1. Defective product cohort in target batch
    target_insp = warehouse.db.execute(
        f"SELECT count(*), sum(CASE WHEN {defect} THEN 1 ELSE 0 END) "
        f"FROM inspections WHERE batch = ? AND status = 'completed'",
        [batch],
    ).fetchone()
    target_total = int(target_insp[0] or 0)
    target_defects = int(target_insp[1] or 0)

    # 2. Reconstruct upstream production history
    ancestors = warehouse.upstream_ancestors(batch)
    temporal_violations = warehouse.validate_temporal_consistency()

    # 3. Load contextual features (restrict to completed operations with adequate samples)
    rows = warehouse.db.execute(
        "SELECT operation, batch, stage, grade, machine_id, source_lot, "
        "start_epoch, end_epoch, value, peak, std_dev, trend_slope, "
        "max_excursion, frac_outside_limits, sample_count "
        "FROM features"
    ).fetchall()

    cohorts: dict[tuple[str, str], list[tuple[Any, ...]]] = defaultdict(list)
    for r in rows:
        if r[3] is not None and r[8] is not None and r[14] >= 12:
            cohorts[(r[2], r[3])].append(r)

    # Batch-level outcomes (completed inspections only)
    outcomes: dict[str, tuple[int, int]] = {}
    for b, f_cnt, n_cnt in warehouse.db.execute(
        f"SELECT batch, sum(CASE WHEN {defect} THEN 1 ELSE 0 END), count(*) "
        f"FROM inspections WHERE status = 'completed' GROUP BY batch"
    ).fetchall():
        outcomes[b] = (int(f_cnt or 0), int(n_cnt or 0))

    raw_hypotheses: list[dict[str, Any]] = []

    for (stage, grade), group in cohorts.items():
        if STAGE_DEFECTS.get(stage) != defect:
            continue
        if len(group) < 5:
            continue

        target_row = next((r for r in group if r[0] in ancestors), None)
        if target_row is None:
            continue

        vals = np.array([r[8] for r in group], dtype=float)
        slopes = np.array([r[11] if r[11] is not None else 0.0 for r in group], dtype=float)
        excursions = np.array([r[12] if r[12] is not None else 0.0 for r in group], dtype=float)

        # Compute multi-feature anomaly score for each operation in cohort
        op_scores: dict[str, float] = {}
        for r in group:
            z_val = _robust_z(vals, float(r[8]))
            z_slope = _robust_z(slopes, float(r[11] or 0.0))
            z_exc = _robust_z(excursions, float(r[12] or 0.0))
            op_scores[r[0]] = max(z_val, 0.8 * z_slope, 0.9 * z_exc)

        target_score = op_scores[target_row[0]]
        if target_score <= 3.0:
            continue

        abnormal_ops = [r for r in group if op_scores[r[0]] > 3.0]
        exposed_batches = {r[1] for r in abnormal_ops if r[1] in outcomes}
        control_batches = ({r[1] for r in group if r[1] in outcomes} - exposed_batches)

        if len(exposed_batches) < 2 or len(control_batches) < 2:
            continue

        # Cluster-aware (batch-level) defect rates to prevent pseudoreplication
        exp_rates = np.array([outcomes[b][0] / outcomes[b][1] for b in exposed_batches if outcomes[b][1] > 0], dtype=float)
        ctrl_rates = np.array([outcomes[b][0] / outcomes[b][1] for b in control_batches if outcomes[b][1] > 0], dtype=float)
        if len(exp_rates) < 2 or len(ctrl_rates) < 2:
            continue

        a = sum(outcomes[b][0] for b in exposed_batches)
        n1 = sum(outcomes[b][1] for b in exposed_batches)
        c = sum(outcomes[b][0] for b in control_batches)
        n0 = sum(outcomes[b][1] for b in control_batches)

        p1 = (a + 0.5) / (n1 + 1.0)
        p0 = (c + 0.5) / (n0 + 1.0)
        rr = p1 / p0
        rd = float(np.mean(exp_rates) - np.mean(ctrl_rates))

        # Cluster-robust SE for log(RR) using between-batch variance of rates
        se_exp = float(np.std(exp_rates, ddof=1) / math.sqrt(len(exp_rates))) / max(float(np.mean(exp_rates)), 1e-4)
        se_ctrl = float(np.std(ctrl_rates, ddof=1) / math.sqrt(len(ctrl_rates))) / max(float(np.mean(ctrl_rates)), 1e-4)
        se_cluster = math.sqrt(se_exp ** 2 + se_ctrl ** 2 + (1.0 / (a + 0.5) - 1.0 / (n1 + 1.0) + 1.0 / (c + 0.5) - 1.0 / (n0 + 1.0)))
        lower_ci = math.exp(math.log(rr) - 1.96 * se_cluster)
        upper_ci = math.exp(math.log(rr) + 1.96 * se_cluster)

        # Batch-level Mann-Whitney U test (one-sided: exposed > control)
        u_stat, p_val = mannwhitneyu(exp_rates, ctrl_rates, alternative="greater")

        # Cohen's h effect size
        cohens_h = 2.0 * (math.asin(math.sqrt(min(1.0, max(0.0, p1)))) - math.asin(math.sqrt(min(1.0, max(0.0, p0)))))

        # Traceable evidence paths
        paths = warehouse.evidence_paths(target_row[0], batch, max_paths=2)

        raw_hypotheses.append({
            "stage": stage,
            "operation": target_row[0],
            "machine_id": target_row[4],
            "source_lot": target_row[5],
            "grade": grade,
            "measurement_window": {"start_epoch": target_row[6], "end_epoch": target_row[7]},
            "relative_risk": round(rr, 4),
            "lower_ci": round(lower_ci, 4),
            "upper_ci": round(upper_ci, 4),
            "risk_difference": round(rd, 4),
            "cohens_h": round(cohens_h, 4),
            "p_value": float(p_val),
            "exposed_batches": sorted(exposed_batches),
            "exposed_batch_count": len(exposed_batches),
            "control_batch_count": len(control_batches),
            "exposed_products": n1,
            "control_products": n0,
            "defects": a,
            "anomaly_score": round(target_score, 4),
            "evidence_paths": paths,
            "is_downstream_symptom": False,
            "supporting_evidence": [
                f"Batch-level defect rate {np.mean(exp_rates):.3f} (n={len(exposed_batches)} batches) vs control {np.mean(ctrl_rates):.3f} (n={len(control_batches)} batches)",
                f"Contextual anomaly score {target_score:.2f} in {stage} ({grade}) at {target_row[4]}",
            ],
            "conflicting_evidence": [],
        })

    # Multiple-testing correction (Benjamini-Hochberg)
    adj_ps = _adjust_pvalues_bh([h["p_value"] for h in raw_hypotheses])
    for h, adj_p in zip(raw_hypotheses, adj_ps):
        h["adjusted_p"] = float(adj_p)
        h["supported"] = bool(adj_p < 0.05 and h["lower_ci"] > 1.0 and h["exposed_batch_count"] >= 3)
        if not h["supported"]:
            h["conflicting_evidence"].append(
                f"Insufficient statistical evidence after cluster-aware adjustment (adj_p={adj_p:.4f}, lower_ci={h['lower_ci']:.2f})"
            )

    # Distinguish upstream initiating faults from downstream symptoms
    stage_order = {s: idx for idx, s in enumerate(STAGES)}
    supported_stages = [h for h in raw_hypotheses if h["supported"]]
    for h in raw_hypotheses:
        if not h["supported"]:
            continue
        h_idx = stage_order.get(h["stage"], 99)
        for upstream_h in supported_stages:
            u_idx = stage_order.get(upstream_h["stage"], 99)
            if u_idx < h_idx:
                overlap = len(set(h["exposed_batches"]) & set(upstream_h["exposed_batches"]))
                if overlap >= 0.7 * len(h["exposed_batches"]):
                    h["is_downstream_symptom"] = True
                    h["conflicting_evidence"].append(
                        f"Likely downstream symptom of earlier {upstream_h['stage']} anomaly ({overlap}/{len(h['exposed_batches'])} shared exposed batches)"
                    )
                    break

    raw_hypotheses.sort(
        key=lambda h: (h["supported"], not h["is_downstream_symptom"], h["lower_ci"], h["risk_difference"]),
        reverse=True,
    )

    status = "supported_hypothesis" if any(h["supported"] for h in raw_hypotheses) else "insufficient_evidence"
    return {
        "batch": batch,
        "defect": defect,
        "target_batch_inspected": target_total,
        "target_batch_defects": target_defects,
        "status": status,
        "hypotheses": raw_hypotheses,
        "temporal_consistency_violations": len(temporal_violations),
        "caveat": "Statistical association in observational production data does not by itself establish causation.",
    }
