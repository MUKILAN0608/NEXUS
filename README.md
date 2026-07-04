<div align="center">

# Graph Neural Network-Based Game-Theoretic Predictive Linux Memory Management

**A research-grade framework for real-time Linux kernel memory observation, graph-based temporal prediction, and game-theoretic decision optimization.**

[![Ubuntu](https://img.shields.io/badge/Ubuntu-24.04_LTS-E95420?style=for-the-badge&logo=ubuntu&logoColor=white)](https://ubuntu.com/)
[![Python](https://img.shields.io/badge/Python-3.13+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![PyTorch](https://img.shields.io/badge/PyTorch-Geometric-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white)](https://pytorch.org/)
[![Kernel](https://img.shields.io/badge/Linux_Kernel-6.x-FCC624?style=for-the-badge&logo=linux&logoColor=black)](https://kernel.org/)
[![License](https://img.shields.io/badge/License-Research-4B0082?style=for-the-badge)](#license)
[![Status](https://img.shields.io/badge/Status-Production_Ready-success?style=for-the-badge)](#status)

</div>

---

## Overview

This framework observes live Linux memory subsystem behavior through kernel interfaces (`/proc`, `/sys`, eBPF), encodes system state as dynamic graphs, and trains a **GraphSAGE + GRU** temporal neural network to forecast short-horizon memory pressure. A **congestion-game** decision layer then converts these forecasts into concrete, per-process memory management actions.

All data originates from real kernel telemetry captured under synthetic workload stress — there is no simulated or fabricated training signal.

> [!NOTE]
> Designed and validated on **Ubuntu 24.04 LTS**, Linux Kernel 6.x, running on an `n2-standard-8` (8 vCPU / 32GB RAM) reference environment.

---

## Table of Contents

- [Quick Start](#quick-start)
- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [Repository Layout](#repository-layout)
- [Model Architecture](#model-architecture)
- [Game-Theoretic Decision Layer](#game-theoretic-decision-layer)
- [Workload Profiles](#workload-profiles)
- [Database Schema](#database-schema)
- [Performance](#performance)
- [Dataset Statistics](#dataset-statistics)
- [Installation](#installation)
- [Docker Deployment](#docker-deployment)
- [Documentation](#documentation)
- [Contributing](#contributing)
- [License](#license)

---

## Quick Start

```bash
# 1. One-time environment setup
bash setup_dataset.sh

# 2. Generate a real Linux kernel dataset
bash generate_dataset.sh

# 3. Train the model and launch the dashboard
bash run.sh
```

The Streamlit dashboard becomes available at **`http://localhost:8501`**.

> [!TIP]
> `generate_dataset.sh` fully automates baseline collection, workload execution, graph construction, and dataset validation — no manual steps required.

---

## Key Features

| Capability | Description |
|---|---|
| **Real Kernel Telemetry** | All metrics sourced from `/proc`, `/sys`, and eBPF — zero synthetic data |
| **Automated Workload Generation** | 10 `stress-ng`-driven profiles covering diverse memory access patterns |
| **Dynamic Graph Construction** | Memory state encoded as PyTorch Geometric graphs, updated per snapshot |
| **Temporal Dataset Pipeline** | Sliding-window sequence generation for supervised forecasting |
| **GraphSAGE + GRU Model** | Spatial graph convolutions fused with temporal recurrence |
| **Game-Theoretic Optimization** | Congestion-game utility functions recommend per-process actions |
| **Production-Grade Engineering** | End-to-end logging, validation, and error handling across all services |

---

## System Architecture

```mermaid
flowchart LR
    A[Kernel Interfaces<br/>/proc · /sys · eBPF] --> B[Memory Collector]
    B --> C[Dynamic Graph Builder]
    C --> D[Temporal Dataset Generator]
    D --> E[GraphSAGE + GRU Model]
    E --> F[Game-Theoretic<br/>Decision Engine]
    F --> G[Memory Action<br/>Recommendation]
    B --> H[(SQLite Database)]
    C --> H
    D --> H
    E --> H
    E --> I[Streamlit Dashboard]
    F --> I
```

---

## Repository Layout

| Directory | Purpose |
|---|---|
| `collector/` | Linux memory metrics collection |
| `ebpf/` | Optional eBPF event tracing |
| `graph/` | Dynamic memory state graph builder |
| `dataset/` | Temporal dataset generation |
| `models/` | PyTorch GNN model definitions |
| `training/` | Training pipeline |
| `inference/` | Model inference service |
| `game_theory/` | Game-theoretic recommendation engine |
| `database/` | SQLite schema and access layer |
| `ipc/` | ZeroMQ inter-service communication |
| `dashboard/` | Streamlit visualization layer |
| `evaluation/` | Workload generation and validation |
| `config/` | Configuration files |
| `utils/` | Logging and system utilities |
| `docs/` | Full documentation set |

---

## Model Architecture

**GraphSAGE + GRU Temporal Network**

```mermaid
flowchart TD
    A[Input: Sequence of 4<br/>Memory State Graphs] --> B[3-Layer GCN<br/>128 Hidden Channels]
    B --> C[Global Mean Pooling]
    C --> D[GRU Temporal Aggregation]
    D --> E[3-Layer MLP Head]
    E --> F[Output: 5 Memory Metrics<br/>t + 1s Horizon]
```

**Predicted metrics:**

| # | Metric |
|---|---|
| 1 | Memory pressure |
| 2 | Fragmentation index |
| 3 | Swap usage |
| 4 | Huge page usage |
| 5 | NUMA imbalance |

---

## Game-Theoretic Decision Layer

A congestion game models per-process memory behavior, with each process selecting from five candidate actions based on a computed utility function over the model's predictions.

| Action | Effect |
|---|---|
| **Stay** | Maintain current allocation behavior |
| **Swap** | Offload memory to swap space |
| **Compact** | Trigger memory compaction |
| **UseHugePages** | Switch to huge page allocation |
| **DelayAllocation** | Defer pending memory requests |

---

## Workload Profiles

Ten workload profiles are executed automatically during dataset generation, each producing ~60 metric snapshots with distinct memory access signatures.

| # | Profile | Description |
|---|---|---|
| 1 | Idle | Baseline system behavior |
| 2 | Memory Pressure | 4GB sustained allocation |
| 3 | Swap Intensive | 8GB memory over-commit |
| 4 | Page Fault Intensive | Random write access pattern |
| 5 | Huge Page Intensive | Large contiguous allocations |
| 6 | NUMA | Multi-node memory access |
| 7 | Mixed CPU + Memory | Combined compute/memory load |
| 8 | Cache Intensive | L3 cache stress operations |
| 9 | Disk I/O | I/O-bound workload |
| 10 | Random Mixed | Composite stress pattern |

---

## Database Schema

SQLite database: `./data/memory_intelligence.db`

| Table | Contents |
|---|---|
| `memory_metrics` | System-wide memory state |
| `process_metrics` | Per-process memory usage |
| `graph_snapshots` | Serialized PyTorch Geometric graphs |
| `temporal_sequences` | Labeled training samples |
| `workload_events` | Workload execution log |
| `training_metadata` | Pipeline state and checkpoints |

```bash
sqlite3 ./data/memory_intelligence.db "SELECT COUNT(*) FROM temporal_sequences;"
```

---

## Performance

Benchmarked on `n2-standard-8` (8 vCPU, 32GB RAM):

| Stage | Latency |
|---|---|
| Metric collection | ~10 ms / snapshot |
| Graph construction | ~50 ms / snapshot |
| Model inference | ~5 ms / sample |
| Dashboard updates | Real-time |

---

## Dataset Statistics

Typical output of a single `bash generate_dataset.sh` run:

| Metric | Volume |
|---|---|
| Memory metric snapshots | ~600 |
| Graph snapshots | ~600 |
| Temporal sequences | ~550 |
| Process records | ~5,000 |
| Workload events | ~500 |
| Unique workload types | 10 |
| Unique processes observed | 100+ |

---

## Installation

> [!IMPORTANT]
> Requires **Ubuntu 24.04 LTS**, **Linux Kernel 6.x**, **Python 3.13+**, **32GB RAM**, and `stress-ng` installed.

```bash
# Clone the repository
git clone <repo>
cd GNN

# One-time setup
bash setup_dataset.sh

# Generate dataset from real Linux metrics
bash generate_dataset.sh

# Train the model and launch the dashboard
bash run.sh
```

---

## Docker Deployment

```bash
docker build -t gnn-memory:latest .
docker run -p 8501:8501 gnn-memory:latest
```

---

## Documentation

| Guide | Description |
|---|---|
| [Dataset Generation](docs/dataset_generation.md) | Real Linux kernel data collection pipeline |
| [Architecture](docs/architecture.md) | Full system design and component breakdown |
| [Installation Guide](docs/installation.md) | Setup instructions for Ubuntu 24.04 |
| [API Reference](docs/api.md) | Module-level API documentation |
| [Model Documentation](docs/model.md) | GNN architecture and training details |
| [User Manual](docs/user_manual.md) | End-user operational guide |
| [Developer Manual](docs/developer_manual.md) | Extension and contribution guide |

**Log files** (`./logs/`): `ComprehensiveMemoryCollector.log`, `WorkloadGenerator.log`, `GraphBuilder.log`, `Trainer.log`, `InferenceService.log`, and additional per-service logs.

---

## Contributing

Refer to the [Developer Manual](docs/developer_manual.md) for architectural details, module boundaries, and extension patterns.

---

## License

Research framework intended for academic and experimental use.

---

<div align="center">

**Status: Production Ready** — automated real-kernel dataset generation and GNN training pipeline

</div>
