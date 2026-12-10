from fastapi.testclient import TestClient

from quant_research_agent.api import app


def test_backtest_api_server_data_offline():
    client = TestClient(app)
    response = client.post(
        "/backtest",
        json={
            "code": "def signal(df):\n    return (df / df.shift(15) - 1).shift(1).clip(-1, 1).fillna(0)\n",
            "tickers": ["AAA", "BBB", "CCC"],
            "offline": True,
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["ok"] is True
    assert payload["source"] == "synthetic"
    assert "train" in payload and "oos" in payload
    assert "sharpe" in payload["oos"]


def test_papertrade_api_offline():
    client = TestClient(app)
    response = client.post(
        "/papertrade",
        json={
            "code": "def signal(df):\n    return (df / df.shift(15) - 1).shift(1).clip(-1, 1).fillna(0)\n",
            "tickers": ["AAA", "BBB", "CCC"],
            "offline": True,
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["ok"] is True
    assert "metrics" in payload
    assert payload["order_count"] > 0
