#!/usr/bin/env bash
cd /home/user/wt-a
export PYTHONDONTWRITEBYTECODE=1 HEAVY_GUARD_MAX_RUN=18000
t0=$(date +%s)
bash $HOME/.claude/scripts/heavy-guard.sh -- bash -c '
set -e
mkdir -p .circuit-cache/jr-pilot4-r2
bash scripts/stack/studies/jr_pilot4/s8_run.sh .circuit-cache/jr-pilot4-prep .circuit-cache/jr-pilot4-r2/s8
JR4_STACK=8l JR4_START_BOARD=.circuit-cache/jr-pilot4-r2/s8/osc-jack-right.kicad_pcb bash scripts/stack/studies/jr_pilot4/s2_run.sh .circuit-cache/jr-pilot4-prep .circuit-cache/jr-pilot4-r1 6
'
rc=$?
echo "END rc $rc wall $(( $(date +%s) - t0 ))s"
