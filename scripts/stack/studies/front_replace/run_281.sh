#!/usr/bin/env bash
# DS-281 hand rule on the DS-280 placement of JL and JR, on copies of the DS-280 candidates, behind the same switch as
# run_all.sh (FR_RUN=1; off by default). Per board: copy the DS-280 candidate project; the hand rule (hand_281.py, once
# per DS-280 unanchored part, farthest first, nothing else moves, no IC moves); apply it (oracle); extract; native DRC
# with schematic parity (oracle; raw report in OUT_DIR.raw); the link check on K run 2h; rear and front renders; the
# stray picture; the census (census_281.py) on today's board (the DS-270 baseline extract) and on the candidate. Then
# the link check on all 62 links (P from DS-270, the DS-270 re-site record), the inputs recorded again, and the
# acceptance per board (measure_277.py, read against the DS-281 terms by result281.py).
# Usage: FR_RUN=1 run_281.sh [OUT_DIR] [RUN277_DIR] [RUN280_DIR]   (defaults .circuit-cache/front-replace/run281, run277, run280)
set -euo pipefail
if [ "${FR_RUN:-0}" != 1 ]; then echo "front_replace: switch FR_RUN is off; nothing run"; exit 0; fi
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
S=scripts/stack/studies/front_replace
E=scripts/stack/studies/front_evict
O=${1:-.circuit-cache/front-replace/run281}
I=${2:-.circuit-cache/front-replace/run277}
J=${3:-.circuit-cache/front-replace/run280}
RAW=$O.raw
P270=.circuit-cache/front-evict/run270/P/board/osc-control-routed-draft.kicad_pcb
RESITE=.circuit-cache/front-evict/run270/base/link-resite-ds269.json
T=.circuit-cache/front-evict/run270
DS278=$S/result-ds278.json
PY=/home/user/venv312/bin/python
export PYTHONDONTWRITEBYTECODE=1
for f in $P270 $RESITE $DS278 $I/JL/best.json $I/JR/best.json $J/JL/repair/poses.json $J/JR/repair/poses.json $J/JL/repair/repair.json $J/JR/repair/repair.json $T/JL/before.json $T/JR/before.json; do [ -f "$f" ] || { echo "missing input $f"; exit 1; }; done
mkdir -p "$O" "$RAW"
$PY $S/inputs.py "$O/inputs.json"
sha256sum $P270 $RESITE $DS278 $I/JL/after.json $I/JR/after.json $I/JL/best.json $I/JR/best.json $J/JL/repair/poses.json $J/JR/repair/poses.json $J/JL/repair/repair.json $J/JR/repair/repair.json $T/JL/before.json $T/JR/before.json | sed 's#  .*/front-evict/#  front-evict/#; s#  .*/front-replace/#  front-replace/#' > "$O/fixed-inputs.sha256"
for B in JL JR; do
  case $B in JL) N=osc-jack-left ;; JR) N=osc-jack-right ;; esac
  W=$O/$B
  mkdir -p "$W" "$RAW/$B"
  cp -r "$J/$B/board" "$W/board"
  PCB=$W/board/$N.kicad_pcb
  $PY $S/hand_281.py $B "$I" "$J" "$DS278" "$W/repair" > "$W/repair.log"
  bash scripts/kicad/run.sh python3 $S/apply_277.py "$PCB" "$W/repair/poses.json" "$PCB" "$W/applied.json" | tail -1
  bash scripts/kicad/run.sh python3 scripts/stack/studies/mc04_k_replace/extract_k.py "$PCB" "$W/after.json" | tail -1
  bash scripts/kicad/run.sh kicad-cli pcb drc --format json --severity-all --schematic-parity -o "$RAW/$B/drc-after.json" "$PCB" | tail -1
  $PY $E/drc_summary.py "$RAW/$B/drc-after.json" "$W/drc-after-summary.json"
  $PY $E/link_check_front.py $B "$PCB" "$RESITE" "$W/link-check.json" > "$W/link-check.log" 2>&1
  for side in rear front; do
    if [ $side = rear ]; then L=B.Fab,B.CrtYd,B.Cu,Edge.Cuts; M=--mirror; else L=F.Fab,F.CrtYd,F.Cu,Edge.Cuts; M=; fi
    bash scripts/kicad/run.sh kicad-cli pcb export pdf --mode-single --scale 0 $M --erd --ev --sp -l $L -o "$W/$side.pdf" "$PCB" | tail -1
    $PY -c "import re,sys
f=sys.argv[1]; b=open(f,'rb').read(); n=re.subn(rb'/CreationDate \\((D:[^)]*)\\)', lambda m: b'/CreationDate (' + re.sub(rb'[0-9]', b'0', m.group(1)) + b')', b)
assert n[1] == 1, f; open(f,'wb').write(n[0])" "$W/$side.pdf"
    pdftoppm -r 100 -png -singlefile "$W/$side.pdf" "$W/$side"
  done
  python3 $S/draw_strays_279.py "$W/after.json" "$W/repair/repair.json" "$W/strays.png"
  $PY $S/census_281.py $B "$T/$B/before.json" "$I" "$DS278" today "$W/census-today.json"
  $PY $S/census_281.py $B "$W/after.json" "$I" "$DS278" candidate "$W/census-candidate.json"
  $PY $S/census_281.py $B "$T/$B/before.json" "$I" "$DS278" today "$W/census-today-own-owners.json" own
  $PY $S/census_281.py $B "$W/after.json" "$I" "$DS278" candidate "$W/census-candidate-own-owners.json" own
done
$PY $E/link_check_all.py "$O/JL/board/osc-jack-left.kicad_pcb" "$O/JR/board/osc-jack-right.kicad_pcb" "$P270" "$RESITE" "$O/link-check-all.json" > "$O/link-check-all.log" 2>&1
$PY $S/inputs.py "$O/inputs-after.json"
for B in JL JR; do
  W=$O/$B
  BEST=$I/$B/$($PY -c "import json,sys; print(json.load(open(sys.argv[1]))['best_dir'])" "$I/$B/best.json")
  $PY $S/measure_277.py $B "$I/$B/extract.json" "$W/after.json" "$BEST/plan.json" "$W/repair/placement.json" "$I/$B/drc-before-summary.json" \
    "$W/drc-after-summary.json" "$W/link-check.json" "$O/inputs.json" "$O/inputs-after.json" "$I/$B/rule-areas.json" "$W/acceptance.json"
done
echo "done $O"
