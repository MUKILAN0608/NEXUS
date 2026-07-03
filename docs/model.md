# Model Documentation

## Architecture

The model is a temporal GraphSAGE with GRU aggregation.

```
Input: Sequence of 4 graph snapshots
  ↓
GCN Layers (3 layers, 128 hidden channels)
  ↓
Global Mean Pooling (per-graph aggregation)
  ↓
GRU (temporal modeling)
  ↓
MLP Head (3-layer, outputs 5 values)
Output: [memory_pressure, fragmentation, swap_usage, huge_page_usage, numa_imbalance]
```

## Hyperparameters

- Hidden channels: 128
- Number of layers: 3
- Learning rate: 0.001
- Epochs: 5
- Batch size: 8
- Optimizer: Adam
- Loss: Mean Squared Error

## Training

```bash
python3 -m training.train_model
```

## Inference

```bash
python3 -m inference.serve_inference
```

## Checkpoint Path

Default: `./data/gnn_checkpoint.pt`
