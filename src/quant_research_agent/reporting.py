from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def write_leaderboard(records: list[dict[str, Any]], output_dir: str | Path) -> None:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    rows = []
    for record in records:
        oos = record.get("oos") or {}
        train = record.get("train") or {}
        paper = (record.get("paper") or {}).get("metrics") or {}
        rows.append(
            {
                "round": record["round"],
                "revision": record["revision"],
                "approved": record["review"].get("approved", False),
                "train_sharpe": train.get("sharpe"),
                "oos_sharpe": oos.get("sharpe"),
                "oos_max_drawdown": oos.get("max_drawdown"),
                "oos_total_return": oos.get("total_return"),
                "paper_sharpe": paper.get("sharpe"),
                "paper_total_return": paper.get("total_return"),
                "paper_orders": (record.get("paper") or {}).get("order_count"),
                "paper_rejects": (record.get("paper") or {}).get("reject_count"),
                "trades": oos.get("trades"),
                "hypothesis": record["hypothesis"],
            }
        )
    import csv

    with (output / "leaderboard.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["round"])
        writer.writeheader()
        writer.writerows(rows)
    (output / "leaderboard.json").write_text(json.dumps(records, indent=2))


def write_round_chart(records: list[dict[str, Any]], output_dir: str | Path) -> Path:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    path = output / "round_sharpe.png"
    rounds = [r["round"] for r in records]
    sharpe = [(r.get("oos") or {}).get("sharpe", 0.0) for r in records]
    approved = [r["review"].get("approved", False) for r in records]
    colors = ["#18794e" if ok else "#b42318" for ok in approved]

    plt.figure(figsize=(8.5, 4.8))
    plt.axhline(0.8, color="#667085", linewidth=1, linestyle="--", label="approval bar")
    plt.bar(rounds, sharpe, color=colors, width=0.62)
    plt.plot(rounds, sharpe, color="#111827", marker="o", linewidth=1.5)
    plt.xticks(rounds)
    plt.xlabel("Research round")
    plt.ylabel("Out-of-sample Sharpe")
    plt.title("Self-improvement across research rounds")
    plt.legend(frameon=False)
    plt.tight_layout()
    plt.savefig(path, dpi=160)
    plt.close()
    return path


def write_html_report(
    records: list[dict[str, Any]],
    lessons: list[dict[str, Any]],
    output_dir: str | Path,
    config: dict[str, Any],
) -> Path:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    path = output / "report.html"
    rows = []
    for record in records:
        oos = record.get("oos") or {}
        train = record.get("train") or {}
        status = "approved" if record["review"].get("approved") else "rejected"
        paper = (record.get("paper") or {}).get("metrics") or {}
        rows.append(
            "<tr>"
            f"<td>{record['round']}</td><td>{record['revision']}</td><td>{status}</td>"
            f"<td>{train.get('sharpe', '')}</td><td>{oos.get('sharpe', '')}</td>"
            f"<td>{oos.get('max_drawdown', '')}</td><td>{oos.get('total_return', '')}</td>"
            f"<td>{paper.get('sharpe', '')}</td><td>{paper.get('total_return', '')}</td>"
            f"<td>{html.escape(record['hypothesis'])}</td>"
            "</tr>"
        )
    lesson_items = "".join(
        f"<li><strong>Round {x.get('round')}:</strong> {html.escape(str(x.get('lesson', '')))} <span>{html.escape(str(x.get('verdict', '')))}</span></li>"
        for x in lessons
    )
    body = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Quant research agent report</title>
<style>
body{{font-family:Inter,ui-sans-serif,system-ui,sans-serif;margin:40px;color:#111827;max-width:1180px}}
h1{{font-size:34px;letter-spacing:-.03em}} h2{{margin-top:32px}}
table{{border-collapse:collapse;width:100%;font-size:13px}}td,th{{border-bottom:1px solid #e5e7eb;padding:9px;text-align:left;vertical-align:top}}
th{{color:#667085;font-weight:600}}img{{max-width:760px;width:100%;border:1px solid #e5e7eb;border-radius:12px}}
li{{margin:8px 0}}li span{{color:#667085}}.meta{{color:#667085}}
</style></head><body>
<h1>Self-improving quant research report</h1>
<p class="meta">Data source: {html.escape(str(config.get("data_source")))}; provider: {html.escape(str(config.get("provider")))}; train ends {html.escape(str(config.get("train_end")))}.</p>
<h2>Round vs out-of-sample Sharpe</h2>
<img src="round_sharpe.png" alt="Round versus out-of-sample Sharpe">
<h2>Leaderboard</h2>
<table><thead><tr><th>Round</th><th>Revision</th><th>Status</th><th>Train Sharpe</th><th>OOS Sharpe</th><th>OOS max DD</th><th>OOS return</th><th>Paper Sharpe</th><th>Paper return</th><th>Hypothesis</th></tr></thead><tbody>{"".join(rows)}</tbody></table>
<h2>Lessons memory</h2><ol>{lesson_items}</ol>
</body></html>"""
    path.write_text(body)
    return path
