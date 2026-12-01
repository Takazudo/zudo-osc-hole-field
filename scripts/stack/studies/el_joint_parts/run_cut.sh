#!/usr/bin/env bash
# EL joint parts task, DS-301 (1): the EL reserve keep-outs cut to the DS-31 edge on a new copy of the stage 4 EL board
# (.circuit-cache/eljs4-osc-stage-optical/, only read) at .circuit-cache/eljcut-osc-stage-optical/, DRC with parity, two
# runs compared (DS-287). The tracked EL board is hashed before and after. KiCad runs are serial.
# Usage: run_cut.sh --cut [OUT_DIR]   (default .circuit-cache/el-joint/cut)
set -euo pipefail
if [ "${1:-}" != --cut ]; then echo "el_joint_parts: pass --cut to cut the EL reserves on a copy; nothing run"; exit 0; fi
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
S=scripts/stack/studies/el_joint_parts
O=${2:-.circuit-cache/el-joint/cut}
PY=${SHAPELY_PYTHON:-/home/user/venv312/bin/python}
SRC=.circuit-cache/eljs4-osc-stage-optical
T=.circuit-cache/eljcut-osc-stage-optical
F='/^swig\/python/d;/Debug: Adding duplicate image handler/d'
FIXED="boards/osc-stage-optical/osc-stage-optical.kicad_pcb design/stack/geometry/parameters.json $SRC/osc-stage-optical.kicad_pcb
 design/grid/placements.lock.json"
export PYTHONDONTWRITEBYTECODE=1
one() {
  rm -rf "./$O" "./$T"; mkdir -p "$O"
  sha256sum $FIXED > "$O/fixed-inputs.sha256"
  cp -r "$SRC" "$T"
  bash scripts/kicad/run.sh python3 $S/cut_reserve.py "$SRC/osc-stage-optical.kicad_pcb" "$T/osc-stage-optical.kicad_pcb" \
    "$O/cut.json" 2>&1 | sed -e "$F"
  [ -s "$O/cut.json" ] || { echo "STOP: oracle cut failed"; exit 1; }
  # control: the source board loaded and saved with no change (the oracle's save normalisation)
  bash scripts/kicad/run.sh python3 $S/place_joint.py --resave "$SRC/osc-stage-optical.kicad_pcb" "$O/resave.kicad_pcb" 2>&1 | sed -e "$F"
  bash scripts/kicad/run.sh python3 $S/place_joint.py --read "$T/osc-stage-optical.kicad_pcb" "$O/after-osc-stage-optical.json" 2>&1 | sed -e "$F"
  bash scripts/kicad/run.sh kicad-cli pcb drc --schematic-parity --format json --severity-all -o "$O/drc-EL.json" \
    "$T/osc-stage-optical.kicad_pcb" > /dev/null
  sha256sum $FIXED > "$O/fixed-inputs-after.sha256"
  cmp "$O/fixed-inputs.sha256" "$O/fixed-inputs-after.sha256"
  (cd .circuit-cache && find eljcut-osc-stage-optical -type f | sort | xargs sha256sum) > "$O/tree.sha256"
}
one
rm -rf "./$O-a"; cp -a "$O" "$O-a"
one
if diff -rq -I '"date":' "$O-a" "$O" > "$O-repro.txt"; then echo "two runs identical (run-date line left out)"
else echo "two runs differ:"; cat "$O-repro.txt"; fi
$PY $S/check_cut.py "$O" $S/result-ds301-cut.json
