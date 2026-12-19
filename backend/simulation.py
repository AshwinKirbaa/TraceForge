"""Reproducible synthetic manufacturing simulator with independent ERP, MES, SCADA, and QMS sources."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any
import numpy as np

STAGES = ("furnace", "machining", "assembly")

STAGE_FEATURES = {
    "furnace": "temperature",
    "machining": "vibration",
    "assembly": "torque",
}

STAGE_UNITS = {
    "furnace": "C",
    "machining": "mm/s",
    "assembly": "Nm",
}

STAGE_DEFECTS = {
    "furnace": "crack",
    "machining": "crack",
    "assembly": "joint",
}

# Product-specific baselines (mean, std)
PRODUCT_SPECS = {
    "P-STD": {"furnace": (850.0, 4.5), "machining": (3.0, 0.20), "assembly": (40.0, 1.0)},
    "P-HVY": {"furnace": (868.0, 5.0), "machining": (3.6, 0.25), "assembly": (44.0, 1.2)},
}

OPERATING_LIMITS = {
    "P-STD": {"furnace": (832.0, 868.0), "machining": (2.2, 3.8), "assembly": (36.5, 43.5)},
    "P-HVY": {"furnace": (848.0, 888.0), "machining": (2.7, 4.5), "assembly": (40.0, 48.0)},
}

SUPPORTED_FAULTS = {
    "furnace_overheating",
    "tool_wear",
    "material_contamination",
    "assembly_torque",
    "calibration_drift",
}


@dataclass
class Factory:
    erp: list[dict[str, Any]]
    mes: list[dict[str, Any]]
    scada: list[dict[str, Any]]
    qms: list[dict[str, Any]]
    truth: dict[str, Any] = field(default_factory=dict)

    @property
    def sensors(self) -> list[dict[str, Any]]:
        """Backward-compatible alias for SCADA records."""
        return self.scada


def _iso_ts(base_dt: datetime, seconds: float) -> str:
    return (base_dt + timedelta(seconds=float(seconds))).isoformat()


def generate(
    seed: int = 42,
    batches: int = 120,
    products_per_batch: int = 30,
    faults: tuple[str, ...] = ("furnace_overheating",),
    harmless_anomalies: bool = True,
    inject_data_issues: bool = True,
    batch_splits_merges: bool = True,
    delayed_defects: bool = True,
    amplified_downstream: bool = False,
    severe_harmless: bool = False,
    confounded_grade: bool = False,
    missing_sensor_rate: float = 0.0,
) -> Factory:
    """Generate a reproducible multi-stage manufacturing dataset.

    Fault types:
      - furnace_overheating: Furnace temperature excursion -> downstream machining vibration & cracks.
      - tool_wear: Progressive machining vibration trend -> cracks.
      - material_contamination: ERP material lot contamination -> furnace + machining instability -> cracks.
      - assembly_torque: Assembly torque abnormality -> joint defects.
      - calibration_drift: Slow sensor drift in machining -> cracks.
    """
    if batches < 20 or products_per_batch < 5:
        raise ValueError("At least 20 batches and 5 products_per_batch required")

    for f in faults:
        if f not in SUPPORTED_FAULTS:
            raise ValueError(f"Unsupported fault type: {f}")

    rng = np.random.default_rng(seed)
    base_dt = datetime(2026, 1, 1, 6, 0, 0, tzinfo=timezone.utc)

    erp: list[dict[str, Any]] = []
    mes: list[dict[str, Any]] = []
    scada: list[dict[str, Any]] = []
    qms: list[dict[str, Any]] = []

    # Fault exposure windows (batches)
    n_exposed = max(4, batches // 5)
    exposed_windows: dict[str, set[int]] = {}
    for idx, f in enumerate(faults):
        start_b = (idx * (batches // 4)) % max(1, batches - n_exposed)
        exposed_windows[f] = set(range(start_b, min(batches, start_b + n_exposed)))

    # Harmless anomaly batches (no defect increase)
    harmless_batches: set[int] = set()
    if harmless_anomalies and batches >= 25:
        harmless_batches = {batches - 3, batches - 4}

    # Material lots: some shared across batches, some contaminated
    contaminated_lots: set[str] = set()
    lot_map: dict[int, str] = {}
    for b in range(batches):
        lot_idx = b // 2  # 2 batches per material lot
        lot_id = f"LOT-{lot_idx:04d}"
        lot_map[b] = lot_id
        if "material_contamination" in faults and b in exposed_windows.get("material_contamination", set()):
            contaminated_lots.add(lot_id)

    seen_lots: set[str] = set()
    for b in range(batches):
        lot_id = lot_map[b]
        if lot_id not in seen_lots:
            seen_lots.add(lot_id)
            grade = "P-STD" if (b // 2) % 2 == 0 else "P-HVY"
            supplier = "SUP-ALPHA" if lot_id not in contaminated_lots else "SUP-GAMMA"
            erp.append({
                "material_lot_id": lot_id,
                "product_grade": grade,
                "supplier_code": supplier,
                "received_at": _iso_ts(base_dt, max(0, b * 600 - 3600)),
                "purity_pct": round(float(rng.normal(99.2 if lot_id not in contaminated_lots else 94.5, 0.3)), 2),
            })

    # Track batch lineage (splits and merges)
    split_children: dict[str, list[str]] = {}
    merge_parents: dict[str, list[str]] = {}
    truth_faults: list[dict[str, Any]] = []
    exposed_batches_by_fault: dict[str, list[str]] = {f: [] for f in faults}

    for b in range(batches):
        batch_id = f"B{b:04d}"
        lot_id = lot_map[b]
        grade = "P-STD" if (b // 2) % 2 == 0 else "P-HVY"
        recipe_id = f"RCP-{grade}"
        machine_ids = {
            "furnace": f"FURN-{(b % 2) + 1}",
            "machining": f"CNC-{(b % 3) + 1}",
            "assembly": f"ASM-{(b % 2) + 1}",
        }

        is_furnace_fault = b in exposed_windows.get("furnace_overheating", set())
        is_tool_wear = b in exposed_windows.get("tool_wear", set())
        is_mat_contam = lot_id in contaminated_lots
        is_torque_fault = b in exposed_windows.get("assembly_torque", set())
        is_calib_drift = b in exposed_windows.get("calibration_drift", set())
        is_harmless = b in harmless_batches

        for f, bset in exposed_windows.items():
            if b in bset:
                exposed_batches_by_fault[f].append(batch_id)

        # Base defect probabilities
        crack_prob = 0.08 if (confounded_grade and grade == "P-HVY") else 0.015
        joint_prob = 0.05 if (confounded_grade and grade == "P-HVY") else 0.010

        batch_start_s = b * 600.0
        for s_idx, stage in enumerate(STAGES):
            op_id = f"OP-{b:04d}-{s_idx}"
            op_start = batch_start_s + s_idx * 150.0
            op_end = op_start + 120.0
            mean_val, std_val = PRODUCT_SPECS[grade][stage]

            # Parent linkage: stage 0 links to ERP lot (with format variation), later stages link to previous op
            parent_ref = f"L{lot_id[4:]}" if s_idx == 0 else f"OP-{b:04d}-{s_idx - 1}"
            mes.append({
                "op_id": op_id,
                "batch_no": batch_id,
                "lot_ref": parent_ref,
                "stage_name": stage,
                "machine_id": machine_ids[stage],
                "recipe_id": recipe_id,
                "product_grade": grade,
                "start_ts": _iso_ts(base_dt, op_start),
                "end_ts": _iso_ts(base_dt, op_end),
                "parent_batch_ids": [],
            })

            # Generate 24 SCADA samples per operation
            n_samples = 24
            # Progressive tool wear or calibration drift slope
            slope = 0.0
            shift = 0.0
            noise_mult = 1.0

            if stage == "furnace":
                if is_furnace_fault:
                    shift += std_val * (3.8 if amplified_downstream else 6.5)
                    crack_prob = 1.0 - (1.0 - crack_prob) * 0.62
                if is_mat_contam:
                    shift += std_val * 3.5
                    noise_mult = 1.8
                    crack_prob = 1.0 - (1.0 - crack_prob) * 0.72
                if is_harmless:
                    # Brief harmless spike that doesn't cause defects
                    shift += std_val * 0.5

            elif stage == "machining":
                if is_tool_wear:
                    slope = std_val * 0.35  # progressive ramp
                    shift += std_val * 2.5
                    crack_prob = 1.0 - (1.0 - crack_prob) * 0.60
                if is_calib_drift:
                    slope = std_val * 0.25
                    shift += std_val * 3.0
                    crack_prob = 1.0 - (1.0 - crack_prob) * 0.68
                if is_furnace_fault:
                    # Downstream symptom: overheated material vibrates more in machining
                    shift += std_val * (6.5 if amplified_downstream else 1.6)
                if severe_harmless and is_harmless:
                    shift += std_val * 7.5
                if is_mat_contam:
                    shift += std_val * 1.8

            elif stage == "assembly":
                if is_torque_fault:
                    shift += std_val * 6.0
                    joint_prob = 1.0 - (1.0 - joint_prob) * 0.58
                if is_harmless:
                    # Harmless torque blip
                    shift += std_val * 0.4

            for t_i in range(n_samples):
                if missing_sensor_rate > 0.0 and rng.random() < missing_sensor_rate:
                    continue
                t_sec = op_start + t_i * 5.0
                val = mean_val + shift + slope * t_i + rng.normal(0.0, std_val * noise_mult)
                if is_harmless and t_i == 12:
                    val += std_val * 5.0  # single-point harmless spike

                # Realistic unit variation: 10% of furnace readings reported in Fahrenheit
                unit = STAGE_UNITS[stage]
                reported_val = float(val)
                if stage == "furnace" and (b % 10 == 0):
                    unit = "F"
                    reported_val = float(val * 9.0 / 5.0 + 32.0)

                scada.append({
                    "op_id": op_id,
                    "machine_id": machine_ids[stage],
                    "ts": _iso_ts(base_dt, t_sec),
                    "metric": STAGE_FEATURES[stage],
                    "val": round(reported_val, 4),
                    "unit": unit,
                })

        # QMS inspections for products in this batch
        # Delayed defect manifestation: some products inspected later
        delay_s = 1200.0 if (delayed_defects and b % 5 == 0) else 200.0
        for p_i in range(products_per_batch):
            prod_id = f"P{b:04d}-{p_i:03d}"
            # Last few batches may have products awaiting inspection
            awaiting = (b >= batches - 2) and (p_i >= products_per_batch // 2)
            if awaiting:
                qms.append({
                    "product_id": prod_id,
                    "batch_id": batch_id,
                    "inspected_at": None,
                    "status": "pending",
                    "crack_defect": None,
                    "joint_defect": None,
                })
            else:
                qms.append({
                    "product_id": prod_id,
                    "batch_id": batch_id,
                    "inspected_at": _iso_ts(base_dt, batch_start_s + 450.0 + delay_s),
                    "status": "completed",
                    "crack_defect": bool(rng.random() < crack_prob),
                    "joint_defect": bool(rng.random() < joint_prob),
                })

    # Optional batch split & merge events in MES
    if batch_splits_merges and batches >= 10:
        # Split B0002 into B0002-S1 and B0002-S2 (represented as downstream sub-batches)
        split_children["B0002"] = ["B0002-S1", "B0002-S2"]
        for s_idx, sub_id in enumerate(["B0002-S1", "B0002-S2"]):
            mes.append({
                "op_id": f"OP-SPLIT-{s_idx}",
                "batch_no": sub_id,
                "lot_ref": lot_map[2],
                "stage_name": "assembly",
                "machine_id": "ASM-1",
                "recipe_id": "RCP-P-STD",
                "product_grade": "P-STD",
                "start_ts": _iso_ts(base_dt, 2 * 600.0 + 400.0),
                "end_ts": _iso_ts(base_dt, 2 * 600.0 + 460.0),
                "parent_batch_ids": ["B0002"],
            })
        # Merge B0003 and B0004 into B0004-M
        merge_parents["B0004-M"] = ["B0003", "B0004"]
        mes.append({
            "op_id": "OP-MERGE-0",
            "batch_no": "B0004-M",
            "lot_ref": lot_map[3],
            "stage_name": "assembly",
            "machine_id": "ASM-2",
            "recipe_id": "RCP-P-HVY",
            "product_grade": "P-HVY",
            "start_ts": _iso_ts(base_dt, 4 * 600.0 + 400.0),
            "end_ts": _iso_ts(base_dt, 4 * 600.0 + 460.0),
            "parent_batch_ids": ["B0003", "B0004"],
        })

    # Inject realistic data issues: duplicate SCADA record & missing lot reference
    if inject_data_issues and scada:
        scada.append(dict(scada[0]))  # exact duplicate
        if len(mes) > 3:
            mes[-1]["lot_ref"] = "LOT-9999"  # unresolved material lot

    for f in faults:
        truth_faults.append({
            "fault_type": f,
            "stage": "furnace" if f in {"furnace_overheating", "material_contamination"} else (
                "machining" if f in {"tool_wear", "calibration_drift"} else "assembly"
            ),
            "exposed_batches": sorted(exposed_batches_by_fault[f]),
        })

    return Factory(
        erp=erp,
        mes=mes,
        scada=scada,
        qms=qms,
        truth={
            "seed": seed,
            "faults": list(faults),
            "fault_details": truth_faults,
            "contaminated_lots": sorted(contaminated_lots),
            "harmless_batches": [f"B{b:04d}" for b in sorted(harmless_batches)],
            "split_children": split_children,
            "merge_parents": merge_parents,
        },
    )
