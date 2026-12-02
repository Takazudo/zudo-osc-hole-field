#!/usr/bin/env bash
# JR pilot 5 reproducibility: class 6 again on one branch from its board after class 5, in a fresh folder
# .circuit-cache/jr-pilot5-r<branch>/, under heavy-guard. Usage: repro.sh 6l|8l
# Environment: PYTHONDONTWRITEBYTECODE=1, JR4_STACK=<branch>, HEAVY_GUARD_MAX_RUN=18000; 8l: JR4_START_BOARD as run-branch.sh.
cd /home/user/wt-a
B=${1:?branch}; SRC=.circuit-cache/jr-pilot5-$B; R=.circuit-cache/jr-pilot5-r$B; P=.circuit-cache/jr-pilot5-prep
export PYTHONDONTWRITEBYTECODE=1 JR4_STACK=$B HEAVY_GUARD_MAX_RUN=18000
[[ $B == 8l ]] && export JR4_START_BOARD=$P/s8/osc-jack-right.kicad_pcb
rm -rf ./$R; mkdir -p $R/stage2
for f in fp-lib-table sym-lib-table osc-jack-right.kicad_dru osc-jack-right.kicad_pro osc-jack-right.kicad_sch; do cp -p $P/$f $R/; done
cp -a $P/sheets $R/
for n in 1 2 3 4 5; do cp -p $SRC/stage2/prop-$n-* $SRC/stage2/rec-$n-* $R/stage2/; done
cp -p $SRC/stage2/board-after-5.kicad_pcb $SRC/stage2/dump-5.json $SRC/stage2/islands-5.json $R/stage2/
t0=$(date +%s)
bash $HOME/.claude/scripts/heavy-guard.sh -- bash scripts/stack/studies/jr_pilot5/s2_run.sh $P $R 6 6
rc=$?
echo "END rc $rc wall $(( $(date +%s) - t0 ))s"
