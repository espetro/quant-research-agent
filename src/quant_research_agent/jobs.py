from __future__ import annotations

import json
import threading
import time
import traceback
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .data import DEFAULT_TICKERS
from .llm import LLMConfig, make_provider
from .workflow import QuantResearchWorkflow, WorkflowConfig


@dataclass
class JobState:
    id: str
    status: str = "queued"
    config: dict[str, Any] = field(default_factory=dict)
    result: dict[str, Any] | None = None
    error: str | None = None
    created_at: float = field(default_factory=time.time)


class JobManager:
    def __init__(self, root: str = "reports/app-jobs"):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.jobs: dict[str, JobState] = {}
        self.lock = threading.Lock()
        self._load_completed()

    def start(self, request: dict[str, Any]) -> JobState:
        job_id = uuid.uuid4().hex[:10]
        job = JobState(id=job_id, config=request)
        with self.lock:
            self.jobs[job_id] = job
        thread = threading.Thread(target=self._run, args=(job,), daemon=True)
        thread.start()
        return job

    def _load_completed(self) -> None:
        for output_dir in self.root.iterdir():
            leaderboard = output_dir / "leaderboard.json"
            if not output_dir.is_dir() or not leaderboard.exists():
                continue
            try:
                all_candidates = output_dir / "all_candidates.json"
                lessons = output_dir / "lessons.json"
                result = {
                    "records": json.loads(leaderboard.read_text()),
                    "all_records": json.loads(all_candidates.read_text())
                    if all_candidates.exists()
                    else [],
                    "lessons": json.loads(lessons.read_text()) if lessons.exists() else [],
                    "config": json.loads((output_dir / "run-config.json").read_text())
                    if (output_dir / "run-config.json").exists()
                    else {},
                    "artifacts": {},
                }
                self.jobs[output_dir.name] = JobState(
                    id=output_dir.name,
                    status="completed",
                    result=result,
                    created_at=output_dir.stat().st_mtime,
                )
            except Exception:
                continue

    def get(self, job_id: str) -> JobState | None:
        with self.lock:
            return self.jobs.get(job_id)

    def list(self) -> list[JobState]:
        with self.lock:
            return list(self.jobs.values())

    def _run(self, job: JobState) -> None:
        job.status = "running"
        try:
            output_dir = self.root / job.id
            output_dir.mkdir(parents=True, exist_ok=True)
            request = job.config
            provider_name = request.get("provider") or "offline"
            provider = None
            if provider_name != "offline":
                default_model = "claude-haiku-4-5"
                if provider_name == "openrouter":
                    default_model = "anthropic/claude-haiku-4.5"
                if provider_name == "cauce":
                    default_model = "openrouter/free"
                provider = make_provider(
                    LLMConfig(provider=provider_name, model=request.get("model") or default_model)
                )
            cfg = WorkflowConfig(
                rounds=int(request.get("rounds") or 3),
                max_revisions=int(
                    request.get("max_revisions")
                    if request.get("max_revisions") is not None
                    else 2
                ),
                tickers=request.get("tickers") or DEFAULT_TICKERS,
                offline=bool(request.get("offline", True)),
                data_source=str(request.get("data_source") or "auto"),
                train_end=str(request.get("train_end") or "2021-12-31"),
                demo_incident=bool(request.get("demo_incident", True)),
                output_dir=str(output_dir),
                memory_path=str(output_dir / "lessons.json"),
                alpaca_paper=bool(request.get("alpaca_paper", False)),
                alpaca_submit=bool(request.get("alpaca_submit", False)),
            )
            result = QuantResearchWorkflow(
                cfg, provider=provider, provider_name=provider_name
            ).run()
            (output_dir / "run-config.json").write_text(json.dumps(request, indent=2))
            job.result = result
            job.status = "completed"
        except Exception as exc:
            job.error = f"{type(exc).__name__}: {exc}\n{traceback.format_exc(limit=4)}"
            job.status = "failed"

    def artifact_path(self, job_id: str, filename: str) -> Path | None:
        if filename not in {
            "leaderboard.csv",
            "leaderboard.json",
            "all_candidates.json",
            "round_sharpe.png",
            "report.html",
            "lessons.json",
        }:
            return None
        path = self.root / job_id / filename
        return path if path.exists() else None


def public_job(job: JobState) -> dict[str, Any]:
    result = job.result or {}
    records = result.get("records") or []
    return {
        "id": job.id,
        "status": job.status,
        "config": job.config,
        "error": job.error,
        "rounds": [
            {
                "round": r.get("round"),
                "revision": r.get("revision"),
                "approved": (r.get("review") or {}).get("approved"),
                "train": r.get("train"),
                "oos": r.get("oos"),
                "paper": r.get("paper"),
                "alpaca": r.get("alpaca"),
                "hypothesis": r.get("hypothesis"),
                "critic": r.get("critic"),
                "review": r.get("review"),
            }
            for r in records
        ],
        "lessons": result.get("lessons") or [],
        "artifacts": {
            name: f"/jobs/{job.id}/artifacts/{name}"
            for name in [
                "leaderboard.csv",
                "leaderboard.json",
                "all_candidates.json",
                "round_sharpe.png",
                "report.html",
                "lessons.json",
            ]
        }
        if job.status == "completed"
        else {},
    }


def dumps_job(job: JobState) -> str:
    return json.dumps(public_job(job), indent=2)
