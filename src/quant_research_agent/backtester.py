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
    }
