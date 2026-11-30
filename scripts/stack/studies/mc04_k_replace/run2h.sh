#!/usr/bin/env bash
# Run 2h K candidate (DS-266: run 2g with the face-aware exact-gap hand steps, exact_fit.py, and the record corrections), whole pipeline: plan driver with the recorded hand decisions, finish (oracle) on final,
# DS-247 hand moves, the DS-254 C1607 move, the DS-265 bypass nudges (bypass_nudge.py), finish (oracle) on fixed, summaries and the DS-249 link check.
# Usage: run2h.sh [OUT_DIR]   (default .circuit-cache/mc04-k-replace/run2h; paths in plan-draft.json carry OUT_DIR)
set -euo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
S=scripts/stack/studies/mc04_k_replace
C=${1:-.circuit-cache/mc04-k-replace/run2h}
PY=/home/user/venv312/bin/python
export KR_RUN2H=1 KR_RUN2G=1 KR_RUN2F=1 KR_RUN2E=1 KR_RUN2D=1 PYTHONDONTWRITEBYTECODE=1
$PY $S/run2c.py "$C" > "$C.driver.log" 2>&1
MOVE=$($PY -c "import json,sys; print(','.join(json.load(open(sys.argv[1]))['moves']))" "$C/run2c-log.json")
export KR_RUN2C=1 KR_MOVE=$MOVE KR_OVERLAP=1 RESITE=link-resite-run2e.json
mkdir -p "$C/final"
cp "$C"/round3-overlap/{poses,plan-draft,meta}.json "$C/final/"
bash $S/finish.sh "$C/final" "$C/final/board" > "$C/final/finish.log" 2>&1
$PY $S/summarize.py "$C/final" "$C/final/board" "$C/final/summary.json" > /dev/null
$PY -c "import json,sys; m=json.load(open(sys.argv[1])); json.dump({'feedback_beyond_5mm': {'parts': m['C6']['M2']['unmet']}}, open(sys.argv[2], 'w'))" \
  "$C/final/board/metrics.json" "$C/final/feedback.json"
$PY $S/hand_fix.py "$C/final" "$C/area-plan-r3.json" "$C/final/feedback.json" "$C/fixed-ds247" > "$C/hand-fix.log"
$PY $S/tail_zone_fix.py "$C/fixed-ds247" "$C/fixed-ds254" > "$C/tail-zone-fix.log"
$PY $S/bypass_nudge.py "$C/fixed-ds254" "$C/area-plan-r3.json" "$C/fixed" > "$C/bypass-nudge.log"
bash $S/finish.sh "$C/fixed" "$C/fixed/board" > "$C/fixed/finish.log" 2>&1
$PY $S/summarize.py "$C/fixed" "$C/fixed/board" "$C/fixed/summary.json" > /dev/null
LC_K_FILE="$C/fixed/board/k-candidate.kicad_pcb" LC_RESITE=$S/link-resite-run2e.json \
  LC_CANDIDATE="the K run 2h candidate (DS-266)" $PY $S/link_check_ds249.py "$C/link-check-ds249.json" > "$C/link-check.log" 2>&1
echo "done $C"
