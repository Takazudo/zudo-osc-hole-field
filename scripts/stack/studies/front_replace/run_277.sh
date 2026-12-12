#!/usr/bin/env bash
# DS-277 front-board re-placement, three plan rounds each for JL and JR, on copies, behind the same switch as run_all.sh
# (FR_RUN=1; off by default). Per board: copy the board project; extract it, its rule areas and the other-face geometry of
# its movable parts (oracle); height classes; native DRC with schematic parity today (oracle; raw report in OUT_DIR.raw).
# Three plan rounds (JL and JR side by side; each round: the plan with seats, bypass with "M1 by via", JL F2 remedies
# and patches, its picture, the placer, the quota factors for the next round), the best round selected; it is applied
# to the copy (oracle; routing removed); extract; native DRC after; the link check on K run 2h; rear and front renders.
# Then the
# link check on all 62 links (JL and JR candidates, P from DS-270, the DS-270 re-site record), the acceptance table per
# board, and the inputs recorded again.
# Usage: FR_RUN=1 run_277.sh [OUT_DIR]   (default .circuit-cache/front-replace/run277)
set -euo pipefail
if [ "${FR_RUN:-0}" != 1 ]; then echo "front_replace: switch FR_RUN is off; nothing run"; exit 0; fi
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
S=scripts/stack/studies/front_replace
E=scripts/stack/studies/front_evict
O=${1:-.circuit-cache/front-replace/run277}
RAW=$O.raw
P270=.circuit-cache/front-evict/run270/P/board/osc-control-routed-draft.kicad_pcb
RESITE=.circuit-cache/front-evict/run270/base/link-resite-ds269.json
PY=/home/user/venv312/bin/python
export PYTHONDONTWRITEBYTECODE=1
for f in $P270 $RESITE; do [ -f "$f" ] || { echo "missing DS-270 input $f"; exit 1; }; done
mkdir -p "$O" "$RAW"
$PY $S/inputs.py "$O/inputs.json"
sha256sum $P270 $RESITE | sed 's#  .*/front-evict/#  front-evict/#' > "$O/ds270-inputs.sha256"
prep() {
  B=$1
  case $B in JL) D=boards/osc-jack-left; N=osc-jack-left ;; JR) D=boards/osc-jack-right; N=osc-jack-right ;; esac
  W=$O/$B
  mkdir -p "$W/board" "$RAW/$B"
  cp "$D/$N.kicad_pcb" "$D/$N.kicad_pro" "$D/$N.kicad_sch" "$W/board/"
  [ -f "$D/$N.kicad_dru" ] && cp "$D/$N.kicad_dru" "$W/board/"
  cp -r "$D/sheets" "$W/board/"
  REL=$(realpath --relative-to="$W/board" .)
  sed "s#\${KIPRJMOD}/../..#\${KIPRJMOD}/$REL#" "$D/fp-lib-table" > "$W/board/fp-lib-table"
  sed "s#\${KIPRJMOD}/../..#\${KIPRJMOD}/$REL#" "$D/sym-lib-table" > "$W/board/sym-lib-table"
  PCB=$W/board/$N.kicad_pcb
  bash scripts/kicad/run.sh python3 scripts/stack/studies/mc04_k_replace/extract_k.py "$PCB" "$W/extract.json" | tail -1
  bash scripts/kicad/run.sh python3 $E/extract_rule_areas.py "$PCB" "$W/rule-areas.json" | tail -1
  bash scripts/kicad/run.sh python3 $S/extract_flip_276.py "$PCB" "$W/flip.json" | tail -1
  $PY $S/heights.py $B "$W/extract.json" "$W/heights.json"
  bash scripts/kicad/run.sh kicad-cli pcb drc --format json --severity-all --schematic-parity -o "$RAW/$B/drc-before.json" "$PCB" | tail -1
  $PY $E/drc_summary.py "$RAW/$B/drc-before.json" "$W/drc-before-summary.json"
}
rounds() {
  # three plan rounds: plan (with the previous round's quota factors), placer, factors for the next round
  B=$1
  W=$O/$B
  BO=
  for k in 1 2 3; do
    K=$W/round$k
    mkdir -p "$K"
    $PY $S/plan_277.py $B "$W/extract.json" "$W/rule-areas.json" "$W/heights.json" "$W/flip.json" "$K/plan.json" "$K/labels" $BO > "$K/plan.log"
    python3 $S/draw_seats.py "$K/plan.json" "$K/labels" "$K/plan.png" > /dev/null
    $PY $S/place_277.py $B "$W/extract.json" "$W/rule-areas.json" "$W/heights.json" "$W/flip.json" "$K/plan.json" "$K/labels" "$K/place" > "$K/place.log"
    $PY $S/boost_277.py "$K/plan.json" "$K/place/placement.json" "$K/boost-next.json"
    BO=$K/boost-next.json
  done
  $PY $S/select_277.py "$W/best.json" "$W/round1" "$W/round2" "$W/round3" > "$W/best.log"
}
finish() {
  B=$1
  case $B in JL) N=osc-jack-left ;; JR) N=osc-jack-right ;; esac
  W=$O/$B
  PCB=$W/board/$N.kicad_pcb
  BEST=$W/$($PY -c "import json,sys; print(json.load(open(sys.argv[1]))['best_dir'])" "$W/best.json")
  bash scripts/kicad/run.sh python3 $S/apply_277.py "$PCB" "$BEST/place/poses.json" "$PCB" "$W/applied.json" | tail -1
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
}
for B in JL JR; do prep $B; done
pids=()
for B in JL JR; do rounds $B & pids+=($!); done
for p in "${pids[@]}"; do wait $p; done
for B in JL JR; do finish $B; done
$PY $E/link_check_all.py "$O/JL/board/osc-jack-left.kicad_pcb" "$O/JR/board/osc-jack-right.kicad_pcb" "$P270" "$RESITE" "$O/link-check-all.json" > "$O/link-check-all.log" 2>&1
$PY $S/inputs.py "$O/inputs-after.json"
for B in JL JR; do
  W=$O/$B
  BEST=$W/$($PY -c "import json,sys; print(json.load(open(sys.argv[1]))['best_dir'])" "$W/best.json")
  $PY $S/measure_277.py $B "$W/extract.json" "$W/after.json" "$BEST/plan.json" "$BEST/place/placement.json" "$W/drc-before-summary.json" \
    "$W/drc-after-summary.json" "$W/link-check.json" "$O/inputs.json" "$O/inputs-after.json" "$W/rule-areas.json" "$W/acceptance.json"
done
echo "done $O"
