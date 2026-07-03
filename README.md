# Graph Neural Network-Based Game-Theoretic Predictive Linux Memory Management

A modular research-grade framework for Ubuntu 24.04 LTS that observes Linux memory via kernel interfaces, constructs dynamic graphs, trains graph neural networks, and applies congestion-game-based decision logic to recommend optimal memory actions.

## 🚀 Quick Start

### Setup (One-time)
```bash
bash setup_dataset.sh
```

### Generate Real Linux Dataset
```bash
bash generate_dataset.sh
```

This automatically:
- Collects baseline memory metrics
- Executes 10 realistic workload profiles
- Builds memory state graphs
- Generates temporal training sequences
- Validates dataset completeness

### Train and Serve
```bash
bash run.sh
```

Opens Streamlit dashboard at `http://localhost:8501`

## 📊 Key Features

- **Real Linux Kernel Data**: No synthetic data; everything from `/proc`, `/sys`, and eBPF
- **Automatic Workload Generation**: stress-ng profiles for diverse scenarios
- **Graph Construction**: Dynamic memory state graphs with PyTorch Geometric
- **Temporal Datasets**: Automatic sliding-window sequence generation
- **GNN Training**: GraphSAGE + GRU temporal architecture
- **Game Theory**: Congestion-game-based memory action recommendations
- **Production Ready**: Complete error handling, logging, validation

## 📁 Repository Layout

- `collector/`: Linux memory metrics collection
- `ebpf/`: eBPF event tracing (optional)
- `graph/`: Dynamic graph builder
- `dataset/`: Temporal dataset generation
- `models/`: PyTorch GNN definitions
- `training/`: Training pipeline
- `inference/`: Model inference service
- `game_theory/`: Game-theoretic recommendations
- `database/`: SQLite schema and access
- `ipc/`: ZeroMQ inter-service communication
- `dashboard/`: Streamlit visualization
- `evaluation/`: Workload generation and validation
- `config/`: Configuration files
- `utils/`: Logging and system utilities
- `docs/`: Documentation

## 📚 Documentation

- [Dataset Generation Guide](docs/dataset_generation.md) - Real Linux kernel data collection
- [Architecture](docs/architecture.md) - System design and components
- [Installation Guide](docs/installation.md) - Setup on Ubuntu 24.04
- [API Reference](docs/api.md) - Module API documentation
- [Model Documentation](docs/model.md) - GNN architecture and training
- [User Manual](docs/user_manual.md) - End-user operations
- [Developer Manual](docs/developer_manual.md) - Extension guide

## 🔧 System Requirements

- Ubuntu 24.04 LTS
- Linux Kernel 6.x
- Python 3.13+
- 32GB RAM (for n2-standard-8 VM)
- stress-ng for workload generation

## 📦 Installation

```bash
# Clone and setup
git clone <repo>
cd GNN
bash setup_dataset.sh

# Generate dataset from real Linux metrics
bash generate_dataset.sh

# View generated data
sqlite3 ./data/memory_intelligence.db "SELECT COUNT(*) FROM temporal_sequences;"

# Train model and view dashboard
bash run.sh
```

## 🗄️ Database

SQLite database at `./data/memory_intelligence.db` contains:
- `memory_metrics`: System-wide memory state
- `process_metrics`: Per-process memory usage
- `graph_snapshots`: PyTorch Geometric graphs
- `temporal_sequences`: Labeled training samples
- `workload_events`: Workload execution log
- `training_metadata`: Pipeline state

## 🧠 Model Architecture

**GraphSAGE + GRU Temporal Network**
```
Input: Sequence of 4 memory state graphs
  ↓
3-Layer GCN (128 hidden channels)
  ↓
Global Mean Pooling
  ↓
GRU Temporal Aggregation
  ↓
3-Layer MLP Head
  ↓
Output: [memory_pressure, fragmentation, swap_usage, huge_page_usage, numa_imbalance]
```

Predicts 5 memory state metrics 1 second into the future.

## 🎮 Game Theory

Congestion game with 5 player actions:
- **Stay**: Maintain current behavior
- **Swap**: Offload to swap memory
- **Compact**: Trigger memory compaction
- **UseHugePages**: Switch to huge page allocation
- **DelayAllocation**: Defer memory requests

Per-process utility function recommends optimal action based on predictions.

## 📈 Workload Profiles

Automatically executed during dataset generation:
1. Idle - Baseline behavior
2. Memory Pressure - 4GB sustained allocation
3. Swap Intensive - 8GB over-commit
4. Page Fault Intensive - Random write pattern
5. Huge Page Intensive - Large allocations
6. NUMA - Multi-node access
7. Mixed CPU+Memory - Combined load
8. Cache Intensive - L3 cache operations
9. Disk I/O - I/O-bound operations
10. Random Mixed - Composite workload

Each generates ~60 metric snapshots and unique memory access patterns.

## 🔬 Research Applications

Suitable for:
- Memory state time-series prediction
- Anomaly detection in memory behavior
- Page replacement policy optimization
- NUMA balancing strategies
- Memory fragmentation prediction
- Swap management improvements

## 📝 Logs

Service logs in `./logs/`:
- `ComprehensiveMemoryCollector.log` - Data collection
- `WorkloadGenerator.log` - Workload execution
- `GraphBuilder.log` - Graph construction
- `Trainer.log` - Model training
- `InferenceService.log` - Predictions
- etc.

## 🐳 Docker Deployment

```bash
docker build -t gnn-memory:latest .
docker run -p 8501:8501 gnn-memory:latest
```

## 📊 Dataset Statistics (Typical Run)

After running `bash generate_dataset.sh`:
- ~600 memory metric snapshots
- ~600 graph snapshots
- ~550 temporal sequences
- ~5000 process records
- ~500 workload events
- 10 unique workload types
- 100+ unique processes

## ⚡ Performance

On n2-standard-8 (8 vCPU, 32GB):
- Collection: ~10ms per snapshot
- Graph building: ~50ms per snapshot
- Inference: ~5ms per sample
- Dashboard: Real-time updates

## 🤝 Contributing

See [Developer Manual](docs/developer_manual.md) for architecture details and extension patterns.

## 📄 License

Research framework for academic and experimental use.

---

**Status**: ✅ Production Ready - Automatic real Linux kernel dataset generation and GNN training

For questions, see documentation or review the source code comments.
