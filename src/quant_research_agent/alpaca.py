from __future__ import annotations

import math
import os
import time
from dataclasses import dataclass
from typing import Any

import pandas as pd
import requests


@dataclass
class AlpacaOrder:
    symbol: str
    qty: float
    side: str
    type: str = "market"
    time_in_force: str = "day"
    client_order_id: str | None = None

    def payload(self) -> dict[str, Any]:
        body: dict[str, Any] = {
            "symbol": self.symbol,
            "qty": round(abs(self.qty), 4),
            "side": self.side,
            "type": self.type,
            "time_in_force": self.time_in_force,
        }
        if self.client_order_id:
            body["client_order_id"] = self.client_order_id[:48]
        return body


class AlpacaPaperClient:
    def __init__(self, base_url: str = "https://paper-api.alpaca.markets/v2", timeout: int = 20):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        key = os.environ.get("ALPACA_API_KEY_ID")
        secret = os.environ.get("ALPACA_API_KEY_SECRET")
        if not key or not secret:
            raise RuntimeError("ALPACA_API_KEY_ID and ALPACA_API_KEY_SECRET are not set")
        self.session = requests.Session()
        self.session.headers.update(
            {
                "APCA-API-KEY-ID": key,
                "APCA-API-SECRET-KEY": secret,
                "content-type": "application/json",
            }
        )

    def get(self, path: str) -> Any:
        response = self.session.get(f"{self.base_url}{path}", timeout=self.timeout)
        response.raise_for_status()
        return response.json()

    def post(self, path: str, payload: dict[str, Any]) -> Any:
        response = self.session.post(f"{self.base_url}{path}", json=payload, timeout=self.timeout)
        response.raise_for_status()
        return response.json()

    def account(self) -> dict[str, Any]:
        return self.get("/account")

    def clock(self) -> dict[str, Any]:
        return self.get("/clock")

    def positions(self) -> list[dict[str, Any]]:
        return self.get("/positions")

    def submit_order(self, order: AlpacaOrder) -> dict[str, Any]:
        return self.post("/orders", order.payload())


def build_rebalance_orders(
    latest_signal: pd.Series,
    latest_prices: pd.Series,
    equity: float,
    current_positions: list[dict[str, Any]] | None = None,
    min_qty: float = 0.001,
    max_notional_per_order: float = 5_000.0,
) -> list[AlpacaOrder]:
    """Convert terminal target exposures into a simple rebalance order list.

    Signal values use the same convention as the vectorized backtester: each column
    contributes weight / number_of_assets to portfolio exposure. Order sizing uses
    the last historical close in the research dataset, so results are a validation
    dry run unless they are explicitly submitted to the paper account.
    """
    current_qty = {
        str(x.get("symbol", "")).upper(): float(x.get("qty", 0) or 0)
        for x in current_positions or []
    }
    n_assets = max(len(latest_signal), 1)
    orders: list[AlpacaOrder] = []
    stamp = int(time.time())
    for symbol, raw_weight in latest_signal.items():
        price = float(latest_prices.get(symbol, 0) or 0)
        if not price or price <= 0:
            continue
        portfolio_weight = float(raw_weight) / n_assets
        target_qty = portfolio_weight * equity / price
        delta_qty = target_qty - current_qty.get(str(symbol).upper(), 0.0)
        if max_notional_per_order > 0 and abs(delta_qty) * price > max_notional_per_order:
            delta_qty = math.copysign(max_notional_per_order / price, delta_qty)
        if abs(delta_qty) < min_qty:
            continue
        orders.append(
            AlpacaOrder(
                symbol=str(symbol).upper(),
                qty=abs(delta_qty),
                side="buy" if delta_qty > 0 else "sell",
                client_order_id=f"qra-{stamp}-{str(symbol).upper()}",
            )
        )
    return orders


def alpaca_paper_summary(
    latest_signal: pd.Series,
    latest_prices: pd.Series,
    submit: bool = False,
) -> dict[str, Any]:
    client = AlpacaPaperClient()
    account = client.account()
    clock = client.clock()
    positions = client.positions()
    equity = float(account.get("equity") or account.get("cash") or 0)
    orders = build_rebalance_orders(latest_signal, latest_prices, equity, positions)
    response: dict[str, Any] = {
        "ok": True,
        "mode": "submit" if submit else "dry-run",
        "account_status": account.get("status"),
        "equity": equity,
        "market_open": clock.get("is_open"),
        "timestamp": clock.get("timestamp"),
        "open_positions": len(positions),
        "orders": [x.payload() for x in orders],
    }
    if submit:
        submitted = []
        errors = []
        for order in orders:
            try:
                submitted.append(client.submit_order(order))
            except Exception as exc:
                errors.append({"symbol": order.symbol, "error": f"{type(exc).__name__}: {exc}"})
        response["submitted_count"] = len(submitted)
        response["submitted"] = submitted
        response["errors"] = errors
    return response
