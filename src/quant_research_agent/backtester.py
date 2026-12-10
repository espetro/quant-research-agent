from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .models import Metrics

TRADING_DAYS = 252


def run_backtest(
    prices: pd.DataFrame,
    positions: pd.DataFrame,
    cost_bps: float = 5.0,
) -> tuple[Metrics, pd.Series]:
    """Vectorized daily backtest. Signals are executed on the next bar."""
    if prices.empty:
        raise ValueError("prices are empty")
    aligned = positions.reindex_like(prices).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    aligned = aligned.clip(-1.0, 1.0)
    held = aligned.shift(1).fillna(0.0)
    asset_returns = prices.pct_change().replace([np.inf, -np.inf], np.nan).fillna(0.0)

    gross = (held * asset_returns).mean(axis=1)
    changes = held.diff().abs().fillna(held.abs())
    turnover = changes.mean(axis=1)
    cost = turnover * (cost_bps / 10_000)
    net = (gross - cost).fillna(0.0)

    mean = float(net.mean())
    std = float(net.std(ddof=1))
    sharpe = 0.0 if std == 0 or math.isnan(std) else mean / std * math.sqrt(TRADING_DAYS)
    downside = net[net < 0]
    downside_std = float(downside.std(ddof=1)) if len(downside) > 1 else 0.0
    sortino = (
        0.0
        if downside_std == 0 or math.isnan(downside_std)
        else mean / downside_std * math.sqrt(TRADING_DAYS)
    )
    active = held.abs().mean(axis=1) > 1e-9
    active_net = net[active]
    win_rate = 0.0 if active_net.empty else float((active_net > 0).mean())
    annual_volatility = std * math.sqrt(TRADING_DAYS)
    var_95 = float(np.percentile(net, 5)) if len(net) else 0.0

    benchmark = asset_returns.mean(axis=1)
    benchmark_var = float(benchmark.var(ddof=1))
    beta = 0.0
    alpha = 0.0
    information_ratio = 0.0
    if benchmark_var > 0 and len(net) > 1:
        beta = float(net.cov(benchmark) / benchmark_var)
        alpha = float((mean - beta * float(benchmark.mean())) * TRADING_DAYS)
        active_return = net - benchmark
        active_std = float(active_return.std(ddof=1))
        if active_std > 0:
            information_ratio = float(
                active_return.mean() / active_std * math.sqrt(TRADING_DAYS)
            )

    equity = (1 + net).cumprod()
    drawdown = equity / equity.cummax() - 1
    trades = int((changes > 1e-9).sum().sum())
    metrics = Metrics(
        sharpe=round(float(sharpe), 4),
        max_drawdown=round(float(drawdown.min()), 4),
        turnover=round(float(turnover.mean()), 4),
        trades=trades,
        total_return=round(float(equity.iloc[-1] - 1), 4),
        days=int(len(net)),
        sortino=round(float(sortino), 4),
        win_rate=round(float(win_rate), 4),
        annual_volatility=round(float(annual_volatility), 4),
        var_95=round(float(var_95), 4),
        alpha=round(float(alpha), 4),
        beta=round(float(beta), 4),
        information_ratio=round(float(information_ratio), 4),
    )
    return metrics, net


def metrics_dict(metrics: Metrics) -> dict:
    return {
        "sharpe": metrics.sharpe,
        "max_drawdown": metrics.max_drawdown,
        "turnover": metrics.turnover,
        "trades": metrics.trades,
        "total_return": metrics.total_return,
        "days": metrics.days,
        "sortino": metrics.sortino,
        "win_rate": metrics.win_rate,
        "annual_volatility": metrics.annual_volatility,
        "var_95": metrics.var_95,
        "alpha": metrics.alpha,
        "beta": metrics.beta,
        "information_ratio": metrics.information_ratio,
    }
