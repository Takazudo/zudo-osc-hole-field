#!/usr/bin/env bash
# JR pilot 6 reproducibility, each in a fresh folder under heavy-guard. Usage: repro.sh class6|swap
#   class6: class 6 again from the 8L board after class 5 (.circuit-cache/jr-pilot6-r6/);
#   swap:   the swap pass again from the board after class 9 (.circuit-cache/jr-pilot6-rswap/), to the record run's trial count.
# Environment: PYTHONDONTWRITEBYTECODE=1, JR4_STACK=8l, HEAVY_GUARD_MAX_RUN=18000,
# JR4_START_BOARD=.circuit-cache/jr-pilot6-prep/s8/osc-jack-right.kicad_pcb.
cd /home/user/wt-a
W=${1:?class6|swap}; SRC=.circuit-cache/jr-pilot6-8l; P=.circuit-cache/jr-pilot6-prep
export PYTHONDONTWRITEBYTECODE=1 JR4_STACK=8l HEAVY_GUARD_MAX_RUN=18000 JR4_START_BOARD=$P/s8/osc-jack-right.kicad_pcb
[[ $W == class6 ]] && R=.circuit-cache/jr-pilot6-r6 || R=.circuit-cache/jr-pilot6-rswap
rm -rf ./$R; mkdir -p $R/stage2
for f in fp-lib-table sym-lib-table osc-jack-right.kicad_dru osc-jack-right.kicad_pro osc-jack-right.kicad_sch; do cp -p $P/$f $R/; done
cp -a $P/sheets $R/
t0=$(date +%s)
if [[ $W == class6 ]]; then
  for n in 1 2 3 4 5; do cp -p $SRC/stage2/prop-$n-* $SRC/stage2/rec-$n-* $R/stage2/; done
  cp -p $SRC/stage2/board-after-5.kicad_pcb $SRC/stage2/dump-5.json $SRC/stage2/islands-5.json $R/stage2/
  bash $HOME/.claude/scripts/heavy-guard.sh -- bash scripts/stack/studies/jr_pilot6/s2_run.sh $P $R 6 6
else
  cp -p $SRC/stage2/prop-[1-9]-*.json $SRC/stage2/rec-[1-9]-*.json $SRC/stage2/board-after-9.kicad_pcb $SRC/stage2/dump-9.json $SRC/stage2/padshapes.json $R/stage2/
  # the record run (.circuit-cache/jr-pilot6-swap) ended at the safety stop: replay to its recorded trial count
  MT=$(python3 -c "import json;r=json.load(open('.circuit-cache/jr-pilot6-swap/stage2/rec-s-swap.json'));print(r['safety_stop_trial'] if r['safety_stop_trial'] is not None else 'none')")
  bash $HOME/.claude/scripts/heavy-guard.sh -- bash scripts/stack/studies/jr_pilot6/s2b_run.sh $R $MT
fi
rc=$?
echo "END rc $rc wall $(( $(date +%s) - t0 ))s"
