# trading-engine

A trading engine for developing and testing strategies with Codex. The current milestone is offline simulation. Later milestones add live signals, alerts and automated execution. Interactive Brokers is the first planned broker integration. This project is independent of Interactive Brokers.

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

1. Test a public example strategy against a synthetic replay with expected signals and near misses.
2. Evaluate strategies on historical data against a baseline, accounting for simulated fills and costs.
3. Feed read-only market data to the same strategies and deliver alerts. Add freshness checks, persistent state and recovery.
4. Exercise the order lifecycle in paper trading with deterministic risk limits, reconciliation and a tested stop mechanism.
5. Review live execution separately after validating the paper workflow and account permissions.

## Distribution

No open-source license has been selected yet. Public visibility alone does not grant an open-source license. Choose one before inviting redistribution or contributions.
