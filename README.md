<div align="center">

# Graph Neural Network-Based Game-Theoretic Predictive Linux Memory Management

### Real-Time Kernel Memory Observation · Temporal Graph Learning · Game-Theoretic Decision Optimization

<p>
<a href="https://ubuntu.com/"><img src="https://img.shields.io/badge/Ubuntu-24.04_LTS-E95420?style=for-the-badge&logo=ubuntu&logoColor=white" /></a>
<a href="https://kernel.org/"><img src="https://img.shields.io/badge/Linux_Kernel-6.x-FCC624?style=for-the-badge&logo=linux&logoColor=black" /></a>
<a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.13+-3776AB?style=for-the-badge&logo=python&logoColor=white" /></a>
<a href="https://pytorch.org/"><img src="https://img.shields.io/badge/PyTorch-Geometric-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white" /></a>
</p>
<p>
<a href="#"><img src="https://img.shields.io/badge/Streamlit-Dashboard-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white" /></a>
<a href="#"><img src="https://img.shields.io/badge/SQLite-Database-003B57?style=for-the-badge&logo=sqlite&logoColor=white" /></a>
<a href="#"><img src="https://img.shields.io/badge/ZeroMQ-IPC-DF0000?style=for-the-badge&logo=zeromq&logoColor=white" /></a>
<a href="#"><img src="https://img.shields.io/badge/Docker-Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white" /></a>
</p>
<p>
<img src="https://img.shields.io/badge/Status-Production_Ready-success?style=for-the-badge" />
<img src="https://img.shields.io/badge/License-Research_Use-4B0082?style=for-the-badge" />
<img src="https://img.shields.io/badge/Data-100%25_Real_Kernel_Telemetry-black?style=for-the-badge" />
</p>

</div>

<br>

> A closed-loop systems research framework that observes live Linux memory behavior at the kernel level, models it as an evolving graph, forecasts short-horizon memory pressure with a temporal GNN, and resolves the forecast into concrete per-process actions via a formal congestion-game model.

<br>

## At a Glance

<div align="center">

| Kernel Telemetry | Graph Snapshots | Temporal Sequences | Workload Profiles | Inference Latency |
|:---:|:---:|:---:|:---:|:---:|
| **`/proc` · `/sys` · eBPF** | **~600 / run** | **~550 / run** | **10** | **~5 ms** |

</div>

<br>

## Table of Contents

<table>
<tr>
<td valign="top">

**Getting Started**
- [Overview](#overview)
- [Quick Start](#quick-start)
- [Key Features](#key-features)
- [Installation](#installation)

**Architecture**
- [System Architecture](#system-architecture)
- [Data Flow](#data-flow-step-by-step)
- [Repository Layout](#repository-layout)
- [Configuration](#configuration)

</td>
<td valign="top">

**Core Engine**
- [Model Architecture](#model-architecture)
- [Training Pipeline](#training-pipeline)
- [Game-Theoretic Decision Layer](#game-theoretic-decision-layer)
- [Inference Service](#inference-service)

**Operations**
- [Dashboard](#dashboard)
- [Workload Profiles](#workload-profiles)
- [Database Schema](#database-schema)
- [Inter-Process Communication](#inter-process-communication)

</td>
<td valign="top">

**Reference**
- [Logging](#logging)
- [Performance](#performance)
- [Dataset Statistics](#dataset-statistics)
- [Docker Deployment](#docker-deployment)
- [Troubleshooting](#troubleshooting)
- [Research Applications](#research-applications)
- [Documentation](#documentation)
- [License](#license)

</td>
</tr>
</table>

<br>

---

## Overview

This framework observes live Linux memory subsystem behavior through kernel interfaces (`/proc`, `/sys`, eBPF), encodes system state as dynamic graphs, and trains a **GraphSAGE + GRU** temporal neural network to forecast short-horizon memory pressure. A **congestion-game** decision layer then converts these forecasts into concrete, per-process memory management actions.

The system is built around a closed loop: collect real kernel telemetry, represent it structurally as a graph, learn its temporal dynamics, and act on the predictions using a formal decision-theoretic model. Every stage is designed to be inspected, logged, and independently re-run, making the framework suitable for both applied systems research and rigorous coursework-style experimentation.

All data originates from real kernel telemetry captured under synthetic workload stress — there is no simulated or fabricated training signal.

> [!NOTE]
> Designed and validated on **Ubuntu 24.04 LTS**, Linux Kernel 6.x, running on an `n2-standard-8` (8 vCPU / 32GB RAM) reference environment. Behavior on other distributions or kernel versions is not guaranteed.

<br>

<table>
<tr>
<th width="50%">Why Graphs Instead of Flat Time-Series?</th>
<th width="50%">Why Game Theory Instead of Fixed Heuristics?</th>
</tr>
<tr>
<td valign="top">

Flat time-series forecasting treats each metric as independent, predicting `swap_usage` purely from its own history. This framework instead models memory state as a **graph**, where nodes represent processes, NUMA nodes, or memory zones, and edges encode shared memory regions, cgroup membership, or NUMA locality — capturing structural dependencies a flat model would miss.

</td>
<td valign="top">

Kernel memory management traditionally relies on fixed heuristics — static swappiness values, watermark-triggered reclaim — that ignore *competition* between processes for a shared, finite resource. Framing allocation as a **congestion game** lets each process's optimal action depend on both the forecast and the anticipated behavior of others.

</td>
</tr>
</table>

<br>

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
> `generate_dataset.sh` fully automates baseline collection, workload execution, graph construction, and dataset validation — no manual steps required. A full run typically completes in under 15 minutes on the reference hardware.

<br>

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
| **Persistent Storage** | Every stage of the pipeline is checkpointed to SQLite for reproducibility |
| **Service-Oriented Design** | Collector, trainer, and inference run as decoupled processes over ZeroMQ |
| **Production-Grade Engineering** | End-to-end logging, validation, and error handling across all services |
| **Extensible by Design** | New workload profiles, graph features, or game actions can be added without touching the core pipeline |

<br>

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
    B <--> J[ZeroMQ IPC Bus]
    E <--> J
    F <--> J
```

The architecture follows a **pipeline-with-shared-state** pattern: each stage writes its output to the central SQLite database, so any stage can be re-run, inspected, or replaced independently without breaking the rest of the system. Live coordination between long-running services (collector, inference, dashboard) happens over a lightweight ZeroMQ message bus.

<br>

---

## Data Flow (Step by Step)

| Step | Stage | Description |
|:---:|---|---|
| 1 | **Collection** | The collector polls `/proc/meminfo`, `/proc/[pid]/status`, `/sys/devices/system/node/`, and optional eBPF probes at a fixed interval, producing a raw memory metrics snapshot. |
| 2 | **Graph Construction** | Each snapshot becomes a PyTorch Geometric `Data` object: nodes represent processes and memory zones, edges encode NUMA locality and shared-memory relationships, and node features encode per-entity resource usage. |
| 3 | **Windowing** | The dataset generator assembles overlapping sequences of 4 consecutive graph snapshots, each paired with a ground-truth label 1 second into the future. |
| 4 | **Training** | The GraphSAGE + GRU model learns to map structural and temporal patterns to the 5 target memory metrics. |
| 5 | **Inference** | At serving time, the most recent 4 snapshots are fed through the trained model to produce a live forecast. |
| 6 | **Decision** | The game-theoretic layer converts the forecast into a per-process utility score over 5 candidate actions and recommends the highest-utility action. |
| 7 | **Presentation** | Predictions, recommendations, and historical trends are rendered in the Streamlit dashboard in real time. |

<br>

---

## Repository Layout

| Directory | Purpose |
|---|---|
| `collector/` | Linux memory metrics collection from `/proc`, `/sys`, and eBPF |
| `ebpf/` | Optional eBPF event tracing programs and loaders |
| `graph/` | Dynamic memory state graph builder (PyTorch Geometric) |
| `dataset/` | Temporal dataset generation and sliding-window sequencing |
| `models/` | PyTorch GNN model definitions (GraphSAGE, GRU, MLP head) |
| `training/` | Training loop, optimizer configuration, checkpointing |
| `inference/` | Model inference service exposed over ZeroMQ |
| `game_theory/` | Congestion-game formulation and utility computation |
| `database/` | SQLite schema definitions and data access layer |
| `ipc/` | ZeroMQ inter-service communication primitives |
| `dashboard/` | Streamlit visualization and monitoring UI |
| `evaluation/` | Workload generation scripts and dataset validation |
| `config/` | YAML/JSON configuration files for all services |
| `utils/` | Shared logging, path resolution, and system utilities |
| `docs/` | Full documentation set (architecture, API, manuals) |

<br>

---

## Configuration

All tunable parameters are centralized under `config/`, avoiding hard-coded values across the codebase.

| File | Controls |
|---|---|
| `config/collector.yaml` | Sampling interval, enabled kernel interfaces, eBPF toggle |
| `config/graph.yaml` | Node/edge feature definitions, graph normalization strategy |
| `config/dataset.yaml` | Sequence length, prediction horizon, train/val/test split ratios |
| `config/model.yaml` | Hidden channel size, GCN depth, GRU hidden size, learning rate |
| `config/game_theory.yaml` | Action set, utility weighting, congestion penalty coefficients |
| `config/dashboard.yaml` | Refresh interval, displayed metrics, port binding |

> [!IMPORTANT]
> Changing `config/dataset.yaml`'s sequence length or prediction horizon requires regenerating the dataset (`bash generate_dataset.sh`) before retraining, since existing temporal sequences will no longer match the new windowing.

<br>

---

## Model Architecture

<div align="center">

### GraphSAGE + GRU Temporal Network

</div>

```mermaid
flowchart TD
    A[Input: Sequence of 4<br/>Memory State Graphs] --> B[3-Layer GCN<br/>128 Hidden Channels]
    B --> C[Global Mean Pooling]
    C --> D[GRU Temporal Aggregation]
    D --> E[3-Layer MLP Head]
    E --> F[Output: 5 Memory Metrics<br/>t + 1s Horizon]
```

### Layer-by-Layer Breakdown

| Stage | Detail |
|---|---|
| **Input** | 4 consecutive graph snapshots, each with per-node features (memory usage, page faults, NUMA node ID) |
| **GCN Encoder** | 3 stacked GraphSAGE convolution layers, 128 hidden channels, ReLU activations, dropout between layers |
| **Pooling** | Global mean pooling collapses each graph into a single fixed-size embedding per timestep |
| **Temporal Aggregation** | A GRU consumes the 4-step sequence of graph embeddings, capturing short-term temporal dynamics |
| **Prediction Head** | 3-layer MLP maps the final GRU hidden state to the 5 output metrics |

### Predicted Metrics

| # | Metric | Description |
|:---:|---|---|
| 1 | Memory pressure | Aggregate system-wide memory contention indicator |
| 2 | Fragmentation index | Degree of external memory fragmentation |
| 3 | Swap usage | Projected swap space utilization |
| 4 | Huge page usage | Projected huge page allocation levels |
| 5 | NUMA imbalance | Skew in memory usage across NUMA nodes |

<br>

---

## Training Pipeline

| Aspect | Detail |
|---|---|
| **Loss function** | Mean squared error across the 5 target metrics, with optional per-metric weighting |
| **Optimizer** | Adam, with learning rate and weight decay configurable via `config/model.yaml` |
| **Checkpointing** | Model weights and optimizer state persisted after every epoch to `training_metadata` in SQLite |
| **Validation** | Held-out **temporal** split (not random) to avoid leakage across adjacent sequences |
| **Reproducibility** | Fixed, configurable random seeds for data splitting, weight initialization, and workload ordering |

<br>

---

## Game-Theoretic Decision Layer

A congestion game models per-process memory behavior, with each process selecting from five candidate actions based on a computed utility function over the model's predictions. The utility function penalizes actions that would worsen predicted system-wide congestion, encouraging processes to converge toward a Nash-equilibrium-like allocation rather than each greedily optimizing in isolation.

| Action | Effect |
|---|---|
| **Stay** | Maintain current allocation behavior |
| **Swap** | Offload memory to swap space |
| **Compact** | Trigger memory compaction |
| **UseHugePages** | Switch to huge page allocation |
| **DelayAllocation** | Defer pending memory requests |

**Utility computation** (per process, per action):

```
U(action) = predicted_benefit(action) - congestion_penalty(action, other_processes)
```

The action with the highest computed `U` is returned as the recommendation for that process at the current timestep.

<br>

---

## Inference Service

The inference service runs as an independent long-lived process, listening for prediction requests over the ZeroMQ IPC bus.

| Property | Detail |
|---|---|
| **Input** | Most recent 4 graph snapshots for a given process or system scope |
| **Output** | 5 predicted memory metrics + recommended game-theoretic action |
| **Latency** | ~5 ms per sample on reference hardware |
| **Failure handling** | Falls back to the last known-good prediction if the model fails to load, with a logged warning |

<br>

---

## Dashboard

The Streamlit dashboard (`dashboard/`) provides real-time visualization of:

- Live memory metrics per process and system-wide
- Historical trends for all 5 predicted metrics
- Current game-theoretic action recommendations per process
- Workload execution status during dataset generation

Launch independently with:

```bash
streamlit run dashboard/app.py
```

<br>

---

## Workload Profiles

Ten workload profiles are executed automatically during dataset generation, each producing ~60 metric snapshots with a distinct memory access signature.

| # | Profile | Description |
|:---:|---|---|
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

> [!NOTE]
> Additional workload profiles can be added by extending `evaluation/workloads.py` with a new `stress-ng` invocation and registering it in `config/dataset.yaml`.

<br>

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

<br>

---

## Inter-Process Communication

Services communicate over **ZeroMQ** rather than direct function calls, allowing the collector, trainer, inference service, and dashboard to run as independent processes — or even on separate machines in a distributed deployment.

| Channel | Pattern | Purpose |
|---|:---:|---|
| Collector → Graph Builder | PUB/SUB | Streams raw metric snapshots as they're captured |
| Inference → Dashboard | PUB/SUB | Streams live predictions and recommendations |
| Dashboard → Inference | REQ/REP | On-demand prediction requests for a specific process |

<br>

---

## Logging

Every service writes structured logs to `./logs/`:

| Log File | Source |
|---|---|
| `ComprehensiveMemoryCollector.log` | Data collection |
| `WorkloadGenerator.log` | Workload execution |
| `GraphBuilder.log` | Graph construction |
| `Trainer.log` | Model training |
| `InferenceService.log` | Predictions |

Log verbosity is configurable per service via `config/*.yaml`.

<br>

---

## Performance

Benchmarked on `n2-standard-8` (8 vCPU, 32GB RAM):

| Stage | Latency |
|---|---:|
| Metric collection | ~10 ms / snapshot |
| Graph construction | ~50 ms / snapshot |
| Model inference | ~5 ms / sample |
| Dashboard updates | Real-time |

<br>

---

## Dataset Statistics

Typical output of a single `bash generate_dataset.sh` run:

| Metric | Volume |
|---|---:|
| Memory metric snapshots | ~600 |
| Graph snapshots | ~600 |
| Temporal sequences | ~550 |
| Process records | ~5,000 |
| Workload events | ~500 |
| Unique workload types | 10 |
| Unique processes observed | 100+ |

<br>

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

See the [Installation Guide](docs/installation.md) for dependency versions, virtual environment setup, and platform-specific notes.

<br>

---

## Docker Deployment

```bash
docker build -t gnn-memory:latest .
docker run -p 8501:8501 gnn-memory:latest
```

> [!NOTE]
> The container runs the collector, dashboard, and inference service in a single image for simplicity. For a distributed deployment, split each service into its own container and connect them over a shared ZeroMQ network.

<br>

---

## Troubleshooting

| Symptom | Likely Cause | Suggested Fix |
|---|---|---|
| `generate_dataset.sh` exits early | `stress-ng` not installed | `sudo apt install stress-ng` |
| Empty `temporal_sequences` table | Dataset generation interrupted mid-run | Delete `./data/memory_intelligence.db` and re-run `generate_dataset.sh` |
| Dashboard shows no live data | Inference service not running | Confirm `run.sh` started all services; check `InferenceService.log` |
| eBPF probes fail to load | Missing kernel headers or insufficient privileges | Install `linux-headers-$(uname -r)` and run with required capabilities |
| Training loss does not converge | Learning rate too high, or insufficient data | Lower learning rate in `config/model.yaml`; generate a larger dataset |

<br>

---

## Research Applications

<table>
<tr>
<td valign="top">

- Memory state time-series prediction
- Anomaly detection in memory behavior
- Page replacement policy optimization

</td>
<td valign="top">

- NUMA balancing strategies
- Memory fragmentation prediction
- Swap management improvements

</td>
<td valign="top">

- Comparative GNN architecture studies
- Multi-agent resource allocation research

</td>
</tr>
</table>

<br>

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

<br>

---

## Contributing

Refer to the [Developer Manual](docs/developer_manual.md) for architectural details, module boundaries, and extension patterns. Contributions that add new workload profiles, graph feature encodings, or game-theoretic action sets are especially welcome.

<br>

---

## License

Research framework intended for academic and experimental use.

<br>

<div align="center">

**Status: Production Ready** — automated real-kernel dataset generation and GNN training pipeline

<sub>Built for systems research on real Linux kernel telemetry — no synthetic data, no shortcuts.</sub>

</div>
