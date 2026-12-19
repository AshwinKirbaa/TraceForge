"""Typed FastAPI interface for TraceForge root-cause investigation."""
from __future__ import annotations

from typing import Any
import uuid
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .simulation import generate
from .storage import Warehouse
from .analysis import investigate
from .impact import analyze_impact, simulate_counterfactual


class InvestigationRequest(BaseModel):
    batch: str = Field(..., min_length=1)
    defect: str = Field(default="crack", pattern="^(crack|joint)$")


class ImpactRequest(BaseModel):
    exposed_batches: list[str] = Field(..., min_length=1)
    defect: str = Field(default="crack", pattern="^(crack|joint)$")


class CounterfactualRequest(BaseModel):
    exposed_batches: list[str] = Field(..., min_length=1)
    intervention: str = Field(..., min_length=1)


def create_app(warehouse: Warehouse | None = None) -> FastAPI:
    app = FastAPI(title="TraceForge", version="0.2.0")
    wh = warehouse or Warehouse(generate(seed=42, batches=60, products_per_batch=25))
    app.state.warehouse = wh
    app.state.dataset_version = "v1-default"

    @app.get("/api/factory/overview")
    def overview() -> dict[str, Any]:
        w: Warehouse = app.state.warehouse
        total_products = w.db.execute("SELECT count(*) FROM inspections").fetchone()[0]
        total_batches = w.db.execute("SELECT count(DISTINCT batch) FROM operations").fetchone()[0]
        return {
            "total_batches": int(total_batches),
            "total_products": int(total_products),
            "data_quality": w.data_quality,
        }

    @app.get("/api/data-quality")
    def data_quality() -> dict[str, Any]:
        w: Warehouse = app.state.warehouse
        return {
            "summary": w.data_quality,
            "issues": w.issues,
            "temporal_violations": w.validate_temporal_consistency(),
        }

    @app.get("/api/batches")
    def list_batches(limit: int = 50, offset: int = 0) -> dict[str, Any]:
        w: Warehouse = app.state.warehouse
        rows = w.db.execute(
            "SELECT batch, min(grade), count(*) AS ops FROM operations GROUP BY batch ORDER BY batch LIMIT ? OFFSET ?",
            [limit, offset],
        ).fetchall()
        return {
            "batches": [{"batch": r[0], "grade": r[1], "operations": int(r[2])} for r in rows],
            "limit": limit,
            "offset": offset,
        }

    @app.get("/api/batches/{batch}/lineage")
    def batch_lineage(batch: str) -> dict[str, Any]:
        w: Warehouse = app.state.warehouse
        if not w.graph.has_node(batch):
            raise HTTPException(status_code=404, detail=f"Unknown batch: {batch}")
        ancestors = sorted(w.upstream_ancestors(batch))
        descendants = sorted(w.downstream_exposure(batch))
        return {
            "batch": batch,
            "upstream_ancestors": ancestors,
            "downstream_exposure": descendants,
        }

    @app.post("/api/investigations")
    def create_investigation(req: InvestigationRequest) -> dict[str, Any]:
        w: Warehouse = app.state.warehouse
        try:
            result = investigate(w, req.batch, req.defect)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        inv_id = f"INV-{uuid.uuid4().hex[:10]}"
        result["investigation_id"] = inv_id
        w.save_investigation(inv_id, app.state.dataset_version, result)
        return result

    @app.get("/api/investigations/{investigation_id}")
    def get_investigation(investigation_id: str) -> dict[str, Any]:
        inv = app.state.warehouse.get_investigation(investigation_id)
        if inv is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        return inv

    @app.get("/api/investigations/{investigation_id}/evidence")
    def get_investigation_evidence(investigation_id: str) -> dict[str, Any]:
        inv = app.state.warehouse.get_investigation(investigation_id)
        if inv is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        return {
            "investigation_id": investigation_id,
            "batch": inv["batch"],
            "defect": inv["defect"],
            "hypotheses": [
                {
                    "stage": h["stage"],
                    "operation": h["operation"],
                    "supported": h["supported"],
                    "is_downstream_symptom": h["is_downstream_symptom"],
                    "supporting_evidence": h["supporting_evidence"],
                    "conflicting_evidence": h["conflicting_evidence"],
                    "evidence_paths": h["evidence_paths"],
                }
                for h in inv["hypotheses"]
            ],
        }

    @app.get("/api/batches/{batch}/investigation")
    def batch_investigation(batch: str, defect: str = "crack") -> dict[str, Any]:
        w: Warehouse = app.state.warehouse
        try:
            return investigate(w, batch, defect)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/impact")
    def impact_analysis(req: ImpactRequest) -> dict[str, Any]:
        w: Warehouse = app.state.warehouse
        try:
            return analyze_impact(w, req.exposed_batches, req.defect)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/counterfactuals")
    def counterfactual_simulation(req: CounterfactualRequest) -> dict[str, Any]:
        w: Warehouse = app.state.warehouse
        try:
            return simulate_counterfactual(w, req.exposed_batches, req.intervention)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return app


app = create_app()
