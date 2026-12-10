# Design: self-improving quant research workflow

## Goal

Validate an ownership loop before turning it into the Anthropic × Sim hackathon demo:

1. research agent proposes a hypothesis and executable `signal(df)`;
2. deterministic backtester evaluates it;
3. self-critic catches structural mistakes;
4. strict reviewer approves or rejects;
5. researcher revises within a bounded budget;
6. lessons memory changes the next fresh case.

The claim being tested is workflow transfer, not market alpha.

## Architecture

### Agent lane

- **ResearchAgent**: produces `{hypothesis, code}` using lessons memory and reviewer feedback. Claude is the intended hackathon provider; OpenRouter and deterministic offline providers keep the harness runnable.
- **SelfCriticAgent**: deterministic audit first, optional LLM narrative second. Critical findings include future shifts, unsafe execution, missing contract, file/network/system access. Warnings cover fragile parameter shape and low trade count.
- **ReviewerAgent**: fixed deterministic gate. LLM output may explain the decision but cannot override it. Current starting bar: OOS Sharpe > 0.8, OOS max drawdown above -20%, OOS Sharpe at least half of positive train Sharpe.

### Deterministic lane

- **Market data**: daily adjusted closes, default 20 liquid US tickers, train through 2021-12-31 and OOS 2022-01-01 through 2025. yfinance is cached locally before a demo.
- **Synthetic fallback**: deterministic momentum-prone series used only for harness validation when offline or data download fails. It is labeled in every report and never treated as market evidence.
- **Backtester**: vectorized pandas; positions are shifted one bar before execution; 5 bps cost per unit turnover; portfolio return is the cross-sectional mean of position-weighted asset returns.
- **Sandbox**: restricted builtins, pandas/numpy-only imports, 10-second alarm, same-shape DataFrame contract, clipped finite positions.

### Memory

`lessons.json` stores round, metrics, verdict, concise lesson, hypothesis metadata and provider. Lessons are included in future research prompts. The exact OOS metrics are retained for the hackathon feedback loop; this is useful for learning but means the harness is not a statistically clean research process.

## Interfaces

### Strategy contract

```python
def signal(df):
    # df: date-indexed adjusted-close prices, tickers as columns
    # return: same-shaped DataFrame of target positions in [-1, 1]
```

### CLI

```bash
quant-agent cache-data
quant-agent run --rounds 5 --provider anthropic --model claude-haiku-4-5
quant-agent run --rounds 5 --offline --demo-incident
```

### HTTP

- `POST /backtest`: execute generated code against request prices or server-cached prices.
- `GET /memory`: read lessons.
- `POST /memory`: append a lesson.

These endpoints are intentionally thin so Sim can own the agent/control-flow canvas while deterministic execution remains outside the LLM.

## Failure handling

- invalid JSON/model output → deterministic fallback candidate marked as fallback;
- generated-code exception → critic-critical feedback and revision;
- unsafe operation → rejected before trust is placed in metrics;
- reviewer rejection → concise feedback enters the next revision;
- revision budget exhausted → final rejected candidate is logged and the next round starts;
- market-data download failure → synthetic fallback, explicitly labeled.

## Validation acceptance

The offline validation run must show:

1. the planted future-shift bug is caught on round 1 revision 0;
2. the agent revises rather than stopping;
3. final round records exist for all rounds;
4. memory entries are appended once per round;
5. leaderboard, chart and HTML report are produced;
6. round-5 OOS Sharpe beats round 1 in the deterministic harness.

Real-market validation is separate and must be labeled exploratory. Lack of improvement is still a valid result: report pass rate and failure reasons honestly.

## Hackathon demo shape

The three-minute script follows the reference deck:

1. ownership-loop hook;
2. Sim canvas walkthrough;
3. one live round with a planted mistake;
4. five-round leaderboard/chart and lessons memory;
5. next step: risk manager and paper execution.
