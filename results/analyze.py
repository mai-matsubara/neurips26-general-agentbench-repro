"""Aggregate results/episodes.jsonl -> results/analysis.json (no LLM calls).

- mean ± std (std over the 3 run-level means, like the paper's n=3) per condition, per domain
- denominators: expected / present / eval-errored episodes (missing or errored count as reward 0)
- paired per-task comparison B vs G (task-level mean over runs; sign counts; exact sign test)
- official G100 traces on the same task subset (single run, as shipped)
- first divergence candidates (same seed, B reward 1 and G reward 0)
"""
import collections
import json
import math
import os
import statistics as st

R = os.path.dirname(os.path.abspath(__file__))
SEL = json.load(open(os.path.join(R, "task_selection.json")))
SUBSET = SEL["subset20_indices"]
SEEDS = [300, 301, 302]
EP = [json.loads(l) for l in open(os.path.join(R, "episodes.jsonl"))]
CONDS = sorted({e["condition"] for e in EP})
I2T = {int(k): v for k, v in SEL["index_to_task"].items()}


def grid(cond):
    """{(idx, seed): record} restricted to subset & seeds."""
    g = {}
    for e in EP:
        if e["condition"] == cond and e["task_index"] in SUBSET and e["simulation_seed_base"] in SEEDS:
            g[(e["task_index"], e["simulation_seed_base"])] = e
    return g


def rew(e):
    return float(e["reward"]) if e and e.get("reward") is not None else 0.0


def summarize(cond):
    g = grid(cond)
    out = {"expected": len(SUBSET) * len(SEEDS), "present": len(g),
           "eval_errors": sum(1 for e in g.values() if e.get("eval_error")),
           "agent_errors": sum(1 for e in g.values() if e.get("agent_error")),
           "cost_usd": round(sum(e["cost_usd"] for e in g.values()), 4)}
    for dom in ["all", "retail", "airline", "telecom"]:
        idxs = [i for i in SUBSET if dom == "all" or I2T[i][0] == dom]
        run_means = []
        for s in SEEDS:
            run_means.append(100 * sum(rew(g.get((i, s))) for i in idxs) / len(idxs))
        out[dom] = {"n_tasks": len(idxs), "run_means": [round(x, 1) for x in run_means],
                    "mean": round(st.mean(run_means), 2),
                    "std": round(st.stdev(run_means), 2) if len(run_means) > 1 else None}
    return out


def sign_test(n_pos, n_neg):
    n = n_pos + n_neg
    if n == 0:
        return None
    k = min(n_pos, n_neg)
    p = sum(math.comb(n, i) for i in range(0, k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def paired(cb, cg):
    gb, gg = grid(cb), grid(cg)
    rows, pos, neg, tie = [], 0, 0, 0
    for i in SUBSET:
        b = st.mean(rew(gb.get((i, s))) for s in SEEDS)
        g = st.mean(rew(gg.get((i, s))) for s in SEEDS)
        rows.append({"task_index": i, "domain": I2T[i][0], "task_id": I2T[i][1], "B": round(b, 3), "G": round(g, 3)})
        pos += b > g
        neg += b < g
        tie += b == g
    return {"B": cb, "G": cg, "B_better": pos, "G_better": neg, "ties": tie,
            "sign_test_p_two_sided": sign_test(pos, neg), "per_task": rows}


def first_div(a, b):
    for k, (x, y) in enumerate(zip(a, b)):
        if x["name"] != y["name"] or x["arguments"] != y["arguments"]:
            return k, x, y
    if len(a) != len(b):
        k = min(len(a), len(b))
        return k, (a[k] if k < len(a) else None), (b[k] if k < len(b) else None)
    return None


def strip(name):
    for p in ("retail_", "airline_", "telecom_"):
        if name and name.startswith(p):
            return name[len(p):], p[:-1]
    return name, None


def divergences(cb, cg):
    gb, gg = grid(cb), grid(cg)
    cands = []
    for i in SUBSET:
        for s in SEEDS:
            b, g = gb.get((i, s)), gg.get((i, s))
            if not b or not g or rew(b) != 1.0 or rew(g) != 0.0:
                continue
            # compare agent tool calls only, with the framework's domain prefix stripped
            ta = [{"name": strip(t["name"])[0], "arguments": t["arguments"]} for t in b["tool_calls"] if t["requestor"] == "assistant"]
            tb = [{"name": t["name"], "arguments": t["arguments"]} for t in g["tool_calls"] if t["requestor"] == "assistant"]
            tb_cmp = [{"name": strip(t["name"])[0], "arguments": t["arguments"]} for t in tb]
            d = first_div(ta, tb_cmp)
            if d is None:
                continue
            k, x, y = d
            gy = tb[k] if k < len(tb) else None
            foreign = gy and (strip(gy["name"])[1] not in (None, I2T[i][0]) or "__" in (gy["name"] or ""))
            cands.append({"task_index": i, "domain": I2T[i][0], "task_id": I2T[i][1], "seed": s, "step": k,
                          "B_call": x, "G_call": gy, "G_foreign_tool": bool(foreign),
                          "G_eval_error": (g.get("eval_error") or "")[:200] or None})
    return cands


def official_subset():
    o = json.load(open(os.path.join(R, "official_g100_rescore.json")))
    m = {}
    for r in o["rows"]:
        for i, (d, t) in I2T.items():
            if d == r["domain"] and t == r["task_id"]:
                m[i] = r
    sub = [m[i] for i in SUBSET if i in m]
    return {"n": len(sub), "mean_stored": round(100 * sum(r["stored_reward"] or 0 for r in sub) / len(sub), 1),
            "mean_lenient": round(100 * sum(r["lenient"]["reward"] for r in sub) / len(sub), 1),
            "n_eval_errors": sum(1 for r in sub if r["stored_error"]),
            "all50_stored": round(100 * o["stored_mean"], 1), "all50_lenient": round(100 * o["lenient_mean"], 1)}


if __name__ == "__main__":
    out = {"subset20": SUBSET, "seeds": SEEDS, "conditions": {c: summarize(c) for c in CONDS},
           "official_g100_traces": official_subset()}
    if "B_native" in CONDS and "G100_framework" in CONDS:
        out["paired_native_vs_g100"] = paired("B_native", "G100_framework")
        out["divergences_native_vs_g100"] = divergences("B_native", "G100_framework")
    if "B_framework_d0" in CONDS and "G100_framework" in CONDS:
        out["paired_fw0_vs_g100"] = paired("B_framework_d0", "G100_framework")
        out["divergences_fw0_vs_g100"] = divergences("B_framework_d0", "G100_framework")
    if "B_native" in CONDS and "B_framework_d0" in CONDS:
        out["paired_native_vs_fw0"] = paired("B_native", "B_framework_d0")
    # eval-error rates per condition with lenient-style breakdown
    json.dump(out, open(os.path.join(R, "analysis.json"), "w"), indent=1, ensure_ascii=False, default=str)
    for c, v in out["conditions"].items():
        print(c, {k: v[k] for k in ("expected", "present", "eval_errors", "cost_usd")},
              {d: (v[d]["mean"], v[d]["std"]) for d in ("all", "retail", "airline", "telecom")})
    print("official", out["official_g100_traces"])
    for k in [k for k in out if k.startswith("paired")]:
        p = out[k]
        print(k, p["B_better"], p["G_better"], p["ties"], p["sign_test_p_two_sided"])
    print("divergence candidates:", len(out.get("divergences_native_vs_g100", [])), len(out.get("divergences_fw0_vs_g100", [])))
