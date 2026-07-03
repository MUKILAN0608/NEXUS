# API Documentation

## Collector Module

```python
from collector.collector import MemoryCollector
from config.config import load_config

config = load_config()
collector = MemoryCollector(config)
collector.collect()
```

## Graph Builder Module

```python
from graph.builder import GraphBuilder
from config.config import load_config

config = load_config()
builder = GraphBuilder(config)
builder.build_snapshot()
```

## Training Module

```python
from training.train_model import Trainer
from config.config import load_config

config = load_config()
trainer = Trainer(config)
trainer.train()
```

## Inference Module

```python
from inference.serve_inference import InferenceService
from config.config import load_config

config = load_config()
service = InferenceService(config)
service.run()
```

## Game Theory Recommender

```python
from game_theory.recommender import CongestionGameRecommender
from config.config import load_config

config = load_config()
recommender = CongestionGameRecommender(config)
recommendation = recommender.recommend(process, prediction)
```

## Database Access

```python
from database.access import DatabaseClient

db = DatabaseClient("./data/memory_intelligence.db")
metrics = db.query_recent_metrics(limit=20)
predictions = db.query_recent_predictions(limit=10)
recommendations = db.query_recent_recommendations(limit=10)
db.close()
```
