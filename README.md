# trading-engine

A trading engine for developing and testing strategies with Codex. The current milestone is historical data collection and offline simulation. Later milestones add live signals, alerts and automated execution. The read-only historical data source is Interactive Brokers TWS. This project is independent of Interactive Brokers.

## Start locally

Use Python 3.11 or later. The simulator uses the standard library.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
trading-engine simulate
python -m unittest discover -s tests -v
```

Without installing: `PYTHONPATH=src python -m trading_engine simulate`.
The demo emits one synthetic `DEMO` event and a HOLD decision. BUY/SELL proposals are rejected. This command runs locally using synthetic data.

## Download and replay a STIR session

Run from the repository root with the project environment active. Download uses
the official TWS Python SDK installed locally in that environment. For a fresh
environment, install the SDK from its extracted source directory:

```sh
python -m pip install "./.local/tws-api/TWS API 1052.01/source/pythonclient"
```

Enable read-only socket access in TWS. Set `--port` to the configured local port
(default 7496). Resolve the contract ID for the desired expiry first. For example,
the December 2026 three-month CORRA contract has ID 692702513.

```sh
trading-engine download --product CRA --contract-id 692702513 --date 2026-12-04 --minutes 1
trading-engine replay --bars .trading-data/ibkr/CDE/692702513/2026-12-04_1min_TRADES.csv
```

Use `CRA` for three-month CORRA (CDE) and `SR3` for three-month SOFR (CME).
The date identifies the session by its scheduled close. The SOFR session includes
the prior evening. Download accepts 1-, 5-, and 15-minute trade bars for a single
expiry and checks the contract identity with TWS. The CSV uses UTC bar-start
timestamps and retains the local symbol, contract ID, exchange, contract month,
interval, OHLC and volume. Files live under the ignored `.trading-data/` by
default. A successful refresh atomically replaces the same session file.

Replay works offline. Add `--strategy your_package.module:YourStrategy` to load
an installed private plugin, or use the default HOLD strategy for a smoke test.
Each completed bar arrives as a `BarEvent` with its end time in `timestamp` and
its close in `price`. Replay preserves gaps and distinguishes zero volume from
missing volume (`None`). Output is a JSON summary. Add `--decisions` to see each
timestamped proposal and its assessment. Fill simulation and P&L are future work.

## Use Codex as the terminal

Start `codex` from the repo root. The project-scoped configuration exposes the
synthetic replay and event inspection tools in a trusted workspace. In Codex,
use `/mcp` to check that `trading-engine` is available, then ask **“Use trading-engine
to run the demo replay and explain why event 2 was rejected.”**

The server uses the local Python 3.11+ on your PATH. It keeps the latest synthetic
replay in memory for the lifetime of the MCP connection.

## Strategy extensions

A trusted Python plugin implements `decide(MarketEvent) -> Decision`. Install your strategy package locally, then use `trading-engine simulate --strategy your_package.module:YourStrategy`. Public code never needs access to the plugin source or its repository during CI. Plugins execute Python with the process's permissions; this is **not** a security sandbox.

Keep proprietary strategies in an independent private repository, installed only in your private development/runtime environment. Keep runtime logs, databases and credentials outside both repositories. See [architecture](docs/architecture.md).

## Next milestones

1. Run one installed private strategy against a saved STIR session and inspect its timed decisions.
2. Evaluate strategies on historical data against a baseline, accounting for simulated fills and costs.
3. Feed read-only market data to the same strategies and deliver alerts. Add freshness checks, persistent state and recovery.
4. Exercise the order lifecycle in paper trading with deterministic risk limits, reconciliation and a tested stop mechanism.
5. Review live execution separately after validating the paper workflow and account permissions.

## Distribution

No open-source license has been selected yet. Public visibility alone does not grant an open-source license. Choose one before inviting redistribution or contributions.
