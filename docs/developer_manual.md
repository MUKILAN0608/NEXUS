# Developer Manual

## Architecture Overview

The framework is designed as a modular service-oriented architecture with independent components communicating via SQLite and ZeroMQ.

## Component Responsibilities

**Collector (Module 1)**
- Reads `/proc/meminfo`, `/proc/vmstat`, `/proc/zoneinfo`, etc.
- Parses system memory state
- Inserts into `memory_metrics` and `process_metrics` tables
- File: `collector/collector.py`

**eBPF Collector (Module 2)**
- Attaches kprobes to memory allocation/faulting
- Records events in `events` table
- File: `ebpf/collector.py`

**Graph Builder (Module 4)**
- Converts metrics to graph representation
- Creates process nodes, memory region nodes, resource nodes
- Stores PyTorch tensors in `graph_snapshots` table
- File: `graph/builder.py`

**Temporal Dataset (Module 5)**
- Sequences N graph snapshots for training
- Creates supervised (input sequence, target) pairs
- File: `dataset/temporal.py`

**GNN Model (Module 6)**
- GraphSAGE + GRU architecture
- Outputs 5 memory state predictions
- File: `models/gnn.py`

**Training (Module 6)**
- Trains model on temporal sequences
- Saves checkpoint
- File: `training/train_model.py`

**Inference (Module 6)**
- Loads trained model
- Produces predictions
- File: `inference/serve_inference.py`

**Game Theory (Module 7)**
- Congestion game utility function
- Selects action: stay, swap, compact, huge_pages, delay_allocation
- File: `game_theory/recommender.py`

**Dashboard (Module 11)**
- Streamlit web interface
- Real-time metric visualization
- File: `dashboard/app.py`

## Adding New Features

1. **New Metrics**: Extend `SystemInspector` in `utils/system.py`
2. **New Graph Features**: Update `GraphBuilder._create_nodes()` in `graph/builder.py`
3. **New Model Output**: Update model head and loss function in `models/gnn.py`
4. **New Game Actions**: Add to `recommender.py` utility function

## Database Schema

See `database/schema.py` and `database/schema.sql` for full table definitions.

Key tables:
- `memory_metrics`: System-wide memory state snapshots
- `process_metrics`: Per-process memory usage
- `graph_snapshots`: PyTorch Data objects serialized
- `predictions`: Model outputs
- `recommendations`: Game-theoretic actions
- `events`: eBPF-observed kernel events

## Testing

Run unit tests:
```bash
python3 -m pytest tests/
```

## Continuous Collection

Services are designed to run indefinitely:
- Collector polls every 1 second (configurable)
- Graph builder snapshots every 1 second
- Dataset is built on-demand from accumulated snapshots
- Training runs for N epochs, then repeats
- Inference runs in background loop

## Performance Tuning

- Increase collection interval to reduce disk I/O
- Reduce model batch size for lower memory footprint
- Disable eBPF if kernel doesn't support it
- Use GPU for inference: modify `InferenceService.device` selection
