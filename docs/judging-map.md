# Judging map

| Criterion | Weight | How this project answers it | Evidence to show |
| --- | ---: | --- | --- |
| Hard problem | 25% | Quant research ownership: hypotheses become executable code, are statistically validated, criticized, reviewed and revised across a multi-asset universe. | system diagram + one generated candidate |
| Runs on its own | 25% | The orchestrator runs bounded unattended rounds. Deterministic tools catch planted structural failures and force revision. | live `--demo-incident` run |
| Learns | 25% | Lessons memory is read before each new round/case and feeds the next research prompt. | `lessons.json` diff across Case A/B |
| Manager sign-off | 25% | Output is a usable research-review trail even if no alpha is claimed: hypothesis, code, metrics, critic findings, reviewer decision, lesson. | `report.html` + leaderboard |

## Framing boundary

The room is engineers and the Sim team. Lead with the ownership loop and system boundaries, not finance jargon. The exploration is credible only if the deck separates:

- workflow transfer — the thing being validated;
- market performance — an open test subject to real data runs;
- execution/risk — explicitly out of scope for the first demo.
