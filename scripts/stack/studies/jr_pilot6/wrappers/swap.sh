#!/usr/bin/env bash
# JR pilot 6 stage 2b (the swap pass) under heavy-guard, in a fresh folder made from the verified board after class 9.
# Usage: swap.sh [SWAP_DIR]   (default .circuit-cache/jr-pilot6-swap)
# The folder is recreated: the project files from the preparation folder, and from .circuit-cache/jr-pilot6-8l/stage2
# the board after class 9, dump-9.json, padshapes.json and the class 1 to 9 proposals and records, after
# stage2/files.sha256 (written when class 9 ended) is checked. No partial output of an earlier swap run is used.
# Environment: PYTHONDONTWRITEBYTECODE=1, JR4_STACK=8l, HEAVY_GUARD_MAX_RUN=18000 (the 14,400 s safety stop + 3,600 s).
cd /home/user/wt-a
DIR=${1:-.circuit-cache/jr-pilot6-swap}; SRC=.circuit-cache/jr-pilot6-8l/stage2; P=.circuit-cache/jr-pilot6-prep
[[ $DIR == .circuit-cache/jr-pilot6-* ]] || { echo "refusing $DIR" >&2; exit 2; }
export PYTHONDONTWRITEBYTECODE=1 JR4_STACK=8l HEAVY_GUARD_MAX_RUN=18000
(cd $SRC && sha256sum -c --quiet files.sha256) || { echo "STOP: class 9 outputs do not match their hash list" >&2; exit 1; }
cmp $SRC/board-after-9.kicad_pcb $SRC/board-stage2.kicad_pcb || { echo "STOP: board after class 9 differs from board-stage2" >&2; exit 1; }
rm -rf ./$DIR; mkdir -p $DIR/stage2
for f in fp-lib-table sym-lib-table osc-jack-right.kicad_dru osc-jack-right.kicad_pro osc-jack-right.kicad_sch; do cp -p $P/$f $DIR/; done
cp -a $P/sheets $DIR/
cp -p $SRC/prop-[1-9]-*.json $SRC/rec-[1-9]-*.json $SRC/board-after-9.kicad_pcb $SRC/dump-9.json $SRC/padshapes.json $DIR/stage2/
t0=$(date +%s)
bash $HOME/.claude/scripts/heavy-guard.sh -- bash scripts/stack/studies/jr_pilot6/s2b_run.sh "$DIR"
rc=$?
echo "END rc $rc wall $(( $(date +%s) - t0 ))s"
