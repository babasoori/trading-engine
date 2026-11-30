import argparse
from dataclasses import asdict
import json
import os
import sys

from .chat import run_chat
from .contracts import MarketEvent
from .engine import run
from .replay import ReplayRow, load_strategy, replay
from .strategies import HoldStrategy


SHELL_HELP = """Commands
  replay [module:ClassName]   Replay the demo with a trusted strategy
  inspect <event-number>     Show the event and assessment from the latest replay
  chat                      Open the conversational replay agent
  help                      Show commands
  exit                      Close the shell"""


def show_replay(rows: list[ReplayRow], strategy_name: str) -> None:
    print(f"\nReplay  /  {strategy_name}")
    print(f"  {'#':>2}  {'Timestamp':20}  {'Market':10}  {'Proposal':14}  Assessment")
    for number, row in enumerate(rows, start=1):
        event, assessment = row.event, row.assessment
        decision = assessment.decision
        market = f"{event.symbol} {event.price:g}"
        proposal = f"{decision.action} {decision.quantity} {decision.symbol}"
        outcome = "accepted" if assessment.accepted else "rejected"
        print(f"  {number:>2}  {event.timestamp:20}  {market:10}  {proposal:14}  {outcome}")

    accepted = sum(row.assessment.accepted for row in rows)
    print(f"\n  {len(rows)} events  /  {accepted} accepted  /  {len(rows) - accepted} rejected")
    print("  inspect <number> shows the assessment reason.\n")


def show_event(number: int, row: ReplayRow) -> None:
    event, assessment = row.event, row.assessment
    decision = assessment.decision
    outcome = "accepted" if assessment.accepted else "rejected"
    print(f"\nEvent {number}  /  {event.symbol}")
    print(f"  Market      {event.price:g} at {event.timestamp}")
    print(f"  Proposal    {decision.action} {decision.quantity} {decision.symbol}")
    print(f"  Assessment  {outcome}")
    print(f"  Reason      {assessment.reason}\n")


def run_shell() -> None:
    latest_replay = []
    title = "ibkr-agent  /  Offline simulation"
    if sys.stdout.isatty() and not os.getenv("NO_COLOR") and os.getenv("TERM") != "dumb":
        title = f"\x1b[1;36m{title}\x1b[0m"
    print(f"\n{title}")
    print("  replay to begin  /  chat for conversation  /  help for commands\n")
    while True:
        try:
            words = input("ibkr-agent > ").split()
        except (EOFError, KeyboardInterrupt):
            print()
            return

        match words:
            case []:
                continue
            case ["help"]:
                print(SHELL_HELP)
            case ["exit"]:
                return
            case ["chat"]:
                run_chat()
            case ["replay", *strategy_args] if len(strategy_args) <= 1:
                try:
                    latest_replay = replay(*strategy_args)
                except (Exception, SystemExit) as exc:
                    print(f"Replay failed ({type(exc).__name__}): {exc}")
                    continue
                strategy_name = strategy_args[0] if strategy_args else "DemoStrategy"
                show_replay(latest_replay, strategy_name)
            case ["inspect", event_number]:
                try:
                    number = int(event_number)
                except ValueError:
                    print("Event number must be an integer.")
                    continue
                if not 1 <= number <= len(latest_replay):
                    print("No such event in the latest replay. Run replay to see event numbers.")
                    continue
                show_event(number, latest_replay[number - 1])
            case _:
                print("Invalid command. Type chat for natural-language requests or help for commands.")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Simulation only: no broker connections or orders")
    parser.add_argument("command", choices=["simulate", "shell", "chat"])
    parser.add_argument("--strategy", help="Trusted installed Python plugin as module:ClassName")
    args = parser.parse_args(argv)
    if args.command == "chat":
        if args.strategy is not None:
            parser.error("Chat uses the built-in demo strategy.")
        raise SystemExit(run_chat())
    if args.command == "shell":
        if args.strategy is not None:
            parser.error("Select a shell strategy with replay module:ClassName.")
        return run_shell()
    strategy = load_strategy(args.strategy) if args.strategy else HoldStrategy()
    events = [MarketEvent("DEMO", 100.0, "2026-01-01T00:00:00Z")]
    for result in run(strategy, events):
        print(json.dumps(asdict(result), sort_keys=True))

if __name__ == "__main__":
    main()
