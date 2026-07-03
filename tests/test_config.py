import os
from config.config import load_config


def test_load_default_config():
    config = load_config()
    assert config["collector"]["interval_seconds"] == 1
    assert config["game"]["swap_cost"] == 1.3
    assert isinstance(config["dashboard"]["port"], int)


def test_load_missing_file():
    config = load_config("./config/nonexistent.yaml")
    assert config["collector"]["sqlite_path"] == "./data/memory_intelligence.db"
