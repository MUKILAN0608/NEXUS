# Dataset Documentation

## Overview

The temporal dataset converts graph snapshots collected over time into supervised sequences for training the GNN model.

## Structure

- Input: Sequence of K consecutive graph snapshots at times t, t+1, ..., t+K-1
- Output: Target graph snapshot at time t+K

## Temporal Window

- Default sequence length (K): 4 graph snapshots
- Snapshot interval: 1 second
- Total window: 4 seconds history to predict next state

## Features Per Node

Each node carries normalized features:
- Memory RSS (GB)
- Memory VMS (GB)
- Shared memory (GB)
- Swapped memory (GB)
- Thread count

## Labels

For each temporal sample, the model predicts:
- Memory pressure: 0-1 scale of memory utilization
- Fragmentation: external fragmentation metric
- Swap usage: GB of swap in use
- Huge page usage: utilization of huge pages
- NUMA imbalance: memory distribution across NUMA nodes

## Usage

```python
from dataset.temporal import TemporalGraphDataset

dataset = TemporalGraphDataset(
    db_path="./data/memory_intelligence.db",
    sequence_length=4
)
```

## Size

30,000–50,000 samples generated from continuous collection with 1-second intervals.
