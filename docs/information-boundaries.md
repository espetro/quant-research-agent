# Information boundaries and evaluation sandbox

The workflow treats market information as a controlled input, not as shared context every agent can inspect.

## What each role can see

| Role | Sees | Does not see | Why |
|---|---|---|---|
| Research agent | Goal, ticker names, prior lessons, reviewer feedback | Raw train prices, raw OOS prices, future dates | Ideas must come from reasoning and transferred lessons, not direct curve inspection |
| Sandbox runner | Full price frames needed to execute `signal(df)` | Nothing persisted beyond the run | Execution is deterministic and isolated |
| Self-critic | Candidate code, sandbox error, train metrics | Raw OOS prices, exact OOS curve | It can catch leakage and contract failures without optimizing to the test period |
| Reviewer | Train and OOS aggregate metrics, critic findings, fixed approval bar | Raw price series | Approval needs OOS evidence; aggregate-only access limits but does not remove selection bias |
| Paper broker | OOS price frame and final approved/rejected candidate | Research prompt and lessons | It scores execution realism after research decisions are fixed |
| Human operator | Leaderboard, code, critic findings, reviewer reasons, paper orders/rejects, lessons | Hidden-only state does not exist | The operator is the accountability layer |

This is a hackathon-grade boundary. It is stronger than putting prices into the prompt, but exact OOS metric feedback can still influence later idea selection. A cleaner production design would separate development, validation, and final test universes or time periods.

## Execution layers

1. **Vectorized research backtest.** Fast screening over train and OOS periods with a one-bar position shift and 5 bps cost.
2. **Event-driven paper broker.** Final round candidates are replayed through `simulate_paper_trading`: orders are queued at close, filled after a lag, charged directional slippage and commission, checked against a leverage cap, and written to the report as paper Sharpe, paper return, order count, and rejects.
3. **Alpaca paper account.** The final candidate can be translated into dry-run rebalance orders against real account state. Order submission stays behind an explicit flag; no live-trading authority is implied.
4. **Sim workflow.** Agent blocks propose and review. Function blocks call the deterministic `/backtest`, `/papertrade`, and `/memory` endpoints, so the model never decides whether a fill or metric is valid.

## Metrics under observation

- train Sharpe
- OOS Sharpe
- OOS max drawdown
- OOS total return
- turnover and trade count
- paper Sharpe and paper total return
- paper order count and rejected/scaled orders
- approval status, revision count, critic findings, reviewer feedback
- lesson written after each round
