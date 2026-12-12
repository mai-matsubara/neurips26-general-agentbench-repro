"""Offline re-scoring of saved tau2 evaluation files (General-AgentBench format).

No LLM calls (tau2 NL assertions are not part of the reward basis for these tasks;
if any task needs them the script reports it instead of calling an LLM).

Modes:
  strict  : tau2's own evaluate_simulation, unchanged (must reproduce stored rewards)
  lenient : identical, except Environment.set_state does not raise when a replayed
            tool response differs from the recorded one (it just replays the call).
            This isolates the "replay mismatch -> exception -> reward 0" artifact.

Usage (cwd = vendor/General-AgentBench/general_agent, TAU2_DATA_DIR set):
  python /abs/spike/rescore_tau2.py <dir-with-evaluations> <task_file.json> <out.json>
"""
import glob
import json
import os
import sys

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), "..", "benchmarks", "tau2-bench", "src"))

from loguru import logger  # noqa: E402

logger.remove()
logger.add(sys.stderr, level="ERROR")

from tau2.data_model.simulation import SimulationRun  # noqa: E402
from tau2.data_model.tasks import Task  # noqa: E402
from tau2.environment.environment import Environment  # noqa: E402
from tau2.evaluator.evaluator import EvaluationType, evaluate_simulation  # noqa: E402
from tau2.data_model.message import AssistantMessage, UserMessage, ToolMessage  # noqa: E402

_orig_set_state = Environment.set_state
MISMATCHES = []


def lenient_set_state(self, initialization_data, initialization_actions, message_history):
    if initialization_data is not None:
        if initialization_data.agent_data is not None:
            self.tools.update_db(initialization_data.agent_data)
        if initialization_data.user_data is not None:
            self.user_tools.update_db(initialization_data.user_data)
    if initialization_actions is not None:
        for action in initialization_actions:
            self.run_env_function_call(action)
    pending = {}
    for m in message_history:
        if isinstance(m, (AssistantMessage, UserMessage)) and m.is_tool_call():
            for tc in m.tool_calls:
                pending[tc.id] = tc
        elif isinstance(m, ToolMessage) and m.id in pending:
            tc = pending.pop(m.id)
            resp = self.get_response(tc)
            if str(resp.content) != str(m.content):
                MISMATCHES.append({"tool": tc.name, "args": tc.arguments,
                                   "replayed": str(resp.content)[:200], "recorded": str(m.content)[:200]})
    self.sync_tools()


from types import SimpleNamespace  # noqa: E402
from source.native_evaluators import Tau2Evaluator  # noqa: E402

_CONV = Tau2Evaluator()


def load_sim(ev, task, domain):
    """Rebuild the tau2 SimulationRun exactly as the framework does at eval time."""
    msgs = [SimpleNamespace(role=m.get("role"), content=m.get("content"),
                            tool_calls=m.get("tool_calls") or None,
                            tool_call_id=m.get("tool_call_id")) for m in ev["messages"]]
    trace = SimpleNamespace(messages=msgs, error=None, start_time=ev.get("start_time"),
                            end_time=ev.get("end_time"), duration=ev.get("duration") or 0.0)
    return _CONV.convert_trace_to_simulation(trace, task, domain)


def score(ev, task, domain, mode):
    Environment.set_state = lenient_set_state if mode == "lenient" else _orig_set_state
    try:
        ri = evaluate_simulation(simulation=load_sim(ev, task, domain), task=task, evaluation_type=EvaluationType.ALL,
                                 solo_mode=False, domain=domain)
        return {"reward": ri.reward, "error": None,
                "breakdown": {str(k): v for k, v in (ri.reward_breakdown or {}).items()}}
    except Exception as e:  # noqa: BLE001
        return {"reward": 0.0, "error": f"{type(e).__name__}: {str(e)[:300]}"}


def main(ev_dir, task_file, out_path):
    tasks = {(e["domain"], e["task"]["id"]): Task.model_validate(e["task"]) for e in json.load(open(task_file))}
    rows = []
    for f in sorted(glob.glob(os.path.join(ev_dir, "*.json"))):
        ev = json.load(open(f))
        domain = ev.get("domain") or os.path.basename(f).split("_")[1]
        task = tasks[(domain, ev["task_id"])]
        stored = (ev.get("reward_info") or {}).get("reward")
        n0 = len(MISMATCHES)
        s = score(ev, task, domain, "strict")
        l = score(ev, task, domain, "lenient")
        rows.append({"file": os.path.basename(f), "domain": domain, "task_id": ev["task_id"],
                     "stored_reward": stored, "stored_error": (ev.get("error") or "")[:200] or None,
                     "strict": s, "lenient": l, "mismatches": MISMATCHES[n0:]})
    n = len(rows)
    out = {
        "n": n,
        "stored_mean": sum((r["stored_reward"] or 0) for r in rows) / n,
        "strict_mean": sum(r["strict"]["reward"] for r in rows) / n,
        "lenient_mean": sum(r["lenient"]["reward"] for r in rows) / n,
        "strict_matches_stored": sum(abs((r["stored_reward"] or 0) - r["strict"]["reward"]) < 1e-9 for r in rows),
        "n_stored_eval_errors": sum(1 for r in rows if r["stored_error"]),
        "n_flipped_by_lenient": sum(1 for r in rows if r["lenient"]["reward"] > r["strict"]["reward"]),
        "rows": rows,
    }
    json.dump(out, open(out_path, "w"), indent=1, default=str)
    print({k: v for k, v in out.items() if k != "rows"})


if __name__ == "__main__":
    main(*sys.argv[1:4])
