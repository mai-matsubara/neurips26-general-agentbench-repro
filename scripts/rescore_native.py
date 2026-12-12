"""Offline re-scoring of native tau2 runs (results/tau2_data_overlay/simulations/*.json).

Re-runs tau2's own evaluate_simulation on every saved simulation and compares the result
with the stored reward. No LLM / API calls: if a task's reward basis needs an NL-assertion
judge, that episode is reported as "skipped_needs_llm" instead of calling a model.

  TAU2_DATA_DIR=results/tau2_data_overlay .venv/bin/python -I scripts/rescore_native.py <out.json>
"""
import glob
import json
import os
import sys
from pathlib import Path

from loguru import logger

logger.remove()
logger.add(sys.stderr, level="ERROR")

from tau2.data_model.simulation import Results  # noqa: E402
from tau2.data_model.tasks import Task  # noqa: E402
from tau2.evaluator.evaluator import EvaluationType, evaluate_simulation  # noqa: E402

root = Path(os.environ["TAU2_DATA_DIR"]) / "simulations"
rows = []
for f in sorted(glob.glob(str(root / "native_seed*_*.json"))):
    dom = Path(f).stem.split("_")[-1]
    res = Results.load(Path(f))
    tasks = {t.id: t for t in res.tasks}
    lite = Path(os.environ["TAU2_DATA_DIR"]) / "tau2" / "domains" / dom / "tasks_lite.json"
    for t in json.load(open(lite)):
        tasks.setdefault(str(t["id"]), Task.model_validate(t))
    for sim in res.simulations:
        task = tasks[sim.task_id]
        stored = sim.reward_info.reward if sim.reward_info else None
        crit = task.evaluation_criteria
        basis = [str(b) for b in (crit.reward_basis or [])] if crit else []
        if any("NL_ASSERTION" in b for b in basis):
            rows.append({"file": os.path.basename(f), "task_id": task.id, "stored": stored,
                         "rescored": None, "status": "skipped_needs_llm"})
            continue
        try:
            ri = evaluate_simulation(simulation=sim, task=task, evaluation_type=EvaluationType.ALL,
                                     solo_mode=False, domain=dom)
            r, st = ri.reward, "ok"
        except Exception as e:  # noqa: BLE001
            r, st = 0.0, "eval_error:" + type(e).__name__
        rows.append({"file": os.path.basename(f), "task_id": task.id, "stored": stored,
                     "rescored": r, "status": st})
ok = [x for x in rows if x["rescored"] is not None]
out = {"n": len(rows), "n_rescored": len(ok),
       "matches_stored": sum(abs((x["stored"] or 0) - x["rescored"]) < 1e-9 for x in ok),
       "rows": rows}
json.dump(out, open(sys.argv[1], "w"), indent=1)
print({k: v for k, v in out.items() if k != "rows"})
