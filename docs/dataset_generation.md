# Automated Linux Memory Dataset Generation

This redesigned framework automatically generates research-quality training datasets directly from Linux kernel runtime behavior.

## Quick Start

```bash
bash generate_dataset.sh
```

This runs the complete pipeline:
1. **Baseline Collection**: 5 minutes of idle system metrics
2. **Workload Generation**: stress-ng executes 10 different workload profiles
3. **Graph Construction**: Converts metrics to memory state graphs
4. **Temporal Sequences**: Builds sliding-window training sequences
5. **Validation**: Verifies dataset completeness
6. **Ready for Training**: Exports to PyTorch Geometric format

## What Gets Collected

### Real Linux Metrics
- `/proc/meminfo`: RAM, swap, huge pages
- `/proc/vmstat`: Page faults, compaction, NUMA
- `/proc/stat`: CPU utilization
- `/proc/buddyinfo`: Memory allocator state
- `/proc/slabinfo`: Kernel memory slabs
- `/proc/pagetypeinfo`: Memory fragmentation
- `/proc/[pid]/status` & `/proc/[pid]/smaps`: Per-process memory
- `/sys/devices/system/node`: NUMA node stats
- eBPF events: Kernel memory events (optional)

### Workload Profiles (Automatic)
- **Idle**: Baseline behavior
- **Memory Pressure**: 4GB sustained allocation
- **Swap Intensive**: 8GB over-commit
- **Page Fault Intensive**: Random write pattern
- **Huge Pages**: Large allocation patterns
- **NUMA**: Multi-node memory access
- **Mixed CPU+Memory**: Combined load
- **Cache Intensive**: L3 cache operations
- **Disk I/O**: I/O-bound operations
- **Random Mixed**: Composite workload

Each workload runs for 60-90 seconds, generating realistic time-series data.

## Database Schema

### Key Tables
- `memory_metrics`: System-wide state snapshots (1 per second)
- `process_metrics`: Per-process memory usage
- `graph_snapshots`: PyTorch Geometric Data objects
- `graph_nodes`: Node metadata for each graph
- `graph_edges`: Edge relationships
- `temporal_sequences`: Labeled training samples
- `workload_events`: Workload execution log
- `training_metadata`: Pipeline metadata

### Graph Representation
- **Nodes**: Process, MemoryRegion, RAM, Swap, HugePage, NUMA, CPU, PageCache, MemoryZone
- **Edges**: Allocated, Mapped, Shared, Swapped, Cached, Migrated, Adjacent, NUMA Affinity
- **Features**: Normalized memory quantities, thread counts

### Labels (Auto-generated)
- **Memory Pressure**: (Total - Free) / Total
- **Fragmentation**: External fragmentation index
- **Swap Usage**: SwapUsed / SwapTotal
- **Huge Page Usage**: HugePagesUsed / HugePagesTotal
- **NUMA Imbalance**: Node distribution variance

## Pipeline Stages

### Stage 1: Collection (5 min)
Captures baseline metrics while system is idle, establishing normal behavior pattern.

### Stage 2: Workload Execution (~15 min)
Runs 10 stress-ng workload profiles sequentially, each creating distinct memory behavior.
Each workload generates:
- 60-90 snapshots per workload
- 100+ unique processes
- Diverse memory access patterns

### Stage 3: Graph Construction
Converts metric snapshots into graph representations:
- Process → RAM: allocation
- Process → Swap: swap-out mapping
- NUMA Node → RAM: affinity
- etc.

### Stage 4: Temporal Sequences
Builds training samples using sliding windows:
```
Input: Graph(t), Graph(t+1), Graph(t+2), Graph(t+3)
       (4-step history)
       ↓
Output: Graph(t+4) with labels
        (1-step prediction)
```

### Stage 5: Validation
Checks dataset completeness:
- ✅ Minimum 100 metric snapshots
- ✅ Minimum 50 graph snapshots
- ✅ Minimum 30 temporal sequences
- ✅ Multiple unique processes
- ✅ Multiple workload types executed

### Stage 6: Ready for Training
Once validated, dataset is stored in SQLite and ready for:
- PyTorch Geometric DataLoader
- GNN model training
- Time-series prediction tasks

## Dataset Size

Typical run generates:
- **~600 metric snapshots** (1 per second over ~10 min)
- **~600 graph snapshots** (1 per metric)
- **~550 temporal sequences** (4-step windows)
- **~5000 process records** (100+ processes × 50 snapshots)
- **~500 workload events** (10 profiles, multiple status changes)

## Configuration

Edit `config/default.yaml`:

```yaml
collector:
  interval_seconds: 1           # Collection frequency
  sqlite_path: ./data/memory_intelligence.db

dataset:
  sequence_length: 4             # History window
  predict_horizon: 1             # Prediction horizon
```

## Validation

After generation, validate the dataset:

```python
from evaluation.validation_pipeline import DataValidationPipeline
from utils.config import load_config

config = load_config()
validator = DataValidationPipeline(config)
passed, results = validator.validate_all()

# Check stats
stats = validator.get_dataset_stats()
print(stats)
```

## Storage Location

- Database: `./data/memory_intelligence.db`
- Logs: `./logs/`
- Model: `./data/gnn_checkpoint.pt` (after training)

## Next Steps

1. **Generate Dataset**
   ```bash
   bash generate_dataset.sh
   ```

2. **Train Model**
   ```bash
   bash run.sh
   ```

3. **View Results**
   ```bash
   sqlite3 ./data/memory_intelligence.db
   SELECT COUNT(*) FROM temporal_sequences;
   ```

## Troubleshooting

### `stress-ng not found`
```bash
sudo apt-get install stress-ng
```

### Insufficient permissions for eBPF
eBPF collection requires root; metrics are collected from `/proc` as regular user.

### Dataset too small
Increase collection duration in config or run pipeline multiple times.

## Key Differences from Original

| Aspect | Original | Redesigned |
|--------|----------|-----------|
| Data Source | Synthetic/random | Real Linux kernel |
| Collection | Manual | Automatic |
| Workloads | None | 10 realistic profiles |
| Graph Building | Real-time only | Batch + real-time |
| Sequences | Manual curation | Automatic generation |
| Labels | Placeholder | Computed from metrics |
| Validation | None | Comprehensive checks |
| Database | Minimal schema | Production schema |

## Research Applications

This dataset is suitable for:
- Time-series memory prediction
- Memory anomaly detection
- Resource allocation optimization
- Page replacement policy learning
- NUMA balancing strategies
- Memory fragmentation prediction
- Swap management strategies

---

**Status**: ✅ Ready for production dataset generation
