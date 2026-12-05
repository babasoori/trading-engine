import argparse
from dataclasses import asdict
import json

from .contracts import MarketEvent
from .engine import run
from .mcp import serve
from .replay import load_strategy
from .strategies import HoldStrategy


def main(argv=None):
    parser = argparse.ArgumentParser(description="Simulation only: no broker connections or orders")
    parser.add_argument("command", choices=["simulate", "mcp"])
    parser.add_argument("--strategy", help="Trusted installed Python plugin as module:ClassName")
    args = parser.parse_args(argv)
    if args.command == "mcp":
        if args.strategy is not None:
            parser.error("MCP uses the built-in demo strategy.")
        return serve()
    strategy = load_strategy(args.strategy) if args.strategy else HoldStrategy()
    events = [MarketEvent("DEMO", 100.0, "2026-01-01T00:00:00Z")]
    for result in run(strategy, events):
        print(json.dumps(asdict(result), sort_keys=True))

if __name__ == "__main__":
    main()
