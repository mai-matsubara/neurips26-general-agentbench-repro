"""Export one JSONL record per episode from raw outputs (no LLM calls).

Sources:
  framework (g100 / fw0): results/raw/<cond>_seed<S>/{evaluations,traces}/*.json + spike/cost_ledger.jsonl
  native tau2:            results/tau2_data_overlay/simulations/native_seed<S>_<domain>.json
Writes results/episodes.jsonl
"""
import glob
import json
import os
import re

R = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(R)
BENCH = json.load(open(os.path.join(ROOT, "vendor/General-AgentBench/general_agent/data/tau2bench_benchmark.json")))
KEY2IDX = {(e["domain"], e["task"]["id"]): i for i, e in enumerate(BENCH)}
LEDGER = [json.loads(l) for l in open(os.path.join(ROOT, "spike/cost_ledger.jsonl"))]


def tc_list(messages, fmt):
    out = []
    for m in messages:
        for tc in (m.get("tool_calls") or []):
            if fmt == "openai":
                name = tc.get("name") or tc.get("function", {}).get("name")
                args = tc.get("arguments") or tc.get("function", {}).get("arguments")
            else:
                name, args = tc.get("name"), tc.get("arguments")
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except Exception:
                    pass
            out.append({"requestor": m.get("role") if fmt == "openai" else tc.get("requestor", m.get("role")),
                        "name": name, "arguments": args})
    return out


def framework_records():
    recs = []
    for d in sorted(glob.glob(os.path.join(R, "raw", "*_seed*"))):
        cond, seed = re.match(r"(.+)_seed(\d+)$", os.path.basename(d)).groups()
        label = os.path.basename(d)
        for f in sorted(glob.glob(os.path.join(d, "evaluations", "*.json"))):
            ev = json.load(open(f))
            dom = ev.get("domain") or os.path.basename(f).split("_")[1]
            idx = KEY2IDX[(dom, ev["task_id"])]
            trf = os.path.join(d, "traces", os.path.basename(f))
            tr = json.load(open(trf)).get("trace", {}) if os.path.exists(trf) else {}
            led = [e for e in LEDGER if e.get("label") == label and e.get("task_index") == idx]
            agent = [e for e in led if e["role"] == "agent"]
            user = [e for e in led if e["role"] == "user_sim"]
            ri = ev.get("reward_info") or {}
            recs.append({
                "task_index": idx, "task_id": ev["task_id"], "domain": dom,
                "condition": {"g100": "G100_framework", "fw0": "B_framework_d0",
                              "g100fix": "G100_framework_fixed", "fw0fix": "B_framework_d0_fixed"}.get(cond, cond),
                "harness": "general_agentbench_run.py" + (" + tau2_schema_fix.patch" if cond.endswith("fix") else ""),
                "distraction_count": 100 if cond.startswith("g100") else 0,
                "simulation_seed_base": int(seed), "simulation_seed": ev.get("seed"),
                "tool_seed": idx, "reward": ri.get("reward"),
                "eval_error": (ev.get("error") or None) and str(ev.get("error"))[:500],
                "agent_error": tr.get("error"), "termination_reason": ev.get("termination_reason"),
                "tool_calls": tc_list(ev.get("messages") or [], "openai"),
                "tokens": {"agent_prompt": sum(e["prompt_tokens"] for e in agent),
                           "agent_completion": sum(e["completion_tokens"] for e in agent),
                           "user_prompt": sum(e["prompt_tokens"] for e in user),
                           "user_completion": sum(e["completion_tokens"] for e in user)},
                "cost_usd": round(sum(e["cost"] for e in led), 6),
                "duration_s": ev.get("duration"),
                "source_file": os.path.relpath(f, ROOT),
            })
    return recs


def native_records():
    recs = []
    for f in sorted(glob.glob(os.path.join(R, "tau2_data_overlay", "simulations", "native_seed*_*.json"))):
        seed, dom = re.match(r"native_seed(\d+)_(\w+)\.json$", os.path.basename(f)).groups()
        data = json.load(open(f))
        for sim in data.get("simulations", []):
            msgs = sim.get("messages") or []
            ag = [m for m in msgs if m.get("role") == "assistant"]
            us = [m for m in msgs if m.get("role") == "user"]
            u = lambda ms, k: sum(((m.get("usage") or {}).get(k) or 0) for m in ms)  # noqa: E731
            ri = sim.get("reward_info") or {}
            info = ri.get("info") or {}
            recs.append({
                "task_index": KEY2IDX.get((dom, sim["task_id"])), "task_id": sim["task_id"], "domain": dom,
                "condition": "B_native", "harness": "tau2-bench native (tau2 run, *_lite task set)",
                "distraction_count": None, "simulation_seed_base": int(seed), "simulation_seed": sim.get("seed"),
                "tool_seed": None, "reward": ri.get("reward"),
                "eval_error": (info.get("error") or info.get("note")) if isinstance(info, dict) else None,
                "agent_error": None, "termination_reason": sim.get("termination_reason"),
                "tool_calls": tc_list(msgs, "tau2"),
                "tokens": {"agent_prompt": u(ag, "prompt_tokens"), "agent_completion": u(ag, "completion_tokens"),
                           "user_prompt": u(us, "prompt_tokens"), "user_completion": u(us, "completion_tokens")},
                "cost_usd": round((sim.get("agent_cost") or 0) + (sim.get("user_cost") or 0), 6),
                "duration_s": sim.get("duration"),
                "source_file": os.path.relpath(f, ROOT),
            })
    return recs


if __name__ == "__main__":
    import sys
    recs = framework_records() + native_records()
    if len(sys.argv) > 1 and sys.argv[1] == "--rebuild-to":
        # replay check: write a fresh full export elsewhere instead of appending
        with open(sys.argv[2], "w") as fh:
            for r in recs:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        print("rebuilt", len(recs), "->", sys.argv[2])
        raise SystemExit(0)
    path = os.path.join(R, "episodes.jsonl")
    # append-only: keep existing records untouched, add episodes not yet present
    key = lambda r: (r["condition"], r["simulation_seed_base"], r["task_index"])  # noqa: E731
    old = [json.loads(l) for l in open(path)] if os.path.exists(path) else []
    have = {key(r) for r in old}
    new = [r for r in recs if key(r) not in have]
    with open(path, "a") as fh:
        for r in new:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("appended", len(new))
    recs = old + new
    import collections
    c = collections.Counter((r["condition"], r["simulation_seed_base"]) for r in recs)
    print(len(recs), dict(c))
    tot = sum(e["cost"] for e in LEDGER)
    print("ledger cumulative $%.4f" % tot)
