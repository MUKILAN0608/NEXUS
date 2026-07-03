# Evaluation Guide

## Workload Generation

The evaluation module uses `stress-ng` and `fio` to generate synthetic memory workloads.

```bash
python3 -m evaluation.run_evaluation
```

## Metrics Collected

- **Accuracy**: Prediction accuracy for memory pressure
- **Recall**: True positive rate for high-pressure predictions
- **Precision**: Positive predictive value
- **F1 Score**: Harmonic mean of precision and recall
- **ROC AUC**: Area under the receiver operating characteristic curve
- **RMSE**: Root mean squared error
- **MAE**: Mean absolute error
- **Prediction Latency**: Time to infer one sample (milliseconds)
- **Memory Overhead**: RAM used by the framework (MB)
- **CPU Overhead**: CPU utilization by services (%)
- **Inference Time**: Time to perform prediction on GPU/CPU (milliseconds)

## Workload Patterns

1. Virtual memory pressure (stress-ng --vm)
2. Disk I/O pressure (stress-ng --hdd)
3. Page cache impact
4. NUMA locality effects

## Results

Results are stored in SQLite:
- predictions table: model outputs
- events table: eBPF-observed memory events
- recommendations table: game-theoretic actions

Query results:
```sql
SELECT timestamp, memory_pressure, fragmentation FROM predictions ORDER BY timestamp DESC LIMIT 100;
SELECT * FROM events WHERE event_type = 'page_fault' ORDER BY timestamp DESC LIMIT 50;
SELECT * FROM recommendations ORDER BY timestamp DESC LIMIT 20;
```
