---
title: "Reproduction: General AgentBench Table 2 (GPT-OSS-120B, Tau2)"
emoji: 🧰
colorFrom: blue
colorTo: yellow
sdk: static
app_file: space/index.html
pinned: false
short_description: Verified - 63.0 to 26.0 drop reproduced; schema-bug side note
tags:
  - neurips-2026
  - arxiv:2602.18998
  - reproduction
---

# Reproducing General AgentBench, Table 2: GPT-OSS-120B on Tau2-Bench

**Paper:** General AgentBench ([arXiv 2602.18998](https://arxiv.org/abs/2602.18998)), NeurIPS 2026
**Claim (Table 2):** when GPT-OSS-120B has to work inside the unified General AgentBench
framework, where each Tau2-Bench task also exposes 100 distractor tools from unrelated
MCP servers, its Tau2 success rate drops from **63.0 ± 5.12** (Baseline, domain tools only)
to **26.0 ± 1.32** (General).
**Verdict: verified.**

## Results

Same 20 tasks, 3 runs each (seeds 300/301/302). Success rate in %, mean ± std over runs.

| Setting | Paper (50 tasks × 3) | Ours (20 tasks × 3) | Ours, episodes solved |
|---|---|---|---|
| Baseline: native tau2 harness, domain tools only | 63.0 ± 5.12 | **60.0 ± 10.0** | 36 / 60 |
| General: General AgentBench + 100 distractor tools | 26.0 ± 1.32 | **23.3 ± 7.6** | 14 / 60 |
| Drop | 37.0 | **36.7** | |

- Paired over the same task × seed: 13 episodes solved only in Baseline, 1 only in General
  (sign test p = 0.0018).
- By domain (Baseline → General): retail 79.2 → 33.3, airline 66.7 → 41.7, telecom 37.5 → 4.2.
- The official GPT-OSS-120B General traces that ship with the paper's repository re-score
  offline to exactly **26.0** on all 50 tasks (30.0 on our 20-task subset).
- Full tables: [`results/tables.md`](results/tables.md). Machine-readable: [`results.json`](results.json).
  Per-episode records: [`results/episodes.jsonl`](results/episodes.jsonl).

### Why "verified"

The paper's Baseline number comes from tau2's own harness (the repository's
`benchmarks/tau2-bench/run.sh` and job scripts run `tau2 run --task-set-name <domain>_lite`),
and General comes from the unified framework with `--distraction-count 100`. We ran both
setups on the same tasks with the same model and sampling settings. We got the same level
and the same size of drop, inside the paper's error bars.

### Side finding: a tool-schema bug in the framework (does not change the verdict)

`general_agent/source/servers/tau2_server.py` rebuilds each tau2 tool for MCP from a bare
Python type. In the process it loses array item types and argument descriptions. The model
is told that `item_ids` is a list of *objects*. GPT-OSS-120B then sends
`[{"item_id": "…"}]` in about 98% of exchange and return calls, and every one of them fails.
The official GPT-OSS traces show the same pattern (10/10). The official Gemini-2.5-Pro traces
do not (0/12). Details and a no-API reproduction: [`results/falsification.md`](results/falsification.md).

We fixed it with a 17-line patch ([`results/patches/tau2_schema_fix.patch`](results/patches/tau2_schema_fix.patch),
applied to a copy, never to the vendor tree) and re-ran 20 tasks with seed 300:

| Seed 300, n = 20 tasks, 1 run | Success | Wilson 95% CI |
|---|---|---|
| Baseline (native) | 50 | [29.9, 70.1] |
| Framework, domain tools only, bugged → fixed | 25 → 40 | fixed: [21.9, 61.3] |
| Framework + 100 distractors, bugged → fixed | 15 → 20 | fixed: [8.1, 41.6] |

After the fix the malformed calls go to 0%. The domain-tools-only framework run moves up
toward native: retail 37.5 → 75, the same as native. The General condition barely moves,
and is still well below native (6 vs 0 discordant tasks, exact McNemar p = 0.031). So the bug
mostly corrupts an in-framework control, not the paper's comparison.

**Uncertainty.** The fixed conditions have only one run on 20 tasks, so their CIs are wide. How
much of the remaining gap comes from the extra tools and how much from other differences
between the two harnesses (system prompt, tool naming, message handling) is **not**
separated by these data. Only 6 of 60 General episodes actually called a distractor tool.

## Scope and differences from the paper (honest scale)

- **Tasks:** 20 of the 50 Tau2 tasks (8 retail, 4 airline, 8 telecom; fixed list in
  [`results/task_selection.json`](results/task_selection.json)). We dropped to 20 because a
  10-task pilot projected that all 50 would exceed the $10 budget ([`results/scale_decision.md`](results/scale_decision.md)).
- **Runs:** 3 runs for the main comparison; 1 run for the schema-fix conditions.
- **Model and serving:** `openai/gpt-oss-120b` through Hugging Face Inference Providers
  (auto-routed), with LiteLLM. The paper used Bedrock/Novita. Temperatures follow the
  repository: agent 0.7, user simulator 0.0. The user simulator is also GPT-OSS-120B.
- **Tool pool:** 245 of 301 tools. 10 MCP servers that need Node or extra builds were not
  started, so the 100 distractors are sampled from 245 tools (same `tool_seed` rule as the paper).
- **tau2 data:** General AgentBench does not ship the tau2 domain data. We use upstream
  tau2-bench at `c5b2d22` (the last v0.2.1-dev data) and rebuild the `*_lite` task sets from
  the 50 tasks bundled with General AgentBench. The tasks match after removing null fields.
- **Only Tau2 and only GPT-OSS-120B** from Table 2 were reproduced.
- **Cost:** $6.83 of HF Inference Providers credit in total (provider-reported, logged
  per call in [`spike/cost_ledger.jsonl`](spike/cost_ledger.jsonl)). Hardware: a laptop CPU.

## Reproduce

```bash
bash scripts/setup.sh      # once: clones the pinned upstream code + data, builds .venv from uv.lock
./run.sh                   # = ./run.sh replay: offline, no API calls, about 2 minutes
```

`./run.sh replay` re-scores every saved episode with tau2's own evaluator: our 220 episodes
and the 50 official traces. It rebuilds the per-episode table from the raw outputs, checks
it against the committed one, re-runs all statistics and the schema-bug scan, and
regenerates `results.json`, `results/tables.md` and the explainer's `space/data.json`.

`./run.sh full` re-runs every experiment. It needs `HF_TOKEN` in `.env`, about $7 of
Inference Providers credit and ~2.5 hours. A cost guard ([`scripts/guard_run.py`](scripts/guard_run.py))
stops all runs at a cumulative cap. Outputs differ run to run, because the model samples
at temperature 0.7 and the provider routing can change.

Pinned versions:

| Component | Version |
|---|---|
| General AgentBench | `cxcscmu/General-AgentBench@35f5c027c31ddcb3366b28674c6cb2957460c0e2` |
| tau2 data | `sierra-research/tau2-bench@c5b2d228d850c59b749b93cf32c4745d3aa53967` |
| Python environment | `uv.lock` (Python 3.11.9; also `requirements.lock.txt`) |

## Repository layout

| Path | What it is |
|---|---|
| `run.sh` | single entry point (`replay` / `full`) |
| `scripts/` | setup, cost guard, offline re-scorers, results and explainer builders, path redaction |
| `results/run_main.sh` | per-condition experiment runner used by `run.sh full` |
| `results/episodes.jsonl` | one record per episode (220): condition, seed, reward, tool calls, tokens, cost |
| `results/raw/`, `results/tau2_data_overlay/simulations/` | full raw outputs of every run (framework and native) |
| `results/logs/` | full console logs of every run, including failed episodes |
| `results/analysis*.json`, `results/tables.md` | statistics |
| `results/falsification.md`, `results/falsification/`, `results/patches/` | schema bug: evidence, no-API repro, patch |
| `results/SUMMARY.md`, `spike/REPORT.md` | working notes in Japanese (the first spike, decisions, analysis) |
| `spike/` | the initial one-task go/no-go spike and the global cost ledger |
| `space/` | the explainer Space (static HTML) |
| `submission/` | submission checklist and the agent-trace redaction log (the trace itself is a separate Hub dataset) |
| `REDACTIONS.md` | every replacement made before publishing |

Absolute local paths in the logs were replaced with `<REPO>` / `<HOME>` / `<USER>`
(`scripts/redact_paths.py`). Nothing else in the logs was changed; see [`REDACTIONS.md`](REDACTIONS.md).

## Explainer

This Space is both the reproduction and the explainer entry (Best explainer). The page it opens,
`space/index.html`, is the one-screen explainer. It has one toggle,
"only the tools it needs" vs "+100 distractor tools", and switching it changes the success
bars (paper vs ours, with denominators) and a side-by-side run of the same task, with the first
divergent step highlighted.

### Why this concept / what was confusing / how the Space explains it

<!-- WRITTEN BY THE AUTHOR -->

#### Motivation

Does giving an AI agent access to more tools actually make it more capable? As connecting multiple MCP servers to AI agents becomes increasingly common in real-world applications, understanding the impact of tool proliferation on agent reliability is particularly relevant. I chose to reproduce this finding to explore how irrelevant tools affect an agent's ability to select appropriate actions and follow required procedures.

#### Challenges and Methodological Considerations

Several aspects of the original experiment required careful investigation:

* Different execution environments: The Baseline condition uses the native Tau2-Bench environment, while the General condition uses the General-AgentBench framework. Therefore, the performance difference cannot be attributed exclusively to irrelevant tools.
* Tool sampling: Unlike the other models evaluated with the full tool set, GPT-OSS-120B was evaluated with 100 randomly selected distractor tools rather than all 301 tools.
* Tool availability: In my reproduction environment, 10 MCP servers failed to initialize, leaving 245 available tools instead of the original 301.
* Framework bug: I discovered a tool schema serialization bug that omitted array item types and parameter descriptions. This introduced a potential confounding factor, making it difficult to isolate the impact of irrelevant tools from that of the execution framework itself. Preliminary experiments after fixing the bug suggest that the performance degradation persists, although additional runs are needed.

#### Interactive Explanation

The interactive explanation page is designed to help readers understand not only the quantitative results but also how individual agent failures occur.

* Condition toggle: Switch between the relevant-tools-only condition and the condition with 100 irrelevant tools.
* Performance comparison: Compare success rates using bar charts.
* Side-by-side execution traces: Examine how the agent behaves on the same task under both conditions, with the first point of divergence highlighted in yellow.
* Reproducibility and limitations: Review the framework bug, its potential impact, and preliminary results obtained after the fix.

The goal is to make the experimental findings accessible while transparently communicating the limitations of the reproduction and distinguishing observed results from causal interpretations.

## Agent

The experiments, analysis and write-up were run with Claude Code (Claude Opus 5.5). The raw
session trace is published separately (link in the submission).
