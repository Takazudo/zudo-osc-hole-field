#!/usr/bin/env bash
cd /home/user/wt-a
export PYTHONDONTWRITEBYTECODE=1 JR4_STACK=8l HEAVY_GUARD_MAX_RUN=18000 JR4_START_BOARD=.circuit-cache/jr-pilot4-prep/s8/osc-jack-right.kicad_pcb
t0=$(date +%s)
bash $HOME/.claude/scripts/heavy-guard.sh -- bash scripts/stack/studies/jr_pilot4/s2_run.sh .circuit-cache/jr-pilot4-prep $1 ${2:-9}
rc=$?
echo "END rc $rc wall $(( $(date +%s) - t0 ))s"
