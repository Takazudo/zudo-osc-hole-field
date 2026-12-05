#!/usr/bin/env bash
# JR pilot 6b reproducibility: the swap pass again in a fresh folder (.circuit-cache/jr-pilot6b-r<N>) under heavy-guard.
# If the record run (.circuit-cache/jr-pilot6b-swap) took more than 3,600 s of process time, the second run covers the
# first 50 queued edges (MAX_EDGES 50) and is compared with the record run's proposal at queue entry 50; otherwise the
# whole pass is compared. Then s6b_repro.py writes the comparison. Usage: repro.sh N
cd /home/user/wt-a
N=${1:?n}; R=.circuit-cache/jr-pilot6b-r$N; SW=.circuit-cache/jr-pilot6b-swap
M=$(python3 -c "import json;r=json.load(open('$SW/stage2/rec-s-swap.json'));print(50 if r['process_sec']>3600 else 'none')")
bash scripts/stack/studies/jr_pilot6b/wrappers/swap.sh $R $M
rc=$?
echo "swap rc $rc"
PYTHONDONTWRITEBYTECODE=1 python3 scripts/stack/studies/jr_pilot6b/s6b_repro.py $SW/stage2 $R/stage2 $M .circuit-cache/jr-pilot6b-logs/repro-r$N.json
