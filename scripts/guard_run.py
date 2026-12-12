"""Cost-guarded launcher for General-AgentBench run.py (spike only).

Usage (from vendor/General-AgentBench/general_agent):
    SPIKE_LABEL=baseline python /abs/path/spike/guard_run.py <run.py args...>

What it does, without modifying the vendored code:
  1. Registers a LiteLLM callback that appends every successful LLM call
     (tokens + provider-reported cost) to spike/cost_ledger.jsonl.
  2. Aborts the whole process (os._exit) once the cumulative cost across all
     ledger entries reaches SPIKE_COST_CAP (default 4.50 USD; hard cap is 5).
  3. Strips secrets (HF_TOKEN etc.) from the environment of every MCP server
     subprocess, so third-party servers never see the token.
  4. Runs run.py via runpy with the given argv.
Nothing here prints or stores secret values.
"""
from __future__ import annotations

import json
import os
import runpy
import sys
import threading
import time
from pathlib import Path

SPIKE_DIR = Path(__file__).resolve().parent.parent / "spike"  # the global cost ledger lives in spike/
LEDGER = SPIKE_DIR / "cost_ledger.jsonl"
CAP = float(os.environ.get("SPIKE_COST_CAP", "4.50"))
LABEL = os.environ.get("SPIKE_LABEL", "unlabeled")
# Fallback price if the provider does not report cost (conservative, USD / token)
PRICE_IN = float(os.environ.get("SPIKE_PRICE_IN", "0.15")) / 1e6
PRICE_OUT = float(os.environ.get("SPIKE_PRICE_OUT", "0.60")) / 1e6
SECRET_KEYS = {"HF_TOKEN", "HUGGINGFACE_API_KEY", "HUGGING_FACE_HUB_TOKEN",
               "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY",
               "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "SERPER_API_KEY"}

_lock = threading.Lock()
NATIVE = len(sys.argv) > 1 and sys.argv[1] == "--tau2-native"
CURRENT_TASK = [None]  # original index in data/tau2bench_benchmark.json (framework mode)
ORIG_INDICES = [int(x) for x in os.environ.get("SPIKE_ORIG_INDICES", "").split(",") if x.strip()]


def _ledger_total() -> float:
    total = 0.0
    if LEDGER.exists():
        for line in LEDGER.read_text().splitlines():
            try:
                total += float(json.loads(line).get("cost", 0.0))
            except Exception:
                pass
    return total


_total = _ledger_total()
if _total >= CAP:
    print(f"[guard] cumulative cost {_total:.4f} >= cap {CAP}; refusing to start", flush=True)
    sys.exit(3)
print(f"[guard] label={LABEL} start_cumulative_cost=${_total:.4f} cap=${CAP}", flush=True)


def _usage_get(usage, key, default=0):
    if usage is None:
        return default
    if isinstance(usage, dict):
        return usage.get(key, default)
    return getattr(usage, key, default)


def _record(kwargs, response_obj, start_time, end_time, mode: str):
    global _total
    usage = getattr(response_obj, "usage", None)
    pt = _usage_get(usage, "prompt_tokens", 0) or 0
    ct = _usage_get(usage, "completion_tokens", 0) or 0
    cost = _usage_get(usage, "cost", None)
    src = "provider_usage.cost"
    if cost is None:
        cost = kwargs.get("response_cost")
        src = "litellm.response_cost"
    if cost is None:
        cost = pt * PRICE_IN + ct * PRICE_OUT
        src = "fallback_price"
    try:
        dur = (end_time - start_time).total_seconds()
    except Exception:
        dur = None
    # sync completion() = tau2 user simulator; async acompletion() = agent
    role = "user_sim" if mode == "sync" else "agent"
    if NATIVE:
        role = "native_unsplit"
    entry = {"ts": time.time(), "label": LABEL, "role": role, "task_index": CURRENT_TASK[0],
             "model": kwargs.get("model"),
             "prompt_tokens": pt, "completion_tokens": ct, "cost": float(cost),
             "cost_source": src, "latency_s": dur}
    with _lock:
        with LEDGER.open("a") as f:
            f.write(json.dumps(entry) + "\n")
        # re-read the shared ledger so parallel processes enforce one global cap
        _total = _ledger_total()
        if _total >= CAP:
            print(f"[guard] COST CAP HIT: ${_total:.4f} >= ${CAP}. Aborting.", flush=True)
            os._exit(42)


import litellm  # noqa: E402
from litellm.integrations.custom_logger import CustomLogger  # noqa: E402


class _Guard(CustomLogger):
    def log_success_event(self, kwargs, response_obj, start_time, end_time):
        _record(kwargs, response_obj, start_time, end_time, "sync")

    async def async_log_success_event(self, kwargs, response_obj, start_time, end_time):
        _record(kwargs, response_obj, start_time, end_time, "async")


litellm.callbacks = [_Guard()]


def _patch_host():
    """Scrub secrets from MCP server subprocess environments."""
    from source import host as host_mod

    orig_create = host_mod.BenchmarkHost.create_client
    orig_http = host_mod.BenchmarkHost.create_http_client

    async def create_client(self, name, command, args=None, env=None, cwd=None, *a, **k):
        if env is None:
            # mcp default env is a safe subset (PATH, HOME, ...); add tau2 data dir.
            from mcp.client.stdio import get_default_environment
            env = get_default_environment()
            if os.environ.get("TAU2_DATA_DIR"):
                env["TAU2_DATA_DIR"] = os.environ["TAU2_DATA_DIR"]
        env = {kk: vv for kk, vv in env.items() if kk not in SECRET_KEYS}
        return await orig_create(self, name, command, args, env, cwd, *a, **k)

    async def create_http_client(self, *a, **k):
        saved = {kk: os.environ.pop(kk) for kk in list(os.environ) if kk in SECRET_KEYS}
        try:
            if isinstance(k.get("env"), dict):
                k["env"] = {kk: vv for kk, vv in k["env"].items() if kk not in SECRET_KEYS}
            return await orig_http(self, *a, **k)
        finally:
            os.environ.update(saved)

    host_mod.BenchmarkHost.create_client = create_client
    host_mod.BenchmarkHost.create_http_client = create_http_client

    # Keep the paper's distractor seed (= tool_seed(None->0) + index in the 50-task file)
    # when running a subset file: map local index -> original index.
    from source import agent as agent_mod
    orig_set = agent_mod.UniversalAgent.set_active_tools

    def set_active_tools(self, required_client_names, distraction_count=10, seed=None,
                         excluded_client_names=None):
        local = seed or 0
        orig = ORIG_INDICES[local] if ORIG_INDICES else local
        CURRENT_TASK[0] = orig
        return orig_set(self, required_client_names=required_client_names,
                        distraction_count=distraction_count, seed=orig,
                        excluded_client_names=excluded_client_names)

    agent_mod.UniversalAgent.set_active_tools = set_active_tools


def _patch_tau2_cost():
    """Native tau2: record provider-reported usage.cost on each message."""
    from tau2.utils import llm_utils

    def get_response_cost(response):
        c = _usage_get(getattr(response, "usage", None), "cost", None)
        if c is None:
            c = (getattr(response, "_hidden_params", {}) or {}).get("response_cost") or 0.0
        return float(c)

    llm_utils.get_response_cost = get_response_cost


if __name__ == "__main__":
    t0 = time.time()
    if NATIVE:
        _patch_tau2_cost()
        from tau2.cli import main as tau2_main
        sys.argv = ["tau2"] + sys.argv[2:]
        try:
            tau2_main()
        finally:
            print(f"[guard] label={LABEL} wall_time_s={time.time() - t0:.1f} "
                  f"end_cumulative_cost=${_total:.4f}", flush=True)
        sys.exit(0)
    sys.path.insert(0, os.getcwd())
    _patch_host()
    sys.argv = ["run.py"] + sys.argv[1:]
    try:
        runpy.run_path("run.py", run_name="__main__")
    finally:
        print(f"[guard] label={LABEL} wall_time_s={time.time() - t0:.1f} "
              f"end_cumulative_cost=${_total:.4f}", flush=True)
