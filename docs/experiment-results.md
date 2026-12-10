# Experiment results for the presentation

Date: 2026-12-09. Four runs were launched in parallel on the same VM. This matrix measures time to validated evidence, not trading profitability.

## Time to evidence

| Lane | Input data | Runtime | Outcome | Presentation use |
|---|---:|---:|---|---|
| Synthetic canonical harness | deterministic synthetic prices, 20 tickers, 2015–2025 | 10.9s | 5 rounds completed, 5 lessons written, 4 rounds approved | Best live demo lane: fast, reproducible, shows self-improvement |
| Historical deterministic harness | cached yfinance daily prices for AAPL/MSFT/NVDA/AMZN/GOOGL | 10.9s | 3 rounds completed, 3 lessons written, 0 rounds approved | Shows factual historical evaluation and that the reviewer does not rubber-stamp weak candidates |
| Alpaca paper dry run | paper account state plus final candidate exposure | about 5s to artifact in the parallel batch | account ACTIVE, equity 100000, dry-run rebalance orders generated | Shows real paper-broker connectivity without waiting for live-market fills |
| CAUCE `openrouter/free` live model | cached yfinance prices, one research round | did not finish within 243.6s in the parallel batch | timed out before evidence; an isolated earlier run completed and is checked in | Use as a cost/TTV caveat, not as the live presentation path |

## Canonical improvement curve

Synthetic data, fixed reviewer bar, planted round-1 lookahead incident:

| Round | Verdict | OOS Sharpe | Max drawdown | Revisions |
|---:|---|---:|---:|---:|
| 1 | rejected | -1.7201 | -34.09% | 3 |
| 2 | approved | 0.8815 | -14.75% | 0 |
| 3 | approved | 1.6349 | -5.05% | 0 |
| 4 | approved | 1.7055 | -3.55% | 0 |
| 5 | approved | 1.1982 | -8.14% | 0 |

Round 1 proves the critic catches future-shifted returns. Rounds 2–5 show the next-case transfer mechanism on the controlled harness: later rounds start in better strategy families instead of repeating the incident. These results validate the ownership loop; they are not evidence of market alpha.

## Historical-data reality check

Cached real daily data, deterministic curriculum, same fixed bar:

| Round | Verdict | OOS Sharpe | Max drawdown | Revisions |
|---:|---|---:|---:|---:|
| 1 | rejected | 0.6403 | -22.51% | 1 |
| 2 | rejected | -0.4715 | -48.23% | 1 |
| 3 | rejected | 0.3114 | -27.81% | 1 |

This is useful evidence for the pitch. The system completes quickly on factual historical data and still rejects candidates that miss the economic bar. The measurable behavior is loop discipline, not a manufactured pass.

## Alpaca evidence

The canonical harness ends with an Alpaca dry-run rebalance:

- account status: ACTIVE
- equity: 100000
- open positions at check time: 0
- mode: dry-run
- orders generated: 20 symbols
- orders submitted: 0

Alpaca therefore works as a paper-account connectivity and order-construction lane. It is not yet evidence about live-data execution quality, fill timing, or reconciliation.

## Suggested pitch framing

1. Lead with the loop diagram and the 10.9s synthetic canonical run.
2. Show the improvement table, then say exactly what is synthetic and why: controlled validation of self-improvement behavior.
3. Show the historical table as the anti-overfitting control: fast factual evaluation, zero false approvals.
4. Show Alpaca as connectivity evidence: real paper account, dry-run orders, no claim about live execution yet.
5. Use the CAUCE timeout as an implementation lesson: free model routing is useful for cheap validation, but hosted/production model routing is needed for a reliable live demo.

## Artifact locations

- canonical harness: `docs/validation/`
- isolated CAUCE live-model smoke: `docs/validation/cauce-smoke/`
- isolated OpenRouter/Claude smoke: `docs/validation/openrouter-smoke/`
- parallel matrix raw outputs: `reports/experiment-matrix/` on the experiment VM, not checked in
