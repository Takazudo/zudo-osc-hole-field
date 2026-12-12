#!/usr/bin/env bash
# JR pilot 6b stage 3 (DS-321; copied from JR pilot 6 stage 3, DS-317; as pilot 5: as pilot 4, plus the uncapped dangling-via count, s3_dangling.py): final checks of the stage 2 board in ROUTE_DIR, all through the oracle.
# Final refill DRC (s2_drc.sh: kicad-cli pcb drc --schematic-parity --refill-zones), the complete native ratsnest on the
# board as saved (ratsnest.py) and after an in-memory refill (s0_edges.py refill), the clusters of the open nets
# (s3_ends.py), the -12V islands and plane areas (s2_islands.py), on 6L the -12V completion with the In3.Cu fill
# removed (s3_m12.py, on a scratch copy), the plane and copper figures (s3_figures.py), the footprint poses against the
# base (s3_poses.py), a dump of the board (grid_dump.py) and the stage 1 board's open edges after a refill. Then the
# pictures per copper layer (s3_pictures.sh; JR4_STACK=8l adds In5.Cu and In6.Cu). finish_routes.py is not run. Nothing here writes the board.
# Usage: bash scripts/stack/studies/jr_relief_cap/s3_run.sh PREP_DIR ROUTE_DIR BOARD OUT POSE_BASE_BOARD   (repository root).
# JR pilot 6b runs it once: PREP_DIR the start folder (its stage1/board-stage1.kicad_pcb), BOARD
# stage2/board-after-swap.kicad_pcb (the final board) to OUT stage3, poses against the 8L copy before routing
# (POSE_BASE_BOARD). The board is first copied to the working board.
# Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
PREP=${1:?prep}; DIR=${2:?route dir}; BRD=${3:?board}; ON=${4:?out}; POSEB=${5:?pose base board}
for x in "$PREP" "$DIR"; do [[ $x == .circuit-cache/jr-relief-cap/* ]] || { echo "refusing $x" >&2; exit 2; }; done
D=scripts/stack/studies/jr_relief_cap
PCB=$DIR/osc-jack-right.kicad_pcb; O=$DIR/$ON
cp -p "$DIR/$BRD" "$PCB"
rm -rf "$O"; mkdir -p "$O"
q() { grep -v 'Debug:' | tail -${1:-1}; }
k() { bash scripts/kicad/run.sh python3 "$@" 2>&1 | q; }
bash $D/s2_drc.sh "$DIR" "$O/final" | tail -2
k scripts/pcbgen/ratsnest.py "$PCB" "$O/ratsnest.json"
k $D/s0_edges.py "$PCB" "$O/edges.json" refill
k $D/s0_edges.py "${S3_START_BOARD:-$PREP/stage1/board-stage1.kicad_pcb}" "$O/edges-stage1.json" refill
k $D/s3_ends.py "$PCB" "$O/ends.json"
k $D/s2_islands.py "$PCB" "$O/islands.json"
k $D/s3_figures.py "$PCB" "$O/figures.json"
M12=
if [[ ${JR4_STACK:-6l} == 6l ]]; then
  mkdir -p "$O/m12"; cp -p "$DIR/osc-jack-right.kicad_pro" "$O/m12/m12.kicad_pro"
  k $D/s3_m12.py "$PCB" "$O/m12/m12.kicad_pcb" "$O/m12.json"
  M12=m12.json
fi
k $D/s3_poses.py "$POSEB" "$PCB" "$O/poses.json"
k $D/s3_dangling.py "$O/dangling.json" "$PCB"
k scripts/pcbgen/grid_dump.py "$PCB" "$O/dump.json"
mkdir -p "$O/pic"; cp -p "$PCB" "$O/pic/osc-jack-right.kicad_pcb"; cp -p "$DIR/osc-jack-right.kicad_pro" "$O/pic/"
bash $D/s3_pictures.sh "$O/pic/osc-jack-right.kicad_pcb" "$O/pictures" | tail -1
rm -f "$O/pic/osc-jack-right-refilled.kicad_pcb"
(cd "$O" && sha256sum ratsnest.json edges.json edges-stage1.json ends.json islands.json figures.json $M12 poses.json dangling.json final/drc-summary.json pictures/*.svgz > files.sha256)
head -2 "$O/files.sha256"
