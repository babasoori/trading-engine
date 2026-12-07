import argparse
from collections import Counter
from dataclasses import asdict
from datetime import date
import json
from pathlib import Path

from .bars import read_bars
from .contracts import MarketEvent
from .engine import assess, run
from .mcp import serve
from .replay import load_strategy
from .strategies import HoldStrategy
from .tws_history import PRODUCTS, download


def main(argv=None):
    parser = argparse.ArgumentParser(description="STIR market data and offline simulation")
    plugin_help = "Trusted installed Python plugin as module:ClassName"
    parser.add_argument("--strategy", help=argparse.SUPPRESS)
    commands = parser.add_subparsers(dest="command", required=True)
    sim = commands.add_parser("simulate", help="Run the synthetic example")
    sim.add_argument("--strategy", default=argparse.SUPPRESS, help=plugin_help)
    commands.add_parser("mcp", help="Serve the synthetic demo tools")
    fetch = commands.add_parser("download", help="Download a completed STIR trade session from local TWS")
    fetch.add_argument("--product", choices=PRODUCTS, required=True)
    fetch.add_argument("--contract-id", type=int, required=True)
    fetch.add_argument("--date", type=date.fromisoformat, required=True, metavar="YYYY-MM-DD")
    fetch.add_argument("--minutes", type=int, choices=(1, 5, 15), default=1)
    fetch.add_argument("--port", type=int, default=7496)
    fetch.add_argument("--data-dir", type=Path, default=Path(".trading-data"))
    replay = commands.add_parser("replay", help="Replay a local trade bar CSV offline")
    replay.add_argument("--bars", required=True, type=Path)
    replay.add_argument("--strategy", default=argparse.SUPPRESS, help=plugin_help)
    replay.add_argument("--decisions", action="store_true", help="Print each timed decision before the summary")
    args = parser.parse_args(argv)
    if args.command in ("mcp", "download") and args.strategy:
        parser.error("--strategy applies to simulate or replay")
    if args.command == "mcp":
        return serve()
    try:
        if args.command == "download":
            summary = download(args.product, args.contract_id, args.date, args.minutes,
                               args.data_dir, args.port)
            print(json.dumps(summary))
            return
        strategy = load_strategy(args.strategy) if args.strategy else HoldStrategy()
        if args.command == "replay":
            events = read_bars(args.bars)
            actions = Counter()
            for event in events:
                result = assess(event, strategy.decide(event))
                actions[result.decision.action] += 1
                if args.decisions:
                    print(json.dumps({"timestamp": event.timestamp, **asdict(result)}))
            print(json.dumps({"contract_id": events[0].contract_id, "bars": len(events),
                              "first_bar_end": events[0].timestamp, "last_bar_end": events[-1].timestamp,
                              "actions": actions}))
            return
        events = [MarketEvent("DEMO", 100.0, "2026-01-01T00:00:00Z")]
        for result in run(strategy, events):
            print(json.dumps(asdict(result), sort_keys=True))
    except (OSError, RuntimeError, ValueError, ImportError) as exc:
        parser.exit(1, f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    main()
