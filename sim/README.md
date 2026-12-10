# Sim workflow source

`quant-loop/` is the workflow-as-code draft for the hackathon canvas. It mirrors the validated Python orchestrator and keeps deterministic execution outside the model:

- Claude Agent blocks: research, self-critic, reviewer
- Function blocks: memory read/write, vectorized backtest, paper execution
- Loop containers: outer research rounds, inner revision loop
- Variables: feedback, approval state, revision counter

The draft now compiles and applies cleanly in Sim. It is available in Hiroko's Workspace as [Self-improving quant research](https://www.sim.ai/workspace/d885c77c-dcb2-4b69-883f-6fc6d060db0e/w/cce0ae5f-9ca2-4f94-ad1c-c3d7c5b7cb02) (`cce0ae5f-9ca2-4f94-ad1c-c3d7c5b7cb02`). No live run has been attempted yet; the workspace is shared, so treat this as integration-ready rather than load-tested.

## Setup

1. Start the API somewhere Sim can reach:

   ```bash
   uvicorn quant_research_agent.api:app --host 0.0.0.0 --port 8000
   ```

   For the event, deploy or tunnel it and use that URL as `backtestapi`. The API exposes `/backtest` and `/papertrade`.

2. Update the existing draft after editing this directory:

   ```bash
   sim workflows source get cce0ae5f-9ca2-4f94-ad1c-c3d7c5b7cb02 --dir ./sim-live
   cp quant-loop/workflow.ts ./sim-live/workflow.ts
   cp -r quant-loop/functions ./sim-live/functions
   cd ./sim-live
   sim workflows source check
   sim workflows source apply --dry
   sim workflows source apply
   ```

   The checked-in source was also applied through the v2 source API, with zero errors and zero warnings. The workspace dry run remains the authority because block catalogs can differ by workspace.

3. Required inputs and credentials:

   - start input `backtestapi`, for example `https://your-tunnel.example.com`
   - start input `tickers`, `goal`, `rounds`
   - an Anthropic-capable model credential for `claude-haiku-4-5`
   - LiteLLM/OpenRouter BYOK is configured in the workspace as a fallback; switch the three Agent model fields to `openrouter/free` only for low-cost connectivity checks

## Current simplifications

- The outer loop is fixed at five research rounds. `rounds` remains a Start input for the run contract, but Sim workflow source is static and the loop does not use it yet.
- Memory writes run after every revision attempt rather than only once per final round. That makes the learning trace richer but noisier than the canonical Python orchestrator.
- The local Python orchestrator is the canonical evidence path. Use it for the recorded demo if a live Sim run is too slow during the presentation.
