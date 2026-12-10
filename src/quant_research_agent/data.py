from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

DEFAULT_TICKERS = [
    "AAPL",
    "MSFT",
    "NVDA",
    "AMZN",
    "GOOGL",
    "META",
    "AVGO",
    "JPM",
    "XOM",
    "UNH",
    "LLY",
    "COST",
    "HD",
    "PG",
    "NFLX",
    "MA",
    "V",
    "AMD",
    "CRM",
    "KO",
]


def cache_key(tickers: list[str], start: str, end: str) -> str:
    raw = ",".join(tickers) + f"|{start}|{end}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def cache_path(cache_dir: Path, tickers: list[str], start: str, end: str) -> Path:
    return cache_dir / f"prices-{cache_key(tickers, start, end)}.parquet"


def load_prices(
    tickers: list[str] | None = None,
    start: str = "2015-01-01",
    end: str = "2025-12-31",
    cache_dir: str | Path = "data",
    offline: bool = False,
) -> tuple[pd.DataFrame, str]:
    tickers = tickers or DEFAULT_TICKERS
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_path(cache_dir, tickers, start, end)
    if path.exists():
        frame = pd.read_parquet(path).sort_index()
        return frame, "cache"

    if offline:
        return synthetic_prices(tickers, start, end), "synthetic"

    try:
        import yfinance as yf

        downloaded = yf.download(
            tickers,
            start=start,
            end=end,
            auto_adjust=True,
            progress=False,
            threads=False,
            timeout=20,
        )
        close = downloaded["Close"] if isinstance(downloaded.columns, pd.MultiIndex) else downloaded
        close = close.dropna(axis=1, how="all").ffill().dropna(how="any")
        close = close.reindex(columns=[t for t in tickers if t in close.columns])
        if close.shape[0] < 500 or close.shape[1] < max(3, len(tickers) // 2):
            raise ValueError("insufficient market data downloaded")
        close.to_parquet(path)
        return close, "yfinance"
    except Exception:
        return synthetic_prices(tickers, start, end), "synthetic"


def synthetic_prices(tickers: list[str], start: str, end: str, seed: int = 7) -> pd.DataFrame:
    """Deterministic momentum-prone prices used only to validate the agent harness.

    The series carries slow-moving drift regimes plus noise. That makes trend and
    mean-reversion templates separable so harness tests can exercise reviewer
    feedback; it is deliberately not a model of real market alpha.
    """
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(start, end)
    n = len(dates)

    prices = {}
    center = (len(tickers) - 1) / 2
    for j, ticker in enumerate(tickers):
        drift_innovation = rng.normal(0.0, 0.00015, n)
        drift = np.zeros(n)
        phi = 0.99
        for i in range(1, n):
            drift[i] = phi * drift[i - 1] + drift_innovation[i]
        base_drift = (j - center) * 0.000005
        noise = rng.normal(0.0, 0.018, n)
        returns = base_drift + drift + noise
        curve = 100 * np.exp(np.cumsum(returns))
        prices[ticker] = curve
    frame = pd.DataFrame(prices, index=dates)
    return frame.dropna()


def split_train_oos(
    prices: pd.DataFrame, train_end: str = "2021-12-31"
) -> tuple[pd.DataFrame, pd.DataFrame]:
    cutoff = pd.Timestamp(train_end)
    train = prices.loc[prices.index <= cutoff].copy()
    oos = prices.loc[prices.index > cutoff].copy()
    if train.empty or oos.empty:
        raise ValueError("train/out-of-sample split is empty")
    return train, oos
