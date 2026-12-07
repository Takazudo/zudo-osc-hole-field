#!/usr/bin/env bash
# JR ways out, stage 2 (DS-342): the 10-layer scratch run on JR. The C4 trial's start board (run D, in-pad trial, eight
# layers, prepared by trial.sh) is copied to ten layers (s10_make.py), then classes 1 to 9 with the in-pad rung
# (JRD_INPAD=1), the swap pass on the refilled basis and stage 3 with its sort, as C6, within a 6 h wall budget counted
# from the start of class 1. Every oracle step runs through heavy-guard; host python for the sorts.
#   0 seed .circuit-cache/jr-ways-out/jr (the base project and rule files) from jr-relief-cap/jr; check the C4 trial
#     hash list and copy its preparation folder, stage 0 record and start board
#   1 s10_make.py; project and rule files compared with the base; start DRC (0 errors, parity 0, else STOP)
#   2 s2_run.sh classes 1 to 9 (JR4_STACK=10l); a DRC error, parity item or changed earlier copper is a STOP (exit 1)
#   3 stage 3 after class 9 and its sort; 4 the swap pass, its safety stop the budget left less 1,800 s (ASSUMED split);
#   5 final stage 3 and sort; gate L at most 140 open edges (ASSUMED)
# Usage: bash scripts/stack/studies/jr_ways_out/l10_run.sh   (repository root). Unvalidated draft tooling; scratch boards.
set -uo pipefail
cd "$(dirname "$0")/../../../.."
D=scripts/stack/studies/jr_ways_out; PY=${PY:-/home/user/venv312/bin/python}; G=.circuit-cache/jr-ways-out
C4=.circuit-cache/jr-relief-cap/trial/D/jr-L2; T=$G/l10; OUT=$D/l10; BUDGET=21600; RESERVE=1800
export PYTHONDONTWRITEBYTECODE=1 JR4_STACK=10l JRD_INPAD=1
HG() { bash $HOME/.claude/scripts/heavy-guard.sh --max-run "$1" -- "${@:2}"; }
el() { echo $(( $(date +%s) - t0 )); }
stop() { echo "STOP: $*"; echo "L10 END stop wall $(el)"; exit 1; }
t0=$(date +%s); mkdir -p "$OUT"
(cd $C4/route/stage2 && sha256sum -c --quiet files.sha256) || stop "C4 trial outputs differ from their hash list"
[[ $(sha256sum < $C4/route/stage2/board-stage2.kicad_pcb | cut -c1-8) == b100543f ]] || stop "C4 board is not b100543f"
rm -rf ./$G/jr ./$T; mkdir -p $G $T; cp -a .circuit-cache/jr-relief-cap/jr $G/jr
cp -a $C4/prep $T/prep; cp -p $C4/stage0.json $C4/start.kicad_pcb $T/; mv $T/start.kicad_pcb $T/start-8l.kicad_pcb
echo "== L10 step 1 ten-layer copy"
# input beside a copy of its project file, so pcbnew keeps the net classes when it saves (as s2_apply.sh)
cp -p $T/start-8l.kicad_pcb $T/prep/s10in.kicad_pcb; cp -p $T/prep/osc-jack-right.kicad_pro $T/prep/s10in.kicad_pro
HG 1800 bash scripts/kicad/run.sh python3 $D/s10_make.py $T/prep/s10in.kicad_pcb $T/prep/osc-jack-right.kicad_pcb $OUT/s10-make.json 2>&1 | grep -v Debug | tail -1
rm -f $T/prep/s10in.kicad_pcb $T/prep/s10in.kicad_pro $T/prep/s10in.kicad_prl
python3 -c "import json,sys; sys.exit(0 if json.load(open('$OUT/s10-make.json'))['verdict']=='PASS' else 1)" || stop "ten-layer copy differs from its source"
rm -f $T/prep/osc-jack-right.kicad_prl; cp -p $C4/prep/osc-jack-right.kicad_prl $T/prep/ 2>/dev/null
cmp $G/jr/osc-jack-right.kicad_pro $T/prep/osc-jack-right.kicad_pro || stop "project file changed"
cmp $G/jr/osc-jack-right.kicad_dru $T/prep/osc-jack-right.kicad_dru || stop "rule file changed"
cp -p $T/prep/osc-jack-right.kicad_pcb $T/start.kicad_pcb
HG 1800 bash $D/s2_drc.sh $T/prep $T/drc-start | tail -1
python3 -c "import json,sys; s=json.load(open('$T/drc-start/drc-summary.json')); print('start DRC errors', s['rule_errors'], 'parity', s['schematic_parity_issues']); sys.exit(1 if s['rule_errors'] or s['schematic_parity_issues'] else 0)" \
  || stop "start DRC error or parity item"
t0=$(date +%s)
echo "== L10 step 2 classes 1 to 9 (budget from here)"
HG $BUDGET env JR_ST0=$T/stage0.json JR4_START_BOARD=$T/start.kicad_pcb bash $D/s2_run.sh $T/prep $T/route 9 \
  || stop "classes 1 to 9 (see the lines above)"
echo "classes 1 to 9 done wall $(el)"
[[ -f $T/route/stage2/board-after-9.kicad_pcb ]] || stop "no board after class 9 (safety stop before class 9)"
echo "== L10 step 3 stage 3 after class 9 (wall $(el))"
HG 7200 env S3_START_BOARD=$T/start.kicad_pcb bash $D/s3_run.sh $T/prep $T/route stage2/board-after-9.kicad_pcb stage3-after9 $T/start.kicad_pcb \
  || stop "stage 3 after class 9"
python3 -c "import json,sys; s=json.load(open('$T/route/stage3-after9/final/drc-summary.json')); print('after 9 refill DRC errors', s['rule_errors'], 'parity', s['schematic_parity_issues']); sys.exit(1 if s['rule_errors'] or s['schematic_parity_issues'] else 0)" \
  || stop "after class 9 refill DRC error or parity item"
$PY $D/s3_sort.py $T/route $T/stage0.json $OUT/open-edges-after-9.json $OUT/open-edges-after-9.svgz $OUT/copper-use-after-9.json stage3-after9 | tail -3
left=$(( BUDGET - $(el) - RESERVE ))
echo "== L10 step 4 swap pass, safety stop $left s process time (wall $(el))"
if (( left < 600 )); then
  echo "swap pass NOT RUN: $left s left in the 6 h budget"; echo "$left" > $OUT/swap-not-run
else
  rm -rf ./$T/swap; cp -a $T/route $T/swap; W=$T/swap
  HG $(( left + 3600 )) env JRC_SWAP_SAFETY_SEC=$left bash $D/s2b_run.sh $W $G/jr $T/stage0.json $OUT/open-edges-after-9.json none
  rc=$?; echo "swap rc $rc wall $(el)"
  [[ $rc == 1 ]] && stop "swap pass: DRC error, parity item, changed copper or raised open edges"
  [[ $rc == 3 ]] && stop "swap queue differs from the after-class-9 list"
  [[ $rc == 0 || $rc == 4 ]] || stop "swap pass exit $rc"
  echo "== L10 step 5 final stage 3 (wall $(el))"
  HG 7200 env S3_START_BOARD=$T/start.kicad_pcb bash $D/s3_run.sh $T/prep $W stage2/board-after-swap.kicad_pcb stage3 $T/start.kicad_pcb \
    || stop "final stage 3"
  python3 -c "import json,sys; s=json.load(open('$W/stage3/final/drc-summary.json')); print('final refill DRC errors', s['rule_errors'], 'parity', s['schematic_parity_issues']); sys.exit(1 if s['rule_errors'] or s['schematic_parity_issues'] else 0)" \
    || stop "final refill DRC error or parity item"
  $PY $D/s3_sort.py $W $T/stage0.json $OUT/open-edges-final.json $OUT/open-edges-final.svgz $OUT/copper-use.json stage3 | tail -3
  cp -p $W/stage2/open-edges-swap-check.json $OUT/
fi
echo "L10 END ok wall $(el)"
