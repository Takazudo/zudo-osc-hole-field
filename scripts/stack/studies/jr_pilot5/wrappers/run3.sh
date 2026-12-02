#!/usr/bin/env bash
# JR pilot 5 stage 3 on one branch under heavy-guard, then the sort and copper use (host python).
# Usage: run3.sh 6l|8l. Environment: PYTHONDONTWRITEBYTECODE=1, JR4_STACK=<branch>, HEAVY_GUARD_MAX_RUN=7200.
cd /home/user/wt-a
B=${1:?branch}
export PYTHONDONTWRITEBYTECODE=1 JR4_STACK=$B HEAVY_GUARD_MAX_RUN=7200
D=scripts/stack/studies/jr_pilot5
t0=$(date +%s)
bash $HOME/.claude/scripts/heavy-guard.sh -- bash $D/s3_run.sh .circuit-cache/jr-pilot5-prep .circuit-cache/jr-pilot5-$B
rc=$?
echo "END rc $rc wall $(( $(date +%s) - t0 ))s"
mkdir -p $D/pictures/$B
/home/user/venv312/bin/python $D/s3_sort.py .circuit-cache/jr-pilot5-$B $D/stage0.json $D/open-edges-$B.json $D/pictures/$B/jr-pilot5-$B-open-edges.svgz $D/copper-use-$B.json
cp -p .circuit-cache/jr-pilot5-$B/stage3/pictures/*.svgz $D/pictures/$B/
