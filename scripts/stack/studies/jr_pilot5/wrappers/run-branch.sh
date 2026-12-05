#!/usr/bin/env bash
# JR pilot 5 stage 2 on one branch under heavy-guard. Usage: run-branch.sh 6l|8l ROUTE_DIR [LAST_CLASS] [FROM_CLASS]
# Environment: PYTHONDONTWRITEBYTECODE=1, JR4_STACK=<branch>, HEAVY_GUARD_MAX_RUN=18000 (the 14,400 s safety stop + 3,600 s),
# 8l: JR4_START_BOARD=.circuit-cache/jr-pilot5-prep/s8/osc-jack-right.kicad_pcb.
cd /home/user/wt-a
B=${1:?branch}; DIR=${2:?route dir}
export PYTHONDONTWRITEBYTECODE=1 JR4_STACK=$B HEAVY_GUARD_MAX_RUN=18000
[[ $B == 8l ]] && export JR4_START_BOARD=.circuit-cache/jr-pilot5-prep/s8/osc-jack-right.kicad_pcb
t0=$(date +%s)
bash $HOME/.claude/scripts/heavy-guard.sh -- bash scripts/stack/studies/jr_pilot5/s2_run.sh .circuit-cache/jr-pilot5-prep "$DIR" ${3:-9} ${4:-1}
rc=$?
echo "END rc $rc wall $(( $(date +%s) - t0 ))s"
