#!/usr/bin/env bash
# One-time setup: fetch the pinned upstream code and data, build the Python env, and build
# the patched copy used by the "*_fixed" conditions. Needs network once; no API keys, no cost.
#   bash scripts/setup.sh
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

GAB_URL="https://github.com/cxcscmu/General-AgentBench"
GAB_SHA="35f5c027c31ddcb3366b28674c6cb2957460c0e2"
TAU2_URL="https://github.com/sierra-research/tau2-bench"
TAU2_SHA="c5b2d228d850c59b749b93cf32c4745d3aa53967"   # last v0.2.1-dev data before tau3 changed the tasks

mkdir -p vendor

# 1. General AgentBench at the pinned commit (no submodules; benchmarks are vendored in-tree)
if [[ ! -d vendor/General-AgentBench/.git ]]; then
  git clone "$GAB_URL" vendor/General-AgentBench
fi
git -C vendor/General-AgentBench checkout -q "$GAB_SHA"
[[ "$(git -C vendor/General-AgentBench rev-parse HEAD)" == "$GAB_SHA" ]]

# 2. tau2 domain data (gitignored in General AgentBench) from upstream tau2-bench, data only
if [[ ! -d vendor/tau2-bench-upstream/.git ]]; then
  git clone --filter=blob:none --no-checkout "$TAU2_URL" vendor/tau2-bench-upstream
  git -C vendor/tau2-bench-upstream sparse-checkout set --no-cone \
    'data/tau2/domains/retail/*' 'data/tau2/domains/airline/*' \
    'data/tau2/domains/telecom/*' 'data/tau2/user_simulator/*'
fi
git -C vendor/tau2-bench-upstream checkout -q "$TAU2_SHA"
[[ "$(git -C vendor/tau2-bench-upstream rev-parse HEAD)" == "$TAU2_SHA" ]]

# 3. Python env, exactly as locked (Python 3.11; tau2 installed editable from the vendor tree)
uv sync --frozen

# 4. tau2 data overlay: upstream files via relative symlinks + our reconstructed tasks_lite.json
#    (the paper's 50-task lite split, rebuilt from general_agent/data/tau2bench_benchmark.json)
for d in retail airline telecom; do
  dst="results/tau2_data_overlay/tau2/domains/$d"
  mkdir -p "$dst"
  for f in vendor/tau2-bench-upstream/data/tau2/domains/$d/*; do
    b="$(basename "$f")"
    [[ "$b" == "tasks_lite.json" ]] && continue
    ln -sfn "../../../../../vendor/tau2-bench-upstream/data/tau2/domains/$d/$b" "$dst/$b"
  done
done
ln -sfn "../../../vendor/tau2-bench-upstream/data/tau2/user_simulator" results/tau2_data_overlay/tau2/user_simulator

# 5. Patched copy of general_agent for the schema-fix conditions (vendor tree stays untouched)
PT=results/patched_tree/General-AgentBench
mkdir -p "$PT"
rsync -a --delete --exclude traces --exclude results --exclude logs --exclude __pycache__ \
  --exclude serper_error_log.txt \
  vendor/General-AgentBench/general_agent/ "$PT/general_agent/"
ln -sfn ../../../vendor/General-AgentBench/benchmarks "$PT/benchmarks"
( cd "$PT/general_agent" && patch -p4 -s < "$ROOT/results/patches/tau2_schema_fix.patch" )

echo "setup done: General-AgentBench@${GAB_SHA:0:7}, tau2 data@${TAU2_SHA:0:7}, patched tree built"
