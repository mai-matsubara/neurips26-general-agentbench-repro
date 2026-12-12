"""Offline re-score + tool-use analysis of the official GPT-OSS-120B tau2 traces
shipped in General-AgentBench (general_agent/traces/baseline/...distraction_100).

No LLM calls. Usage:
    python -I spike/analyze_official_traces.py <trace_dir> <out.json>
"""
import collections
import glob
import json
import os
import sys

DOMAIN_PREFIX = {"retail": "retail_", "airline": "airline_", "telecom": "telecom_"}


def tool_calls(messages):
    for i, m in enumerate(messages):
        for tc in (m.get("tool_calls") or []):
            name = tc.get("name") or tc.get("function", {}).get("name")
            args = tc.get("arguments") or tc.get("function", {}).get("arguments")
            yield i, name, args


def main(trace_dir, out_path):
    per_dom = collections.defaultdict(list)
    rows = []
    for f in sorted(glob.glob(os.path.join(trace_dir, "evaluations", "*.json"))):
        ev = json.load(open(f))
        dom = os.path.basename(f).split("_")[1]
        reward = (ev.get("reward_info") or {}).get("reward") or 0.0
        per_dom[dom].append(reward)
        tf = os.path.join(trace_dir, "traces", os.path.basename(f))
        calls, off = [], []
        if os.path.exists(tf):
            tr = json.load(open(tf))["trace"]
            for i, name, args in tool_calls(tr["messages"]):
                calls.append(name)
                # tau2 telecom user-device tools have no prefix; flag only foreign-server tools
                if "__" in (name or ""):
                    off.append({"msg_idx": i, "name": name, "args": args})
        rows.append({"domain": dom, "task_id": ev.get("task_id"), "reward": reward,
                     "termination": ev.get("termination_reason"), "duration_s": ev.get("duration"),
                     "n_tool_calls": len(calls), "foreign_tool_calls": off})
    allr = [r for v in per_dom.values() for r in v]
    summary = {
        "n_tasks": len(allr),
        "avg_reward_pct": round(100 * sum(allr) / max(1, len(allr)), 2),
        "per_domain": {d: {"n": len(v), "avg_pct": round(100 * sum(v) / len(v), 1)} for d, v in per_dom.items()},
        "n_tasks_with_foreign_tool_calls": sum(1 for r in rows if r["foreign_tool_calls"]),
        "tasks": rows,
    }
    json.dump(summary, open(out_path, "w"), indent=1)
    print(json.dumps({k: v for k, v in summary.items() if k != "tasks"}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
