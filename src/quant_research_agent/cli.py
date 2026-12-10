from __future__ import annotations

import argparse
import json
import os

from .data import DEFAULT_TICKERS, load_prices
from .llm import LLMConfig, make_provider
from .workflow import QuantResearchWorkflow, WorkflowConfig


def parse_tickers(values: list[str] | None) -> list[str] | None:
    if not values:
        return None
    return [x.strip().upper() for x in " ".join(values).replace(",", " ").split() if x.strip()]


def provider_from_args(args):
    provider_name = "offline" if args.offline and args.provider == "auto" else args.provider
    model = args.model
    if provider_name == "auto":
        if os.environ.get("ANTHROPIC_API_KEY"):
            provider_name = "anthropic"
            model = model or "claude-haiku-4-5"
        elif os.environ.get("CAUCE_AI_API_KEY"):
            provider_name = "cauce"
            model = model or os.environ.get("CAUCE_AI_MODEL") or "openrouter/free"
        elif os.environ.get("OPENROUTER_API_KEY") or os.environ.get("AI_API_KEY_PAID"):
            provider_name = "openrouter"
            model = model or os.environ.get("AI_MODEL_ID_PAID") or "anthropic/claude-haiku-4.5"
        else:
            provider_name = "offline"
    if provider_name == "offline":
        return None, "offline"
    if provider_name == "openrouter":
        model = model or os.environ.get("AI_MODEL_ID_PAID") or "anthropic/claude-haiku-4.5"
    if provider_name == "cauce":
        model = model or os.environ.get("CAUCE_AI_MODEL") or "openrouter/free"
    try:
        provider = make_provider(
            LLMConfig(provider=provider_name, model=model or "claude-haiku-4-5")
        )
        return provider, provider_name
    except Exception as exc:
        print(
            f"warning: {provider_name} unavailable ({exc}); falling back to offline deterministic agents"
        )
        return None, "offline"


def main() -> None:
    parser = argparse.ArgumentParser(prog="quant-agent")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run the self-improving research workflow")
    run.add_argument("--rounds", type=int, default=5)
    run.add_argument("--max-revisions", type=int, default=3)
    run.add_argument("--tickers", nargs="*", default=None)
    run.add_argument(
        "--goal",
        default="find a robust daily long/short strategy on this liquid US equity universe",
    )
    run.add_argument("--train-end", default="2021-12-31")
    run.add_argument("--data-dir", default="data")
    run.add_argument(
        "--data-source",
        choices=["auto", "yfinance", "alpaca", "synthetic"],
        default="auto",
        help="market data source; alpaca uses Alpaca historical bars",
    )
    run.add_argument("--output-dir", default="reports")
    run.add_argument("--memory-path", default="lessons.json")
    run.add_argument(
        "--offline", action="store_true", help="deterministic agents and synthetic data"
    )
    run.add_argument(
        "--demo-incident",
        action="store_true",
        help="plant a lookahead bug in round 1 for the critic to catch",
    )
    run.add_argument(
        "--provider",
        choices=["auto", "offline", "anthropic", "openrouter", "cauce"],
        default="auto",
    )
    run.add_argument("--model", default=None)
    run.add_argument(
        "--llm-reviewers", action="store_true", help="let the LLM narrate critic/reviewer decisions"
    )
    run.add_argument(
        "--alpaca-paper",
        action="store_true",
        help="build final-round rebalance orders against the Alpaca paper account without submitting them",
    )
    run.add_argument(
        "--alpaca-submit",
        action="store_true",
        help="submit the generated rebalance orders to the Alpaca paper account",
    )

    cache = sub.add_parser("cache-data", help="download and cache yfinance daily adjusted closes")
    cache.add_argument("--tickers", nargs="*", default=None)
    cache.add_argument("--data-dir", default="data")

    args = parser.parse_args()
    if args.command == "cache-data":
        tickers = parse_tickers(args.tickers) or DEFAULT_TICKERS
        frame, source = load_prices(tickers=tickers, cache_dir=args.data_dir, offline=False)
        print(
            json.dumps(
                {"source": source, "rows": len(frame), "tickers": list(frame.columns)}, indent=2
            )
        )
        return

    provider, provider_name = provider_from_args(args)
    cfg = WorkflowConfig(
        rounds=args.rounds,
        max_revisions=args.max_revisions,
        tickers=parse_tickers(args.tickers),
        goal=args.goal,
        train_end=args.train_end,
        data_dir=args.data_dir,
        output_dir=args.output_dir,
        memory_path=args.memory_path,
        offline=args.offline,
        data_source=args.data_source,
        demo_incident=args.demo_incident,
        alpaca_paper=args.alpaca_paper or args.alpaca_submit,
        alpaca_submit=args.alpaca_submit,
    )
    workflow = QuantResearchWorkflow(
        cfg, provider=provider, provider_name=provider_name, use_llm_reviewers=args.llm_reviewers
    )
    result = workflow.run()
    summary = {
        "data_source": result["config"]["data_source"],
        "provider": result["config"]["provider"],
        "rounds": [
            {
                "round": r["round"],
                "approved": r["review"].get("approved"),
                "oos_sharpe": (r.get("oos") or {}).get("sharpe"),
                "max_drawdown": (r.get("oos") or {}).get("max_drawdown"),
                "revision": r["revision"],
            }
            for r in result["records"]
        ],
        "artifacts": result["artifacts"],
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
