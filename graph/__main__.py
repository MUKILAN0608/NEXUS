"""Graph builder service entrypoint."""
from config.config import load_config
from graph.builder import GraphBuilder


def main() -> None:
    config = load_config()
    builder = GraphBuilder(config)
    builder.run()


if __name__ == "__main__":
    main()
