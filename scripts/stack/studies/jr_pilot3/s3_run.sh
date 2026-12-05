#!/usr/bin/env bash
# JR pilot 3 stage 3 (brief Revision 1, DS-312): final checks of the stage 2 board in ROUTE_DIR, all through the oracle.
# Final refill DRC (s2_drc.sh: kicad-cli pcb drc --schematic-parity --refill-zones), the complete native ratsnest on the
# board as saved (ratsnest.py) and after an in-memory refill (s0_edges.py refill), the clusters of the open nets
# (s3_ends.py), the -12V In3.Cu islands, the plane and copper figures (s3_figures.py), the footprint poses against the
# base (s3_poses.py), a dump of the board (grid_dump.py) and the stage 1 board's open edges after a refill. Then the
# pictures per copper layer (s3_pictures.sh). finish_routes.py is not run. Nothing here writes the board.
# Usage: bash scripts/stack/studies/jr_pilot3/s3_run.sh PREP_DIR ROUTE_DIR   (repository root; output in ROUTE_DIR/stage3)
# Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
PREP=${1:?prep}; DIR=${2:?route dir}
for x in "$PREP" "$DIR"; do [[ $x == .circuit-cache/jr-pilot3-* ]] || { echo "refusing $x" >&2; exit 2; }; done
D=scripts/stack/studies/jr_pilot3; BASE=.circuit-cache/jr-pilot3-base
PCB=$DIR/osc-jack-right.kicad_pcb; O=$DIR/stage3
cmp -s "$PCB" "$DIR/stage2/board-stage2.kicad_pcb" || { echo "STOP: the board differs from stage2/board-stage2.kicad_pcb" >&2; exit 1; }
rm -rf "$O"; mkdir -p "$O"
q() { grep -v 'Debug:' | tail -${1:-1}; }
k() { bash scripts/kicad/run.sh python3 "$@" 2>&1 | q; }
bash $D/s2_drc.sh "$DIR" "$O/final" | tail -2
k scripts/pcbgen/ratsnest.py "$PCB" "$O/ratsnest.json"
k $D/s0_edges.py "$PCB" "$O/edges.json" refill
k $D/s0_edges.py "$PREP/stage1/board-stage1.kicad_pcb" "$O/edges-stage1.json" refill
k $D/s3_ends.py "$PCB" "$O/ends.json"
k $D/s2_islands.py "$PCB" "$O/islands.json"
k $D/s3_figures.py "$PCB" "$O/figures.json"
k $D/s3_poses.py "$BASE/osc-jack-right.kicad_pcb" "$PCB" "$O/poses.json"
k scripts/pcbgen/grid_dump.py "$PCB" "$O/dump.json"
mkdir -p "$O/pic"; cp -p "$PCB" "$O/pic/osc-jack-right.kicad_pcb"; cp -p "$DIR/osc-jack-right.kicad_pro" "$O/pic/"
bash $D/s3_pictures.sh "$O/pic/osc-jack-right.kicad_pcb" "$O/pictures" | tail -1
rm -f "$O/pic/osc-jack-right-refilled.kicad_pcb"
(cd "$O" && sha256sum ratsnest.json edges.json edges-stage1.json ends.json islands.json figures.json poses.json final/drc-summary.json pictures/*.svgz > files.sha256)
head -2 "$O/files.sha256"
