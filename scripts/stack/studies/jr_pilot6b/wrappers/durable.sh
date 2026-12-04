#!/usr/bin/env bash
# JR pilot 6b durable copy: the final board, the reports (result, README, swaps, open edges), the swap proposal and record (and the proposal at queue entry 50), the
# refilled clusters before and after, the DRC summaries, keep and closure records, islands, stage 3 of the final board,
# the replay's proposal, record and comparison, the start folder's hash lists, and the logs. Then SHA256SUMS over every
# file (sorted paths) and its tracked copy durable-files.sha256. Usage: durable.sh
set -euo pipefail
cd /home/user/wt-a
D=scripts/stack/studies/jr_pilot6b; C=.circuit-cache; O=/mnt/project-files/osc-fh12-variant/jr-pilot6b/
mkdir -p $O
W=$C/jr-pilot6b-swap/stage2; T=${O}swap/stage2; mkdir -p $T/drc-s
cp -p $W/board-after-swap.kicad_pcb $W/prop-s-swap.json $W/rec-s-swap.json $W/keep-s.json $W/keep-s-79.json $W/open-edges-swap-check.json \
      $W/files-swap.sha256 $T/
[[ -f $W/prop-s-swap-at-50.json ]] && cp -p $W/prop-s-swap-at-50.json $T/
cp -p $W/drc-s/drc-summary.json $T/drc-s/
for f in $W/islands-s.json $W/dump-s.json $W/clusters-9.json $W/clusters-s.json; do gzip -9 -n -c $f > $T/$(basename $f).gz; done
Q=${O}swap/stage3; mkdir -p $Q
(cd $C/jr-pilot6b-swap/stage3 && cp -p --parents ratsnest.json edges.json edges-stage1.json ends.json islands.json figures.json poses.json dangling.json final/drc-summary.json files.sha256 $Q/)
gzip -9 -n -c $C/jr-pilot6b-swap/stage3/dump.json > $Q/dump.json.gz
for R in $C/jr-pilot6b-r[0-9]*; do
  [[ -d $R/stage2 ]] || continue
  T=${O}replay-$(basename $R)/stage2; mkdir -p $T/drc-s
  cp -p $R/stage2/prop-s-swap.json $R/stage2/rec-s-swap.json $R/stage2/board-after-swap.kicad_pcb $R/stage2/keep-s.json $R/stage2/files-swap.sha256 $T/
  cp -p $R/stage2/drc-s/drc-summary.json $T/drc-s/
done
mkdir -p ${O}logs; cp -p $C/jr-pilot6b-logs/* ${O}logs/
mkdir -p ${O}reports; cp -p $D/result.json $D/README.md $D/swaps.json $D/open-edges-final.json $D/copper-use.json $D/attempts.json ${O}reports/
(cd $O && find . -type f ! -path ./SHA256SUMS -printf '%P\n' | LC_ALL=C sort | xargs -d '\n' sha256sum > SHA256SUMS)
(cd $O && sha256sum -c --quiet SHA256SUMS) && echo "re-read OK"
cp ${O}SHA256SUMS $D/durable-files.sha256
wc -l $D/durable-files.sha256
