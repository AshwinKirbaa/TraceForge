"""Comprehensive automated test suite for TraceForge backend."""
from pathlib import Path
from fastapi.testclient import TestClient
import numpy as np
import pytest

from backend.simulation import generate
from backend.storage import Warehouse
from backend.analysis import investigate, _robust_z
from backend.impact import analyze_impact, simulate_counterfactual
from backend.main import create_app


def test_data_integration_and_parquet(tmp_path: Path):
    factory = generate(seed=101, batches=30, products_per_batch=15, inject_data_issues=True)
    w = Warehouse(factory, persist_dir=tmp_path)
    try:
        dq = w.data_quality
        assert dq["scada_duplicates_removed"] >= 1
        assert dq["temperature_f_to_c_converted"] >= 1
        assert dq["unresolved_lot_references"] >= 1
        for tbl in ("erp_lots", "operations", "scada_measurements", "inspections", "features"):
            assert (tmp_path / f"{tbl}.parquet").exists()
    finally:
        w.close()


def test_lineage_splits_merges_and_temporal():
    factory = generate(seed=102, batches=30, products_per_batch=15, batch_splits_merges=True)
    w = Warehouse(factory)
    try:
        assert w.validate_temporal_consistency() == []
        desc = w.downstream_exposure("B0002")
        assert "B0002-S1" in desc and "B0002-S2" in desc
        anc_m = w.upstream_ancestors("B0004-M")
        assert "B0003" in anc_m and "B0004" in anc_m
        shared = w.shared_ancestors("B0000", "B0001")
        assert "LOT-0000" in shared
    finally:
        w.close()


def test_zero_mad_fallback():
    vals = np.array([10.0, 10.0, 10.0, 10.0, 12.0])
    assert _robust_z(vals, 15.0) > 0.0
    const_vals = np.array([5.0, 5.0, 5.0, 5.0])
    assert _robust_z(const_vals, 5.0) == 0.0


def test_furnace_overheating_and_downstream_symptom():
    w = Warehouse(generate(seed=77, batches=60, products_per_batch=25, faults=("furnace_overheating",)))
    try:
        res = investigate(w, "B0000", "crack")
        assert res["status"] == "supported_hypothesis"
        assert res["hypotheses"][0]["stage"] == "furnace"
        assert res["hypotheses"][0]["supported"]
        assert not res["hypotheses"][0]["is_downstream_symptom"]
    finally:
        w.close()


def test_tool_wear_progressive_trend():
    w = Warehouse(generate(seed=88, batches=60, products_per_batch=25, faults=("tool_wear",)))
    try:
        res = investigate(w, "B0000", "crack")
        assert res["status"] == "supported_hypothesis"
        assert res["hypotheses"][0]["stage"] == "machining"
        assert res["hypotheses"][0]["supported"]
    finally:
        w.close()


def test_assembly_torque_joint_defect():
    w = Warehouse(generate(seed=91, batches=60, products_per_batch=25, faults=("assembly_torque",)))
    try:
        res = investigate(w, "B0000", "joint")
        assert res["status"] == "supported_hypothesis"
        assert res["hypotheses"][0]["stage"] == "assembly"
        assert res["hypotheses"][0]["supported"]
    finally:
        w.close()


def test_multiple_simultaneous_faults():
    w = Warehouse(generate(seed=95, batches=80, products_per_batch=25, faults=("furnace_overheating", "assembly_torque")))
    try:
        res_crack = investigate(w, "B0000", "crack")
        assert res_crack["hypotheses"][0]["stage"] == "furnace"
        # assembly_torque starts at batch 20 (80 // 4)
        res_joint = investigate(w, "B0020", "joint")
        assert res_joint["hypotheses"][0]["stage"] == "assembly"
    finally:
        w.close()


def test_healthy_production_abstains():
    w = Warehouse(generate(seed=83, batches=60, products_per_batch=25, faults=(), harmless_anomalies=True))
    try:
        res = investigate(w, "B0000", "crack")
        assert res["status"] == "insufficient_evidence"
    finally:
        w.close()


def test_impact_analysis_and_counterfactuals():
    factory = generate(seed=111, batches=40, products_per_batch=20, faults=("furnace_overheating",))
    w = Warehouse(factory)
    try:
        exposed = factory.truth["fault_details"][0]["exposed_batches"]
        impact = analyze_impact(w, exposed, "crack")
        assert impact["total_exposed_products"] == impact["confirmed_defects"] + impact["passed_inspection"] + impact["awaiting_inspection"]
        assert impact["confirmed_defects"] > 0

        cf = simulate_counterfactual(w, exposed, "correct_furnace_temperature")
        assert cf["counterfactual_defect_rate"] <= cf["observed_defect_rate"]
        assert cf["expected_defects_prevented"] >= 0.0
        assert len(cf["assumptions"]) >= 1
    finally:
        w.close()


def test_api_endpoints():
    w = Warehouse(generate(seed=42, batches=40, products_per_batch=20, faults=("furnace_overheating",)))
    try:
        app = create_app(w)
        client = TestClient(app)

        assert client.get("/api/factory/overview").status_code == 200
        assert client.get("/api/data-quality").status_code == 200
        assert client.get("/api/batches").status_code == 200
        assert client.get("/api/batches/B0000/lineage").status_code == 200
        assert client.get("/api/batches/UNKNOWN/lineage").status_code == 404

        inv_resp = client.post("/api/investigations", json={"batch": "B0000", "defect": "crack"})
        assert inv_resp.status_code == 200
        inv_id = inv_resp.json()["investigation_id"]
        assert client.get(f"/api/investigations/{inv_id}").status_code == 200
        assert client.get(f"/api/investigations/{inv_id}/evidence").status_code == 200

        imp_resp = client.post("/api/impact", json={"exposed_batches": ["B0000", "B0001"], "defect": "crack"})
        assert imp_resp.status_code == 200

        cf_resp = client.post("/api/counterfactuals", json={"exposed_batches": ["B0000", "B0001"], "intervention": "correct_furnace_temperature"})
        assert cf_resp.status_code == 200

        assert client.post("/api/investigations", json={"batch": "B0000", "defect": "invalid"}).status_code == 422
    finally:
        w.close()


def test_confounded_grade_and_amplified_downstream():
    factory = generate(
        seed=123,
        batches=80,
        products_per_batch=25,
        faults=("furnace_overheating",),
        amplified_downstream=True,
        severe_harmless=True,
        confounded_grade=True,
    )
    w = Warehouse(factory)
    try:
        res = investigate(w, "B0000", "crack")
        assert res["status"] == "supported_hypothesis"
        assert res["hypotheses"][0]["stage"] == "furnace"
        assert not res["hypotheses"][0]["is_downstream_symptom"]
        # If machining was also flagged, it must be marked as a downstream symptom
        mach = [h for h in res["hypotheses"] if h["stage"] == "machining"]
        if mach:
            assert mach[0]["is_downstream_symptom"]
    finally:
        w.close()


def test_investigation_persistence_across_restart(tmp_path: Path):
    db_file = tmp_path / "traceforge.duckdb"
    w1 = Warehouse(generate(seed=55, batches=40, products_per_batch=20, faults=("furnace_overheating",)), db_path=db_file)
    app1 = create_app(w1)
    client1 = TestClient(app1)
    resp = client1.post("/api/investigations", json={"batch": "B0000", "defect": "crack"})
    assert resp.status_code == 200
    inv_id = resp.json()["investigation_id"]
    w1.close()

    # Simulate application restart with a fresh Warehouse pointing to the same DuckDB file
    w2 = Warehouse(factory=None, db_path=db_file)
    try:
        app2 = create_app(w2)
        client2 = TestClient(app2)
        get_resp = client2.get(f"/api/investigations/{inv_id}")
        assert get_resp.status_code == 200
        assert get_resp.json()["investigation_id"] == inv_id
        assert get_resp.json()["batch"] == "B0000"
    finally:
        w2.close()


def test_invalid_api_inputs():
    w = Warehouse(generate(seed=42, batches=30, products_per_batch=15))
    try:
        app = create_app(w)
        client = TestClient(app)
        assert client.post("/api/investigations", json={"batch": "NONEXISTENT", "defect": "crack"}).status_code == 400
        assert client.get("/api/investigations/INV-DOESNOTEXIST").status_code == 404
        assert client.post("/api/counterfactuals", json={"exposed_batches": ["B0000"], "intervention": "bad_op"}).status_code == 400
    finally:
        w.close()


def test_e2e_frontend_apis_and_demo_workflow(tmp_path: Path):
    db_file = tmp_path / "e2e.duckdb"
    app = create_app(db_path=db_file)
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/api/factory/overview").status_code == 200
        analytics = client.get("/api/factory/analytics").json()
        assert analytics["data_provenance"] == "observed_synthetic"
        assert analytics["production_volume"]["total_batches"] == 63

        # Demo scenarios & generation
        scenarios = client.get("/api/demo/scenarios").json()["scenarios"]
        assert any(s["id"] == "tool_wear" for s in scenarios)
        gen = client.post("/api/demo/generate", json={"scenario": "tool_wear", "seed": 77, "batches": 40, "products_per_batch": 20})
        assert gen.status_code == 200
        assert gen.json()["scenario"] == "tool_wear"

        # Run investigation on active demo
        inv = client.post("/api/investigations", json={"batch": "B0000", "defect": "crack"})
        assert inv.status_code == 200
        inv_id = inv.json()["investigation_id"]
        assert inv.json()["hypotheses"][0]["stage"] == "machining"

        # Cytoscape lineage graph
        lin = client.get(f"/api/investigations/{inv_id}/lineage").json()
        assert lin["node_count"] > 0 and lin["edge_count"] > 0
        assert any(n["data"]["is_suspected_root_cause"] for n in lin["nodes"])

        # Sensor evidence & downsampling
        op_id = inv.json()["hypotheses"][0]["operation"]
        sens = client.get(f"/api/operations/{op_id}/sensors?limit=5&downsample=true").json()
        assert sens["returned_points"] <= 5
        assert sens["downsampled"] is True
        assert sens["contextual_baseline"]["median"] is not None

        # Impact & counterfactuals
        exposed = inv.json()["hypotheses"][0]["exposed_batches"]
        assert client.post("/api/impact", json={"exposed_batches": exposed, "defect": "crack"}).status_code == 200
        cf = client.post("/api/counterfactuals", json={"exposed_batches": exposed, "intervention": "replace_machining_tool"}).json()
        assert cf["synthetic"] is True

        # Demo evaluation reveals ground truth
        ev = client.get("/api/demo/evaluation").json()
        assert ev["synthetic"] is True
        assert "tool_wear" in ev["ground_truth"]["faults"]

        # Benchmark endpoint
        assert client.get("/api/benchmarks").status_code == 200

        # Reset demo
        assert client.post("/api/demo/reset").status_code == 200



def test_frontend_pages_and_assets_share_api_origin():
    """The static mount must serve every page without shadowing API routes."""
    frontend = Path(__file__).resolve().parents[1] / "frontend"
    with TestClient(create_app()) as client:
        assert client.get("/health").json()["status"] == "ok"
        assert "total_batches" in client.get("/api/factory/overview").json()
        for page in frontend.glob("*.html"):
            response = client.get("/" + page.name)
            assert response.status_code == 200, page.name
            assert 'id="app"' in response.text
        assert client.get("/").status_code == 200
        assert client.get("/assets/app.js").status_code == 200
        assert client.get("/assets/styles.css").status_code == 200
        assert "TRACEFORGE_BENCHMARKS" in client.get("/assets/benchmark-data.js").text
