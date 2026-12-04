#!/usr/bin/env bash
# JR pilot 6 stage 3 on the 8L route folder under heavy-guard, then the sort and copper use (host python).
# Usage: run3.sh after9|final. after9: the board after class 9 (stage2/board-stage2.kicad_pcb) to stage3-after9;
# final: the board after the swap pass (.circuit-cache/jr-pilot6-swap/stage2/board-after-swap.kicad_pcb) to stage3 there.
# Environment: PYTHONDONTWRITEBYTECODE=1, JR4_STACK=8l, HEAVY_GUARD_MAX_RUN=7200.
cd /home/user/wt-a
W=${1:?after9|final}
export PYTHONDONTWRITEBYTECODE=1 JR4_STACK=8l HEAVY_GUARD_MAX_RUN=7200
D=scripts/stack/studies/jr_pilot6; R=.circuit-cache/jr-pilot6-8l
if [[ $W == after9 ]]; then BRD=stage2/board-stage2.kicad_pcb; ON=stage3-after9; OE=open-edges-after-9.json; CU=copper-use-after-9.json
else R=.circuit-cache/jr-pilot6-swap; BRD=stage2/board-after-swap.kicad_pcb; ON=stage3; OE=open-edges-final.json; CU=copper-use.json; fi
t0=$(date +%s)
bash $HOME/.claude/scripts/heavy-guard.sh -- bash $D/s3_run.sh .circuit-cache/jr-pilot6-prep $R $BRD $ON
rc=$?
echo "END rc $rc wall $(( $(date +%s) - t0 ))s"
mkdir -p $D/pictures/$W
/home/user/venv312/bin/python $D/s3_sort.py $R $D/stage0.json $D/$OE $D/pictures/$W/jr-pilot6-$W-open-edges.svgz $D/$CU $ON
cp -p $R/$ON/pictures/*.svgz $D/pictures/$W/
