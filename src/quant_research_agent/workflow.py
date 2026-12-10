from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .agents import ResearchAgent, ReviewerAgent, SelfCriticAgent
from .alpaca import alpaca_paper_summary
from .backtester import metrics_dict, run_backtest
from .data import DEFAULT_TICKERS, load_prices, split_train_oos
from .llm import ChatProvider
from .memory import LessonsMemory
from .models import CandidateRecord
from .paper import PaperBrokerConfig, simulate_paper_trading
from .reporting import write_html_report, write_leaderboard, write_round_chart
from .sandbox import SandboxError, compile_positions


@dataclass
class WorkflowConfig:
    rounds: int = 5
    max_revisions: int = 3
    tickers: list[str] | None = None
    goal: str = "find a robust daily long/short strategy on this liquid US equity universe"
    train_end: str = "2021-12-31"
    data_dir: str = "data"
    output_dir: str = "reports"
    memory_path: str = "lessons.json"
    offline: bool = False
    data_source: str = "auto"
    demo_incident: bool = False
    cost_bps: float = 5.0
    alpaca_paper: bool = False
    alpaca_submit: bool = False


class QuantResearchWorkflow:
    def __init__(
        self,
        config: WorkflowConfig,
        provider: ChatProvider | None = None,
        provider_name: str = "offline",
        use_llm_reviewers: bool = False,
    ):
        self.config = config
        self.provider = provider
        self.provider_name = provider_name
        self.research = ResearchAgent(provider, offline=config.offline or provider is None)
        self.critic = SelfCriticAgent(provider, use_llm=use_llm_reviewers)
        self.reviewer = ReviewerAgent(provider, use_llm=use_llm_reviewers)

    def run(self) -> dict[str, Any]:
        cfg = self.config
        Path(cfg.output_dir).mkdir(parents=True, exist_ok=True)
        memory_parent = Path(cfg.memory_path).parent
        if str(memory_parent) != ".":
            memory_parent.mkdir(parents=True, exist_ok=True)
        tickers = cfg.tickers or DEFAULT_TICKERS
        prices, data_source = load_prices(
            tickers=tickers,
            cache_dir=cfg.data_dir,
            offline=cfg.offline,
            data_source=cfg.data_source,
        )
        train_prices, oos_prices = split_train_oos(prices, cfg.train_end)
        memory = LessonsMemory(cfg.memory_path)
        lessons = memory.entries[:]
        final_records: list[dict[str, Any]] = []
        all_records: list[dict[str, Any]] = []

        for round_number in range(1, cfg.rounds + 1):
            feedback = None
            round_records: list[dict[str, Any]] = []
            approved_record: dict[str, Any] | None = None

            for revision in range(cfg.max_revisions + 1):
                try:
                    candidate = self.research.propose(
                        universe=tickers,
                        goal=cfg.goal,
                        lessons=lessons,
                        feedback=feedback,
                        round_number=round_number,
                        revision=revision,
                        demo_incident=cfg.demo_incident,
                    )
                except Exception as exc:
                    retry_feedback = (
                        f"model output was invalid: {exc}. Return strict parseable JSON only."
                    )
                    try:
                        candidate = self.research.propose(
                            universe=tickers,
                            goal=cfg.goal,
                            lessons=lessons,
                            feedback=retry_feedback,
                            round_number=round_number,
                            revision=revision,
                            demo_incident=False,
                        )
                    except Exception:
                        candidate = self._offline_fallback(round_number, revision)
                        candidate.provider = f"{self.provider_name}-fallback"

                train_metrics = None
                oos_metrics = None
                error = None
                try:
                    train_positions = compile_positions(candidate.code, train_prices)
                    train_metrics, _ = run_backtest(train_prices, train_positions, cfg.cost_bps)
                    oos_positions = compile_positions(candidate.code, oos_prices)
                    oos_metrics, _ = run_backtest(oos_prices, oos_positions, cfg.cost_bps)
                except SandboxError as exc:
                    error = str(exc)
                except Exception as exc:
                    error = f"backtest failed: {type(exc).__name__}: {exc}"

                audit = self.critic.audit(candidate, train_metrics, error)
                review = self.reviewer.review(candidate, train_metrics, oos_metrics, audit)
                record = CandidateRecord(
                    round=round_number,
                    revision=revision,
                    hypothesis=candidate.hypothesis,
                    code=candidate.code,
                    provider=candidate.provider,
                    train=metrics_dict(train_metrics) if train_metrics else {},
                    oos=metrics_dict(oos_metrics) if oos_metrics else {},
                    critic=asdict(audit),
                    review=asdict(review),
                    error=error,
                )
                record_dict = asdict(record)
                round_records.append(record_dict)
                all_records.append(record_dict)

                if review.approved:
                    approved_record = record_dict
                    break
                feedback = self._revision_feedback(record_dict)

            final = approved_record or round_records[-1]
            final["paper"] = self._paper_summary(final["code"], oos_prices, cfg.cost_bps)
            if cfg.alpaca_paper:
                final["alpaca"] = self._alpaca_summary(final["code"], oos_prices, cfg.alpaca_submit)
            final_records.append(final)
            verdict = "approved" if final["review"].get("approved") else "rejected"
            lesson = self._lesson(final, round_records)
            memory_entry = memory.append(
                round_number=round_number,
                metrics={"train": final.get("train", {}), "oos": final.get("oos", {})},
                verdict=verdict,
                lesson=lesson,
                metadata={
                    "hypothesis": final["hypothesis"],
                    "revision": final["revision"],
                    "provider": final["provider"],
                    "feedback": final["review"].get("feedback", ""),
                },
            )
            lessons.append(memory_entry)

        output = Path(cfg.output_dir)
        output.mkdir(parents=True, exist_ok=True)
        write_leaderboard(final_records, output)
        chart = write_round_chart(final_records, output)
        run_config = {
            "data_source": data_source,
            "provider": self.provider_name,
            "train_end": cfg.train_end,
            "rounds": cfg.rounds,
            "offline": cfg.offline,
            "requested_data_source": cfg.data_source,
        }
        report = write_html_report(final_records, memory.entries, output, run_config)
        (output / "all_candidates.json").write_text(json.dumps(all_records, indent=2))
        return {
            "records": final_records,
            "all_records": all_records,
            "lessons": memory.entries,
            "config": run_config,
            "artifacts": {
                "leaderboard_csv": str(output / "leaderboard.csv"),
                "leaderboard_json": str(output / "leaderboard.json"),
                "chart": str(chart),
                "report": str(report),
                "memory": cfg.memory_path,
            },
        }

    def _offline_fallback(self, round_number: int, revision: int):
        offline = ResearchAgent(provider=None, offline=True)
        return offline.propose([], "", [], None, round_number, revision, False)

    @staticmethod
    def _paper_summary(code: str, oos_prices, cost_bps: float) -> dict[str, Any]:
        try:
            positions = compile_positions(code, oos_prices)
            result = simulate_paper_trading(
                oos_prices,
                positions,
                PaperBrokerConfig(cost_bps=cost_bps),
            )
            return {
                "metrics": result.metrics,
                "order_count": len(result.orders),
                "reject_count": len(result.rejects),
                "rejects": result.rejects[:5],
            }
        except Exception as exc:
            return {"error": f"{type(exc).__name__}: {exc}"}

    @staticmethod
    def _alpaca_summary(code: str, oos_prices, submit: bool) -> dict[str, Any]:
        try:
            positions = compile_positions(code, oos_prices)
            return alpaca_paper_summary(positions.iloc[-1], oos_prices.iloc[-1], submit=submit)
        except Exception as exc:
            return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

    @staticmethod
    def _revision_feedback(record: dict[str, Any]) -> str:
        parts: list[str] = []
        if record.get("error"):
            parts.append(f"Fix the runtime error: {record['error']}")
        critical = record.get("critic", {}).get("critical", [])
        if critical:
            parts.append("Fix critic findings: " + "; ".join(critical))
        feedback = record.get("review", {}).get("feedback")
        if feedback:
            parts.append(str(feedback))
        warnings = record.get("critic", {}).get("warnings", [])
        if warnings:
            parts.append("Reduce these risks: " + "; ".join(warnings[:3]))
        return "\n".join(dict.fromkeys(parts)) or "Revise the idea with simpler, more robust logic."

    @staticmethod
    def _lesson(record: dict[str, Any], round_records: list[dict[str, Any]] | None = None) -> str:
        critical = list(record.get("critic", {}).get("critical", []))
        for item in round_records or []:
            critical.extend(item.get("critic", {}).get("critical", []))
        if any("lookahead" in x for x in critical):
            return "Never validate or rank using future-shifted returns; all signals must be historical before the execution shift."
        if record["review"].get("approved"):
            return "Simple momentum/risk scaling survived revision better than fragile one-bar prediction; preserve low parameter count and explicit historical shifts."
        if record.get("error"):
            return "Executable contracts matter: return a same-shaped pandas DataFrame before optimizing economics."
        reasons = " ".join(record.get("review", {}).get("reasons", []))
        if "drawdown" in reasons:
            return "Raw directional conviction needs volatility scaling or exposure caps before it can pass risk review."
        if "Sharpe" in reasons:
            return "In-sample fit alone is not enough; prefer slower, diversified signals that retain performance out-of-sample."
        return "Rejected ideas usually fail from leakage, instability, or insufficient robustness rather than missing complexity."
