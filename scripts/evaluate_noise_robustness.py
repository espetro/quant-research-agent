from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from quant_research_agent.backtester import run_backtest
from quant_research_agent.data import load_prices, split_train_oos
from quant_research_agent.sandbox import compile_positions


def noisy_prices(prices, sigma: float, seed: int):
    rng = np.random.default_rng(seed)
    returns = prices.pct_change().fillna(0.0)
    noise = rng.normal(0.0, sigma, returns.shape)
    noisy_returns = returns + noise
    base = prices.iloc[0].copy()
    curve = (1 + noisy_returns.iloc[1:]).cumprod().mul(base, axis=1)
    first = prices.iloc[:1].copy()
    import pandas as pd

    return pd.concat([first, curve]).clip(lower=0.01)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir")
    parser.add_argument("--tickers", nargs="+", required=True)
    parser.add_argument("--train-end", default="2023-12-31")
    parser.add_argument("--data-source", default="alpaca")
    parser.add_argument("--sigma", type=float, default=0.02)
    parser.add_argument("--seeds", type=int, default=5)
    args = parser.parse_args()

    prices, source = load_prices(
        tickers=args.tickers,
        data_source=args.data_source,
        cache_dir="data",
        offline=False,
    )
    _, oos = split_train_oos(prices, args.train_end)
    records = json.loads((Path(args.run_dir) / "leaderboard.json").read_text())
    rows = []
    for record in records:
        baseline = compile_positions(record["code"], oos)
        baseline_metrics, _ = run_backtest(oos, baseline)
        noisy = []
        for seed in range(args.seeds):
            stressed = noisy_prices(oos, args.sigma, seed)
            positions = compile_positions(record["code"], stressed)
            metrics, _ = run_backtest(stressed, positions)
            noisy.append(metrics)
        rows.append(
            {
                "round": record["round"],
                "baseline_sharpe": baseline_metrics.sharpe,
                "baseline_win_rate": baseline_metrics.win_rate,
                "noisy_mean_sharpe": round(float(np.mean([x.sharpe for x in noisy])), 4),
                "noisy_worst_sharpe": round(float(min(x.sharpe for x in noisy)), 4),
                "sharpe_degradation": round(
                    float(baseline_metrics.sharpe - np.mean([x.sharpe for x in noisy])), 4
                ),
                "noisy_mean_win_rate": round(float(np.mean([x.win_rate for x in noisy])), 4),
                "positive_noise_share": round(
                    float(np.mean([x.sharpe > 0 for x in noisy])), 4
                ),
            }
        )
    output = {
        "data_source": source,
        "sigma": args.sigma,
        "seeds": args.seeds,
        "interpretation": "Equity adaptation of TraderBench's noisy stress transform; not the published benchmark score.",
        "rounds": rows,
    }
    path = Path(args.run_dir) / "noise-robustness.json"
    path.write_text(json.dumps(output, indent=2))
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
