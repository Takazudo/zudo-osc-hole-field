#!/usr/bin/env bash
# DS-282 pre-routing tidy pass on copies of the JL and JR candidates (DS-281) and the P candidate (DS-270), behind the
# same switch as run_all.sh (FR_RUN=1; off by default). JL and JR: copy the DS-281 candidate project; the tidy pass
# (tidy_282.py: M2 steps, then gaps); apply it (oracle); extract; native DRC with schematic parity (oracle; raw report
# in OUT_DIR.raw); the link check on K run 2h; rear and front renders. P: copy the DS-270 candidate project; the gap
# step (tidy_p_282.py); apply it with copper void on moved pads (apply270.py, oracle); extract; DRC; the link check;
# renders. Then the link check on all 62 links with the three tidied boards, the inputs recorded again, and the
# acceptance per board (measure_277.py for JL and JR, read against the DS-282 terms by result282.py).
# Usage: FR_RUN=1 run_282.sh [OUT_DIR] [RUN277_DIR] [RUN281_DIR]   (defaults .circuit-cache/front-replace/run282, run277, run281)
set -euo pipefail
if [ "${FR_RUN:-0}" != 1 ]; then echo "front_replace: switch FR_RUN is off; nothing run"; exit 0; fi
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
S=scripts/stack/studies/front_replace
E=scripts/stack/studies/front_evict
O=${1:-.circuit-cache/front-replace/run282}
I=${2:-.circuit-cache/front-replace/run277}
J=${3:-.circuit-cache/front-replace/run281}
RAW=$O.raw
P270=.circuit-cache/front-evict/run270/P/board/osc-control-routed-draft.kicad_pcb
RESITE=.circuit-cache/front-evict/run270/base/link-resite-ds269.json
T=.circuit-cache/front-evict/run270
DS278=$S/result-ds278.json
PY=/home/user/venv312/bin/python
export PYTHONDONTWRITEBYTECODE=1
for f in $P270 $RESITE $DS278 $I/JL/best.json $I/JR/best.json $J/JL/repair/poses.json $J/JR/repair/poses.json $J/JL/after.json $J/JR/after.json $T/P/after.json $T/P/link-resite-ds269.json $T/P/rule-areas.json; do [ -f "$f" ] || { echo "missing input $f"; exit 1; }; done
mkdir -p "$O" "$RAW"
$PY $S/inputs.py "$O/inputs.json"
sha256sum $P270 $RESITE $DS278 $I/JL/after.json $I/JR/after.json $I/JL/best.json $I/JR/best.json $J/JL/repair/poses.json $J/JR/repair/poses.json $J/JL/after.json $J/JR/after.json $T/P/after.json $T/P/link-resite-ds269.json $T/P/rule-areas.json | sed 's#  .*/front-evict/#  front-evict/#; s#  .*/front-replace/#  front-replace/#' > "$O/fixed-inputs.sha256"
for B in JL JR; do
  case $B in JL) N=osc-jack-left ;; JR) N=osc-jack-right ;; esac
  W=$O/$B
  mkdir -p "$W" "$RAW/$B"
  cp -r "$J/$B/board" "$W/board"
  PCB=$W/board/$N.kicad_pcb
  $PY $S/tidy_282.py $B "$I" "$J" "$W/repair" > "$W/repair.log"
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
done
W=$O/P
mkdir -p "$W" "$RAW/P"
cp -r "$T/P/board" "$W/board"
PCB=$W/board/osc-control-routed-draft.kicad_pcb
$PY $S/tidy_p_282.py "$T/P/after.json" "$T/P/rule-areas.json" "$T/P/link-resite-ds269.json" "$W/repair" > "$W/repair.log"
bash scripts/kicad/run.sh python3 $E/apply270.py "$PCB" "$W/repair/poses.json" "$PCB" "$W/voided.json" | tail -1
bash scripts/kicad/run.sh python3 scripts/stack/studies/mc04_k_replace/extract_k.py "$PCB" "$W/after.json" | tail -1
bash scripts/kicad/run.sh kicad-cli pcb drc --format json --severity-all --schematic-parity -o "$RAW/P/drc-after.json" "$PCB" | tail -1
$PY $E/drc_summary.py "$RAW/P/drc-after.json" "$W/drc-after-summary.json"
$PY $E/link_check_front.py P "$PCB" "$T/P/link-resite-ds269.json" "$W/link-check.json" > "$W/link-check.log" 2>&1
for side in rear front; do
  if [ $side = rear ]; then L=B.Fab,B.CrtYd,B.Cu,Edge.Cuts; M=--mirror; else L=F.Fab,F.CrtYd,F.Cu,Edge.Cuts; M=; fi
  bash scripts/kicad/run.sh kicad-cli pcb export pdf --mode-single --scale 0 $M --erd --ev --sp -l $L -o "$W/$side.pdf" "$PCB" | tail -1
  $PY -c "import re,sys
f=sys.argv[1]; b=open(f,'rb').read(); n=re.subn(rb'/CreationDate \\((D:[^)]*)\\)', lambda m: b'/CreationDate (' + re.sub(rb'[0-9]', b'0', m.group(1)) + b')', b)
assert n[1] == 1, f; open(f,'wb').write(n[0])" "$W/$side.pdf"
  pdftoppm -r 100 -png -singlefile "$W/$side.pdf" "$W/$side"
done
$PY $E/link_check_all.py "$O/JL/board/osc-jack-left.kicad_pcb" "$O/JR/board/osc-jack-right.kicad_pcb" "$W/board/osc-control-routed-draft.kicad_pcb" "$RESITE" "$O/link-check-all.json" > "$O/link-check-all.log" 2>&1
$PY $S/inputs.py "$O/inputs-after.json"
for B in JL JR; do
  W=$O/$B
  BEST=$I/$B/$($PY -c "import json,sys; print(json.load(open(sys.argv[1]))['best_dir'])" "$I/$B/best.json")
  $PY $S/measure_277.py $B "$I/$B/extract.json" "$W/after.json" "$BEST/plan.json" "$W/repair/placement.json" "$I/$B/drc-before-summary.json" \
    "$W/drc-after-summary.json" "$W/link-check.json" "$O/inputs.json" "$O/inputs-after.json" "$I/$B/rule-areas.json" "$W/acceptance.json"
done
echo "done $O"
