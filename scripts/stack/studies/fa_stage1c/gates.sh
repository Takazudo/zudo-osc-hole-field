#!/usr/bin/env bash
# FA stage 1c gates on scratch copies (DS-374): FA1m mutation, FA4 DRC and parity, FA6 second run, for the boards
# given (default K, JL, JR). Run from the repository root under the heavy slot. Scratch: .circuit-cache/fa1c/.
set -uo pipefail
BOARDS=${*:-osc-core osc-jack-left osc-jack-right}
C=.circuit-cache/fa1c
declare -A TGT=([osc-core]=eight-layer/boards/v8-osc-core [osc-jack-left]=eight-layer/boards/v8r2-osc-jack-left
  [osc-jack-right]=eight-layer/boards/v8r2-osc-jack-right [osc-control]=mount-agnd/boards/mnta-osc-control
  [osc-stage-optical]=clt-pad-trim/boards/cltptm-osc-stage-optical [osc-octave-1]=mount-agnd/boards/mnta-osc-octave-1
  [osc-octave-3]=mount-agnd/boards/mnta-osc-octave-3 [osc-octave-5]=mount-agnd/boards/mnta-osc-octave-5)
R=/mnt/project-files/osc-fh12-variant
drc() { bash scripts/kicad/run.sh kicad-cli pcb drc --schematic-parity --refill-zones --format json --severity-all -o "$1" "$2" > /dev/null 2>&1; echo "drc $2 rc=$? $(test -s "$1" && echo report || echo NO-REPORT)"; }
for b in $BOARDS; do
  # FA4: the run board inside a copy of its tracked project folder; the target inside a copy of its durable folder.
  rm -rf "$C/proj-run/$b" "$C/proj-tgt/$b"; mkdir -p "$C/proj-run" "$C/proj-tgt"
  cp -r "boards/$b" "$C/proj-run/$b"; cp "$C/run1/$b.kicad_pcb" "$C/proj-run/$b/$b.kicad_pcb"
  cp -r "$R/${TGT[$b]}" "$C/proj-tgt/$b"
  drc "$C/drc-run-$b.json" "$C/proj-run/$b/$b.kicad_pcb"
  drc "$C/drc-tgt-$b.json" "$C/proj-tgt/$b/$b.kicad_pcb"
  # FA1m: ten altered poses on a stripped copy of the tracked board.
  mkdir -p "$C/mut"; cp "boards/$b/$b.kicad_pcb" "$C/mut/$b.kicad_pcb"
  bash scripts/kicad/run.sh python3 scripts/pcbgen/strip_retained_copper.py --board-file "$b=$C/mut/$b.kicad_pcb" "$b" > /dev/null
  bash scripts/kicad/run.sh python3 scripts/stack/studies/fa_stage1c/mutate.py "$b" "$C/mut/$b.kicad_pcb" "$C/mut/$b-altered.json" > /dev/null 2>&1
  echo "mutate $b rc=$?"
done
# FA6: a second full run of the driver's K, JL, JR steps.
mkdir -p "$C/run2"
for b in $BOARDS; do cp "boards/$b/$b.kicad_pcb" "$C/run2/$b.kicad_pcb"; done
bash scripts/kicad/run.sh python3 scripts/pcbgen/strip_retained_copper.py $(for b in $BOARDS; do printf -- '--board-file %s=%s ' "$b" "$C/run2/$b.kicad_pcb"; done) $BOARDS > /dev/null
for b in $BOARDS; do bash scripts/kicad/run.sh python3 scripts/pcbgen/sync.py "$b" --output "$C/run2/$b.kicad_pcb" > /dev/null 2>&1; echo "run2 $b rc=$? $(cmp -s "$C/run1/$b.kicad_pcb" "$C/run2/$b.kicad_pcb" && echo IDENTICAL || echo DIFFERENT)"; done
bash scripts/kicad/run.sh python3 scripts/stack/studies/fa_stage1c/extract.py "$C/extract-mut.json" $(for b in $BOARDS; do printf '%s ' "$C/mut/$b.kicad_pcb"; done) > /dev/null 2>&1
echo "extract-mut rc=$?"
