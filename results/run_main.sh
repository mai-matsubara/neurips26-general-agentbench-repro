#!/usr/bin/env bash
# Main experiment runner (Tau2 x GPT-OSS-120B). Never echoes secrets.
#   bash results/run_main.sh native <seed> <comma-separated original indices>
#   bash results/run_main.sh g100   <seed> <comma-separated original indices>
#   bash results/run_main.sh fw0    <seed> <comma-separated original indices>   (optional auxiliary)
# Original indices refer to vendor/General-AgentBench/general_agent/data/tau2bench_benchmark.json.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COND="${1:?cond}"; SEED="${2:?seed}"; IDX="${3:?indices}"
MODEL="huggingface/openai/gpt-oss-120b"
set -a; . "$ROOT/.env"; set +a
export PATH="$ROOT/.venv/bin:$PATH"
export TAU2_DATA_DIR="$ROOT/results/tau2_data_overlay"
export SPIKE_COST_CAP="${SPIKE_COST_CAP:-8.90}"
BENCH="$ROOT/vendor/General-AgentBench/general_agent/data/tau2bench_benchmark.json"
mkdir -p "$ROOT/results/logs" "$ROOT/results/tasks"

if [[ "$COND" == "native" ]]; then
  export SPIKE_LABEL="native_seed${SEED}"
  cd "$ROOT/vendor/General-AgentBench/benchmarks/tau2-bench"
  for DOM in retail airline telecom; do
    IDS=$(python3 -I -c "
import json,sys
b=json.load(open('$BENCH')); want=[int(x) for x in '$IDX'.split(',')]
print(' '.join(json.dumps(b[i]['task']['id']) for i in want if b[i]['domain']=='$DOM'))")
    [[ -z "$IDS" ]] && continue
    eval "set -- $IDS"
    python "$ROOT/scripts/guard_run.py" --tau2-native run \
      --domain "$DOM" --task-set-name "${DOM}_lite" --task-ids "$@" \
      --agent-llm "$MODEL" --user-llm "$MODEL" \
      --agent-llm-args '{"temperature": 0.7}' --user-llm-args '{"temperature": 0.0}' \
      --num-trials 1 --seed "$SEED" --max-concurrency 3 \
      --save-to "native_seed${SEED}_${DOM}" \
      >> "$ROOT/results/logs/native_seed${SEED}_${DOM}.log" 2>&1
  done
  exit 0
fi

AGENT_DIR="$ROOT/vendor/General-AgentBench/general_agent"
case "$COND" in
  g100) DC=100 ;; fw0) DC=0 ;;
  g100fix) DC=100; AGENT_DIR="$ROOT/results/patched_tree/General-AgentBench/general_agent" ;;  # + results/patches/tau2_schema_fix.patch
  fw0fix)  DC=0;   AGENT_DIR="$ROOT/results/patched_tree/General-AgentBench/general_agent" ;;
  *) echo "unknown"; exit 2 ;;
esac
TF="$ROOT/results/tasks/idx_$(echo "$IDX" | tr ',' '-' | cut -c1-80)_$(echo "$IDX" | shasum | cut -c1-8).json"
python3 -I -c "
import json; b=json.load(open('$BENCH')); want=[int(x) for x in '$IDX'.split(',')]
json.dump([b[i] for i in want], open('$TF','w'))"
export SPIKE_LABEL="${COND}_seed${SEED}" SPIKE_ORIG_INDICES="$IDX"
OUT="$ROOT/results/raw/${COND}_seed${SEED}"
mkdir -p "$OUT"
cd "$AGENT_DIR"
python "$ROOT/scripts/guard_run.py" --benchmark tau2 --task-file "$TF" \
  --model "$MODEL" --user-model "$MODEL" --use-litellm \
  --temperature 0.7 --user-temperature 0.0 \
  --distraction-count "$DC" --simulation-seed "$SEED" \
  --output-dir "$OUT" --task-timeout 3600 --log-level INFO \
  >> "$ROOT/results/logs/${COND}_seed${SEED}.log" 2>&1
