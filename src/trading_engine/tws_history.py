"""One completed CRA or three-month SOFR session via the optional TWS SDK."""
from datetime import datetime, time, timedelta, timezone
import os
from threading import Event, Thread
from zoneinfo import ZoneInfo

from .bars import save_bars

# Exchange, currency and scheduled close in Toronto time.
PRODUCTS = {"CRA": ("CDE", "CAD", time(16, 30)), "SR3": ("CME", "USD", time(17))}



def session_window(product, day):
    eastern = ZoneInfo("America/Toronto")
    end = datetime.combine(day, PRODUCTS[product][2], eastern)
    if product == "SR3":
        start = datetime.combine(day - timedelta(days=1), time(18), eastern)
    else:
        start = datetime.combine(day, time(2), eastern)
    return start, end


def download(product, contract_id, day, minutes, root, port):
    try:
        from ibapi.client import EClient
        from ibapi.common import UNSET_DECIMAL
        from ibapi.contract import Contract
        from ibapi.wrapper import EWrapper
    except ImportError as exc:
        raise RuntimeError("Install the local TWS Python SDK and its dependencies for download") from exc

    start, end = session_window(product, day)
    if end > datetime.now(timezone.utc) or contract_id <= 0:
        raise ValueError("Provide a positive contract ID and a completed session date")
    exchange, currency, _ = PRODUCTS[product]
    contract = Contract()
    contract.conId, contract.secType = contract_id, "FUT"
    contract.exchange, contract.currency = exchange, currency
    ready, qualified, finished = Event(), Event(), Event()
    details, bars, errors = [], [], []

    class Client(EWrapper, EClient):
        def __init__(self):
            EClient.__init__(self, self)

        def nextValidId(self, orderId):
            ready.set()

        def contractDetails(self, reqId, contractDetails):
            details.append(contractDetails)

        def contractDetailsEnd(self, reqId):
            qualified.set()

        def historicalData(self, reqId, bar):
            bars.append(bar)

        def historicalDataEnd(self, reqId, start, end):
            finished.set()

        def error(self, reqId, errorTime, errorCode, errorString, advancedOrderRejectJson=""):
            if reqId in (1, 2) or errorCode in (326, 502, 504, 1100, 1300):
                fail(f"TWS {errorCode}: {errorString}")

    def fail(message):
        errors.append(message)
        for event in (ready, qualified, finished):
            event.set()

    client = Client()

    def connect():
        try:
            client.connect("127.0.0.1", port, os.getpid())
            if client.isConnected():
                client.run()
        except Exception as exc:
            fail(str(exc))
        finally:
            if not finished.is_set():
                fail("TWS disconnected before completing the request")

    def wait(event, label):
        if not event.wait(30):
            raise TimeoutError(f"Timed out waiting for {label}")
        if errors:
            raise RuntimeError(errors[0])

    Thread(target=connect, daemon=True).start()
    try:
        wait(ready, "TWS handshake")
        client.reqContractDetails(1, contract)
        wait(qualified, "contract details")
        if len(details) != 1:
            raise ValueError("Expected exactly one matching futures contract")
        instrument = details[0].contract
        if (instrument.conId != contract_id or instrument.tradingClass != product
                or instrument.secType != "FUT" or instrument.currency != currency):
            raise ValueError(f"Contract {contract_id} does not match {product}")
        symbol, month = instrument.localSymbol, details[0].contractMonth
        end_utc = end.astimezone(timezone.utc).strftime("%Y%m%d-%H:%M:%S")
        bar_size = "1 min" if minutes == 1 else f"{minutes} mins"
        client.reqHistoricalData(2, contract, end_utc, "1 D", bar_size, "TRADES", 0, 2, False, [])
        try:
            wait(finished, "historical bars")
        except TimeoutError:
            client.cancelHistoricalData(2)
            raise
    finally:
        client.disconnect()

    rows = []
    for bar in bars:
        stamp = datetime.fromtimestamp(int(bar.date), timezone.utc)
        if start <= stamp and stamp + timedelta(minutes=minutes) <= end:
            rows.append(dict(timestamp_utc=stamp.isoformat(), contract_id=contract_id,
                             exchange=exchange, symbol=symbol, contract_month=month,
                             interval_minutes=minutes, open=bar.open, high=bar.high,
                             low=bar.low, close=bar.close,
                             volume="" if bar.volume == UNSET_DECIMAL else bar.volume))
    if not rows:
        raise ValueError(f"No completed trade bars returned for {product} on {day}")
    path = root / "ibkr" / exchange / str(contract_id) / f"{day}_{minutes}min_TRADES.csv"
    return save_bars(path, rows)
