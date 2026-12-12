#!/usr/bin/env bash
# JR fixed-cap relief, step C6 (manager decision 2026-12-06, brief Addendum 2): classes 7 to 9, the swap pass (standard
# vias, refilled basis) and the final sort on the C4 board (run D with the in-pad rung), in a fresh copy of its trial
# folder, within a 6 h wall budget. Every oracle step runs through heavy-guard; host python for the sorts.
#   1 copy trial/D/jr-L2 to trial/D6/jr-L2 after checking its class 1 to 6 hash list and board (b100543f...)
#   2 s2_run.sh classes 7 to 9 (FROM_CLASS 7); a DRC error, parity item or changed earlier copper is a STOP (exit 1)
#   3 stage 3 of the board after class 9 (s3_run.sh) and its sort (s3_sort.py): the refilled open edges after class 9
#   4 the swap pass (s2b_run.sh) in a copy of the route folder, its queue checked against step 3's list; its safety stop
#     is the time left in the budget less a 1,800 s reserve for step 5 (ASSUMED split)
#   5 stage 3 of the board after the swap pass and its sort: the final refilled open edges; gate B at most 140 (ASSUMED)
# Usage: bash scripts/stack/studies/jr_relief_cap/c6_run.sh   (repository root). Unvalidated draft tooling; scratch boards.
set -uo pipefail
cd "$(dirname "$0")/../../../.."
D=scripts/stack/studies/jr_relief_cap; PY=${PY:-/home/user/venv312/bin/python}; G=.circuit-cache/jr-relief-cap
SRC=$G/trial/D/jr-L2; T=$G/trial/D6/jr-L2; OUT=$D/c6; BUDGET=21600; RESERVE=1800
export PYTHONDONTWRITEBYTECODE=1 JR4_STACK=8l
HG() { bash $HOME/.claude/scripts/heavy-guard.sh --max-run "$1" -- "${@:2}"; }
t0=$(date +%s); el() { echo $(( $(date +%s) - t0 )); }
stop() { echo "STOP: $*"; echo "C6 END stop wall $(el)"; exit 1; }
mkdir -p "$OUT"
(cd $SRC/route/stage2 && sha256sum -c --quiet files.sha256) || stop "C4 class 1 to 6 outputs differ from their hash list"
[[ $(sha256sum < $SRC/route/stage2/board-stage2.kicad_pcb | cut -c1-8) == b100543f ]] || stop "C4 board is not b100543f"
rm -rf ./$G/trial/D6; mkdir -p $G/trial/D6; cp -a $SRC $T
echo "== C6 step 2 classes 7 to 9 (wall $(el))"
HG 14400 env JR_ST0=$T/stage0.json JR4_START_BOARD=$T/start.kicad_pcb bash $D/s2_run.sh $T/prep $T/route 9 7 \
  || stop "classes 7 to 9 (see the lines above)"
echo "classes 7 to 9 done wall $(el)"
[[ -f $T/route/stage2/board-after-9.kicad_pcb ]] || stop "no board after class 9 (safety stop before class 9)"
echo "== C6 step 3 stage 3 after class 9 (wall $(el))"
HG 7200 env S3_START_BOARD=$T/start.kicad_pcb bash $D/s3_run.sh $T/prep $T/route stage2/board-after-9.kicad_pcb stage3-after9 $T/start.kicad_pcb \
  || stop "stage 3 after class 9"
python3 -c "import json,sys; s=json.load(open('$T/route/stage3-after9/final/drc-summary.json')); print('after 9 refill DRC errors', s['rule_errors'], 'parity', s['schematic_parity_issues']); sys.exit(1 if s['rule_errors'] or s['schematic_parity_issues'] else 0)" \
  || stop "after class 9 refill DRC error or parity item"
$PY $D/s3_sort.py $T/route $T/stage0.json $OUT/open-edges-after-9.json $OUT/open-edges-after-9.svgz $OUT/copper-use-after-9.json stage3-after9 | tail -3
left=$(( BUDGET - $(el) - RESERVE ))
echo "== C6 step 4 swap pass, safety stop $left s process time (wall $(el))"
if (( left < 600 )); then
  echo "swap pass NOT RUN: $left s left in the 6 h budget"; echo "$left" > $OUT/swap-not-run
else
  rm -rf ./$G/trial/D6/swap; cp -a $T/route $G/trial/D6/swap; W=$G/trial/D6/swap
  HG $(( left + 3600 )) env JRC_SWAP_SAFETY_SEC=$left bash $D/s2b_run.sh $W $G/jr $T/stage0.json $OUT/open-edges-after-9.json none
  rc=$?; echo "swap rc $rc wall $(el)"
  [[ $rc == 1 ]] && stop "swap pass: DRC error, parity item, changed copper or raised open edges"
  [[ $rc == 3 ]] && stop "swap queue differs from the after-class-9 list"
  [[ $rc == 0 || $rc == 4 ]] || stop "swap pass exit $rc"
  echo "== C6 step 5 final stage 3 (wall $(el))"
  HG 7200 env S3_START_BOARD=$T/start.kicad_pcb bash $D/s3_run.sh $T/prep $W stage2/board-after-swap.kicad_pcb stage3 $T/start.kicad_pcb \
    || stop "final stage 3"
  python3 -c "import json,sys; s=json.load(open('$W/stage3/final/drc-summary.json')); print('final refill DRC errors', s['rule_errors'], 'parity', s['schematic_parity_issues']); sys.exit(1 if s['rule_errors'] or s['schematic_parity_issues'] else 0)" \
    || stop "final refill DRC error or parity item"
  $PY $D/s3_sort.py $W $T/stage0.json $OUT/open-edges-final.json $OUT/open-edges-final.svgz $OUT/copper-use.json stage3 | tail -3
  cp -p $W/stage2/open-edges-swap-check.json $OUT/
fi
echo "C6 END ok wall $(el)"
