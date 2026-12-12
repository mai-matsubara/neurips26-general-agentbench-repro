"""Summarize spike episodes: official reward, tool-call sequence, tokens, cost, wall time,
and first divergence between two conditions. No LLM calls.

Usage: python -I spike/summarize_runs.py baseline general100 [more labels...]
Writes spike/summary.json and spike/runs/<label>/tool_calls.json
"""
import glob
import json
import os
import sys

SPIKE = os.path.dirname(os.path.abspath(__file__))


def load_episode(label):
    d = os.path.join(SPIKE, "runs", label)
    ev_files = glob.glob(os.path.join(d, "evaluations", "*.json"))
    tr_files = glob.glob(os.path.join(d, "traces", "*.json"))
    ev = json.load(open(ev_files[0])) if ev_files else {}
    tr = json.load(open(tr_files[0])) if tr_files else {}
    trace = tr.get("trace", tr)
    msgs = ev.get("messages") or trace.get("messages") or []
    calls = []
    for i, m in enumerate(msgs):
        for tc in (m.get("tool_calls") or []):
            name = tc.get("name") or tc.get("function", {}).get("name")
            args = tc.get("arguments") or tc.get("function", {}).get("arguments")
            calls.append({"msg_idx": i, "name": name, "arguments": args})
    led = [json.loads(l) for l in open(os.path.join(SPIKE, "cost_ledger.jsonl"))
           if json.loads(l).get("label") == label] if os.path.exists(os.path.join(SPIKE, "cost_ledger.jsonl")) else []
    agg = lambda role, k: sum(e[k] for e in led if role in (None, e["role"]))  # noqa: E731
    wall = None
    log = os.path.join(d, "run.log")
    tools_total = active = None
    if os.path.exists(log):
        for line in open(log, errors="ignore"):
            if "[guard]" in line and "wall_time_s=" in line:
                wall = float(line.split("wall_time_s=")[1].split()[0])
            if "Total tools available:" in line:
                tools_total = int(line.split("Total tools available:")[1].split()[0])
            if "Set " in line and "active tools" in line:
                try:
                    active = int(line.split("Set ")[1].split()[0])
                except ValueError:
                    pass
    json.dump(calls, open(os.path.join(d, "tool_calls.json"), "w"), indent=1)
    return {
        "label": label,
        "task": f"{ev.get('task_id')}",
        "reward": (ev.get("reward_info") or {}).get("reward"),
        "reward_info": ev.get("reward_info"),
        "termination_reason": ev.get("termination_reason"),
        "episode_duration_s": ev.get("duration") or trace.get("duration"),
        "process_wall_time_s": wall,
        "tools_loaded_total": tools_total,
        "tools_exposed_to_agent": active if active is not None else tools_total,
        "n_tool_calls": len(calls),
        "llm_calls": {"agent": sum(1 for e in led if e["role"] == "agent"),
                      "user_sim": sum(1 for e in led if e["role"] == "user_sim")},
        "tokens": {r: {"prompt": agg(r, "prompt_tokens"), "completion": agg(r, "completion_tokens")}
                   for r in ("agent", "user_sim")},
        "cost_usd": {"agent": round(agg("agent", "cost"), 5), "user_sim": round(agg("user_sim", "cost"), 5),
                     "total": round(agg(None, "cost"), 5)},
        "cost_sources": sorted({e["cost_source"] for e in led}),
        "tool_calls": calls,
    }


def first_divergence(a, b):
    for i, (x, y) in enumerate(zip(a["tool_calls"], b["tool_calls"])):
        if x["name"] != y["name"] or x["arguments"] != y["arguments"]:
            return {"index": i, a["label"]: x, b["label"]: y}
    if len(a["tool_calls"]) != len(b["tool_calls"]):
        i = min(len(a["tool_calls"]), len(b["tool_calls"]))
        return {"index": i, "note": "one trajectory is a prefix of the other",
                a["label"]: a["tool_calls"][i] if i < len(a["tool_calls"]) else None,
                b["label"]: b["tool_calls"][i] if i < len(b["tool_calls"]) else None}
    return None


if __name__ == "__main__":
    labels = sys.argv[1:]
    eps = [load_episode(l) for l in labels]
    out = {"episodes": eps}
    if len(eps) >= 2:
        out["first_divergence"] = {f"{eps[0]['label']}_vs_{e['label']}": first_divergence(eps[0], e) for e in eps[1:]}
    json.dump(out, open(os.path.join(SPIKE, "summary.json"), "w"), indent=1)
    for e in eps:
        print({k: v for k, v in e.items() if k not in ("tool_calls", "reward_info")})
        print("  calls:", [c["name"] for c in e["tool_calls"]])
    print(json.dumps(out.get("first_divergence"), indent=1)[:2000])
