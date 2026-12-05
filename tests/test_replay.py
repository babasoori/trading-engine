import unittest

from trading_engine.contracts import Decision, MarketEvent
from trading_engine.replay import replay


class ThreeEventStrategy:
    def __init__(self):
        self.calls = 0

    def decide(self, event: MarketEvent) -> Decision:
        self.calls += 1
        if self.calls > 3:
            raise RuntimeError("Expected a fresh strategy")
        return Decision("HOLD", event.symbol)


class ReplayTests(unittest.TestCase):
    def test_replay_returns_events_and_assessments(self):
        rows = replay()
        self.assertEqual([row.event.price for row in rows], [100, 101, 99])
        self.assertEqual(
            [row.assessment.decision.action for row in rows], ["HOLD", "BUY", "SELL"]
        )
        self.assertEqual([row.assessment.accepted for row in rows], [True, False, False])

    def test_replay_loads_a_fresh_strategy_each_time(self):
        strategy = f"{__name__}:ThreeEventStrategy"
        for _ in range(2):
            rows = replay(strategy)
            self.assertEqual(len(rows), 3)
            self.assertTrue(all(row.assessment.accepted for row in rows))
