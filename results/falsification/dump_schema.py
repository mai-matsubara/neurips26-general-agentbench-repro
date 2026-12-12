"""Dump the tool schema that General AgentBench exposes to the agent for selected tau2
tools, next to tau2's native schema. No LLM / API calls.

Run with cwd = a general_agent directory (original vendor tree or the patched copy):
  cd vendor/General-AgentBench/general_agent
  TAU2_DATA_DIR=<data> python -I <this file> <out.json>
"""
import asyncio
import json
import os
import sys

sys.path.insert(0, os.getcwd())
from loguru import logger  # noqa: E402

logger.remove()
import run  # noqa: E402  (sets up tau2 import path)
from mcp.client.stdio import get_default_environment  # noqa: E402
from source.host import BenchmarkHost  # noqa: E402
from tau2.registry import registry  # noqa: E402

TOOLS = {"retail": ["exchange_delivered_order_items", "return_delivered_order_items"],
         "airline": ["book_reservation"]}


async def framework_schemas():
    out = {}
    async with BenchmarkHost() as host:
        for dom, names in TOOLS.items():
            srv = f"tau2-{dom}"
            cfg = dict(run.DEFAULT_SERVERS[srv])
            env = get_default_environment()
            env["TAU2_DATA_DIR"] = os.environ["TAU2_DATA_DIR"]
            cfg["env"] = env
            await host.create_clients_from_config({srv: cfg})
            for s in host.get_filtered_tools_schema([srv], 0, 0):
                f = s.get("function", s)
                for n in names:
                    if f["name"] == f"{dom}_{n}":
                        out[f["name"]] = f["parameters"]
    return out


def native_schemas():
    out = {}
    for dom, names in TOOLS.items():
        env = registry.get_env_constructor(dom)()
        for n in names:
            out[f"{dom}_{n}"] = env.tools.get_tools()[n].openai_schema["function"]["parameters"]
    return out


def item_type(params, key):
    p = params.get("properties", {}).get(key, {})
    if "anyOf" in p:  # Optional[...] wrapper
        p = next((x for x in p["anyOf"] if x.get("type") != "null"), p)
    return (p.get("items") or {}).get("type"), bool(p.get("description"))


if __name__ == "__main__":
    fw = asyncio.run(framework_schemas())
    nat = native_schemas()
    res = {"tree": os.getcwd().split("neurlps-hf-2026/")[-1], "framework": fw, "native": nat, "check": {}}
    for name in nat:
        for key in ("item_ids", "new_item_ids", "passengers"):
            if key in nat[name].get("properties", {}):
                res["check"][f"{name}.{key}"] = {"framework_items_type, has_description": item_type(fw.get(name, {}), key),
                                                 "native_items_type, has_description": item_type(nat[name], key)}
    json.dump(res, open(sys.argv[1], "w"), indent=1)
    for k, v in res["check"].items():
        print(k, v)
