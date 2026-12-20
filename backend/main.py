"""Typed FastAPI interface for TraceForge root-cause investigation."""
from __future__ import annotations

from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
from typing import Any
import uuid

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .simulation import generate
from .storage import Warehouse
from .analysis import investigate
from .impact import analyze_impact, simulate_counterfactual
from .queries import get_cytoscape_lineage, get_sensor_evidence, get_factory_analytics


DEMO_SCENARIOS: dict[str, dict[str, Any]] = {
    "furnace_overheating": {
        "description": "Furnace overheating causing downstream machining vibration and cracks.",
        "faults": ("furnace_overheating",),
        "amplified_downstream": True,
        "severe_harmless": False,
        "confounded_grade": False,
    },
    "tool_wear": {
        "description": "Progressive machining tool wear causing ramp in vibration and cracks.",
        "faults": ("tool_wear",),
        "amplified_downstream": False,
        "severe_harmless": False,
        "confounded_grade": False,
    },
    "material_contamination": {
        "description": "Contaminated ERP material lot causing furnace and machining instability.",
        "faults": ("material_contamination",),
        "amplified_downstream": False,
        "severe_harmless": False,
        "confounded_grade": False,
    },
    "assembly_torque": {
        "description": "Assembly torque abnormality causing joint defects.",
        "faults": ("assembly_torque",),
        "amplified_downstream": False,
        "severe_harmless": False,
        "confounded_grade": False,
    },
    "calibration_drift": {
        "description": "Slow machining calibration drift causing crack defects.",
        "faults": ("calibration_drift",),
        "amplified_downstream": False,
        "severe_harmless": False,
        "confounded_grade": False,
    },
    "multiple_faults": {
        "description": "Simultaneous furnace overheating and assembly torque faults.",
        "faults": ("furnace_overheating", "assembly_torque"),
        "amplified_downstream": False,
        "severe_harmless": False,
        "confounded_grade": True,
    },
    "harmless_anomalies": {
        "description": "Severe harmless sensor spikes with no defect rate increase.",
        "faults": (),
        "amplified_downstream": False,
        "severe_harmless": True,
        "confounded_grade": False,
    },
    "healthy_production": {
        "description": "Normal production without injected faults.",
        "faults": (),
        "amplified_downstream": False,
        "severe_harmless": False,
        "confounded_grade": False,
    },
}


class InvestigationRequest(BaseModel):
    batch: str = Field(..., min_length=1)
    defect: str = Field(default="crack", pattern="^(crack|joint)$")


class ImpactRequest(BaseModel):
    exposed_batches: list[str] = Field(..., min_length=1)
    defect: str = Field(default="crack", pattern="^(crack|joint)$")


class CounterfactualRequest(BaseModel):
    exposed_batches: list[str] = Field(..., min_length=1)
    intervention: str = Field(..., min_length=1)


class DemoGenerateRequest(BaseModel):
    scenario: str = Field(default="furnace_overheating")
    seed: int = Field(default=42, ge=0, le=1_000_000)
    batches: int = Field(default=60, ge=20, le=300)
    products_per_batch: int = Field(default=25, ge=5, le=100)


def _build_factory_for_scenario(scenario: str, seed: int, batches: int, products_per_batch: int):
    if scenario not in DEMO_SCENARIOS:
        raise ValueError(f"Unsupported demo scenario: {scenario}")
    cfg = DEMO_SCENARIOS[scenario]
    return generate(
        seed=seed,
        batches=batches,
        products_per_batch=products_per_batch,
        faults=cfg["faults"],
        amplified_downstream=cfg["amplified_downstream"],
        severe_harmless=cfg["severe_harmless"],
        confounded_grade=cfg["confounded_grade"],
    )


def create_app(warehouse: Warehouse | None = None, db_path: str | Path | None = None) -> FastAPI:
    resolved_db = db_path or os.getenv("TRACEFORGE_DB_PATH")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        if getattr(app.state, "owns_warehouse", False) and app.state.warehouse is not None:
            app.state.warehouse.close()

    app = FastAPI(
        title="TraceForge",
        version="0.3.0",
        description="Cross-System Root-Cause Analysis for Multi-Stage Production Defects (IND06)",
        lifespan=lifespan,
    )

    cors_origins = [o.strip() for o in os.getenv("TRACEFORGE_CORS_ORIGINS", "*").split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    if warehouse is not None:
        wh = warehouse
        app.state.owns_warehouse = False
        app.state.active_factory = None
        app.state.active_scenario = {"scenario": "custom", "seed": None, "batches": None, "products_per_batch": None}
    else:
        default_factory = _build_factory_for_scenario("furnace_overheating", seed=42, batches=60, products_per_batch=25)
        wh = Warehouse(default_factory, db_path=resolved_db)
        app.state.owns_warehouse = True
        app.state.active_factory = default_factory
        app.state.active_scenario = {"scenario": "furnace_overheating", "seed": 42, "batches": 60, "products_per_batch": 25}

    app.state.warehouse = wh
    app.state.dataset_version = f"ds-{uuid.uuid4().hex[:8]}"

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "db_connected": app.state.warehouse is not None,
            "dataset_version": app.state.dataset_version,
        }

    @app.get("/api/factory/overview")
    def overview() -> dict[str, Any]:
        w: Warehouse = app.state.warehouse
        total_products = int(w.db.execute("SELECT count(*) FROM inspections").fetchone()[0] or 0)
        total_batches = int(w.db.execute("SELECT count(DISTINCT batch) FROM operations").fetchone()[0] or 0)
        return {
            "total_batches": total_batches,
            "total_products": total_products,
            "dataset_version": app.state.dataset_version,
            "data_quality": w.data_quality,
        }

    @app.get("/api/factory/analytics")
    def factory_analytics() -> dict[str, Any]:
        return get_factory_analytics(app.state.warehouse)

    @app.get("/api/data-quality")
    def data_quality() -> dict[str, Any]:
        w: Warehouse = app.state.warehouse
        return {
            "summary": w.data_quality,
            "issues": w.issues,
            "temporal_violations": w.validate_temporal_consistency(),
        }

    @app.get("/api/batches")
    def list_batches(
        limit: int = Query(default=50, ge=1, le=500),
        offset: int = Query(default=0, ge=0),
    ) -> dict[str, Any]:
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
        try:
            return get_cytoscape_lineage(app.state.warehouse, batch)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/operations/{operation_id}/sensors")
    def operation_sensors(
        operation_id: str,
        limit: int = Query(default=200, ge=1, le=2000),
        downsample: bool = Query(default=True),
    ) -> dict[str, Any]:
        try:
            return get_sensor_evidence(app.state.warehouse, operation_id, limit=limit, downsample=downsample)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/investigations")
    def create_investigation(req: InvestigationRequest) -> dict[str, Any]:
        w: Warehouse = app.state.warehouse
        try:
            result = investigate(w, req.batch, req.defect)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        inv_id = f"INV-{uuid.uuid4().hex[:10]}"
        result["investigation_id"] = inv_id
        result["dataset_version"] = app.state.dataset_version
        w.save_investigation(inv_id, app.state.dataset_version, result)
        return result

    @app.get("/api/investigations/{investigation_id}")
    def get_investigation(investigation_id: str) -> dict[str, Any]:
        inv = app.state.warehouse.get_investigation(investigation_id)
        if inv is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        return inv

    @app.get("/api/investigations/{investigation_id}/lineage")
    def get_investigation_lineage(investigation_id: str) -> dict[str, Any]:
        inv = app.state.warehouse.get_investigation(investigation_id)
        if inv is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        suspected_ops = {h["operation"] for h in inv["hypotheses"] if h["supported"] and not h["is_downstream_symptom"]}
        symptom_ops = {h["operation"] for h in inv["hypotheses"] if h["is_downstream_symptom"]}
        paths = [p for h in inv["hypotheses"] if h["supported"] for p in h.get("evidence_paths", [])]
        return get_cytoscape_lineage(
            app.state.warehouse,
            inv["batch"],
            suspected_ops=suspected_ops,
            symptom_ops=symptom_ops,
            evidence_paths=paths,
        )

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
        try:
            return investigate(app.state.warehouse, batch, defect)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/impact")
    def impact_analysis(req: ImpactRequest) -> dict[str, Any]:
        try:
            return analyze_impact(app.state.warehouse, req.exposed_batches, req.defect)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/counterfactuals")
    def counterfactual_simulation(req: CounterfactualRequest) -> dict[str, Any]:
        try:
            res = simulate_counterfactual(app.state.warehouse, req.exposed_batches, req.intervention)
            res["synthetic"] = True
            return res
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/benchmarks")
    def get_benchmarks() -> dict[str, Any]:
        results_path = Path("benchmarks/results.json")
        if not results_path.exists():
            raise HTTPException(status_code=404, detail="Benchmark results not found; run benchmarks.run first")
        return json.loads(results_path.read_text(encoding="utf-8"))

    # Interactive Demo Management APIs
    @app.get("/api/demo/scenarios")
    def list_demo_scenarios() -> dict[str, Any]:
        return {
            "scenarios": [
                {"id": k, "description": v["description"]}
                for k, v in DEMO_SCENARIOS.items()
            ]
        }

    @app.get("/api/demo/active")
    def get_active_demo() -> dict[str, Any]:
        return {
            "synthetic": True,
            "dataset_version": app.state.dataset_version,
            **app.state.active_scenario,
        }

    @app.post("/api/demo/generate")
    def generate_demo_dataset(req: DemoGenerateRequest) -> dict[str, Any]:
        try:
            factory = _build_factory_for_scenario(req.scenario, req.seed, req.batches, req.products_per_batch)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        if getattr(app.state, "owns_warehouse", False) and app.state.warehouse is not None:
            app.state.warehouse.close()

        app.state.warehouse = Warehouse(factory, db_path=resolved_db)
        app.state.owns_warehouse = True
        app.state.active_factory = factory
        app.state.active_scenario = {
            "scenario": req.scenario,
            "seed": req.seed,
            "batches": req.batches,
            "products_per_batch": req.products_per_batch,
        }
        app.state.dataset_version = f"ds-{uuid.uuid4().hex[:8]}"
        return {
            "synthetic": True,
            "dataset_version": app.state.dataset_version,
            **app.state.active_scenario,
        }

    @app.post("/api/demo/reset")
    def reset_demo_dataset() -> dict[str, Any]:
        return generate_demo_dataset(DemoGenerateRequest())

    @app.get("/api/demo/evaluation")
    def get_demo_evaluation() -> dict[str, Any]:
        if app.state.active_factory is None:
            raise HTTPException(status_code=404, detail="No active synthetic demo factory")
        return {
            "synthetic": True,
            "dataset_version": app.state.dataset_version,
            "ground_truth": app.state.active_factory.truth,
        }

    # API routes are registered first; the buildless frontend shares their origin.
    frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
    if (frontend_dir / "index.html").is_file():
        app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")

    return app


app = create_app()

