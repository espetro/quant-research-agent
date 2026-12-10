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


def test_favicon_available():
    client = TestClient(app)
    response = client.get("/favicon.svg")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/svg+xml")


def test_job_manager_preserves_zero_max_revisions(monkeypatch, tmp_path):
    import quant_research_agent.jobs as jobs_module

    captured = {}

    class FakeWorkflow:
        def __init__(self, cfg, provider=None, provider_name="offline"):
            captured["max_revisions"] = cfg.max_revisions

        def run(self):
            return {"records": [], "all_records": [], "lessons": []}

    monkeypatch.setattr(jobs_module, "QuantResearchWorkflow", FakeWorkflow)
    manager = jobs_module.JobManager(str(tmp_path))
    job = jobs_module.JobState(
        id="zero-revisions",
        config={"rounds": 1, "max_revisions": 0, "provider": "offline"},
    )
    manager._run(job)
    assert job.status == "completed"
    assert captured["max_revisions"] == 0
