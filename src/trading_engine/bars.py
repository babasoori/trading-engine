"""Portable single-contract trade bars for offline replay."""
import csv
from datetime import datetime, timedelta
from math import isfinite
from pathlib import Path
from tempfile import NamedTemporaryFile

from .contracts import BarEvent

FIELDS = ("timestamp_utc", "contract_id", "exchange", "symbol", "contract_month",
          "interval_minutes", "open", "high", "low", "close", "volume")


def read_bars(path):
    events = []
    previous = None
    identity = None
    with Path(path).open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(FIELDS):
            raise ValueError(f"{path}: unexpected bar CSV header")
        for row in reader:
            try:
                start = datetime.fromisoformat(row["timestamp_utc"])
                minutes = int(row["interval_minutes"])
                contract_id = int(row["contract_id"])
                month = row["contract_month"]
                key = contract_id, row["exchange"], row["symbol"], month, minutes
                if (start.utcoffset() != timedelta(0) or minutes <= 0 or contract_id <= 0
                        or not row["exchange"] or not row["symbol"] or len(month) != 6
                        or datetime.strptime(month, "%Y%m").strftime("%Y%m") != month):
                    raise ValueError("invalid contract, interval or UTC timestamp")
                if identity is not None and key != identity:
                    raise ValueError("contract or interval changed within file")
                if previous is not None and start <= previous:
                    raise ValueError("duplicate or out-of-order timestamp")
                opening, high, low, close = (float(row[name]) for name in ("open", "high", "low", "close"))
                valid_range = 0 < low <= min(opening, close) <= max(opening, close) <= high
                if not valid_range or not all(map(isfinite, (opening, high, low, close))):
                    raise ValueError("invalid STIR bar prices")
                volume = None if row["volume"] == "" else int(row["volume"])
                if volume is not None and volume < 0:
                    raise ValueError("negative volume")
                if None in row:
                    raise ValueError("extra CSV fields")
                end = start + timedelta(minutes=minutes)
                events.append(BarEvent(
                    symbol=row["symbol"], price=close, timestamp=end.isoformat(),
                    contract_id=contract_id, exchange=row["exchange"], contract_month=month,
                    interval_minutes=minutes, open=opening, high=high, low=low, volume=volume,
                ))
                previous, identity = start, key
            except (ValueError, TypeError, OverflowError) as exc:
                raise ValueError(f"{path}:{reader.line_num}: {exc}") from exc
    if not events:
        raise ValueError(f"{path}: no bars")
    return events


def save_bars(path, rows):
    """Publish only a complete, validated file, including during refreshes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = NamedTemporaryFile(dir=path.parent, delete=False, mode="w",
                               newline="", encoding="utf-8")
    temp = Path(stream.name)
    try:
        with stream:
            writer = csv.DictWriter(stream, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        events = read_bars(temp)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
    return {"path": str(path), "bars": len(events), "contract_id": events[0].contract_id,
            "first_bar_end": events[0].timestamp, "last_bar_end": events[-1].timestamp}
