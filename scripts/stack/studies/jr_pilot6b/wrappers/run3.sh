#!/usr/bin/env bash
# JR pilot 6b stage 3 on the final board (the swap folder's board after the swap pass) under heavy-guard, then the
# sort and copper use (host python). Usage: run3.sh [SWAP_DIR]   (default .circuit-cache/jr-pilot6b-swap)
# Environment: PYTHONDONTWRITEBYTECODE=1, JR4_STACK=8l, HEAVY_GUARD_MAX_RUN=7200.
cd /home/user/wt-a
R=${1:-.circuit-cache/jr-pilot6b-swap}; T=.circuit-cache/jr-pilot6b-start
export PYTHONDONTWRITEBYTECODE=1 JR4_STACK=8l HEAVY_GUARD_MAX_RUN=7200
D=scripts/stack/studies/jr_pilot6b
t0=$(date +%s)
bash $HOME/.claude/scripts/heavy-guard.sh -- bash $D/s3_run.sh $T $R stage2/board-after-swap.kicad_pcb stage3 $T/8l-copy/osc-jack-right.kicad_pcb
rc=$?
echo "END rc $rc wall $(( $(date +%s) - t0 ))s"
mkdir -p $D/pictures
/home/user/venv312/bin/python $D/s3_sort.py $R scripts/stack/studies/jr_pilot6/stage0.json $D/open-edges-final.json $D/pictures/jr-pilot6b-final-open-edges.svgz $D/copper-use.json stage3
cp -p $R/stage3/pictures/*.svgz $D/pictures/
