#!/usr/bin/env bash
# JR pilot 6b stage 2b (the swap pass) under heavy-guard, in a fresh folder copied from the start folder (checked before
# and after). Usage: swap.sh SWAP_DIR [MAX_EDGES]   (SWAP_DIR .circuit-cache/jr-pilot6b-swap, or -r<n> for a replay)
# Environment: PYTHONDONTWRITEBYTECODE=1, JR4_STACK=8l, HEAVY_GUARD_MAX_RUN=18000 (the 14,400 s safety stop + 3,600 s).
cd /home/user/wt-a
DIR=${1:?swap dir}; MAXE=${2:-none}; T=.circuit-cache/jr-pilot6b-start; W=scripts/stack/studies/jr_pilot6b/wrappers
[[ $DIR == .circuit-cache/jr-pilot6b-swap* || $DIR == .circuit-cache/jr-pilot6b-r[0-9]* ]] || { echo "refusing $DIR" >&2; exit 2; }
export PYTHONDONTWRITEBYTECODE=1 JR4_STACK=8l HEAVY_GUARD_MAX_RUN=18000
bash $W/check-start.sh "before $DIR" || { echo "STOP: start folder or lock differs" >&2; exit 1; }
rm -rf ./$DIR; mkdir -p $DIR/stage2
for f in fp-lib-table sym-lib-table osc-jack-right.kicad_dru osc-jack-right.kicad_pro osc-jack-right.kicad_sch; do cp -p $T/$f $DIR/; done
cp -a $T/sheets $DIR/
cp -p $T/stage2/* $DIR/stage2/
t0=$(date +%s)
bash $HOME/.claude/scripts/heavy-guard.sh -- bash scripts/stack/studies/jr_pilot6b/s2b_run.sh "$DIR" $T \
  scripts/stack/studies/jr_pilot6/stage0.json scripts/stack/studies/jr_pilot6/open-edges-after-9.json "$MAXE"
rc=$?
echo "END rc $rc wall $(( $(date +%s) - t0 ))s"
bash $W/check-start.sh "after $DIR" || { echo "STOP: start folder or lock changed" >&2; exit 1; }
exit $rc
