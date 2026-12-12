# Implementation-bug note: General AgentBench corrupts tau2 tool schemas (no API needed to reproduce)

**Problem type:** implementation bug (tool-schema serialization) in the evaluation harness.

**What this does NOT show:** it does not overturn the Tau2 numbers in Table 2. The paper's Baseline was run on the native tau2 harness, which does not have the bug. Fixing the bug moved our G100 only from 15 to 20 (seed 300, n=20). See `SUMMARY.md` §0 and §8.

**Claim under test (Table 2):** moving from domain-specific evaluation to the unified General AgentBench tool pool degrades GPT-OSS-120B on Tau2-Bench from 63.0 to 26.0.

## The bug [confirmed]

`general_agent/source/servers/tau2_server.py` (`_register_single_tool`, around L493) rebuilds each tau2 tool as a FastMCP function from a bare Python type (`"array" -> list`). It also computes `param_desc` but never uses it. As a result, the agent sees schemas that differ from tau2's native ones:

| Argument | Native tau2 schema | Schema exposed by General AgentBench |
|---|---|---|
| `exchange_delivered_order_items.item_ids` | `array` of **`string`**, with description ("each such as '1008292230'") | `array` of **`object`**, no description |
| `return_delivered_order_items.item_ids` | `array` of `string`, with description | `array` of `object`, no description |
| `book_reservation.passengers` | `array` of Passenger objects (first_name, last_name, dob) | `array` of bare `object` |

GPT-OSS-120B follows the broken schema. It sends `item_ids: [{"item_id": "..."}]` or `[{"": "..."}]`, tau2 rejects every such write, and the task fails.

## Reproduce without any API spend

Run from the repo root (`neurlps-hf-2026/`). Run `bash scripts/setup.sh` once first.

```bash
# 1) Broken schema vs native schema (original vendor tree)
cd vendor/General-AgentBench/general_agent
TAU2_DATA_DIR=$PWD/../../../results/tau2_data_overlay ../../../.venv/bin/python -I ../../../results/falsification/dump_schema.py /tmp/schema_before.json
cd -
```

```bash
# 2) Same dump with the minimal fix applied (patched copy) -> items become string again, descriptions return
cd results/patched_tree/General-AgentBench/general_agent
TAU2_DATA_DIR=$PWD/../../../tau2_data_overlay ../../../../.venv/bin/python -I ../../../falsification/dump_schema.py /tmp/schema_after.json
cd -
```

```bash
# 3) The paper's own official GPT-OSS-120B traces already contain the malformed calls
python3 -I results/falsification/scan_malformed_calls.py vendor/General-AgentBench/general_agent/traces/baseline/tau2bench_OpenAI-oss-120B_distraction_100/evaluations
```

```bash
# 4) Our episodes: malformed-call rate per condition
python3 -I results/falsification/scan_malformed_calls.py --episodes results/episodes.jsonl
```

The saved outputs are `results/falsification/schema_before.json` and `schema_after.json`. The patch is `results/patches/tau2_schema_fix.patch` (+17 lines; it attaches tau2's native per-argument JSON schema via `pydantic.WithJsonSchema` and inlines `$ref`s).

## Evidence

The numbers are in `results/SUMMARY.md`, sections 2, 3 and 7.

- In the official GPT-OSS-120B G100 traces, every `item_ids` call is malformed (10/10). In the official Gemini-2.5-Pro traces, 0/12 are malformed, so how much a model suffers from the bug depends on the model.
- Same 20 tasks × 3 runs:
  - native tau2 harness: 60.0
  - framework restricted to domain tools only (0 distractors): 23.3
  - framework + 100 distractors (the paper's G): 23.3
- Inside the buggy framework, adding the unified tool pool has no measurable effect: 18/20 tasks tie, sign test p=1.0. The whole drop appears as soon as you switch harness.
- Schema-fix rerun (seed 300, n=20, one run): the malformed-call rate drops to 0%. Framework d0 goes from 25 to **40** (retail from 37.5 to 75, equal to native). G100 goes from 15 to **20**. With the fix, the B→G gap reappears (native 50 vs fixed G100 20, McNemar p=0.031; fixed d0 40 vs fixed G100 20, p=0.22). The bug mainly corrupts the in-framework control. It does not explain away the paper's native-B vs G gap.
