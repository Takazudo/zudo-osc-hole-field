#!/usr/bin/env bash
# FA stage 1a: the same input board through a base sync and the working-tree sync; outputs must be byte-identical.
# Usage: sync_ab.sh [base-ref] (default ad315524, the merged cloud-engineering tip; the first run used 1c2c0073).
# Run from the repository root under the heavy slot. Scratch: .circuit-cache/fa1a/ab/. Prints one line per board file.
set -u
BASE=${1:-ad315524}
OUT=.circuit-cache/fa1a/ab; mkdir -p "$OUT"
git show "$BASE":scripts/pcbgen/sync.py > .circuit-cache/fa1a/sync_base.py
run() { # board_id source_board tag
  local id=$1 src=$2 tag=$3
  cp "$src" "$OUT/$tag.old.kicad_pcb"; cp "$src" "$OUT/$tag.new.kicad_pcb"
  bash scripts/kicad/run.sh python3 .circuit-cache/fa1a/sync_base.py "$id" --output "$OUT/$tag.old.kicad_pcb" > "$OUT/$tag.old.log" 2>&1; ro=$?
  bash scripts/kicad/run.sh python3 scripts/pcbgen/sync.py "$id" --output "$OUT/$tag.new.kicad_pcb" > "$OUT/$tag.new.log" 2>&1; rn=$?
  if cmp -s "$OUT/$tag.old.kicad_pcb" "$OUT/$tag.new.kicad_pcb"; then same=IDENTICAL; else same=DIFFERENT; fi
  echo "$tag old_rc=$ro new_rc=$rn $same old=$(sha256sum "$OUT/$tag.old.kicad_pcb"|cut -c1-16) new=$(sha256sum "$OUT/$tag.new.kicad_pcb"|cut -c1-16)"
}
for b in osc-core osc-jack-left osc-jack-right osc-stage-optical osc-octave-1 osc-octave-2 osc-octave-3 osc-octave-4 osc-octave-5 osc-jack fixture-jacks; do
  [ -f "boards/$b/$b.kicad_pcb" ] && run "$b" "boards/$b/$b.kicad_pcb" "$b"
done
run osc-control boards/osc-control/osc-control-routed-draft.kicad_pcb osc-control-routed-draft
run osc-control boards/osc-control/osc-control-layout.kicad_pcb osc-control-layout
