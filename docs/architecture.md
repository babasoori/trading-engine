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
