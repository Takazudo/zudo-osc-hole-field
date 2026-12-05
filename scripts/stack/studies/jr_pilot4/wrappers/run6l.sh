#!/usr/bin/env bash
cd /home/user/wt-a
export PYTHONDONTWRITEBYTECODE=1 JR4_STACK=6l HEAVY_GUARD_MAX_RUN=18000
t0=$(date +%s)
bash $HOME/.claude/scripts/heavy-guard.sh -- bash scripts/stack/studies/jr_pilot4/s2_run.sh .circuit-cache/jr-pilot4-prep .circuit-cache/jr-pilot4-6l
rc=$?
echo "END rc $rc wall $(( $(date +%s) - t0 ))s"
