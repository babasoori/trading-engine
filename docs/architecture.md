# Architecture and privacy boundary

Codex calls the local replay and inspection tools over MCP. The Python engine passes synthetic market events to a trusted strategy and records each decision alongside its deterministic risk assessment. The latest replay lives in memory for the MCP session. Event timestamps are descriptive in this milestone.

The intended design uses the same strategy code for historical replay and incoming events. A strategy emits a signal. An alert handler can report it, and a future execution adapter can act on it after risk checks. Interactive Brokers is the first planned broker adapter.

| Location | Contents |
| --- | --- |
| Public engine | Generic strategy contracts, adapters, alert formats, risk checks, educational examples and synthetic tests |
| Private strategy repository | Proprietary rules, prompts, parameters, research, backtest results and strategy-specific tests |
| Outside Git | Credentials, webhook URLs, account exports, live signals and alerts, trade logs and trading-state databases |

Use independent sibling repositories and separate public/private coding workspaces. Public CI must never fetch private strategies. Do not put private code in public branches, PRs, issue text, build logs, artifacts or container images. Secret scanners do not identify proprietary strategy logic. Hosted-model privacy is a separate question from GitHub repository visibility.

Future always-on operation needs durable state, bounded queues, disconnect handling, reconciliation, idempotency, market-data entitlement handling, session reauthentication alerts and operator controls. Do not equate this finite simulator with a production trading system.

## IBKR market data and strategy replay

Use the IBKR plugin in Codex for contract discovery and quote snapshots. The
local TWS downloader qualifies one futures contract and requests dated TRADES
bars. Replay reads one saved CSV and loads one trusted strategy. A strategy can
use the expiry-specific symbol and contract ID to identify the instrument.
Local historical bars belong in the ignored `.trading-data/` directory. Public
tests use synthetic bars. The historical CLI and the synthetic MCP demo are
separate entry points.

## Private strategy research

Start with Canadian three-month CORRA and US three-month SOFR futures.
Bond and index futures, stocks and ETFs are possible later expansions.

| Research topic | Data needed for evaluation |
| --- | --- |
| Volume | Per-bar trade volume, with zero, missing and session gaps distinguished. Available in historical trade bars. |
| Open interest | Dated open interest by expiry and its publication time. Trade volume measures a different quantity. |
| Breadth | A defined universe, point-in-time membership and synchronized observations across contracts or instruments. |
| Spreads and arbitrage | Time-aligned legs, executable bid/ask quotes, contract multipliers, fees and assumptions about leg fills. Separate trade-bar files support preliminary inspection. |
| Macroeconomic releases | Release timestamps, time zones and as-published values, including revision history where available. |

Open interest, breadth and macro data ingestion, synchronized multi-leg replay
and execution modeling are future work. Keep strategy hypotheses, parameters
and results in the private research environment.
