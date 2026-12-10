from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .backtester import TRADING_DAYS


@dataclass
class PaperBrokerConfig:
    initial_cash: float = 1_000_000.0
    cost_bps: float = 5.0
    slippage_bps: float = 2.0
    max_leverage: float = 1.0
    execution_lag: int = 1


@dataclass
class PaperResult:
    metrics: dict[str, float | int]
    equity: pd.Series
    orders: list[dict[str, object]]
    rejects: list[dict[str, object]]


def _metrics(returns: pd.Series, turnover: pd.Series, equity: pd.Series) -> dict[str, float | int]:
    std = returns.std(ddof=0)
    sharpe = (
        0.0
        if std == 0 or math.isnan(std)
        else float(returns.mean() / std * math.sqrt(TRADING_DAYS))
    )
    curve = equity / equity.iloc[0]
    drawdown = curve / curve.cummax() - 1
    downside = returns[returns < 0]
    downside_std = float(downside.std(ddof=1)) if len(downside) > 1 else 0.0
    sortino = (
        0.0
        if downside_std == 0 or math.isnan(downside_std)
        else float(returns.mean() / downside_std * math.sqrt(TRADING_DAYS))
    )
    active = turnover > 1e-12
    active_returns = returns[active]
    win_rate = 0.0 if active_returns.empty else float((active_returns > 0).mean())
    annual_volatility = float(std * math.sqrt(TRADING_DAYS))
    var_95 = float(np.percentile(returns, 5)) if len(returns) else 0.0
    return {
        "sharpe": round(sharpe, 4),
        "sortino": round(sortino, 4),
        "win_rate": round(win_rate, 4),
        "annual_volatility": round(annual_volatility, 4),
        "var_95": round(var_95, 4),
        "max_drawdown": round(float(drawdown.min()), 4),
        "turnover": round(float(turnover.mean()), 4),
        "trades": int((turnover > 1e-12).sum()),
        "total_return": round(float(curve.iloc[-1] - 1), 4),
        "days": len(returns),
    }


def simulate_paper_trading(
    prices: pd.DataFrame,
    target_positions: pd.DataFrame,
    config: PaperBrokerConfig | None = None,
) -> PaperResult:
    """Event-driven close-price broker simulation.

    The strategy emits target exposures at close t. The broker queues them and fills
    at close t + execution_lag with directional slippage and commission. Shorts are
    cash-settled in the same account; this is a controlled paper environment, not a
    margin model.
    """
    cfg = config or PaperBrokerConfig()
    aligned = target_positions.reindex_like(prices).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    aligned = aligned.clip(-1.0, 1.0)

    cash = cfg.initial_cash
    units = pd.Series(0.0, index=prices.columns)
    pending: dict[pd.Timestamp, pd.Series] = {}
    equity_values: list[float] = []
    turnover_values: list[float] = []
    orders: list[dict[str, object]] = []
    rejects: list[dict[str, object]] = []

    n_assets = max(len(prices.columns), 1)
    for date, row in prices.iterrows():
        equity_before = cash + float((units * row).sum())
        target = aligned.loc[date] / n_assets
        execution_index = prices.index.get_loc(date) + cfg.execution_lag
        if execution_index < len(prices.index):
            pending[prices.index[execution_index]] = target.copy()

        if date in pending:
            desired_weights = pending.pop(date)
            gross = float(desired_weights.abs().sum())
            scale = 1.0
            if gross > cfg.max_leverage + 1e-9:
                scale = cfg.max_leverage / gross
                rejects.append(
                    {
                        "date": str(date.date()),
                        "reason": "target gross exposure exceeded leverage cap; order scaled",
                        "gross": round(gross, 4),
                    }
                )
            desired_weights = desired_weights * scale
            desired_units = (
                (desired_weights * equity_before / row)
                .replace([np.inf, -np.inf], np.nan)
                .fillna(0.0)
            )
            delta = desired_units - units
            side = np.sign(delta)
            execution_prices = row * (1 + side * cfg.slippage_bps / 10_000)
            notional = (delta.abs() * execution_prices).sum()
            commission = float(notional * cfg.cost_bps / 10_000)
            cash -= float((delta * execution_prices).sum() + commission)
            units = desired_units
            turnover_values.append(float(notional / max(abs(equity_before), 1.0)))
            if notional > 0:
                orders.append(
                    {
                        "date": str(date.date()),
                        "notional": round(float(notional), 2),
                        "commission": round(commission, 2),
                        "gross_exposure": round(
                            float((units.abs() * row).sum() / max(abs(equity_before), 1.0)), 4
                        ),
                    }
                )
        else:
            turnover_values.append(0.0)

        equity_values.append(cash + float((units * row).sum()))

    equity = pd.Series(equity_values, index=prices.index)
    returns = equity.pct_change().replace([np.inf, -np.inf], np.nan).fillna(0.0)
    turnover = pd.Series(turnover_values, index=prices.index)
    return PaperResult(_metrics(returns, turnover, equity), equity, orders, rejects)
