#!/usr/bin/env bash
# EL joint parts task stage 4 (brief C Revision 4, DS-297): the joint parts on new cache copies of the stage 3 EL and
# P boards (.circuit-cache/fh12s3-*, only read). Each copy goes to .circuit-cache/eljs4-<id>/ beside the stage 3
# variant schematic (run_joint.sh output, .circuit-cache/eljv-<id>/) for native schematic parity; the same unmodified
# board beside the same schematic (.circuit-cache/eljs4base-<id>/) is the baseline. Run twice and compared (DS-287).
# Usage: run_s4.sh --stage4 [OUT_DIR] [VARIANT_RUN]   (defaults .circuit-cache/el-joint/s4, .circuit-cache/el-joint/run)
set -euo pipefail
if [ "${1:-}" != --stage4 ]; then echo "el_joint_parts: pass --stage4 to place the joint parts; nothing run"; exit 0; fi
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
S=scripts/stack/studies/el_joint_parts
O=${2:-.circuit-cache/el-joint/s4}
V=${3:-.circuit-cache/el-joint/run}
PY=${SHAPELY_PYTHON:-/home/user/venv312/bin/python}
BOARDS="EL:osc-stage-optical P:osc-control"
FIXED="design/stack/geometry/stack-candidate.json design/grid/placements.lock.json design/stack/geometry/links/link-gate.json
 .circuit-cache/fh12s3-osc-stage-optical/osc-stage-optical.kicad_pcb .circuit-cache/fh12s3-osc-control/osc-control.kicad_pcb
 $V/netlists/osc-stage-optical.net $V/netlists/osc-control.net $V/board-net-tokens.json"
F='/^swig\/python/d;/Debug: Adding duplicate image handler/d'
export PYTHONDONTWRITEBYTECODE=1
oracle() { bash scripts/kicad/run.sh python3 "$@" 2>&1 | sed -e "$F"; }
one() {
  rm -rf "$O"; mkdir -p "$O"
  sha256sum $FIXED > "$O/fixed-inputs.sha256"
  oracle $S/place_joint.py --read .circuit-cache/fh12s3-osc-control/osc-control.kicad_pcb "$O/before-osc-control.json"
  oracle $S/place_joint.py --read .circuit-cache/fh12s3-osc-stage-optical/osc-stage-optical.kicad_pcb "$O/before-osc-stage-optical.json"
  $PY $S/tab_outline.py "$O/before-osc-control.json" "$O/outline.json"
  for row in $BOARDS; do
    key=${row%%:*}; id=${row#*:}
    for T in .circuit-cache/eljs4-$id .circuit-cache/eljs4base-$id; do
      rm -rf "./$T"; mkdir -p "$T"
      cp -r .circuit-cache/eljv-$id/$id.kicad_sch .circuit-cache/eljv-$id/sheets .circuit-cache/eljv-$id/sym-lib-table \
        .circuit-cache/eljv-$id/fp-lib-table "$T/"
      cp .circuit-cache/fh12s3-$id/$id.kicad_pro "$T/"
      if [ -f .circuit-cache/fh12s3-$id/$id.kicad_dru ]; then cp .circuit-cache/fh12s3-$id/$id.kicad_dru "$T/"; fi
    done
    cp .circuit-cache/fh12s3-$id/$id.kicad_pcb .circuit-cache/eljs4base-$id/
    # control: the stage 3 board loaded and saved with no change, for the item comparison in check_s4.py
    oracle $S/place_joint.py --resave .circuit-cache/fh12s3-$id/$id.kicad_pcb "$O/resave-$id.kicad_pcb"
    extra=""; if [ "$key" = P ]; then extra="$O/outline.json"; fi
    oracle $S/place_joint.py .circuit-cache/fh12s3-$id/$id.kicad_pcb .circuit-cache/eljs4-$id/$id.kicad_pcb $key \
      "$V/netlists/$id.net" "$O/place-$key.json" $extra
    oracle $S/place_joint.py --read .circuit-cache/eljs4-$id/$id.kicad_pcb "$O/after-$id.json"
    for x in ".circuit-cache/eljs4-$id:drc-$key" ".circuit-cache/eljs4base-$id:drc-base-$key"; do
      bash scripts/kicad/run.sh kicad-cli pcb drc --schematic-parity --format json --severity-all -o "$O/${x#*:}.json" \
        "${x%%:*}/$id.kicad_pcb" > /dev/null
    done
  done
  $PY $S/tab_outline.py --check "$O/before-osc-control.json" "$O/after-osc-control.json" > "$O/outline-check.json" || true
  $PY $S/pad_check.py "$O/after-osc-stage-optical.json" "$O/after-osc-control.json" "$V/board-net-tokens.json" \
    "$O/pad-check.json" || true
  sha256sum $FIXED > "$O/fixed-inputs-after.sha256"
  cmp "$O/fixed-inputs.sha256" "$O/fixed-inputs-after.sha256"
  (cd .circuit-cache && find eljs4-* eljs4base-* -type f | sort | xargs sha256sum) > "$O/tree.sha256"
}
one
rm -rf "$O-a"; cp -a "$O" "$O-a"
one
# check_s4.py requires every file but the native DRC reports to match byte for byte and compares those by parity
# items, courtyard items, per-type counts and unconnected counts (DS-287; KiCad picks one item of equal violations)
if diff -rq -I '"date":' "$O-a" "$O" > "$O-repro.txt"; then echo "two runs identical (only the run-date line of native reports left out)"
else echo "two runs differ:"; cat "$O-repro.txt"; fi
$PY $S/check_s4.py "$O" "$V" $S/result-stage4.json
