"""Load every General-AgentBench MCP server (no LLM calls) and dump the tool pool.

Run from vendor/General-AgentBench/general_agent:
    python /abs/path/spike/list_tools.py /abs/path/spike/tool_pool.json
"""
import asyncio
import json
import os
import sys
import time

sys.path.insert(0, os.getcwd())
# Reuse the guard's secret scrubbing for server subprocesses.
sys.argv_saved = list(sys.argv)
from importlib.machinery import SourceFileLoader  # noqa: E402

guard = SourceFileLoader("guard_run", os.path.join(os.path.dirname(os.path.abspath(__file__)), "guard_run.py")).load_module()
guard._patch_host()

import run  # noqa: E402
from source.host import BenchmarkHost  # noqa: E402

TIMEOUT = float(os.environ.get("SERVER_TIMEOUT", "60"))


async def main(out_path):
    servers = run.get_all_servers()
    result = {"n_servers_configured": len(servers), "servers": {}}
    async with BenchmarkHost() as host:
        for name, cfg in servers.items():
            t0 = time.time()
            try:
                await asyncio.wait_for(host.create_clients_from_config({name: cfg}), TIMEOUT)
                tools = [t.name for t in host.clients[name].tools] if name in host.clients else []
                result["servers"][name] = {"ok": True, "n_tools": len(tools), "tools": tools,
                                           "secs": round(time.time() - t0, 1)}
            except (KeyboardInterrupt, SystemExit):
                raise
            except BaseException as e:  # noqa: BLE001
                if isinstance(e, asyncio.CancelledError):
                    task = asyncio.current_task()
                    if task is not None and hasattr(task, "uncancel"):
                        task.uncancel()
                result["servers"][name] = {"ok": False, "error": f"{type(e).__name__}: {str(e)[:200]}",
                                           "secs": round(time.time() - t0, 1)}
            print(name, result["servers"][name].get("n_tools", result["servers"][name].get("error")), flush=True)
        schema = host.get_tools_schema()
        result["n_tools_exposed_total"] = len(schema)
        result["n_internal_tools"] = len(getattr(host, "_internal_tools", []) or [])
    result["n_servers_ok"] = sum(1 for v in result["servers"].values() if v["ok"])
    with open(out_path, "w") as f:
        json.dump(result, f, indent=1)
    print("servers ok:", result["n_servers_ok"], "/", len(servers), "| tools exposed:", result["n_tools_exposed_total"])


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
