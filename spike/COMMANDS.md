# Exact commands used in the spike (2026-12-11)

All paths relative to `<REPO>`.

```bash
# 1. Clone (no submodules exist; benchmarks are vendored in-tree)
git clone https://github.com/cxcscmu/General-AgentBench vendor/General-AgentBench
git -C vendor/General-AgentBench rev-parse HEAD   # 35f5c027c31ddcb3366b28674c6cb2957460c0e2

# 2. tau2 domain data is gitignored in General-AgentBench -> take it from upstream tau2-bench
git clone --filter=blob:none --no-checkout https://github.com/sierra-research/tau2-bench vendor/tau2-bench-upstream
git -C vendor/tau2-bench-upstream sparse-checkout set --no-cone 'data/tau2/domains/retail/*' 'data/tau2/domains/airline/*' 'data/tau2/domains/telecom/*' 'data/tau2/user_simulator/*'
git -C vendor/tau2-bench-upstream checkout c5b2d228d850c59b749b93cf32c4745d3aa53967   # last v0.2.1-dev before tau3 1.0.0 changed tasks

# 3. Env (uv instead of conda env "one")
uv venv --python 3.11 .venv
VIRTUAL_ENV=$PWD/.venv uv pip install -e vendor/General-AgentBench/benchmarks/tau2-bench -r vendor/General-AgentBench/general_agent/requirements.txt python-dotenv
VIRTUAL_ENV=$PWD/.venv uv pip install "mcp[cli]>=1.0,<2"          # repo code uses mcp.server.fastmcp (removed in mcp 2.x)
echo "mcp<2" > constraints.txt
VIRTUAL_ENV=$PWD/.venv uv pip install -r vendor/General-AgentBench/benchmarks/mcp-bench/mcp_servers/requirements.txt -c constraints.txt
# NOT run: general_agent `pip install -e .` (hatchling build fails: no package dir), mcp-bench install.sh (sudo / curl|sh / global npm)

# 4. Tool pool listing (no LLM calls)
cd vendor/General-AgentBench/general_agent
PATH=$ROOT/.venv/bin:$PATH TAU2_DATA_DIR=$ROOT/vendor/tau2-bench-upstream/data SERVER_TIMEOUT=45 \
  python $ROOT/spike/list_tools.py $ROOT/spike/tool_pool.json > $ROOT/spike/list_tools.log 2>&1
cd -

# 5. Episodes (retail task id "0"), each wrapped by scripts/guard_run.py (cost cap $4.50 cumulative)
bash spike/run_spike.sh baseline     # --distraction-count 0
bash spike/run_spike.sh general100   # --distraction-count 100  (setting of the paper's GPT-OSS tau2 traces)
bash spike/run_spike.sh generalall   # --distraction-count all  (all loaded tools)

# 6. Offline analysis
.venv/bin/python -I spike/summarize_runs.py baseline general100 generalall
python3 -I spike/analyze_official_traces.py vendor/General-AgentBench/general_agent/traces/baseline/tau2bench_OpenAI-oss-120B_distraction_100 spike/official_traces_gptoss_tau2_d100.json
```

Effective run.py invocation inside `run_spike.sh` (cwd = `vendor/General-AgentBench/general_agent`):

```bash
python $ROOT/scripts/guard_run.py --benchmark tau2 --task-file $ROOT/spike/tasks/tau2_retail_0.json \
  --model huggingface/openai/gpt-oss-120b --user-model huggingface/openai/gpt-oss-120b --use-litellm \
  --temperature 0.7 --user-temperature 0.0 --distraction-count <0|100|all> \
  --output-dir $ROOT/spike/runs/<label> --task-timeout 1800 --log-level INFO --no-resume
```
