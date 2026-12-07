#!/usr/bin/env bash
# JR pilot 3 pictures: one SVG per copper layer with the outline (kicad-cli pcb export svg through scripts/kicad/run.sh,
# board area only), gzip-compressed to .svgz; B.Cu is drawn mirrored, as seen from the back. The zones are refilled
# first on a copy (BOARD-refilled.kicad_pcb with the project file beside it, so the rules apply); the board itself is
# not changed. Usage: bash scripts/stack/studies/jr_relief_cap/s3_pictures.sh BOARD OUT_DIR   (repository root)
set -euo pipefail
cd "$(dirname "$0")/../../../.."
SRC=$1; OUT=$2; mkdir -p "$OUT"
B=${SRC%.kicad_pcb}-refilled.kicad_pcb
cp -p "$SRC" "$B"; cp -p "${SRC%.kicad_pcb}.kicad_pro" "${B%.kicad_pcb}.kicad_pro"
bash scripts/kicad/run.sh python3 -c "import pcbnew,sys; b=pcbnew.LoadBoard(sys.argv[1]); assert pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(sys.argv[1])" "$B" >/dev/null 2>&1
LAYERS="F.Cu In1.Cu In2.Cu In3.Cu In4.Cu B.Cu"; [[ ${JR4_STACK:-6l} == 8l ]] && LAYERS="F.Cu In1.Cu In2.Cu In3.Cu In4.Cu In5.Cu In6.Cu B.Cu"
for L in $LAYERS; do
  m=(); [[ $L == B.Cu ]] && m=(--mirror)
  bash scripts/kicad/run.sh kicad-cli pcb export svg --mode-single --page-size-mode 2 --exclude-drawing-sheet --drill-shape-opt 1 \
    "${m[@]}" --layers "$L,Edge.Cuts" -o "$OUT/jr-relief-cap-${L%.Cu}.svg" "$B" >/dev/null 2>&1
  gzip -9 -n -f "$OUT/jr-relief-cap-${L%.Cu}.svg"
  mv "$OUT/jr-relief-cap-${L%.Cu}.svg.gz" "$OUT/jr-relief-cap-${L%.Cu}.svgz"
done
ls -la "$OUT"
