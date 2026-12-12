"""Schema-fix rerun analysis (seed 300 only, paired by task). No LLM calls.
Writes results/analysis_fix.json."""
import json
import math
import os

R = os.path.dirname(os.path.abspath(__file__))
SEL = json.load(open(os.path.join(R, "task_selection.json")))
SUB = SEL["subset20_indices"]
I2T = {int(k): v for k, v in SEL["index_to_task"].items()}
EP = [json.loads(l) for l in open(os.path.join(R, "episodes.jsonl"))]
CONDS = ["B_native", "B_framework_d0", "G100_framework", "B_framework_d0_fixed", "G100_framework_fixed"]


def get(cond, seed=300):
    return {e["task_index"]: e for e in EP if e["condition"] == cond and e["simulation_seed_base"] == seed}


def r(e):
    return float(e["reward"]) if e and e.get("reward") is not None else 0.0


def rate(cond, dom, seeds=(300,)):
    vals = []
    for s in seeds:
        g = get(cond, s)
        idx = [i for i in SUB if dom == "all" or I2T[i][0] == dom]
        vals.append(100 * sum(r(g.get(i)) for i in idx) / len(idx))
    return round(sum(vals) / len(vals), 1)


def wilson(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(100 * (c - h), 1), round(100 * (c + h), 1)]


def mcnemar(a, b):
    ga, gb = get(a), get(b)
    a_only = sum(1 for i in SUB if r(ga.get(i)) == 1 and r(gb.get(i)) == 0)
    b_only = sum(1 for i in SUB if r(ga.get(i)) == 0 and r(gb.get(i)) == 1)
    n = a_only + b_only
    p = None if n == 0 else min(1.0, 2 * sum(math.comb(n, k) for k in range(0, min(a_only, b_only) + 1)) / 2 ** n)
    both = sum(1 for i in SUB if r(ga.get(i)) == 1 and r(gb.get(i)) == 1)
    return {"A": a, "B": b, "A_only_success": a_only, "B_only_success": b_only, "both_success": both,
            "exact_mcnemar_p": p,
            "per_task": [(I2T[i][0], I2T[i][1][:40], r(ga.get(i)), r(gb.get(i))) for i in SUB]}


if __name__ == "__main__":
    out = {"seed300": {}, "three_run_mean": {}, "wilson95_seed300_all": {}, "paired_seed300": {}}
    for c in CONDS:
        out["seed300"][c] = {d: rate(c, d) for d in ("all", "retail", "airline", "telecom")}
        k = sum(r(get(c).get(i)) for i in SUB)
        out["wilson95_seed300_all"][c] = {"k": k, "n": len(SUB), "ci": wilson(k, len(SUB))}
        if c in ("B_native", "B_framework_d0", "G100_framework"):
            out["three_run_mean"][c] = {d: rate(c, d, (300, 301, 302)) for d in ("all", "retail", "airline", "telecom")}
        g = [e for e in EP if e["condition"] == c and e["simulation_seed_base"] == 300]
        out["seed300"][c]["cost_usd"] = round(sum(e["cost_usd"] for e in g), 4)
        out["seed300"][c]["eval_errors"] = sum(1 for e in g if e["eval_error"])
        out["seed300"][c]["mean_tool_calls"] = round(sum(len(e["tool_calls"]) for e in g) / max(1, len(g)), 1)
    for a, b in [("B_native", "B_framework_d0_fixed"), ("B_framework_d0_fixed", "G100_framework_fixed"),
                 ("G100_framework", "G100_framework_fixed"), ("B_framework_d0", "B_framework_d0_fixed"),
                 ("B_native", "G100_framework_fixed")]:
        out["paired_seed300"][f"{a}__vs__{b}"] = mcnemar(a, b)
    json.dump(out, open(os.path.join(R, "analysis_fix.json"), "w"), indent=1, ensure_ascii=False)
    for c, v in out["seed300"].items():
        print(f"{c:24s}", v, out["wilson95_seed300_all"][c]["ci"])
    print("3-run:", out["three_run_mean"])
    for k, v in out["paired_seed300"].items():
        print(k, {x: v[x] for x in ("A_only_success", "B_only_success", "both_success", "exact_mcnemar_p")})
