from contextlib import redirect_stdout
from io import StringIO
import unittest
from unittest.mock import patch

from ibkr_agent.cli import main
from ibkr_agent.contracts import Decision, MarketEvent
from ibkr_agent.replay import replay


class ThreeEventStrategy:
    def __init__(self):
        self.calls = 0

    def decide(self, event: MarketEvent) -> Decision:
        self.calls += 1
        if self.calls > 3:
            raise RuntimeError("Expected a fresh strategy")
        return Decision("HOLD", event.symbol)


class FailingStrategy:
    def decide(self, event: MarketEvent) -> Decision:
        if event.price == 100:
            return Decision("SELL", event.symbol, 1)
        raise RuntimeError("Demo plugin failed")


class ReplayTests(unittest.TestCase):
    def run_shell(self, *commands: str | Exception) -> str:
        output = StringIO()
        with patch("builtins.input", side_effect=commands), redirect_stdout(output):
            main(["shell"])
        return output.getvalue()

    def test_replay_returns_events_and_assessments(self):
        rows = replay()
        self.assertEqual([row.event.price for row in rows], [100, 101, 99])
        self.assertEqual(
            [row.assessment.decision.action for row in rows], ["HOLD", "BUY", "SELL"]
        )
        self.assertEqual([row.assessment.accepted for row in rows], [True, False, False])

    def test_shell_replay_and_inspect(self):
        output = self.run_shell("help", "replay", "inspect 2", "exit")
        self.assertIn("replay [module:ClassName]", output)
        self.assertIn("Replay  /  DemoStrategy", output)
        self.assertIn("3 events  /  1 accepted  /  2 rejected", output)
        self.assertIn("Event 2  /  DEMO", output)
        self.assertIn("Market      101 at 2026-01-01T00:01:00Z", output)
        self.assertIn("Proposal    BUY 1 DEMO", output)
        self.assertIn("Reason      order submission is disabled in this scaffold", output)

    def test_shell_offers_chat_as_an_explicit_command(self):
        with patch("ibkr_agent.cli.run_chat") as start_chat:
            output = self.run_shell("Run the demo replay.", "chat", "help", "exit")
        start_chat.assert_called_once_with()
        self.assertIn("chat for conversation", output)
        self.assertIn("Type chat for natural-language requests", output)
        self.assertIn("Open the conversational replay agent", output)

    def test_shell_loads_fresh_strategy_for_each_replay(self):
        command = f"replay {__name__}:ThreeEventStrategy"
        output = self.run_shell(command, command, "exit")
        self.assertEqual(output.count("HOLD 0 DEMO"), 6)

    def test_shell_recovers_and_keeps_latest_successful_replay(self):
        output = self.run_shell(
            "unknown",
            "inspect nope",
            "inspect 1",
            "replay",
            "inspect 0",
            "inspect 4",
            f"replay {__name__}:FailingStrategy",
            "replay missing:Strategy",
            "inspect 1",
            EOFError(),
        )
        self.assertIn("Invalid command.", output)
        self.assertIn("Event number must be an integer.", output)
        self.assertEqual(output.count("No such event in the latest replay."), 3)
        self.assertIn("Replay failed (RuntimeError): Demo plugin failed", output)
        self.assertIn("Replay failed (ModuleNotFoundError)", output)
        self.assertIn("Proposal    HOLD 0 DEMO", output)
        self.assertIn("Reason      no action required", output)
