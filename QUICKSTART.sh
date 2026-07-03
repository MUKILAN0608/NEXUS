#!/usr/bin/env bash
# QUICKSTART: Real Linux Kernel Dataset Generation & GNN Training

set -euo pipefail
cd "$(dirname "$0")"

cat << 'EOF'

╔════════════════════════════════════════════════════════════════════╗
║                                                                    ║
║  Graph Neural Network-Based Linux Memory Management              ║
║                                                                    ║
║  🚀 Production-Ready Real Data Collection Pipeline                ║
║                                                                    ║
╚════════════════════════════════════════════════════════════════════╝

What was built:
  ✅ Real Linux kernel metric collection (no synthetic data)
  ✅ 10 realistic workload profiles via stress-ng
  ✅ Automatic graph construction from live metrics
  ✅ Temporal sequence generation with auto-labels
  ✅ Complete validation pipeline
  ✅ Production-quality error handling and logging

The Problem This Solves:
  ❌ Before: "No temporal samples found" - empty database, no training
  ✅ After:  Automatic ~550 training sequences from real Linux behavior

════════════════════════════════════════════════════════════════════

📖 QUICKSTART (3 STEPS)

Step 1: Setup Environment (5 minutes, one-time)
────────────────────────────────────────────────

  bash setup_dataset.sh

  This will:
  • Create Python virtual environment
  • Install all dependencies
  • Set up SQLite database
  • Verify stress-ng installed

Step 2: Generate Real Dataset (25-30 minutes)
──────────────────────────────────────────────

  bash generate_dataset.sh

  This will:
  • Collect 5 min baseline metrics (idle system)
  • Execute 10 workload profiles (~2 min each)
  • Build memory state graphs from metrics
  • Generate temporal training sequences
  • Validate dataset completeness
  
  Expected output:
  ✓ 600 memory metric snapshots
  ✓ 600 graph snapshots
  ✓ 550 temporal sequences
  ✓ 5000+ process records
  ✓ PASSED validation checks

Step 3: Train Model & View Results (10 minutes)
────────────────────────────────────────────────

  bash run.sh

  This will:
  • Train GNN model on real dataset
  • Start inference service
  • Launch Streamlit dashboard
  • Show predictions in browser

  Then navigate to: http://localhost:8501

════════════════════════════════════════════════════════════════════

💾 DATA INSPECTION

View generated metrics:

  sqlite3 ./data/memory_intelligence.db

  # Check how much data was collected
  sqlite> SELECT COUNT(*) FROM memory_metrics;
  sqlite> SELECT COUNT(*) FROM temporal_sequences;
  sqlite> SELECT COUNT(*) FROM workload_events;
  
  # Sample a training sequence
  sqlite> SELECT sequence_id, memory_pressure, swap_usage, numa_imbalance
          FROM temporal_sequences LIMIT 10;
  
  # See workload execution log
  sqlite> SELECT workload_name, workload_type, duration_seconds, status
          FROM workload_events ORDER BY timestamp DESC;

════════════════════════════════════════════════════════════════════

📊 ARCHITECTURE OVERVIEW

Real Linux Kernel
       ↓
┌─────────────────────────────────────┐
│ ComprehensiveMemoryCollector        │
│ • /proc/meminfo, vmstat, stat       │
│ • /proc/[pid]/status, /smaps        │
│ • NUMA stats, Buddy allocator       │
│ • Slab allocator, Page types        │
└─────────────┬───────────────────────┘
              ↓ (1 sample/sec, 600 total)
         ┌──────────────┐
         │ SQLite DB    │
         │ memory_      │
         │ metrics      │
         └──────┬───────┘
                ↓
    ┌─────────────────────────────────────┐
    │ Workload Generator (stress-ng)      │
    │ • Idle, Pressure, Swap, Faults      │
    │ • Huge Pages, NUMA, CPU, Cache      │
    │ • Disk I/O, Random Mixed            │
    └─────────────┬───────────────────────┘
                  ↓ (10 profiles, 2-3 min each)
             ┌──────────────┐
             │ SQLite DB    │
             │ workload_    │
             │ events       │
             └──────┬───────┘
                    ↓
        ┌──────────────────────────────┐
        │ Graph Builder                │
        │ • Processes, Memory Regions  │
        │ • Allocations, NUMA Affinity │
        │ • ~150 nodes/graph           │
        └──────────┬───────────────────┘
                   ↓ (600 graphs)
              ┌──────────────┐
              │ SQLite DB    │
              │ graph_       │
              │ snapshots    │
              └──────┬───────┘
                     ↓
         ┌──────────────────────────────┐
         │ Temporal Sequence Generator  │
         │ • 4-step history → target    │
         │ • Auto-compute 5 labels      │
         └──────────┬───────────────────┘
                    ↓ (550 sequences)
               ┌──────────────┐
               │ SQLite DB    │
               │ temporal_    │
               │ sequences    │
               │ ✓ READY FOR  │
               │   TRAINING   │
               └──────────────┘

════════════════════════════════════════════════════════════════════

📁 KEY FILES

Framework:
  • collector/comprehensive_collector.py   → Real data collection
  • collector/workload_generator.py        → Stress-ng workloads
  • dataset/sequence_generator.py          → Temporal sequences
  • dataset/generate_dataset.py            → Main orchestrator
  • evaluation/validation_pipeline.py      → Quality checks

Scripts:
  • setup_dataset.sh                       → One-time setup
  • generate_dataset.sh                    → Full data pipeline
  • run.sh                                 → Train + serve

Documentation:
  • README.md                              → Overview
  • IMPLEMENTATION_SUMMARY.md              → Technical details
  • docs/dataset_generation.md             → Detailed guide

Database:
  • ./data/memory_intelligence.db          → SQLite (9 tables)

════════════════════════════════════════════════════════════════════

🎯 WHAT THE DATASET INCLUDES

Real Linux Metrics:
  ✓ System-wide RAM, swap, huge pages
  ✓ Page faults, reclamation, compaction
  ✓ Per-process memory maps
  ✓ NUMA node distribution
  ✓ Memory allocator state (buddy, slab)
  ✓ CPU utilization during workloads
  ✓ Swap device usage

Realistic Workloads:
  ✓ Idle (baseline)
  ✓ 4GB sustained memory pressure
  ✓ 8GB over-committed swap
  ✓ Random page faults
  ✓ Huge page allocations
  ✓ NUMA multi-node access
  ✓ Mixed CPU + memory
  ✓ L3 cache intensive
  ✓ Disk I/O
  ✓ Random mixed

Training Labels (Auto-generated):
  ✓ Memory pressure ratio
  ✓ Fragmentation index
  ✓ Swap usage ratio
  ✓ Huge page utilization
  ✓ NUMA imbalance metric

════════════════════════════════════════════════════════════════════

⚡ EXPECTED PERFORMANCE

Setup:                    ~5 minutes
Dataset Generation:      ~25-30 minutes
Model Training:           ~5-10 minutes
Dashboard Ready:          Total ~40-50 minutes

Database Size:            ~200 MB
Temporal Sequences:       ~550 samples
Graph Snapshots:          ~600 graphs
Training Ready:           After validation ✓

════════════════════════════════════════════════════════════════════

🔍 TROUBLESHOOTING

Issue: "stress-ng not found"
  → Script auto-installs it, may need sudo password

Issue: "venv creation failed"
  → Script attempts fallback with --break-system-packages
  → Or manually: python3 -m venv venv

Issue: "Permission denied" on /proc
  → Framework runs as regular user, reads from /proc
  → Root not required (except for eBPF which is optional)

Issue: "Low memory during workloads"
  → Reduce workload intensity in config/default.yaml
  → Or add swap space

Issue: "Database locked"
  → Wait for previous pipeline to complete
  → Or remove ./data/memory_intelligence.db and restart

════════════════════════════════════════════════════════════════════

📚 DOCUMENTATION HIERARCHY

1. START HERE:
   • README.md                       → What the project does
   • IMPLEMENTATION_SUMMARY.md       → What was built

2. TO RUN PIPELINE:
   • docs/dataset_generation.md     → Detailed pipeline guide

3. TO EXTEND/DEBUG:
   • docs/architecture.md            → System design
   • docs/api.md                     → Module API
   • Source code comments            → Implementation details

════════════████════════════════════════════════════════════════════

✅ VERIFICATION CHECKLIST

Before running Step 2, verify:

□ Python 3.10+ available:       python3 --version
□ Virtual env created:          ls -d venv/
□ SQLite database initialized:  ls -l ./data/memory_intelligence.db
□ stress-ng installed:          which stress-ng
□ Permissions OK:               touch ./data/test.txt && rm ./data/test.txt

════════════════════════════════════════════════════════════════════

🎓 RESEARCH APPLICATIONS

This real Linux kernel dataset enables research on:
  • Memory state time-series prediction
  • Anomaly detection in system behavior
  • Page replacement policy optimization
  • NUMA-aware memory balancing
  • Memory fragmentation prediction
  • Dynamic swap management
  • Process memory modeling

════════════════════════════════════════════════════════════════════

💡 KEY INSIGHT

Unlike synthetic datasets, this framework:
  ✓ Captures actual Linux kernel behavior
  ✓ Includes realistic process interactions
  ✓ Reflects real memory access patterns
  ✓ Enables research on production systems
  ✓ No need for artificial data

════════════════════════════════════════════════════════════════════

Ready to begin? Run:

  bash setup_dataset.sh              # (5 min, one-time)
  bash generate_dataset.sh           # (25-30 min)
  bash run.sh                        # (10 min + view results)

Questions? See docs/ directory or review source code comments.

════════════════════════════════════════════════════════════════════

EOF
