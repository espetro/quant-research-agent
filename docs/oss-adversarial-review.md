# Adversarial OSS review

Purpose: treat existing open-source systems as strong objections to this project, then keep only the lessons that change the hackathon design.

Reviewed on 2026-12-09:

- [`tauricresearch/tradingagents`](https://github.com/tauricresearch/tradingagents)
- [`microsoft/qlib`](https://github.com/microsoft/qlib)
- [`anthropics/financial-services`](https://github.com/anthropics/financial-services)

## Short verdict

Our wedge is not another quant library and not another finance chatbot. It is the closed ownership loop: proposal, executable evidence, adversarial review, revision, memory transfer, and paper-environment scoring in one observable run.

| System | What is strong | Adversarial read | Lesson we keep |
|---|---|---|---|
| TradingAgents | Specialist finance agents, persistent sessions, memory, recorded tool results, risk-analysis skills | Strong research copilot, but it does not close the loop from generated strategy code to deterministic backtest, reviewer rejection, revision, and paper execution evidence | Specialist roles matter; observability and persistent memory are baseline expectations, not differentiators |
| Qlib | Mature data/model/workflow stack, experiment recording, nested execution environments, execution realism, portfolio analysis | Much stronger market infrastructure than a hackathon project. Its core abstractions are configuration/model-centric; the LLM-driven R&D loop lives in the separate RD-Agent project | Do not compete on quant infrastructure. Borrow execution realism and experiment tracking concepts; keep the demo focused on agent ownership |
| Claude for Financial Services | Clear professional boundary, staged work product, human sign-off, audit-oriented subagents, no transaction authority | Strong compliance posture, but it drafts analyst/operations artifacts rather than discovering and validating trading strategies | HITL sign-off and explicit authority boundaries should be visible in the pitch. Approval is a control point, not a cosmetic agent persona |

## Objections and responses

### “Qlib already does quant research”

Verified: Qlib covers data, forecasting models, workflow management, backtest/analysis, online-serving concepts, and nested execution environments. It is broader and more mature.

Response: we use a deliberately thin quant substrate. The object of the demo is whether the agent can own a hard workflow: generate executable research, catch leakage, respond to rejection, transfer lessons, and expose measurable evidence. If this were production research infrastructure, Qlib would be a candidate substrate rather than a competitor at the agent-loop layer.

### “TradingAgents already has finance agents and memory”

Verified: TradingAgents exposes equity, macro, quant, and risk specialist agents, persistent sessions, memory, compute tools, and recorded results.

Response: specialist chat plus memory does not prove self-improvement. The hackathon claim needs an executable contract and a measurable before/after. Our reviewer can reject a candidate, the researcher must revise, and the next round carries forward a compact lesson. The checked-in validation artifacts show that loop.

### “Anthropic’s financial-services agents already solve enterprise trust”

Verified: the repository repeatedly stages outputs for qualified human review and states that agents do not execute transactions or bind risk. Managed-agent templates use leaf workers and audit-oriented roles.

Response: that is the right trust shape. We should show HITL pushback as part of the system, with the reviewer gate and paper broker as control points. The demo should stop short of implying autonomous live trading authority.

### “A paper-trading simulation is still just a backtest”

Valid objection. Our event-driven broker is more realistic than the vectorized scorer because it has explicit order timing, slippage, commission, leverage checks, order counts, and rejects. It still uses close prices and a simplified cash/margin model.

Response: present it as a mocked execution environment that tests workflow robustness, not as proof of market alpha. The Alpaca lane now adds a real paper-account/account-state check and dry-run rebalance orders; submitted-order reconciliation and a fuller margin model remain open.

## Design changes justified by this review

1. Keep the deterministic backtester outside the LLM lane.
2. Add paper-trading metrics to every final round candidate.
3. Publish exact failure artifacts, including rejected live-model candidates.
4. Make observability a first-class slide: every round has metrics, verdict, revision count, and lesson.
5. Position the product for quant teams and retail tooling as workflow infrastructure, not as an alpha promise.
