#!/usr/bin/env bash
# DS-270 front-board eviction, second pass, whole study on copies: record the inputs, then JL, JR and P
# (run_board_270.sh; the three boards run side by side, each on its own copy), then the DS-249 link check on K run 2h
# with all three candidates in place. No board stops on a stuck part (DS-270); the DS-269 STOP conditions stay.
# Usage: run_all_270.sh [OUT_DIR]   (default .circuit-cache/front-evict/run270)
set -euo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
S=scripts/stack/studies/front_evict
O=${1:-.circuit-cache/front-evict/run270}
PY=/home/user/venv312/bin/python
export PYTHONDONTWRITEBYTECODE=1
mkdir -p "$O/base"
$PY $S/inputs270.py "$O/inputs.json"
$PY $S/evict.py resite "$O/base/link-resite-ds269.json" > "$O/base/resite.log"
pids=()
for B in JL JR P; do
  bash $S/run_board_270.sh $B "$O/$B" "$O.raw/$B" > "$O/$B.log" 2>&1 &
  pids+=($!)
done
for p in "${pids[@]}"; do wait "$p"; done
$PY $S/link_check_all.py "$O/JL/board/osc-jack-left.kicad_pcb" "$O/JR/board/osc-jack-right.kicad_pcb" \
  "$O/P/board/osc-control-routed-draft.kicad_pcb" "$O/base/link-resite-ds269.json" "$O/link-check-all.json" > "$O/link-check-all.log" 2>&1
echo "done $O"
