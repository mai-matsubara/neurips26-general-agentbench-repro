"""Build space/data.json for the explainer Space from saved results. No network, no API.

  python3 -I scripts/make_space_data.py
"""
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(ROOT, "results")
EP = [json.loads(l) for l in open(os.path.join(R, "episodes.jsonl"))]
A = json.load(open(os.path.join(R, "analysis.json")))
F = json.load(open(os.path.join(R, "analysis_fix.json")))
BENCH = json.load(open(os.path.join(ROOT, "vendor/General-AgentBench/general_agent/data/tau2bench_benchmark.json")))
SECRET = re.compile(r"hf_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|[\w.+-]+@(?!example\.com)[\w-]+\.[\w.]+|/Users/[^/\s\"]+")


def clean(s, n):
    s = re.sub(r"\s+", " ", str(s)).strip()
    s = SECRET.sub("[redacted]", s)
    return s if len(s) <= n else s[: n - 1] + "…"


def counts(cond, seeds=(300, 301, 302)):
    out = {}
    for dom in ("all", "retail", "airline", "telecom"):
        rs = [e["reward"] for e in EP if e["condition"] == cond and e["simulation_seed_base"] in seeds
              and (dom == "all" or e["domain"] == dom)]
        out[dom] = {"k": int(sum(r >= 1.0 for r in rs)), "n": len(rs),
                    "pct": round(100 * sum(r >= 1.0 for r in rs) / len(rs), 1) if rs else None}
    return out


def short_args(a):
    if isinstance(a, str):
        try:
            a = json.loads(a)
        except Exception:
            return clean(a, 70)
    if isinstance(a, dict):
        return clean(", ".join(f"{k}={json.dumps(v, ensure_ascii=False)}" for k, v in a.items()), 90)
    return clean(json.dumps(a, ensure_ascii=False), 90)


def outcome(text):
    t = str(text or "")
    try:
        j = json.loads(t)
        if isinstance(j, dict):
            keys = list(j)[:4]
            return clean("returned {" + ", ".join(keys) + (", …" if len(j) > 4 else "") + "}", 90)
        if isinstance(j, list):
            return f"returned a list of {len(j)} items"
    except Exception:
        pass
    return clean(t, 90)


def native_steps(seed, dom, task_id):
    data = json.load(open(os.path.join(R, f"tau2_data_overlay/simulations/native_seed{seed}_{dom}.json")))
    sim = next(s for s in data["simulations"] if s["task_id"] == task_id)
    steps, pending = [], {}
    for m in sim["messages"]:
        if m["role"] == "assistant" and m.get("tool_calls"):
            for tc in m["tool_calls"]:
                st = {"tool": tc["name"], "args": short_args(tc["arguments"]), "outcome": ""}
                pending[tc["id"]] = st
                steps.append(st)
        elif m["role"] == "tool" and m.get("id") in pending:
            pending[m["id"]]["outcome"] = ("Error: " if m.get("error") else "") + outcome(m.get("content"))
    return steps, sim.get("termination_reason")


def framework_steps(cond_dir, dom, task_id):
    f = glob.glob(os.path.join(R, "raw", cond_dir, "evaluations", f"tau2_{dom}_{task_id}_*.json"))[0]
    ev = json.load(open(f))
    steps, pending = [], {}
    for m in ev["messages"]:
        if m["role"] == "assistant" and m.get("tool_calls"):
            for tc in m["tool_calls"]:
                fn = tc.get("function", tc)
                name = fn["name"]
                st = {"tool": name[len(dom) + 1:] if name.startswith(dom + "_") else name,
                      "args": short_args(fn.get("arguments")), "outcome": "",
                      "distractor": not name.startswith(dom + "_")}
                pending[tc["id"]] = st
                steps.append(st)
        elif m["role"] == "tool" and m.get("tool_call_id") in pending:
            pending[m["tool_call_id"]]["outcome"] = outcome(m.get("content"))
    return steps, ev.get("termination_reason")


def reward(cond, seed, idx):
    return next(e["reward"] for e in EP if e["condition"] == cond and e["simulation_seed_base"] == seed
                and e["task_index"] == idx)


def first_divergence(a, b):
    for i, (x, y) in enumerate(zip(a, b)):
        if (x["tool"], x["args"]) != (y["tool"], y["args"]):
            return i
    return min(len(a), len(b)) if len(a) != len(b) else None


EXAMPLES = [
    {"key": "retail-0", "idx": 30, "seed": 300, "g_dir": "g100_seed300", "g_cond": "G100_framework",
     "note": "Same customer, same order. With only its own tools the agent looks the user up first, then the order "
             "(with the '#'), and completes the exchange. With +100 extra tools it queries the order straight away "
             "without the '#' and gets 'Order not found'. It recovers, but its exchange calls then fail because of the "
             "schema bug (item_ids sent as objects)."},
    {"key": "airline-0", "idx": 20, "seed": 300, "g_dir": "g100_seed300", "g_cond": "G100_framework",
     "note": "A cancellation the airline policy does not allow. With only its own tools the agent reads the "
             "reservation first and hands the case to a human. With +100 extra tools its very first action is "
             "cancel_reservation, with no check, which breaks the policy. No distractor tool is called here. In the "
             "General setting the agent has more tools and also a generic multi-domain prompt, and that changes its "
             "behaviour, not only which tool it picks."},
    {"key": "retail-14", "idx": 35, "seed": 300, "g_dir": "g100_seed300", "g_cond": "G100_framework",
     "bug": True,
     "note": "Side finding (schema bug): the framework tells the model that item_ids is a list of objects, so "
             "GPT-OSS sends [{\"item_id\": ...}] instead of [\"...\"] and every exchange call is rejected. "
             "After fixing the schema this task succeeds with +100 tools too (seed 300)."},
]
trajs = []
for ex in EXAMPLES:
    b = BENCH[ex["idx"]]
    dom, tid = b["domain"], str(b["task"]["id"])
    bs, bterm = native_steps(ex["seed"], dom, tid)
    gs, gterm = framework_steps(ex["g_dir"], dom, tid)
    k = 5
    div = first_divergence(bs, gs)
    trajs.append({
        "key": ex["key"], "domain": dom, "task_id": tid, "seed": ex["seed"], "bug_example": bool(ex.get("bug")),
        "request": clean(b["task"]["user_scenario"]["instructions"]["reason_for_call"], 220),
        "note": ex["note"],
        "needs_only": {"label": "native tau2 harness, domain tools only", "reward": reward("B_native", ex["seed"], ex["idx"]),
                       "n_tool_calls": len(bs), "termination": bterm, "steps": bs[:k]},
        "plus_100": {"label": "General AgentBench, +100 distractor tools", "reward": reward(ex["g_cond"], ex["seed"], ex["idx"]),
                     "n_tool_calls": len(gs), "termination": gterm, "steps": gs[:k]},
        "first_divergence_step": div,
    })

data = {
    "claim": "GPT-OSS-120B on Tau2-Bench: 63.0 -> 26.0 when the agent must pick from a large shared tool pool (Table 2, arXiv 2602.18998)",
    "verdict": "verified",
    "success": {
        "needs_only": {"paper": {"pct": 63.0, "std": 5.12, "n_tasks": 50, "runs": 3},
                       "ours": {**counts("B_native"), "std": A["conditions"]["B_native"]["all"]["std"], "n_tasks": 20, "runs": 3}},
        "plus_100": {"paper": {"pct": 26.0, "std": 1.32, "n_tasks": 50, "runs": 3},
                     "ours": {**counts("G100_framework"), "std": A["conditions"]["G100_framework"]["all"]["std"], "n_tasks": 20, "runs": 3}},
    },
    "schema_bug": {
        "seed300_n20": {k: F["seed300"][k]["all"] for k in F["seed300"]},
        "malformed_item_ids_calls": {"bugged_framework": "~98%", "fixed_framework": "0%", "native": "0%",
                                     "official_gpt_oss_traces": "10/10", "official_gemini_traces": "0/12"},
    },
    "trajectories": trajs,
    "links": {"repo": "https://huggingface.co/spaces/mai-kurosawa/neurips26-general-agentbench-repro/tree/main", "logs": "https://huggingface.co/spaces/mai-kurosawa/neurips26-general-agentbench-repro/tree/main/results/logs", "trace_dataset": "https://huggingface.co/datasets/mai-kurosawa/neurips26-general-agentbench-agent-trace",
              "paper": "https://arxiv.org/abs/2602.18998"},
}
os.makedirs(os.path.join(ROOT, "space"), exist_ok=True)
json.dump(data, open(os.path.join(ROOT, "space", "data.json"), "w"), indent=1, ensure_ascii=False)
# same data as a script so index.html also works when opened from disk (file://)
open(os.path.join(ROOT, "space", "data.js"), "w").write(
    "window.DATA = " + json.dumps(data, ensure_ascii=False) + ";\n")
print("wrote space/data.json and space/data.js")
