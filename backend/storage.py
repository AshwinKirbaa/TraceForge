"""Data integration, DuckDB/Parquet analytical store, and production lineage graph."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import duckdb
import networkx as nx
import polars as pl
from .simulation import Factory, OPERATING_LIMITS


def _normalize_lot_id(raw: str | None) -> str | None:
    if not raw or not isinstance(raw, str):
        return None
    s = raw.strip().upper()
    if s.startswith("LOT-"):
        return s
    if s.startswith("L") and s[1:].isdigit():
        return f"LOT-{s[1:]}"
    return s


def _parse_iso_epoch(ts: str | None) -> float | None:
    if not ts or not isinstance(ts, str):
        return None
    dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


class Warehouse:
    """Integrated analytical store (DuckDB + Parquet) and production lineage graph."""

    def __init__(self, factory: Factory | None = None, persist_dir: str | Path | None = None, db_path: str | Path | None = None):
        self.db_path = str(db_path) if db_path else None
        self.db = duckdb.connect(self.db_path or ":memory:")
        self.graph = nx.DiGraph()
        self.issues: list[dict[str, Any]] = []
        self.data_quality: dict[str, Any] = {}
        self.persist_dir = Path(persist_dir) if persist_dir else None
        self._temporal_violations: list[dict[str, Any]] | None = None

        self.db.execute("""
            CREATE TABLE IF NOT EXISTS investigations (
                investigation_id VARCHAR PRIMARY KEY,
                dataset_version VARCHAR,
                batch VARCHAR,
                defect VARCHAR,
                status VARCHAR,
                created_at VARCHAR,
                result_json VARCHAR
            );
        """)

        if factory is not None:
            self._ingest(factory)
            self._build_lineage()
        else:
            self._build_lineage()

    def _ingest(self, factory: Factory) -> None:
        # 1. Validate & normalize ERP
        if not factory.erp or not factory.mes:
            raise ValueError("ERP and MES records are required")

        erp_rows = []
        for r in factory.erp:
            lot_id = _normalize_lot_id(r.get("material_lot_id"))
            if not lot_id:
                self.issues.append({"source": "ERP", "issue": "missing_lot_id", "record": r})
                continue
            erp_rows.append({
                "lot": lot_id,
                "grade": str(r["product_grade"]).strip(),
                "supplier": str(r.get("supplier_code", "UNKNOWN")).strip(),
                "purity_pct": float(r.get("purity_pct", 99.0)),
                "received_epoch": _parse_iso_epoch(r.get("received_at")),
            })
        erp_df = pl.DataFrame(erp_rows).unique(subset=["lot"], keep="first")

        # 2. Validate & normalize MES
        mes_rows = []
        for r in factory.mes:
            op_id = str(r["op_id"]).strip()
            batch_id = str(r["batch_no"]).strip()
            raw_lot = r.get("lot_ref")
            norm_lot = _normalize_lot_id(raw_lot) if raw_lot and not str(raw_lot).startswith("OP-") else None
            start_ep = _parse_iso_epoch(r.get("start_ts"))
            end_ep = _parse_iso_epoch(r.get("end_ts"))
            if start_ep is None or end_ep is None or end_ep < start_ep:
                self.issues.append({"source": "MES", "op_id": op_id, "issue": "invalid_timestamps"})
                continue
            mes_rows.append({
                "operation": op_id,
                "batch": batch_id,
                "lot_ref": str(raw_lot).strip() if raw_lot else None,
                "normalized_lot": norm_lot,
                "stage": str(r["stage_name"]).strip(),
                "machine_id": str(r["machine_id"]).strip(),
                "recipe_id": str(r.get("recipe_id", "")).strip(),
                "grade": str(r["product_grade"]).strip(),
                "start_epoch": start_ep,
                "end_epoch": end_ep,
                "parent_batches": ",".join(r.get("parent_batch_ids", [])),
            })
        mes_df = pl.DataFrame(mes_rows).unique(subset=["operation"], keep="first")

        # 3. Validate, unit-normalize, and deduplicate SCADA
        scada_raw_count = len(factory.scada)
        scada_rows = []
        f_converted = 0
        for r in factory.scada:
            ts_ep = _parse_iso_epoch(r.get("ts"))
            if ts_ep is None or r.get("val") is None:
                self.issues.append({"source": "SCADA", "op_id": r.get("op_id"), "issue": "missing_value_or_ts"})
                continue
            val = float(r["val"])
            unit = str(r.get("unit", "")).strip()
            metric = str(r["metric"]).strip()
            if metric == "temperature" and unit.upper() == "F":
                val = (val - 32.0) * 5.0 / 9.0
                unit = "C"
                f_converted += 1
            scada_rows.append({
                "operation": str(r["op_id"]).strip(),
                "machine_id": str(r["machine_id"]).strip(),
                "ts_epoch": ts_ep,
                "feature": metric,
                "value": val,
                "unit": unit,
            })
        scada_df = pl.DataFrame(scada_rows)
        scada_dedup_df = scada_df.unique(subset=["operation", "ts_epoch", "feature"], keep="first")
        duplicates_removed = len(scada_df) - len(scada_dedup_df)

        # 4. Validate & normalize QMS
        qms_rows = []
        for r in factory.qms:
            qms_rows.append({
                "product": str(r["product_id"]).strip(),
                "batch": str(r["batch_id"]).strip(),
                "inspected_epoch": _parse_iso_epoch(r.get("inspected_at")),
                "status": str(r.get("status", "completed")).strip(),
                "crack": r.get("crack_defect"),
                "joint": r.get("joint_defect"),
            })
        qms_df = pl.DataFrame(qms_rows).unique(subset=["product"], keep="first")

        # Register and persist to DuckDB (+ optional Parquet)
        self.db.register("erp_df", erp_df)
        self.db.register("mes_df", mes_df)
        self.db.register("scada_df", scada_dedup_df)
        self.db.register("qms_df", qms_df)

        self.db.execute("""
            CREATE OR REPLACE TABLE erp_lots AS SELECT * FROM erp_df;
            CREATE OR REPLACE TABLE operations AS
            SELECT m.*, e.lot AS source_lot, e.supplier, e.purity_pct
            FROM mes_df m
            LEFT JOIN erp_lots e ON m.normalized_lot = e.lot;
            CREATE OR REPLACE TABLE scada_measurements AS SELECT * FROM scada_df;
            CREATE OR REPLACE TABLE inspections AS SELECT * FROM qms_df;
        """)

        # Compute contextual operation-level features in DuckDB (vectorized)
        # Join operating limits for excursion / time-outside-limits
        limits_rows = [
            {"grade": g, "stage": s, "lim_low": lo, "lim_high": hi}
            for g, stages in OPERATING_LIMITS.items()
            for s, (lo, hi) in stages.items()
        ]
        self.db.register("limits_df", pl.DataFrame(limits_rows))

        self.db.execute("""
            CREATE OR REPLACE TABLE features AS
            WITH joined AS (
                SELECT
                    o.operation, o.batch, o.stage, o.grade, o.machine_id, o.recipe_id,
                    o.source_lot, o.start_epoch, o.end_epoch,
                    s.ts_epoch, s.value,
                    l.lim_low, l.lim_high
                FROM operations o
                LEFT JOIN scada_measurements s
                    ON o.operation = s.operation
                    AND s.ts_epoch BETWEEN o.start_epoch AND o.end_epoch
                LEFT JOIN limits_df l
                    ON o.grade = l.grade AND o.stage = l.stage
            ),
            stats AS (
                SELECT
                    operation, batch, stage, grade, machine_id, recipe_id, source_lot,
                    start_epoch, end_epoch,
                    median(value) AS value,
                    max(value) AS peak,
                    min(value) AS trough,
                    stddev_samp(value) AS std_dev,
                    regr_slope(value, ts_epoch - start_epoch) AS trend_slope,
                    max(CASE WHEN value > lim_high THEN value - lim_high
                             WHEN value < lim_low THEN lim_low - value
                             ELSE 0.0 END) AS max_excursion,
                    avg(CASE WHEN value > lim_high OR value < lim_low THEN 1.0 ELSE 0.0 END) AS frac_outside_limits,
                    count(value) AS sample_count
                FROM joined
                GROUP BY ALL
            )
            SELECT * FROM stats;
        """)

        if self.persist_dir is not None:
            self.persist_dir.mkdir(parents=True, exist_ok=True)
            for tbl in ("erp_lots", "operations", "scada_measurements", "inspections", "features"):
                self.db.execute(f"COPY {tbl} TO '{(self.persist_dir / (tbl + '.parquet')).as_posix()}' (FORMAT PARQUET);")

        unresolved_count = self.db.execute(
            "SELECT count(*) FROM operations WHERE normalized_lot IS NOT NULL AND source_lot IS NULL"
        ).fetchone()[0]

        self.data_quality = {
            "erp_lots": len(erp_df),
            "mes_operations": len(mes_df),
            "scada_raw_records": scada_raw_count,
            "scada_deduplicated_records": len(scada_dedup_df),
            "scada_duplicates_removed": duplicates_removed,
            "temperature_f_to_c_converted": f_converted,
            "qms_inspections": len(qms_df),
            "unresolved_lot_references": int(unresolved_count),
            "issue_count": len(self.issues) + int(unresolved_count),
        }

    def _build_lineage(self) -> None:
        ops = self.db.execute(
            "SELECT operation, batch, stage, lot_ref, normalized_lot, source_lot, start_epoch, end_epoch, parent_batches "
            "FROM operations ORDER BY start_epoch"
        ).fetchall()

        for op_id, batch, stage, lot_ref, norm_lot, source_lot, start_ep, end_ep, parent_batches in ops:
            self.graph.add_node(op_id, kind="operation", stage=stage, start_epoch=start_ep, end_epoch=end_ep)
            self.graph.add_node(batch, kind="batch")
            self.graph.add_edge(op_id, batch, relation="produces")

            if norm_lot is not None:
                if source_lot is None:
                    self.issues.append({"source": "LINEAGE", "operation": op_id, "issue": "unresolved_material_lot", "lot_ref": lot_ref})
                else:
                    self.graph.add_node(source_lot, kind="material_lot")
                    self.graph.add_edge(source_lot, op_id, relation="feeds")
            elif lot_ref and lot_ref.startswith("OP-"):
                self.graph.add_edge(lot_ref, op_id, relation="precedes")

            if parent_batches:
                for pb in parent_batches.split(","):
                    pb = pb.strip()
                    if pb:
                        self.graph.add_node(pb, kind="batch")
                        self.graph.add_edge(pb, batch, relation="split_or_merge")

        for product, batch, status in self.db.execute("SELECT product, batch, status FROM inspections").fetchall():
            self.graph.add_node(product, kind="product", status=status)
            self.graph.add_edge(batch, product, relation="contains")

    def upstream_ancestors(self, node_id: str) -> set[str]:
        if not self.graph.has_node(node_id):
            raise ValueError(f"Unknown node: {node_id}")
        return nx.ancestors(self.graph, node_id)

    def shared_ancestors(self, node_a: str, node_b: str) -> set[str]:
        return self.upstream_ancestors(node_a) & self.upstream_ancestors(node_b)

    def downstream_exposure(self, node_id: str) -> set[str]:
        if not self.graph.has_node(node_id):
            raise ValueError(f"Unknown node: {node_id}")
        return nx.descendants(self.graph, node_id)

    def evidence_paths(self, source: str, target: str, max_paths: int = 5) -> list[list[str]]:
        if not (self.graph.has_node(source) and self.graph.has_node(target)):
            return []
        paths = []
        for p in nx.all_simple_paths(self.graph, source, target):
            paths.append(p)
            if len(paths) >= max_paths:
                break
        return paths

    def validate_temporal_consistency(self) -> list[dict[str, Any]]:
        if self._temporal_violations is not None:
            return self._temporal_violations
        violations = []
        for u, v in self.graph.edges():
            u_end = self.graph.nodes[u].get("end_epoch")
            v_start = self.graph.nodes[v].get("start_epoch")
            if u_end is not None and v_start is not None and u_end > v_start:
                violations.append({"upstream": u, "downstream": v, "u_end": u_end, "v_start": v_start})
        self._temporal_violations = violations
        return violations

    def save_investigation(self, inv_id: str, dataset_version: str, result: dict[str, Any]) -> None:
        created_at = datetime.now(timezone.utc).isoformat()
        self.db.execute(
            "INSERT OR REPLACE INTO investigations (investigation_id, dataset_version, batch, defect, status, created_at, result_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            [inv_id, dataset_version, result["batch"], result["defect"], result["status"], created_at, json.dumps(result)],
        )

    def get_investigation(self, inv_id: str) -> dict[str, Any] | None:
        row = self.db.execute(
            "SELECT result_json FROM investigations WHERE investigation_id = ?",
            [inv_id],
        ).fetchone()
        if row is None:
            return None
        return json.loads(row[0])

    def close(self) -> None:
        self.db.close()
