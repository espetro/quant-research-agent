from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .backtester import metrics_dict, run_backtest
from .data import DEFAULT_TICKERS, load_prices, split_train_oos
from .jobs import JobManager, public_job
from .memory import LessonsMemory
from .paper import PaperBrokerConfig, simulate_paper_trading
from .sandbox import SandboxError, compile_positions

app = FastAPI(title="quant-research-agent backtester")


class BacktestRequest(BaseModel):
    code: str
    prices: dict[str, Any] | None = Field(
        default=None,
        description="optional pandas split-orient object: index, columns, data; omit to use server-cached data",
    )
    tickers: list[str] | None = None
    offline: bool = False
    cost_bps: float = 5.0


class MemoryWriteRequest(BaseModel):
    round: int
    metrics: dict[str, Any]
    verdict: str
    lesson: str
    metadata: dict[str, Any] = {}


class RunRequest(BaseModel):
    rounds: int = 3
    max_revisions: int = 2
    tickers: list[str] | None = None
    offline: bool = True
    data_source: str = "auto"
    train_end: str = "2021-12-31"
    demo_incident: bool = True
    provider: str = "offline"
    model: str | None = None
    alpaca_paper: bool = False
    alpaca_submit: bool = False


jobs = JobManager()


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/favicon.svg", include_in_schema=False)
def favicon():
    return FileResponse(Path(__file__).parent / "static" / "favicon.svg")


@app.post("/runs")
def start_run(request: RunRequest):
    job = jobs.start(request.model_dump())
    return public_job(job)


@app.get("/runs")
def list_runs():
    return {
        "runs": [
            public_job(x) for x in sorted(jobs.list(), key=lambda j: j.created_at, reverse=True)
        ]
    }


@app.get("/runs/{job_id}")
def get_run(job_id: str):
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="run not found")
    return public_job(job)


@app.get("/jobs/{job_id}/artifacts/{filename}", include_in_schema=False)
def get_artifact(job_id: str, filename: str):
    path = jobs.artifact_path(job_id, filename)
    if not path:
        raise HTTPException(status_code=404, detail="artifact not found")
    return FileResponse(path)


@app.post("/backtest")
def backtest(request: BacktestRequest):
    try:
        if request.prices is None:
            prices, source = load_prices(
                tickers=request.tickers or DEFAULT_TICKERS,
                cache_dir="data",
                offline=request.offline,
            )
        else:
            prices = pd.DataFrame(**request.prices)
            prices.index = pd.to_datetime(prices.index)
            source = "request"
        if request.prices is None:
            train_prices, oos_prices = split_train_oos(prices)
            train_positions = compile_positions(request.code, train_prices)
            train_metrics, _ = run_backtest(train_prices, train_positions, request.cost_bps)
            oos_positions = compile_positions(request.code, oos_prices)
            oos_metrics, _ = run_backtest(oos_prices, oos_positions, request.cost_bps)
            return {
                "ok": True,
                "source": source,
                "train": metrics_dict(train_metrics),
                "oos": metrics_dict(oos_metrics),
            }

        positions = compile_positions(request.code, prices)
        metrics, returns = run_backtest(prices, positions, request.cost_bps)
        return {
            "ok": True,
            "source": source,
            "metrics": metrics_dict(metrics),
            "equity_final": round(float((1 + returns).cumprod().iloc[-1]), 6),
        }
    except SandboxError as exc:
        return {"ok": False, "error": str(exc), "kind": "sandbox"}
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}", "kind": "backtest"}


@app.post("/papertrade")
def papertrade(request: BacktestRequest):
    try:
        if request.prices is None:
            prices, source = load_prices(
                tickers=request.tickers or DEFAULT_TICKERS,
                cache_dir="data",
                offline=request.offline,
            )
            _, prices = split_train_oos(prices)
        else:
            prices = pd.DataFrame(**request.prices)
            prices.index = pd.to_datetime(prices.index)
            source = "request"
        positions = compile_positions(request.code, prices)
        result = simulate_paper_trading(
            prices,
            positions,
            PaperBrokerConfig(cost_bps=request.cost_bps),
        )
        return {
            "ok": True,
            "source": source,
            "metrics": result.metrics,
            "order_count": len(result.orders),
            "reject_count": len(result.rejects),
            "rejects": result.rejects[:10],
        }
    except SandboxError as exc:
        return {"ok": False, "error": str(exc), "kind": "sandbox"}
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}", "kind": "papertrade"}


@app.get("/memory")
def read_memory():
    return {"entries": LessonsMemory("lessons.json").entries}


@app.post("/memory")
def write_memory(request: MemoryWriteRequest):
    entry = LessonsMemory("lessons.json").append(
        round_number=request.round,
        metrics=request.metrics,
        verdict=request.verdict,
        lesson=request.lesson,
        metadata=request.metadata,
    )
    return {"ok": True, "entry": entry}


def main():
    import uvicorn

    uvicorn.run("quant_research_agent.api:app", host="0.0.0.0", port=8000, reload=False)


if __name__ == "__main__":
    main()
