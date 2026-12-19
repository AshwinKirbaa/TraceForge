"""Downstream impact analysis and structural counterfactual simulation."""
from __future__ import annotations

from typing import Any


def analyze_impact(warehouse, exposed_batches: list[str], defect: str = "crack") -> dict[str, Any]:
    """Trace downstream impact from exposed batches without duplicate counting."""
    if defect not in {"crack", "joint"}:
        raise ValueError(f"Unknown defect type: {defect}")

    downstream_batches: set[str] = set()
    exposed_products: set[str] = set()

    for b in exposed_batches:
        if not warehouse.graph.has_node(b):
            continue
        downstream_batches.add(b)
        for node in warehouse.downstream_exposure(b):
            kind = warehouse.graph.nodes[node].get("kind")
            if kind == "batch":
                downstream_batches.add(node)
            elif kind == "product":
                exposed_products.add(node)

    if not downstream_batches:
        return {
            "defect": defect,
            "exposed_batches": [],
            "downstream_batches": [],
            "total_exposed_products": 0,
            "confirmed_defects": 0,
            "passed_inspection": 0,
            "awaiting_inspection": 0,
            "potentially_affected_products": 0,
        }

    placeholders = ",".join(["?"] * len(downstream_batches))
    rows = warehouse.db.execute(
        f"SELECT product, status, {defect} FROM inspections WHERE batch IN ({placeholders})",
        list(downstream_batches),
    ).fetchall()

    confirmed_defects = 0
    passed_inspection = 0
    awaiting_inspection = 0
    seen_products: set[str] = set()

    for prod, status, is_def in rows:
        if prod in seen_products:
            continue
        seen_products.add(prod)
        if status == "pending":
            awaiting_inspection += 1
        elif is_def:
            confirmed_defects += 1
        else:
            passed_inspection += 1

    return {
        "defect": defect,
        "exposed_batches": sorted(exposed_batches),
        "downstream_batches": sorted(downstream_batches),
        "total_exposed_products": len(seen_products),
        "confirmed_defects": confirmed_defects,
        "passed_inspection": passed_inspection,
        "awaiting_inspection": awaiting_inspection,
        "potentially_affected_products": confirmed_defects + awaiting_inspection,
    }


INTERVENTION_STAGE_MAP = {
    "correct_furnace_temperature": ("furnace", "crack"),
    "replace_machining_tool": ("machining", "crack"),
    "correct_assembly_torque": ("assembly", "joint"),
}


def simulate_counterfactual(
    warehouse,
    exposed_batches: list[str],
    intervention: str,
) -> dict[str, Any]:
    """Simplified structural causal process model for counterfactual intervention."""
    if intervention not in INTERVENTION_STAGE_MAP:
        raise ValueError(f"Unsupported intervention: {intervention}")

    stage, defect = INTERVENTION_STAGE_MAP[intervention]
    if not exposed_batches:
        raise ValueError("At least one exposed batch is required")

    placeholders = ",".join(["?"] * len(exposed_batches))
    exp_stats = warehouse.db.execute(
        f"SELECT count(*), sum(CASE WHEN {defect} THEN 1 ELSE 0 END) "
        f"FROM inspections WHERE status = 'completed' AND batch IN ({placeholders})",
        list(exposed_batches),
    ).fetchone()
    ctrl_stats = warehouse.db.execute(
        f"SELECT count(*), sum(CASE WHEN {defect} THEN 1 ELSE 0 END) "
        f"FROM inspections WHERE status = 'completed' AND batch NOT IN ({placeholders})",
        list(exposed_batches),
    ).fetchone()

    exp_n = int(exp_stats[0] or 0)
    exp_def = int(exp_stats[1] or 0)
    ctrl_n = int(ctrl_stats[0] or 0)
    ctrl_def = int(ctrl_stats[1] or 0)

    observed_rate = exp_def / exp_n if exp_n > 0 else 0.0
    baseline_rate = ctrl_def / ctrl_n if ctrl_n > 0 else 0.0

    # Structural propagation: furnace intervention also mitigates downstream machining excursion
    propagated_effects = [f"Restores {stage} process variable to grade-matched baseline"]
    if intervention == "correct_furnace_temperature":
        propagated_effects.append("Eliminates downstream thermal-induced machining vibration excursion")

    estimated_cf_rate = min(observed_rate, baseline_rate)
    expected_prevented = max(0.0, (observed_rate - estimated_cf_rate) * exp_n)

    return {
        "intervention": intervention,
        "target_stage": stage,
        "target_defect": defect,
        "exposed_batches_count": len(exposed_batches),
        "exposed_products_inspected": exp_n,
        "observed_defect_rate": round(observed_rate, 4),
        "counterfactual_defect_rate": round(estimated_cf_rate, 4),
        "expected_defects_prevented": round(expected_prevented, 2),
        "propagated_effects": propagated_effects,
        "assumptions": [
            "Unexposed control batches represent achievable baseline defect risk under normal operation.",
            "No unmeasured confounding between exposed and unexposed batches within the same product grade.",
            "Intervention completely removes the stage-specific excursion without introducing new faults.",
        ],
    }
