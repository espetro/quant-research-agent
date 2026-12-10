import json

from quant_research_agent.workflow import QuantResearchWorkflow, WorkflowConfig


def test_offline_workflow_catches_incident_and_writes_artifacts(tmp_path):
    cfg = WorkflowConfig(
        rounds=2,
        max_revisions=1,
        tickers=["AAA", "BBB", "CCC", "DDD", "EEE"],
        data_dir=str(tmp_path / "data"),
        output_dir=str(tmp_path / "reports"),
        memory_path=str(tmp_path / "lessons.json"),
        offline=True,
        demo_incident=True,
    )
    result = QuantResearchWorkflow(cfg, provider=None, provider_name="offline").run()

    first = result["all_records"][0]
    assert first["round"] == 1
    assert first["revision"] == 0
    assert any("lookahead" in item for item in first["critic"]["critical"])
    assert not first["review"]["approved"]

    final_first_round = result["records"][0]
    assert final_first_round["revision"] == 1
    assert final_first_round["critic"]["critical"] == []

    assert len(result["records"]) == 2
    memory = json.loads((tmp_path / "lessons.json").read_text())
    assert len(memory) == 2
    assert (tmp_path / "reports" / "leaderboard.csv").exists()
    assert (tmp_path / "reports" / "round_sharpe.png").exists()
    assert (tmp_path / "reports" / "report.html").exists()
