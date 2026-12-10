from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Candidate:
    hypothesis: str
    code: str
    provider: str
    round: int
    revision: int


@dataclass
class Metrics:
    sharpe: float
    max_drawdown: float
    turnover: float
    trades: int
    total_return: float
    days: int
    sortino: float = 0.0
    win_rate: float = 0.0
    annual_volatility: float = 0.0
    var_95: float = 0.0
    alpha: float = 0.0
    beta: float = 0.0
    information_ratio: float = 0.0


@dataclass
class Audit:
    ok: bool
    critical: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


@dataclass
class Review:
    approved: bool
    reasons: list[str]
    feedback: str


@dataclass
class CandidateRecord:
    round: int
    revision: int
    hypothesis: str
    code: str
    provider: str
    train: dict[str, Any]
    oos: dict[str, Any]
    critic: dict[str, Any]
    review: dict[str, Any]
    error: str | None = None


def to_dict(value: Any) -> Any:
    if hasattr(value, "__dataclass_fields__"):
        return asdict(value)
    return value
