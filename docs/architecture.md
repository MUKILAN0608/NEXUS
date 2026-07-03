# Architecture

This framework is designed as a modular research system for Linux memory intelligence. It uses independent services for data collection, feature extraction, graph construction, machine learning, and game-theoretic decision making.

Components:

- Collector: polls `/proc`, `/sys`, and system tools to populate `memory_metrics` and `process_metrics`.
- eBPF Collector: tracks page faults and memory events via BCC.
- Graph Builder: converts raw metrics into `torch_geometric` graph snapshots.
- Dataset: sequences graph snapshots for temporal prediction.
- Model: GraphSAGE with GRU-based temporal aggregation.
- Game Engine: congestion-game utility computation for memory actions.
- Dashboard: Streamlit interface for metrics, predictions, and recommendations.
- Database: SQLite backing store for metrics, graphs, events, and results.
