"""Count tau2 retail calls whose `item_ids` / `new_item_ids` are not a list of strings.
No LLM / API calls. Works on the official traces shipped with General-AgentBench and on
our own outputs.

  python3 -I results/falsification/scan_malformed_calls.py \
      vendor/General-AgentBench/general_agent/traces/baseline/tau2bench_OpenAI-oss-120B_distraction_100/evaluations
  python3 -I results/falsification/scan_malformed_calls.py --episodes results/episodes.jsonl
"""
import collections
import glob
import json
import os
import sys

KEYS = ("item_ids", "new_item_ids")


def bad_args(args):
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except Exception:
            return None
    if not isinstance(args, dict):
        return None
    hits = [k for k in KEYS if k in args]
    if not hits:
        return None
    return any(not isinstance(x, str) for k in hits for x in (args[k] or []))


def scan_eval_dir(d):
    n = b = tasks = tasks_bad = 0
    example = None
    for f in sorted(glob.glob(os.path.join(d, "*retail*.json"))):
        ev = json.load(open(f))
        tb = False
        for m in ev.get("messages", []):
            for tc in m.get("tool_calls") or []:
                fn = tc.get("function", {})
                r = bad_args(tc.get("arguments") or fn.get("arguments"))
                if r is None:
                    continue
                n += 1
                if r:
                    b += 1
                    tb = True
                    example = example or {"file": os.path.basename(f), "name": tc.get("name") or fn.get("name"),
                                           "arguments": tc.get("arguments") or fn.get("arguments")}
        tasks += 1
        tasks_bad += tb
    print(json.dumps({"dir": d, "retail_episodes": tasks, "episodes_with_malformed": tasks_bad,
                      "item_id_calls": n, "malformed_calls": b, "example": example}, indent=1)[:1500])


def scan_episodes(path):
    agg = collections.defaultdict(lambda: [0, 0])
    for line in open(path):
        e = json.loads(line)
        for t in e["tool_calls"]:
            r = bad_args(t["arguments"])
            if r is None:
                continue
            agg[e["condition"]][0] += 1
            agg[e["condition"]][1] += bool(r)
    for c, (n, b) in sorted(agg.items()):
        print(f"{c:28s} item_id calls={n:4d} malformed={b:4d} ({100 * b / max(1, n):.0f}%)")


if __name__ == "__main__":
    if sys.argv[1] == "--episodes":
        scan_episodes(sys.argv[2])
    else:
        scan_eval_dir(sys.argv[1])
