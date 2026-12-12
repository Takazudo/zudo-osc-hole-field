#!/usr/bin/env bash
cd /home/user/wt-a
export PYTHONDONTWRITEBYTECODE=1 JR4_STACK=$1 HEAVY_GUARD_MAX_RUN=7200
t0=$(date +%s)
bash $HOME/.claude/scripts/heavy-guard.sh -- bash scripts/stack/studies/jr_pilot4/s3_run.sh .circuit-cache/jr-pilot4-prep .circuit-cache/jr-pilot4-$1
rc=$?
echo "END rc $rc wall $(( $(date +%s) - t0 ))s"
