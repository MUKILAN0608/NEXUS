"""Main entry point for graph memory intelligence collection."""
if __name__ == "__main__":
    from config.config import load_config
    from collector.collector import MemoryCollector
    config = load_config()
    collector = MemoryCollector(config)
    collector.run()
