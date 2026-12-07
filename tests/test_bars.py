import io
import json
import unittest
from datetime import date
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_engine.bars import read_bars, save_bars
from trading_engine.cli import main
from trading_engine.tws_history import session_window


class BarTests(unittest.TestCase):
    def test_session_date_includes_prior_evening_for_sofr(self):
        day = date(2025, 1, 6)
        start, end = session_window("SR3", day)
        self.assertEqual(start.isoformat(), "2025-01-05T18:00:00-05:00")
        self.assertEqual(end.isoformat(), "2025-01-06T17:00:00-05:00")
        start, end = session_window("CRA", day)
        self.assertEqual(start.isoformat(), "2025-01-06T02:00:00-05:00")
        self.assertEqual(end.isoformat(), "2025-01-06T16:30:00-05:00")

    def test_csv_replay_and_failed_refresh(self):
        first = dict(timestamp_utc="2025-01-02T12:00:00+00:00", contract_id=123,
                     exchange="DEMO", symbol="DEMOH25", contract_month="202503",
                     interval_minutes=1, open=98, high=99, low=97, close=98, volume=0)
        later = dict(first, timestamp_utc="2025-01-02T12:03:00+00:00", volume="")
        with TemporaryDirectory() as directory:
            path = Path(directory) / "session.csv"
            save_bars(path, [first, later])
            with self.assertRaisesRegex(ValueError, "duplicate or out-of-order"):
                save_bars(path, [first, first])
            a, b = read_bars(path)
            self.assertEqual((a.price, a.volume, a.contract_month), (98, 0, "202503"))
            self.assertIsNone(b.volume)
            output = io.StringIO()
            with redirect_stdout(output):
                main(["replay", "--bars", str(path), "--decisions",
                      "--strategy", "trading_engine.strategies:HoldStrategy"])
            one, two, summary = map(json.loads, output.getvalue().splitlines())
            self.assertEqual(one["timestamp"], "2025-01-02T12:01:00+00:00")
            self.assertEqual(two["timestamp"], "2025-01-02T12:04:00+00:00")
            self.assertEqual(summary["actions"], {"HOLD": 2})
