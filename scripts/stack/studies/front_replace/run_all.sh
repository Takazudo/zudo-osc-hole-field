#!/usr/bin/env bash
# DS-271/DS-273 front-board re-placement, step 0 and the first area plan (brief Revision 3), on copies; stops before
# placer round 1. Behind a switch that is off by default: set FR_RUN=1 to run.
# Steps: record and check the inputs; extract JL and JR (oracle); height classes; step 0 screen; the first area plan
# and its picture only when the screen passes; today's M1, M2, M3 and ratsnest baselines.
# Usage: FR_RUN=1 run_all.sh [OUT_DIR]   (default .circuit-cache/front-replace/run)
set -euo pipefail
if [ "${FR_RUN:-0}" != 1 ]; then echo "front_replace: switch FR_RUN is off; nothing run"; exit 0; fi
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
S=scripts/stack/studies/front_replace
O=${1:-.circuit-cache/front-replace/run}
PY=/home/user/venv312/bin/python
export PYTHONDONTWRITEBYTECODE=1
mkdir -p "$O"
$PY $S/inputs.py "$O/inputs.json"
for B in JL JR; do
  case $B in JL) PCB=boards/osc-jack-left/osc-jack-left.kicad_pcb ;; JR) PCB=boards/osc-jack-right/osc-jack-right.kicad_pcb ;; esac
  mkdir -p "$O/$B"
  bash scripts/kicad/run.sh python3 scripts/stack/studies/mc04_k_replace/extract_k.py $PCB "$O/$B/extract.json" | tail -1
  bash scripts/kicad/run.sh python3 scripts/stack/studies/front_evict/extract_rule_areas.py $PCB "$O/$B/rule-areas.json" | tail -1
  $PY $S/heights.py $B "$O/$B/extract.json" "$O/$B/heights.json"
  $PY $S/screen.py $B "$O/$B/extract.json" "$O/$B/rule-areas.json" "$O/$B/heights.json" "$O/$B/screen.json" "$O/$B/usable.png"
  if $PY -c "import json,sys; sys.exit(1 if json.load(open(sys.argv[1]))['stop'] else 0)" "$O/$B/screen.json"; then
    $PY $S/area_plan.py $B "$O/$B/extract.json" "$O/$B/rule-areas.json" "$O/$B/plan.json" "$O/$B/mask"
    python3 $S/draw_plan.py "$O/$B/plan.json" "$O/$B/mask" "$O/$B/plan.png"
  else
    echo "$B: STOP in the step 0 screen; no area plan"
  fi
  $PY $S/metrics.py $B "$O/$B/extract.json" "$O/$B/metrics.json"
done
echo "done $O"
