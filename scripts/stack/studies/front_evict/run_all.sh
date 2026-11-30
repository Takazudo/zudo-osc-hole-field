#!/usr/bin/env bash
# DS-269 front-board eviction, whole study on copies: record the inputs, extract JL, JR and P (oracle), the re-site
# record with the P loop shifts, the screen of all three boards, then each board whose screen finds room for every
# evicted part, in the order JL, JR, P (run_board.sh). A board that stops does not block the next.
# Usage: run_all.sh [OUT_DIR]   (default .circuit-cache/front-evict/run)
set -euo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
S=scripts/stack/studies/front_evict
O=${1:-.circuit-cache/front-evict/run}
PY=/home/user/venv312/bin/python
export PYTHONDONTWRITEBYTECODE=1
mkdir -p "$O/base"
$PY $S/inputs.py "$O/inputs.json"
bash scripts/kicad/run.sh python3 scripts/stack/studies/mc04_k_replace/extract_k.py boards/osc-jack-left/osc-jack-left.kicad_pcb "$O/base/JL-before.json" | tail -1
bash scripts/kicad/run.sh python3 $S/extract_rule_areas.py boards/osc-jack-left/osc-jack-left.kicad_pcb "$O/base/JL-rule-areas.json" | tail -1
bash scripts/kicad/run.sh python3 scripts/stack/studies/mc04_k_replace/extract_k.py boards/osc-jack-right/osc-jack-right.kicad_pcb "$O/base/JR-before.json" | tail -1
bash scripts/kicad/run.sh python3 $S/extract_rule_areas.py boards/osc-jack-right/osc-jack-right.kicad_pcb "$O/base/JR-rule-areas.json" | tail -1
bash scripts/kicad/run.sh python3 scripts/stack/studies/mc04_k_replace/extract_k.py boards/osc-control/osc-control-routed-draft.kicad_pcb "$O/base/P-before.json" | tail -1
bash scripts/kicad/run.sh python3 $S/extract_rule_areas.py boards/osc-control/osc-control-routed-draft.kicad_pcb "$O/base/P-rule-areas.json" | tail -1
$PY $S/evict.py resite "$O/base/link-resite-ds269.json" > "$O/base/resite.log"
$PY $S/evict.py screen "$O/screen.json" "$O/base/link-resite-ds269.json" "$O/base"
for B in JL JR P; do
  if $PY -c "import json,sys; sys.exit(0 if json.load(open(sys.argv[1]))['boards'][sys.argv[2]]['verdict'].startswith('room') else 1)" "$O/screen.json" $B; then
    bash $S/run_board.sh $B "$O/$B" "$O.raw/$B" > "$O/$B.log" 2>&1
  else
    echo "$B: STOP in the screen" > "$O/$B.log"
  fi
done
echo "done $O"
