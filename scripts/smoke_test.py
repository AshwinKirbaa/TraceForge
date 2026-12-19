"""Reusable end-to-end smoke test and latency profiler for TraceForge backend."""
from __future__ import annotations

import json
import os
import sys
from time import perf_counter
import httpx


def main() -> int:
    base_url = os.getenv("TRACEFORGE_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
    latencies: dict[str, float] = {}

    with httpx.Client(base_url=base_url, timeout=30.0) as client:
        # 1. Health
        t0 = perf_counter()
        r = client.get("/health")
        latencies["health_ms"] = round((perf_counter() - t0) * 1000.0, 2)
        assert r.status_code == 200 and r.json()["status"] == "ok", r.text

        # 2. Demo scenarios
        r = client.get("/api/demo/scenarios")
        assert r.status_code == 200
        assert any(s["id"] == "furnace_overheating" for s in r.json()["scenarios"])

        # 3. Generate deterministic dataset
        r = client.post("/api/demo/generate", json={"scenario": "furnace_overheating", "seed": 42, "batches": 60, "products_per_batch": 25})
        assert r.status_code == 200
        ds_ver = r.json()["dataset_version"]

        # 4. Active dataset metadata
        r = client.get("/api/demo/active")
        assert r.status_code == 200 and r.json()["dataset_version"] == ds_ver

        # 5. Factory analytics
        t0 = perf_counter()
        r = client.get("/api/factory/analytics")
        latencies["analytics_ms"] = round((perf_counter() - t0) * 1000.0, 2)
        assert r.status_code == 200 and r.json()["data_provenance"] == "observed_synthetic"

        # 6. List batches & 7. Select affected batch B0000
        r = client.get("/api/batches?limit=20&offset=0")
        assert r.status_code == 200
        batch_id = "B0000"

        # 8. Create investigation
        t0 = perf_counter()
        r = client.post("/api/investigations", json={"batch": batch_id, "defect": "crack"})
        latencies["investigation_ms"] = round((perf_counter() - t0) * 1000.0, 2)
        assert r.status_code == 200
        inv = r.json()
        inv_id = inv["investigation_id"]
        assert inv["dataset_version"] == ds_ver

        # 9. Ranked hypotheses
        assert inv["hypotheses"][0]["stage"] == "furnace"
        op_id = inv["hypotheses"][0]["operation"]
        exposed = inv["hypotheses"][0]["exposed_batches"]

        # 10. Investigation evidence
        r = client.get(f"/api/investigations/{inv_id}/evidence")
        assert r.status_code == 200

        # 11. Lineage visualization
        t0 = perf_counter()
        r = client.get(f"/api/investigations/{inv_id}/lineage")
        latencies["lineage_ms"] = round((perf_counter() - t0) * 1000.0, 2)
        assert r.status_code == 200
        lin = r.json()
        assert lin["node_count"] > 0 and lin["edge_count"] > 0

        # 12. Sensor measurements
        t0 = perf_counter()
        r = client.get(f"/api/operations/{op_id}/sensors?limit=50&downsample=true")
        latencies["sensors_ms"] = round((perf_counter() - t0) * 1000.0, 2)
        assert r.status_code == 200
        sens = r.json()
        assert sens["returned_points"] > 0
        ts_list = [m["ts_epoch"] for m in sens["measurements"]]
        assert ts_list == sorted(ts_list)

        # 13. Impact analysis
        r = client.post("/api/impact", json={"exposed_batches": exposed, "defect": "crack"})
        assert r.status_code == 200
        imp = r.json()
        assert imp["total_exposed_products"] == imp["confirmed_defects"] + imp["passed_inspection"] + imp["awaiting_inspection"]

        # 14. Counterfactual simulation
        r = client.post("/api/counterfactuals", json={"exposed_batches": exposed, "intervention": "correct_furnace_temperature"})
        assert r.status_code == 200 and r.json()["synthetic"] is True

        # 15. Ground-truth evaluation
        r = client.get("/api/demo/evaluation")
        assert r.status_code == 200 and "furnace_overheating" in r.json()["ground_truth"]["faults"]

        # 16. Benchmarks
        r = client.get("/api/benchmarks")
        assert r.status_code == 200

        # 17. Stored investigation retrieval
        r = client.get(f"/api/investigations/{inv_id}")
        assert r.status_code == 200 and r.json()["investigation_id"] == inv_id

        # 18. Reset demo
        r = client.post("/api/demo/reset")
        assert r.status_code == 200

    print(json.dumps({"status": "passed", "base_url": base_url, "latencies_ms": latencies}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
