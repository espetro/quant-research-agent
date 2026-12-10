# quant-research-agent

A small, runnable version of the self-improving quant research loop:

research hypothesis → sandboxed strategy code → deterministic backtest → self-critic → strict reviewer → revision/memory → measurably better next round.

It is built for the Anthropic × Sim hackathon plan, but the core loop runs locally now. Sim integration is kept as workflow-as-code plus a thin HTTP backtester so the non-LLM deterministic piece can be called from Sim.

## Quickstart

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev,api]'
pytest
quant-agent run --rounds 5 --offline --demo-incident
```

Outputs land in `reports/`:

- `leaderboard.csv` / `leaderboard.json` — every final round candidate
- `round_sharpe.png` — round vs out-of-sample Sharpe chart
- `report.html` — self-contained demo report with lessons and round table
- `lessons.json` — persistent lessons memory

`--offline` uses deterministic agents and synthetic market data. It validates the ownership loop, revision behavior, memory writes, paper-environment scoring, and reporting without depending on model or market-data providers.

## Real data and models

Cache real daily data before the demo:

```bash
quant-agent cache-data --tickers AAPL MSFT NVDA AMZN GOOGL META AVGO JPM XOM UNH LLY COST HD PG NFLX MA V AMD CRM KO
```

Use Claude directly when `ANTHROPIC_API_KEY` is set:

```bash
quant-agent run --rounds 5 --provider anthropic --model claude-haiku-4-5
```

OpenRouter is also supported through `OPENROUTER_API_KEY` or `AI_API_KEY_PAID`:

```bash
quant-agent run --rounds 5 --provider openrouter --model anthropic/claude-haiku-4.5
```

Use actual Alpaca historical daily bars with `ALPACA_API_KEY_ID` and `ALPACA_API_KEY_SECRET` set:

```bash
quant-agent run --rounds 5 --max-revisions 1 --provider openrouter --model openai/gpt-oss-20b --data-source alpaca --train-end 2023-12-31 --tickers AAPL MSFT NVDA AMZN GOOGL --alpaca-paper
```

Alpaca's available historical bars for the tested account start in 2020, so the example uses a 2023 train cutoff and a 2024–2025 OOS window.

For a lower-cost provider check, the CAUCE OpenRouter gateway is supported through `CAUCE_AI_API_KEY`:

```bash
quant-agent run --rounds 1 --provider cauce --model openrouter/free
```

If market data cannot be downloaded, the loader uses a deterministic synthetic fallback and marks the run configuration accordingly. The fallback validates the harness; it does not show market edge.

## Demo app

Run the FastAPI app and open `/`:

```bash
uvicorn quant_research_agent.api:app --host 0.0.0.0 --port 8000
```

The app starts background runs, polls their status, and renders the leaderboard, round chart, paper-broker metrics, Alpaca dry-run summary, artifact links, and lessons memory. `/backtest`, `/papertrade`, and `/memory` are the thin endpoints the Sim workflow calls.

## Sim path

1. Start the deterministic backtester API:

   ```bash
   uvicorn quant_research_agent.api:app --host 0.0.0.0 --port 8000
   ```

2. Put it behind a demo-reachable URL (deployment or tunnel).
3. Open the applied Sim draft: [Self-improving quant research](https://www.sim.ai/workspace/d885c77c-dcb2-4b69-883f-6fc6d060db0e/w/cce0ae5f-9ca2-4f94-ad1c-c3d7c5b7cb02).
4. Set the workflow start input `backtestapi` to that URL.

The Sim source in `sim/quant-loop/` compiles and applies with zero errors or warnings. It has not been load-tested because the workspace is shared. The graph mirrors the local loop: research agent → backtest function/API → paper execution → critic agent → reviewer agent → revision branch → memory write. The canonical implementation remains the Python orchestrator so the hackathon demo can fall back to a recorded/cached local run.

## Checked-in validation evidence

`docs/validation/` contains a deterministic five-round harness run. Round 1 plants a lookahead bug, the critic catches it, three revisions still fail the fixed economic bar, and rounds 2 to 5 pass with higher out-of-sample Sharpe than round 1 on synthetic data. The final round also includes event-driven paper-broker metrics and an Alpaca dry-run rebalance against the paper account; no orders were submitted.

`docs/validation/openrouter-smoke/` contains a one-round live-model smoke test using OpenRouter (`anthropic/claude-haiku-4.5`) and cached yfinance data for five liquid stocks. Both candidates execute, the deterministic reviewer rejects them because OOS Sharpe stays below 0.8, and the failure is written to memory. That is the intended behavior: the smoke test validates the loop and provider path, not market alpha.

`docs/validation/cauce-smoke/` repeats that provider check through the CAUCE OpenRouter gateway (`openrouter/free`) using cached yfinance data. The live model produces executable code, the candidate reaches OOS Sharpe -1.0094 with max drawdown -34.7%, the reviewer rejects it against the fixed bar, and the lesson is persisted.

`docs/validation/alpaca-live-model/` contains a five-round live-model run on actual Alpaca historical bars. Baseline OOS Sharpe improved from 0.0365 to 0.6289 while max drawdown tightened from -10.65% to -3.67%, but all rounds remained rejected under the fixed 0.8 Sharpe bar. A TraderBench-inspired noise stress shows the caveat: round 5 is best on clean data but degrades most under noise, while round 4 is more robust. See `docs/traderbench-metrics.md`.

## Validation boundary

The out-of-sample period is 2022–2025 and is never included in the research prompt. The memory stores concise lessons rather than raw price data. This is a hackathon-grade research harness, not a statistically clean research platform; exact OOS metric feedback can still indirectly bias future idea selection.

More detail:

- `docs/information-boundaries.md` — what each agent and execution layer can see, plus the metrics under observation
- `docs/oss-adversarial-review.md` — objections from TradingAgents, Qlib, and Claude for Financial Services, and what changed because of them
- `docs/traderbench-metrics.md` — metrics adopted from TraderBench, Alpaca live-model results, and noise-stress caveats
