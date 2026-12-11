#!/usr/bin/env bash
# FA stage 1c gates on scratch copies (DS-374): FA1m mutation, FA4 DRC and parity, FA6 second run, for the boards
# given (default K, JL, JR). Run from the repository root under the heavy slot. Scratch: .circuit-cache/fa1c/.
# RUN names the synced scratch folder (default run1). FA1m alters ten poses where the retained placement holds at
# least ten, and moves one pose on the route 1 link-part files of EL and the O boards (one or six poses; DS-376 (3)).
# P's tracked board file is osc-control-layout.
set -uo pipefail
BOARDS=${*:-osc-core osc-jack-left osc-jack-right}
C=.circuit-cache/fa1c
RUN=${RUN:-run1}
stem() { if [ "$1" = osc-control ]; then echo osc-control-layout; else echo "$1"; fi; }
poses() { python3 -c "import json,sys;print(len(json.load(open(sys.argv[1]))['poses']))" "design/partition/retained-placement/$1.json" 2>/dev/null || echo 0; }
declare -A TGT=([osc-core]=eight-layer/boards/v8-osc-core [osc-jack-left]=eight-layer/boards/v8r2-osc-jack-left
  [osc-jack-right]=eight-layer/boards/v8r2-osc-jack-right [osc-control]=mount-agnd/boards/mnta-osc-control
  [osc-stage-optical]=clt-pad-trim/boards/cltptm-osc-stage-optical [osc-octave-1]=mount-agnd/boards/mnta-osc-octave-1
  [osc-octave-3]=mount-agnd/boards/mnta-osc-octave-3 [osc-octave-5]=mount-agnd/boards/mnta-osc-octave-5)
R=/mnt/project-files/osc-fh12-variant
drc() { bash scripts/kicad/run.sh kicad-cli pcb drc --schematic-parity --refill-zones --format json --severity-all -o "$1" "$2" > /dev/null 2>&1; echo "drc $2 rc=$? $(test -s "$1" && echo report || echo NO-REPORT)"; }
for b in $BOARDS; do
  # FA4: the run board inside a copy of its tracked project folder; the target inside a copy of its durable folder.
  rm -rf "$C/proj-run/$b" "$C/proj-tgt/$b"; mkdir -p "$C/proj-run" "$C/proj-tgt"
  cp -r "boards/$b" "$C/proj-run/$b"; cp "$C/$RUN/$b.kicad_pcb" "$C/proj-run/$b/$(stem "$b").kicad_pcb"
  cp -r "$R/${TGT[$b]}" "$C/proj-tgt/$b"
  drc "$C/drc-run-$b.json" "$C/proj-run/$b/$(stem "$b").kicad_pcb"
  drc "$C/drc-tgt-$b.json" "$C/proj-tgt/$b/$b.kicad_pcb"
  # FA1m: ten altered poses (one on a route 1 board) on a stripped copy of the tracked board.
  [ "$(poses "$b")" -ge 1 ] || { echo "mutate $b NOT APPLICABLE (no retained poses)"; continue; }
  mkdir -p "$C/mut"; cp "boards/$b/$(stem "$b").kicad_pcb" "$C/mut/$b.kicad_pcb"
  case $b in osc-core|osc-jack-left|osc-jack-right)
    bash scripts/kicad/run.sh python3 scripts/pcbgen/strip_retained_copper.py --board-file "$b=$C/mut/$b.kicad_pcb" "$b" > /dev/null;; esac
  bash scripts/kicad/run.sh python3 scripts/stack/studies/fa_stage1c/mutate.py "$b" "$C/mut/$b.kicad_pcb" "$C/mut/$b-altered.json" > /dev/null 2>&1
  echo "mutate $b rc=$?"
done
# FA6: a second full run of the driver's steps for these boards (strip only on K, JL, JR), from the pre-sync boards
# at FA6_BASE (default HEAD). After the tracked sync is committed, FA6_BASE names the commit before it (DS-376).
mkdir -p "$C/run2"
for b in $BOARDS; do git show "${FA6_BASE:-HEAD}:boards/$b/$(stem "$b").kicad_pcb" > "$C/run2/$b.kicad_pcb"; done
STRIP=$(for b in $BOARDS; do case $b in osc-core|osc-jack-left|osc-jack-right) echo "$b";; esac; done)
[ -z "$STRIP" ] || bash scripts/kicad/run.sh python3 scripts/pcbgen/strip_retained_copper.py $(for b in $STRIP; do printf -- '--board-file %s=%s ' "$b" "$C/run2/$b.kicad_pcb"; done) $STRIP > /dev/null
for b in $BOARDS; do bash scripts/kicad/run.sh python3 scripts/pcbgen/sync.py "$b" --output "$C/run2/$b.kicad_pcb" > /dev/null 2>&1; echo "run2 $b rc=$? $(cmp -s "$C/$RUN/$b.kicad_pcb" "$C/run2/$b.kicad_pcb" && echo IDENTICAL || echo DIFFERENT)"; done
MUTS=$(for b in $BOARDS; do [ -s "$C/mut/$b-altered.json" ] && [ "$(poses "$b")" -ge 1 ] && printf '%s ' "$C/mut/$b.kicad_pcb"; done)
[ -z "$MUTS" ] || { bash scripts/kicad/run.sh python3 scripts/stack/studies/fa_stage1c/extract.py "$C/extract-mut-$RUN.json" $MUTS > /dev/null 2>&1; echo "extract-mut rc=$?"; }
