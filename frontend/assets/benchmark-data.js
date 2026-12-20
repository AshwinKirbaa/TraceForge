window.TRACEFORGE_BENCHMARKS = {
  "source": {
    "path": "benchmarks/results.json",
    "commit": "b442fe12e08a9beb1b276736e81b1f440647cba3",
    "kind": "historical_synthetic_benchmark"
  },
  "results": {
    "scenarios_evaluated": 45,
    "healthy_scenarios_evaluated": 10,
    "total_scenarios": 55,
    "methods": {
      "baseline_a": {
        "top1_accuracy": 0.9556,
        "top3_recall": 1.0,
        "false_attribution_rate": 1.0
      },
      "baseline_b": {
        "top1_accuracy": 0.9556,
        "top3_recall": 1.0,
        "false_attribution_rate": 0.0
      },
      "traceforge": {
        "top1_accuracy": 1.0,
        "top3_recall": 1.0,
        "false_attribution_rate": 0.0
      }
    },
    "performance": {
      "median_investigation_latency_ms": 29.85,
      "p95_investigation_latency_ms": 39.88,
      "median_ingestion_records_per_sec": 49638.3,
      "peak_memory_mb": 7.2
    }
  }
};
