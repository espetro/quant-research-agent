from __future__ import annotations

import json
import re
from dataclasses import asdict

from .llm import ChatProvider, extract_json
from .models import Audit, Candidate, Metrics, Review

RESEARCH_SYSTEM = """You are a disciplined quant researcher.
Return only JSON with keys hypothesis and code.
The code must be self-contained Python defining signal(df), where df is a daily adjusted-close price DataFrame indexed by date with tickers as columns. signal(df) returns a same-shaped DataFrame of positions in [-1, 1].
Do not use future data, network access, file access, or imports beyond pandas/numpy. The backtester already shifts positions by one day.
Use few parameters, simple robust logic, and prefer ideas informed by the lessons memory.
"""


CRITIC_SYSTEM = """You are a quant self-critic. Audit generated strategy code for lookahead bias, leakage, overfitting, invalid output shape, and fragile parameter choices. Return only JSON with keys critical, warnings, notes, each a list of strings."""


REVIEWER_SYSTEM = """You are a strict portfolio manager. Approve only statistically plausible, simple, risk-controlled strategies. Use the supplied metrics and fixed approval criteria. Return only JSON with keys approved, reasons, feedback."""


class ResearchAgent:
    def __init__(self, provider: ChatProvider | None = None, offline: bool = False):
        self.provider = provider
        self.offline = offline or provider is None

    def propose(
        self,
        universe: list[str],
        goal: str,
        lessons: list[dict],
        feedback: str | None,
        round_number: int,
        revision: int,
        demo_incident: bool = False,
    ) -> Candidate:
        if self.offline:
            hypothesis, code = offline_candidate(round_number, revision, feedback, demo_incident)
            return Candidate(hypothesis, code, "offline", round_number, revision)

        lessons_text = json.dumps(lessons[-12:], indent=2) if lessons else "[]"
        prompt = f"""Universe: {", ".join(universe)}
Goal: {goal}
Round: {round_number}; revision: {revision}
Lessons memory:
{lessons_text}

Feedback to fix from the prior attempt:
{feedback or "none"}

Return JSON only."""
        text = self.provider.complete(RESEARCH_SYSTEM, prompt)  # type: ignore[union-attr]
        payload = extract_json(text)
        return Candidate(
            hypothesis=str(payload["hypothesis"]),
            code=str(payload["code"]),
            provider="llm",
            round=round_number,
            revision=revision,
        )


class SelfCriticAgent:
    def __init__(self, provider: ChatProvider | None = None, use_llm: bool = False):
        self.provider = provider
        self.use_llm = use_llm and provider is not None

    def audit(
        self, candidate: Candidate, train_metrics: Metrics | None, sandbox_error: str | None
    ) -> Audit:
        critical: list[str] = []
        warnings: list[str] = []
        notes: list[str] = []
        code = candidate.code

        if sandbox_error:
            critical.append(f"strategy execution failed: {sandbox_error}")
        if re.search(r"\.shift\s*\(\s*-\s*\d+", code):
            critical.append("lookahead bias: negative shift references future rows")
        if re.search(r"\b(open|exec|eval|compile|input)\s*\(", code):
            critical.append("unsafe builtin used in generated strategy")
        if re.search(r"\b(requests|urllib|socket|subprocess|os\.|sys\.)\b", code):
            critical.append("file, system, or network access pattern detected")
        if "def signal" not in code:
            critical.append("missing required signal(df) function")
        numeric_constants = re.findall(r"(?<![\w.])\d+(?:\.\d+)?(?![\w.])", code)
        if len(numeric_constants) > 24:
            warnings.append("many numeric constants; possible overfitting")
        if ".shift(" not in code:
            warnings.append(
                "no explicit historical shift; review whether indicators only use past rows"
            )
        if train_metrics and train_metrics.trades < 20:
            warnings.append("very low trade count; train metrics may be unreliable")

        if self.use_llm and not critical:
            try:
                prompt = f"Code:\n{code}\n\nTrain metrics:\n{asdict(train_metrics) if train_metrics else {}}"
                payload = extract_json(self.provider.complete(CRITIC_SYSTEM, prompt))  # type: ignore[union-attr]
                critical.extend(map(str, payload.get("critical", [])))
                warnings.extend(map(str, payload.get("warnings", [])))
                notes.extend(map(str, payload.get("notes", [])))
            except Exception as exc:
                notes.append(
                    f"LLM critic unavailable; deterministic audit only ({type(exc).__name__})"
                )

        return Audit(
            ok=not critical,
            critical=dedupe(critical),
            warnings=dedupe(warnings),
            notes=dedupe(notes),
        )


class ReviewerAgent:
    def __init__(
        self,
        provider: ChatProvider | None = None,
        use_llm: bool = False,
        min_oos_sharpe: float = 0.8,
        max_drawdown: float = 0.20,
    ):
        self.provider = provider
        self.use_llm = use_llm and provider is not None
        self.min_oos_sharpe = min_oos_sharpe
        self.max_drawdown = max_drawdown

    def review(
        self, candidate: Candidate, train: Metrics | None, oos: Metrics | None, critic: Audit
    ) -> Review:
        reasons: list[str] = []
        approved = critic.ok and train is not None and oos is not None
        if not critic.ok:
            reasons.extend(critic.critical)
        if train is None or oos is None:
            approved = False
            reasons.append("backtest did not complete")
        else:
            if oos.sharpe <= self.min_oos_sharpe:
                approved = False
                reasons.append(f"out-of-sample Sharpe must exceed {self.min_oos_sharpe}")
            if oos.max_drawdown < -abs(self.max_drawdown):
                approved = False
                reasons.append(
                    f"out-of-sample drawdown must stay above {-abs(self.max_drawdown):.0%}"
                )
            if train.sharpe > 0 and oos.sharpe < train.sharpe / 2:
                approved = False
                reasons.append("out-of-sample Sharpe must retain at least half of in-sample Sharpe")

        feedback = (
            "Approved; preserve the core edge and simplify parameters."
            if approved
            else "; ".join(reasons)
        )
        if self.use_llm:
            try:
                prompt = (
                    f"Hypothesis:\n{candidate.hypothesis}\n\nCode:\n{candidate.code}\n\n"
                    f"Train metrics: {asdict(train) if train else None}\n"
                    f"OOS metrics: {asdict(oos) if oos else None}\n"
                    f"Deterministic decision: approved={approved}; reasons={reasons}\n"
                    "Do not override the deterministic decision. Explain it and give concise revision feedback."
                )
                payload = extract_json(self.provider.complete(REVIEWER_SYSTEM, prompt))  # type: ignore[union-attr]
                llm_feedback = str(payload.get("feedback", "")).strip()
                llm_reasons = [str(x) for x in payload.get("reasons", [])]
                if llm_reasons:
                    reasons.extend(x for x in llm_reasons if x not in reasons)
                if llm_feedback:
                    feedback = llm_feedback
            except Exception:
                pass
        return Review(approved=approved, reasons=dedupe(reasons), feedback=feedback)


def dedupe(items: list[str]) -> list[str]:
    return list(dict.fromkeys(item for item in items if item))


def offline_candidate(
    round_number: int,
    revision: int,
    feedback: str | None,
    demo_incident: bool,
) -> tuple[str, str]:
    if demo_incident and round_number == 1 and revision == 0:
        return (
            "Naive directional predictor using next-day returns; intentionally included to validate critic catch.",
            """def signal(df):
    future_ret = df.pct_change().shift(-1)
    positions = future_ret.apply(np.sign)
    return positions.fillna(0.0).clip(-1, 1)
""",
        )

    templates = [
        (
            "Weak short-horizon reversal baseline: yesterday's losers bounce and winners fade.",
            """def signal(df):
    ret = df.pct_change()
    raw = -ret.shift(1) / (ret.rolling(20).std().shift(1) + 1e-9)
    return raw.clip(-1, 1).fillna(0.0)
""",
        ),
        (
            "Time-series momentum: assets with positive 15-day momentum outperform because trends persist.",
            """def signal(df):
    ret = df.pct_change()
    mom = (df / df.shift(15) - 1).shift(1)
    vol = ret.rolling(20).std().shift(1)
    raw = mom / (vol + 1e-9)
    return raw.clip(-1, 1).fillna(0.0)
""",
        ),
        (
            "Dual moving-average momentum: fast trend above slow trend indicates persistent upside drift.",
            """def signal(df):
    fast = df.rolling(15).mean().shift(1)
    slow = df.rolling(60).mean().shift(1)
    spread = (fast - slow) / (slow + 1e-9)
    raw = spread * 18
    return raw.clip(-1, 1).fillna(0.0)
""",
        ),
        (
            "Cross-sectional momentum: allocate toward the strongest 60-day performers and away from laggards.",
            """def signal(df):
    mom = (df / df.shift(60) - 1).shift(1)
    ranks = mom.rank(axis=1, pct=True) - 0.5
    return (ranks * 2).clip(-1, 1).fillna(0.0)
""",
        ),
        (
            "Volatility-scaled blended momentum: combine medium and slow trend, sized down in unstable assets.",
            """def signal(df):
    ret = df.pct_change()
    mom20 = (df / df.shift(20) - 1).shift(1)
    mom60 = (df / df.shift(60) - 1).shift(1)
    vol = ret.rolling(30).std().shift(1)
    raw = (0.65 * mom60 + 0.35 * mom20) / (vol + 1e-9)
    return raw.clip(-1, 1).fillna(0.0)
""",
        ),
    ]
    # Offline mode is a deterministic curriculum for validating the loop. Within a
    # round, revisions repair structural mistakes without silently jumping to the
    # strongest family; across rounds, lessons move the curriculum forward.
    index = min(max(round_number - 1, 0), len(templates) - 1)
    if demo_incident and round_number == 1 and revision > 0:
        index = 0
    hypothesis, code = templates[index]
    if index == 0 and revision > 0:
        horizon = [1, 2, 3, 5][min(revision, 3)]
        hypothesis += f" Revision {revision} tests a {horizon}-day reversal horizon."
        code = f"""def signal(df):
    ret = df.pct_change({horizon})
    raw = -ret.shift(1) / (df.pct_change().rolling(20).std().shift(1) + 1e-9)
    return raw.clip(-1, 1).fillna(0.0)
"""
    return hypothesis, code
