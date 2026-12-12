#!/usr/bin/env bash
# Spike: one tau2 retail task under Baseline (distraction 0) and General.
# Usage: bash spike/run_spike.sh <baseline|general100|generalall>
# Run from the repo root (/Users/.../neurlps-hf-2026). Never echoes secrets.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COND="${1:?condition}"
case "$COND" in
  baseline)   DC=0 ;;
  general100) DC=100 ;;   # what the paper's GPT-OSS-120B tau2 traces used
  generalall) DC=all ;;   # all loaded tools
  *) echo "unknown condition"; exit 2 ;;
esac
MODEL="huggingface/openai/gpt-oss-120b"   # paper: huggingface/openai/gpt-oss-120b:novita
USER_MODEL="huggingface/openai/gpt-oss-120b"  # paper default: bedrock/openai.gpt-oss-120b-1:0

set -a; . "$ROOT/.env"; set +a
export PATH="$ROOT/.venv/bin:$PATH"
export TAU2_DATA_DIR="$ROOT/vendor/tau2-bench-upstream/data"
export SPIKE_LABEL="$COND"
OUT="$ROOT/spike/runs/$COND"
mkdir -p "$OUT"
cd "$ROOT/vendor/General-AgentBench/general_agent"
python "$ROOT/scripts/guard_run.py" \
  --benchmark tau2 \
  --task-file "$ROOT/spike/tasks/tau2_retail_0.json" \
  --model "$MODEL" --user-model "$USER_MODEL" --use-litellm \
  --temperature 0.7 --user-temperature 0.0 \
  --distraction-count "$DC" \
  --output-dir "$OUT" \
  --task-timeout 1800 \
  --log-level INFO --no-resume 2>&1 | tee "$OUT/run.log"
