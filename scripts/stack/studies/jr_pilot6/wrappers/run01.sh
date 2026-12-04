#!/usr/bin/env bash
# JR pilot 6 stages 0 and 1 and the 8L starting copy, under heavy-guard. Environment: HEAVY_GUARD_MAX_RUN=7200, PYTHONDONTWRITEBYTECODE=1.
# Usage: run01.sh START_COMMIT
cd /home/user/wt-a
export PYTHONDONTWRITEBYTECODE=1 HEAVY_GUARD_MAX_RUN=7200
D=scripts/stack/studies/jr_pilot6; P=.circuit-cache/jr-pilot6-prep; P5=/mnt/project-files/osc-fh12-variant/jr-pilot5
t0=$(date +%s)
bash $HOME/.claude/scripts/heavy-guard.sh -- bash -c "
set -e
bash $D/s0_run.sh ${1:?start commit}
bash $D/s1_run.sh .circuit-cache/jr-pilot6-base $P
w1=\$(git show d583550e:scripts/stack/studies/jr_pilot5/durable-files.sha256 | grep '  prep/board-stage1.kicad_pcb\$' | cut -d' ' -f1)
/home/user/venv312/bin/python $D/s1_diff.py $P/stage1/board-stage1.kicad_pcb $P5/prep/board-stage1.kicad_pcb \$w1 $P/stage1/diff.json
bash $D/s8_run.sh $P $P/s8
w8=\$(git show d583550e:scripts/stack/studies/jr_pilot5/durable-files.sha256 | grep '  8l-copy/osc-jack-right.kicad_pcb\$' | cut -d' ' -f1)
/home/user/venv312/bin/python $D/s1_diff.py $P/s8/osc-jack-right.kicad_pcb $P5/8l-copy/osc-jack-right.kicad_pcb \$w8 $P/s8/diff.json
/home/user/venv312/bin/python $D/s1_record.py $P $D/prep.json
"
rc=$?
echo "END rc $rc wall $(( $(date +%s) - t0 ))s"
