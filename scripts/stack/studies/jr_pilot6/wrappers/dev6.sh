#!/usr/bin/env bash
# JR pilot 6 development check of class 6 (not a record): in .circuit-cache/jr-pilot6-dev<branch>/, a copy of the branch's
# board after class 5 with the project files, run s2_fanout.py, apply its proposal, the native DRC gate and the join check.
# Usage: dev6.sh 6l|8l [skip-fanout]. Environment: PYTHONDONTWRITEBYTECODE=1, JR4_STACK=<branch>.
cd /home/user/wt-a
B=${1:?branch}; P=.circuit-cache/jr-pilot6-prep; SRC=.circuit-cache/jr-pilot6-$B/stage2; DV=.circuit-cache/jr-pilot6-dev$B; S=$DV/stage2
D=scripts/stack/studies/jr_pilot6
export PYTHONDONTWRITEBYTECODE=1 JR4_STACK=$B
mkdir -p $S
for f in fp-lib-table sym-lib-table osc-jack-right.kicad_dru osc-jack-right.kicad_pro osc-jack-right.kicad_sch; do cp -p $P/$f $DV/; done
cp -a $P/sheets $DV/
cp -p $SRC/prop-[1-5]-* $SRC/rec-[1-5]-* $SRC/dump-5.json $SRC/islands-5.json $SRC/board-after-5.kicad_pcb $S/
cp -p $S/board-after-5.kicad_pcb $DV/osc-jack-right.kicad_pcb
if [[ ${2:-} != skip-fanout ]]; then
  /home/user/venv312/bin/python $D/s2_fanout.py $S/dump-5.json $D/stage0.json $S/islands-5.json $S/prop-6-fanout.json $S/rec-6-fanout.json || exit 1
fi
bash $D/s2_apply.sh $DV $S/prop-6-fanout.json $S/dump-6.json .circuit-cache/jr-pilot6-base 2>&1 | grep -v Debug | tail -1
bash $D/s2_drc.sh $DV $S/drc-6 | tail -20
bash scripts/kicad/run.sh python3 $D/s2_joins.py $DV/osc-jack-right.kicad_pcb $S/rec-6-fanout.json $S/joins-6.json 2>&1 | grep -v Debug | tail -1
