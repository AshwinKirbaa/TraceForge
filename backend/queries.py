"""Frontend-supporting query helpers for lineage graphs, sensor evidence, and factory analytics."""
from __future__ import annotations

from typing import Any
import numpy as np

from .simulation import OPERATING_LIMITS


def get_cytoscape_lineage(
    warehouse,
    batch: str,
    suspected_ops: set[str] | None = None,
    symptom_ops: set[str] | None = None,
    evidence_paths: list[list[str]] | None = None,
) -> dict[str, Any]:
    """Return a focused Cytoscape.js-compatible subgraph for a batch."""
    if not warehouse.graph.has_node(batch):
        raise ValueError(f"Unknown batch: {batch}")

    suspected_ops = suspected_ops or set()
    symptom_ops = symptom_ops or set()
    evidence_paths = evidence_paths or []

    evidence_edges: set[tuple[str, str]] = set()
    for path in evidence_paths:
        for u, v in zip(path[:-1], path[1:]):
            evidence_edges.add((u, v))

    # Focused subgraph: batch + upstream ancestors + downstream batches (exclude individual products to keep graph clean)
    ancestors = warehouse.upstream_ancestors(batch)
    descendants = {
        n for n in warehouse.downstream_exposure(batch)
        if warehouse.graph.nodes[n].get("kind") != "product"
    }
    sub_nodes = ({batch} | ancestors | descendants)
    sub = warehouse.graph.subgraph(sub_nodes)

    nodes = []
    for nid, attrs in sub.nodes(data=True):
        nodes.append({
            "data": {
                "id": nid,
                "label": nid,
                "kind": attrs.get("kind", "unknown"),
                "stage": attrs.get("stage"),
                "start_epoch": attrs.get("start_epoch"),
                "end_epoch": attrs.get("end_epoch"),
                "is_suspected_root_cause": nid in suspected_ops,
                "is_downstream_symptom": nid in symptom_ops,
            }
        })

    edges = []
    for u, v, attrs in sub.edges(data=True):
        edges.append({
            "data": {
                "id": f"{u}->{v}",
                "source": u,
                "target": v,
                "relation": attrs.get("relation", "linked"),
                "in_evidence_path": (u, v) in evidence_edges,
            }
        })

    return {
        "batch": batch,
        "node_count": len(nodes),
        "edge_count": len(edges),
        "nodes": nodes,
        "edges": edges,
        "evidence_paths": evidence_paths,
    }


def get_sensor_evidence(
    warehouse,
    operation_id: str,
    limit: int = 200,
    downsample: bool = True,
) -> dict[str, Any]:
    """Retrieve bounded/downsampled raw sensor evidence and contextual baseline for an operation."""
    op_row = warehouse.db.execute(
        "SELECT operation, batch, stage, grade, machine_id, start_epoch, end_epoch, value "
        "FROM features WHERE operation = ?",
        [operation_id],
    ).fetchone()
    if op_row is None:
        raise ValueError(f"Unknown operation: {operation_id}")

    _, batch, stage, grade, machine_id, start_ep, end_ep, op_median = op_row

    # Contextual baseline from same (stage, grade)
    cohort_vals = [
        r[0] for r in warehouse.db.execute(
            "SELECT value FROM features WHERE stage = ? AND grade = ? AND value IS NOT NULL",
            [stage, grade],
        ).fetchall()
    ]
    baseline_median = float(np.median(cohort_vals)) if cohort_vals else None
    baseline_mad = float(np.median(np.abs(np.array(cohort_vals) - baseline_median))) if cohort_vals else None

    lim_low, lim_high = OPERATING_LIMITS.get(grade, {}).get(stage, (None, None))

    raw_rows = warehouse.db.execute(
        "SELECT ts_epoch, value, unit FROM scada_measurements "
        "WHERE operation = ? ORDER BY ts_epoch ASC",
        [operation_id],
    ).fetchall()

    total_points = len(raw_rows)
    if downsample and total_points > limit and limit > 0:
        step = max(1, total_points // limit)
        sampled = raw_rows[::step][:limit]
    else:
        sampled = raw_rows[:limit]

    unit = sampled[0][2] if sampled else None
    return {
        "operation_id": operation_id,
        "batch": batch,
        "stage": stage,
        "grade": grade,
        "machine_id": machine_id,
        "unit": unit,
        "measurement_window": {"start_epoch": start_ep, "end_epoch": end_ep},
        "operation_median": round(float(op_median), 4) if op_median is not None else None,
        "contextual_baseline": {
            "median": round(baseline_median, 4) if baseline_median is not None else None,
            "mad": round(baseline_mad, 4) if baseline_mad is not None else None,
        },
        "operating_limits": {"low": lim_low, "high": lim_high},
        "total_points": total_points,
        "returned_points": len(sampled),
        "downsampled": total_points > len(sampled),
        "measurements": [
            {"ts_epoch": float(r[0]), "value": float(r[1]), "unit": r[2]}
            for r in sampled
        ],
    }


def get_factory_analytics(warehouse) -> dict[str, Any]:
    """Aggregate factory overview analytics, handling empty datasets gracefully."""
    total_batches = int(warehouse.db.execute("SELECT count(DISTINCT batch) FROM operations").fetchone()[0] or 0)
    total_operations = int(warehouse.db.execute("SELECT count(*) FROM operations").fetchone()[0] or 0)
    total_products = int(warehouse.db.execute("SELECT count(*) FROM inspections").fetchone()[0] or 0)

    insp_row = warehouse.db.execute(
        "SELECT "
        "sum(CASE WHEN status = 'completed' THEN 1 ELSE 0 END), "
        "sum(CASE WHEN status = 'pending' THEN 1 ELSE 0 END), "
        "sum(CASE WHEN status = 'completed' AND (crack OR joint) THEN 1 ELSE 0 END), "
        "sum(CASE WHEN status = 'completed' AND crack THEN 1 ELSE 0 END), "
        "sum(CASE WHEN status = 'completed' AND joint THEN 1 ELSE 0 END) "
        "FROM inspections"
    ).fetchone()

    inspected = int(insp_row[0] or 0)
    awaiting = int(insp_row[1] or 0)
    any_defect = int(insp_row[2] or 0)
    crack_cnt = int(insp_row[3] or 0)
    joint_cnt = int(insp_row[4] or 0)

    batch_rows = warehouse.db.execute(
        "SELECT batch, count(*), sum(CASE WHEN crack OR joint THEN 1 ELSE 0 END) "
        "FROM inspections WHERE status = 'completed' "
        "GROUP BY batch ORDER BY batch DESC LIMIT 20"
    ).fetchall()

    stage_rows = warehouse.db.execute(
        "SELECT stage, count(*) FROM operations GROUP BY stage ORDER BY stage"
    ).fetchall()

    return {
        "data_provenance": "observed_synthetic",
        "production_volume": {
            "total_batches": total_batches,
            "total_operations": total_operations,
            "total_products": total_products,
        },
        "inspection_summary": {
            "inspected_products": inspected,
            "awaiting_inspection": awaiting,
            "confirmed_defects": any_defect,
            "overall_defect_rate": round(any_defect / inspected, 4) if inspected > 0 else 0.0,
            "defect_breakdown": {
                "crack": crack_cnt,
                "joint": joint_cnt,
            },
        },
        "recent_batch_defect_rates": [
            {
                "batch": r[0],
                "inspected": int(r[1]),
                "defects": int(r[2] or 0),
                "defect_rate": round(int(r[2] or 0) / int(r[1]), 4) if int(r[1]) > 0 else 0.0,
            }
            for r in batch_rows
        ],
        "stage_operation_counts": {r[0]: int(r[1]) for r in stage_rows},
        "data_quality": warehouse.data_quality,
    }
