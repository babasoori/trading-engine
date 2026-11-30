"""Run the synthetic demo and pair each event with its assessment."""

from dataclasses import dataclass
from importlib import import_module

from .contracts import Decision, MarketEvent, Strategy
from .engine import Assessment, run


@dataclass(frozen=True)
class ReplayRow:
    event: MarketEvent
    assessment: Assessment


class DemoStrategy:
    """Exercise all three proposal types using synthetic prices."""

    def decide(self, event: MarketEvent) -> Decision:
        if event.price > 100:
            return Decision("BUY", event.symbol, 1)
        if event.price < 100:
            return Decision("SELL", event.symbol, 1)
        return Decision("HOLD", event.symbol)


def load_strategy(spec: str) -> Strategy:
    module, separator, name = spec.partition(":")
    if not separator or not module or not name:
        raise ValueError("Use installed_module:ClassName")
    # Strategy plugins execute as trusted local Python code.
    strategy = getattr(import_module(module), name)()
    if not callable(getattr(strategy, "decide", None)):
        raise TypeError("Strategy must implement decide(event)")
    return strategy


def replay(strategy_spec: str | None = None) -> list[ReplayRow]:
    strategy = DemoStrategy() if strategy_spec is None else load_strategy(strategy_spec)
    events = [
        MarketEvent("DEMO", 100.0, "2026-01-01T00:00:00Z"),
        MarketEvent("DEMO", 101.0, "2026-01-01T00:01:00Z"),
        MarketEvent("DEMO", 99.0, "2026-01-01T00:02:00Z"),
    ]
    return [ReplayRow(event, result) for event, result in zip(events, run(strategy, events), strict=True)]
