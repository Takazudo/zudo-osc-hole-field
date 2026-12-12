#!/usr/bin/env bash
# JR pilot 7 stage 0 steps 2 and 3: the common start. A fresh .circuit-cache/jr-pilot7-common/ from the start folder; the
# DS-328 re-identification of the -12V In4.Cu and +12V In5.Cu plane zones (scripts/stack/studies/variant_rebuild_8l/
# reidentify_planes.py, host python, record reidentify.json); the result is stage2/board-common.kicad_pcb, hashed. Then
# stage 3 of that board under heavy-guard (s3_run.sh: refill DRC with parity, complete native ratsnest, refilled edges,
# clusters, islands, figures, poses against the 8L copy, dump, pictures) and the sort (s3_sort.py) of its open edges.
# Usage: common.sh   Environment: PYTHONDONTWRITEBYTECODE=1, JR4_STACK=8l, HEAVY_GUARD_MAX_RUN=7200.
set -uo pipefail
cd /home/user/wt-a
export PYTHONDONTWRITEBYTECODE=1 JR4_STACK=8l HEAVY_GUARD_MAX_RUN=7200
T=.circuit-cache/jr-pilot7-start; C=.circuit-cache/jr-pilot7-common; L=.circuit-cache/jr-pilot7-logs; D=scripts/stack/studies/jr_pilot7
bash $D/wrappers/check-start.sh "before common" || { echo "STOP: start folder or lock differs" >&2; exit 1; }
rm -rf ./$C; mkdir -p $C/stage2
for f in fp-lib-table sym-lib-table osc-jack-right.kicad_dru osc-jack-right.kicad_pro osc-jack-right.kicad_sch; do cp -p $T/$f $C/; done
cp -a $T/sheets $C/
cp -p $T/stage2/* $C/stage2/
python3 scripts/stack/studies/variant_rebuild_8l/reidentify_planes.py $T/osc-jack-right.kicad_pcb $C/stage2/board-common.kicad_pcb $C/reidentify.json \
  || { echo "STOP: re-identification refused" >&2; exit 1; }
sha256sum $C/stage2/board-common.kicad_pcb | tee $L/common.sha256
t0=$(date +%s)
bash $HOME/.claude/scripts/heavy-guard.sh -- bash $D/s3_run.sh $T $C stage2/board-common.kicad_pcb stage3 $T/8l-copy/osc-jack-right.kicad_pcb
rc=$?
echo "END stage 3 rc $rc wall $(( $(date +%s) - t0 ))s"
[[ $rc == 0 ]] || exit $rc
mkdir -p $D/pictures/common
/home/user/venv312/bin/python $D/s3_sort.py $C scripts/stack/studies/jr_pilot6/stage0.json $C/open-edges-common.json $D/pictures/common/open-edges.svgz $C/copper-use-common.json stage3
bash $D/wrappers/check-start.sh "after common"
