import pandas as pd

from quant_research_agent.backtester import run_backtest
from quant_research_agent.data import split_train_oos, synthetic_prices
from quant_research_agent.paper import simulate_paper_trading
from quant_research_agent.sandbox import SandboxError, compile_positions


def test_sandbox_compiles_valid_signal():
    prices = synthetic_prices(["AAA", "BBB"], "2020-01-01", "2020-06-30")
    code = """def signal(df):
    mom = (df / df.shift(5) - 1).shift(1)
    return mom.clip(-1, 1).fillna(0)
"""
    positions = compile_positions(code, prices)
    assert isinstance(positions, pd.DataFrame)
    assert positions.shape == prices.shape
    assert positions.abs().max().max() <= 1


def test_sandbox_compiles_from_worker_thread():
    import threading

    prices = synthetic_prices(["AAA"], "2020-01-01", "2020-03-31")
    result = []

    def run():
        result.append(compile_positions("def signal(df):\n    return df * 0\n", prices))

    thread = threading.Thread(target=run)
    thread.start()
    thread.join(12)
    assert not thread.is_alive()
    assert result and result[0].shape == prices.shape


def test_sandbox_blocks_unsafe_import():
    prices = synthetic_prices(["AAA"], "2020-01-01", "2020-03-31")
    try:
        compile_positions("import os\ndef signal(df):\n    return df * 0\n", prices)
    except SandboxError as exc:
        assert "import blocked" in str(exc)
    else:
        raise AssertionError("unsafe import was not blocked")


def test_backtester_returns_metrics():
    prices = synthetic_prices(["AAA", "BBB"], "2020-01-01", "2021-12-31")
    positions = prices.copy() * 0
    positions.iloc[:, 0] = 0.5
    metrics, returns = run_backtest(prices, positions)
    assert metrics.days == len(prices)
    assert len(returns) == len(prices)
    assert metrics.max_drawdown <= 0
    assert 0 <= metrics.win_rate <= 1
    assert metrics.annual_volatility >= 0
    assert metrics.var_95 == metrics.var_95


def test_split_has_train_and_oos():
    prices = synthetic_prices(["AAA"], "2015-01-01", "2025-12-31")
    train, oos = split_train_oos(prices)
    assert len(train) > 1000
    assert len(oos) > 500
    assert train.index.max() < oos.index.min()


def test_paper_broker_simulates_orders_and_metrics():
    prices = synthetic_prices(["AAA", "BBB"], "2020-01-01", "2020-04-30")
    positions = pd.DataFrame(0.5, index=prices.index, columns=prices.columns)
    result = simulate_paper_trading(prices, positions)
    assert result.metrics["days"] == len(prices)
    assert result.metrics["sharpe"] is not None
    assert len(result.orders) > 0
    assert len(result.equity) == len(prices)


def test_alpaca_rebalance_order_generation():
    import pandas as pd

    from quant_research_agent.alpaca import build_rebalance_orders

    signal = pd.Series({"AAA": 1.0, "BBB": -1.0})
    prices = pd.Series({"AAA": 100.0, "BBB": 50.0})
    orders = build_rebalance_orders(signal, prices, 100_000, [], max_notional_per_order=100_000)
    by_symbol = {x.symbol: x for x in orders}
    assert by_symbol["AAA"].side == "buy"
    assert by_symbol["BBB"].side == "sell"
    assert round(by_symbol["AAA"].qty, 3) == 500.0
    assert round(by_symbol["BBB"].qty, 3) == 1000.0
