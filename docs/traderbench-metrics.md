# TraderBench metrics review

Source reviewed: [TraderBench: How Robust Are AI Agents in Adversarial Capital Markets?](https://arxiv.org/pdf/2603.00285), arXiv:2603.00285v1.

## What we adopted

TraderBench scores crypto trading with total return, Sharpe ratio, win rate, and maximum drawdown. We already tracked return, Sharpe, drawdown, turnover, and trade count. The workflow now also emits:

- Sortino ratio
- daily win rate on active days
- annualized volatility
- daily 95% value at risk
- alpha and beta against the equal-weight universe
- information ratio against that benchmark

The same risk metrics are emitted by the event-driven paper broker where they do not require a benchmark.

We also added `scripts/evaluate_noise_robustness.py`, an equity adaptation of TraderBench's noisy stress transform. It evaluates each final-round candidate over five seeded 2% Gaussian-noise price stresses and reports mean/worst noisy Sharpe, Sharpe degradation, noisy win rate, and the share of stressed runs with positive Sharpe. This is not the published TraderBench score; the paper does not specify enough normalization detail to reproduce its exact 0–100 composite.

## What we did not copy directly

TraderBench's crypto composite weights total return at 35%, Sharpe at 30%, win rate at 20%, and maximum drawdown penalty at 15%, then aggregates baseline/noisy/adversarial/meta transforms at 40/30/20/10%. Those weights are useful design guidance, but the paper does not define the raw-to-normalized scoring functions precisely enough for a faithful implementation. We therefore report the underlying metrics rather than inventing a compatible-looking score.

We also did not copy its options metrics. P&L accuracy, Greeks accuracy, strategy quality, and risk management are relevant only if this project expands from equities into derivatives.

## Design lessons confirmed by the paper

1. Performance-based scoring is more reliable than LLM judging. TraderBench found crypto scores varied by only 0.3 points across judges because they are performance-based, while knowledge-retrieval scores varied by 28.8 points. This supports our deterministic reviewer gate: the LLM can explain feedback, but it does not decide approval.
2. Robustness can be an illusion caused by inaction. Our stress harness therefore reports turnover/trades beside risk-adjusted performance rather than treating low drawdown alone as success.
3. Noise robustness can diverge from baseline improvement. A round can look better on clean out-of-sample data while degrading more under stress.
4. Market intervals should be refreshed to reduce benchmark contamination. Alpaca historical bars give us a refreshable factual data lane instead of a fixed synthetic validation set.
5. Multi-seed evaluation matters. The noise script uses five seeds; one stress run would be noise about noise.

## Alpaca live-model experiment

Configuration: five rounds, one revision per round, AAPL/MSFT/NVDA/AMZN/GOOGL, Alpaca historical daily bars, train through 2023-12-31, out-of-sample 2024-01-01 through 2025-12-31, `openai/gpt-oss-20b` through OpenRouter, no order submission.

Runtime: 79.4 seconds end-to-end. Data source: Alpaca cache after the first download.

| Round | OOS Sharpe | Sortino | Win rate | Max drawdown | Total return | VaR 95 | Review |
|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 0.0365 | 0.0457 | 48.97% | -10.65% | -0.41% | -0.88% | rejected |
| 2 | 0.0856 | 0.1047 | 50.13% | -11.23% | 0.71% | -1.04% | rejected |
| 3 | 0.1852 | 0.1694 | 51.75% | -10.68% | 2.55% | -0.94% | rejected |
| 4 | 0.4098 | 0.4929 | 52.61% | -9.11% | 4.80% | -0.54% | rejected |
| 5 | 0.6289 | 0.5728 | 53.73% | -3.67% | 5.51% | -0.36% | rejected |

Baseline performance improved monotonically across the five rounds, but every round still missed the fixed approval bar of OOS Sharpe above 0.8. That is the desired ownership behavior: visible learning without relaxing the economic gate.

## Noise-stress result

| Round | Baseline Sharpe | Mean noisy Sharpe | Worst noisy Sharpe | Sharpe degradation | Positive stress share |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.0365 | -0.0402 | -0.4246 | 0.0767 | 40% |
| 2 | 0.0856 | -0.0168 | -0.4192 | 0.1024 | 60% |
| 3 | 0.1852 | -0.2280 | -1.3397 | 0.4132 | 40% |
| 4 | 0.4098 | 0.1485 | -0.1556 | 0.2613 | 60% |
| 5 | 0.6289 | -0.1569 | -0.8600 | 0.7858 | 60% |

The stress result is the important caveat. Round 5 is best on clean data and has the smallest drawdown, but it degrades most under 2% noise. Round 4 is the more robust candidate despite lower baseline Sharpe. This is exactly why the presentation should show both baseline improvement and stress degradation rather than a single Sharpe curve.

## Alpaca connectivity and limits

The final workflow still contacts the Alpaca paper account in dry-run mode. Account status was ACTIVE with equity 100000 and zero open positions at check time. Round 5 generated no rebalance orders because its low-volatility filter produced zero current target exposure; rounds 2 and 3 did generate five dry-run orders each. This is evidence of connectivity and order construction, not live execution quality.

Alpaca's available historical bars for this account started in 2020, so the experiment uses train through 2023 and a 2024–2025 OOS window rather than the original 2015–2021/2022–2025 split.

Artifacts are checked in under `docs/validation/alpaca-live-model/`.
