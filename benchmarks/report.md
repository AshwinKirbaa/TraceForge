# TraceForge Adversarial Benchmark Report

- **Fault Scenarios Evaluated**: 45
- **Healthy Scenarios Evaluated**: 10
- **Total Scenarios**: 55

## Accuracy Comparison

| Method | Top-1 Accuracy | Top-3 Recall | False Attribution Rate |
|---|---:|---:|---:|
| baseline_a | 95.56% | 100.00% | 100.00% |
| baseline_b | 95.56% | 100.00% | 0.00% |
| traceforge | 100.00% | 100.00% | 0.00% |

## Performance (Measured Without Memory-Profiling Overhead)

- **Median Investigation Latency**: 29.85 ms
- **P95 Investigation Latency**: 39.88 ms
- **Median Ingestion Throughput**: 49638.3 SCADA records/sec
- **Peak Memory Consumption (100-batch scenario)**: 7.2 MB
