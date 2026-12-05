#!/usr/bin/env bash
# JR pilot pictures: one SVG per copper layer with the outline (kicad-cli pcb export svg through scripts/kicad/run.sh,
# board area only, zones as filled on the board), gzip-compressed to .svgz; B.Cu is drawn mirrored, as seen from
# the back. Usage: bash scripts/stack/studies/jr_pilot/s3_pictures.sh BOARD OUT_DIR   (repository root)
set -euo pipefail
cd "$(dirname "$0")/../../../.."
B=$1; OUT=$2; mkdir -p "$OUT"
for L in F.Cu In1.Cu In2.Cu In3.Cu In4.Cu B.Cu; do
  m=(); [[ $L == B.Cu ]] && m=(--mirror)
  bash scripts/kicad/run.sh kicad-cli pcb export svg --mode-single --page-size-mode 2 --exclude-drawing-sheet --drill-shape-opt 1 \
    "${m[@]}" --layers "$L,Edge.Cuts" -o "$OUT/jr-pilot-${L%.Cu}.svg" "$B" >/dev/null 2>&1
  gzip -9 -n -f "$OUT/jr-pilot-${L%.Cu}.svg"
  mv "$OUT/jr-pilot-${L%.Cu}.svg.gz" "$OUT/jr-pilot-${L%.Cu}.svgz"
done
ls -la "$OUT"
