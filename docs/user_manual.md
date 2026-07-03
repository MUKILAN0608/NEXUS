# User Manual

## Installation

```bash
git clone <repo>
cd GNN
bash setup.sh
```

## Running the System

```bash
bash run.sh
```

This starts:
1. Training service
2. Inference service
3. Streamlit dashboard on port 8501

## Dashboard

Navigate to `http://localhost:8501` to view:
- Real-time memory metrics
- Model predictions
- Game-theoretic recommendations
- eBPF event timeline

## Data Location

All data stored in `./data/`:
- `memory_intelligence.db`: SQLite database with all metrics, graphs, and results
- `gnn_checkpoint.pt`: Trained model weights

## Logs

Logs are in `./logs/`:
- `MemoryCollector.log`
- `GraphBuilder.log`
- `Trainer.log`
- `InferenceService.log`
- `CongestionGameRecommender.log`

## Stopping

Press Ctrl+C in terminal running the services, or:
```bash
pkill -f "python.*training.train_model"
pkill -f "python.*inference.serve_inference"
pkill -f "streamlit"
```

## Configuration

Edit `config/default.yaml` to adjust:
- Collector interval
- Graph snapshot interval
- Model hyperparameters
- Game theory cost/reward weights
