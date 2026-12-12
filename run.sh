#!/usr/bin/env bash
# Single entry point.
#
#   ./run.sh            same as ./run.sh replay
#   ./run.sh replay     OFFLINE, no API calls, no cost (~2 min). Re-scores every saved episode
#                       (ours and the official traces shipped with General AgentBench) with tau2's
#                       own evaluator, rebuilds the per-episode table, re-runs all statistics, and
#                       regenerates results.json and results/tables.md.
#   ./run.sh full       Re-runs all experiments (needs HF_TOKEN in .env; about $7 of HF Inference
#                       Providers credit and ~2.5 h). Then runs replay.
#
# Run `bash scripts/setup.sh` once first (clones the pinned upstream code and builds the env).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
MODE="${1:-replay}"
PY="$ROOT/.venv/bin/python"
GA="$ROOT/vendor/General-AgentBench/general_agent"
export TAU2_DATA_DIR="$ROOT/results/tau2_data_overlay"
OUT="$ROOT/results/replay"

[[ -x "$PY" && -d "$GA" ]] || { echo "run 'bash scripts/setup.sh' first"; exit 1; }

if [[ "$MODE" == "full" ]]; then
  [[ -f .env ]] || { echo "full mode needs HF_TOKEN in .env"; exit 1; }
  SUB=$(python3 -I -c "import json;print(','.join(map(str,json.load(open('results/task_selection.json'))['subset20'])))")
  for S in 300 301 302; do
    for C in native g100 fw0; do bash results/run_main.sh "$C" "$S" "$SUB"; done
  done
  for C in fw0fix g100fix; do bash results/run_main.sh "$C" 300 "$SUB"; done
  "$PY" -I results/export_episodes.py          # appends new episodes to results/episodes.jsonl
elif [[ "$MODE" != "replay" ]]; then
  echo "usage: ./run.sh [replay|full]"; exit 2
fi

# ---------------- replay (offline) ----------------
export HF_HUB_OFFLINE=1 LITELLM_LOCAL_MODEL_COST_MAP=True
unset HF_TOKEN OPENAI_API_KEY 2>/dev/null || true
mkdir -p "$OUT"
log() { echo "[replay] $*"; }

log "1/6 re-score official GPT-OSS-120B G100 traces (50 tasks; paper reports 26.0)"
( cd "$GA" && "$PY" "$ROOT/scripts/rescore_tau2.py" \
    traces/baseline/tau2bench_OpenAI-oss-120B_distraction_100/evaluations \
    data/tau2bench_benchmark.json "$ROOT/results/official_g100_rescore.json" 2>/dev/null | tail -1 )

log "2/6 re-score our framework runs (General AgentBench harness)"
for d in "$ROOT"/results/raw/*_seed*; do
  n="$(basename "$d")"
  ( cd "$GA" && "$PY" "$ROOT/scripts/rescore_tau2.py" "$d/evaluations" \
      data/tau2bench_benchmark.json "$OUT/rescore_$n.json" 2>/dev/null | tail -1 | sed "s/^/  $n: /" )
done

log "3/6 re-score our native tau2 runs"
"$PY" -I scripts/rescore_native.py "$OUT/rescore_native.json" 2>/dev/null

log "4/6 rebuild per-episode table from raw outputs and compare with results/episodes.jsonl"
"$PY" -I results/export_episodes.py --rebuild-to "$OUT/episodes_rebuilt.jsonl" >/dev/null
python3 -I - "$OUT/episodes_rebuilt.jsonl" <<'EOF'
import json, sys
k = lambda r: (r["condition"], r["simulation_seed_base"], r["task_index"])
a = {k(r): r for r in map(json.loads, open("results/episodes.jsonl"))}
b = {k(r): r for r in map(json.loads, open(sys.argv[1]))}
same = set(a) == set(b) and all(a[x]["reward"] == b[x]["reward"] for x in a)
print(f"  {len(b)} episodes rebuilt; identical rewards to committed file: {same}")
sys.exit(0 if same else 1)
EOF

log "5/6 statistics and schema-bug evidence"
"$PY" -I results/analyze.py >/dev/null
"$PY" -I results/analyze_fix.py >/dev/null
python3 -I results/falsification/scan_malformed_calls.py --episodes results/episodes.jsonl > "$OUT/malformed_ours.txt"
python3 -I results/falsification/scan_malformed_calls.py \
  "$GA/traces/baseline/tau2bench_OpenAI-oss-120B_distraction_100/evaluations" > "$OUT/malformed_official.txt"

log "6/6 results.json, tables, explainer data"
python3 -I scripts/make_results.py
python3 -I scripts/make_space_data.py
cat results/tables.md

# keep local absolute paths out of anything that gets published
python3 -I scripts/redact_paths.py > /dev/null
