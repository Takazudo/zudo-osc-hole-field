#!/usr/bin/env bash
# JR pilot 6 durable copy: the boards after classes 5, 6 and 9 and after the swap pass, every class proposal and record,
# the swap proposal and record, the DRC summaries, keep, islands, joins, vip and equality records, stage 3 of both boards
# (stage3-after9, stage3), the class 6 and swap replays, stage 0, prep and the 8L copy records, and the logs. Then
# SHA256SUMS over every file (sorted paths) and its tracked copy durable-files.sha256. Usage: durable.sh
cd /home/user/wt-a
D=scripts/stack/studies/jr_pilot6; C=.circuit-cache; O=/mnt/project-files/osc-fh12-variant/jr-pilot6
mkdir -p $O
S=$C/jr-pilot6-8l/stage2; T=$O/8l/stage2; mkdir -p $T
cp -p $S/board-after-5.kicad_pcb $S/board-after-6.kicad_pcb $S/board-after-9.kicad_pcb $S/prop-*.json $S/rec-*.json \
      $S/keep-*.json $S/equality-5.json $S/joins-6.json $S/vip-6.json $S/padshapes.json $S/files.sha256 $T/
for d in $S/drc-*; do mkdir -p $T/$(basename $d); cp -p $d/drc-summary.json $T/$(basename $d)/; done
for f in $S/islands-*.json $S/dump-9.json; do gzip -9 -n -c $f > $T/$(basename $f).gz; done
W=$C/jr-pilot6-swap/stage2; T=$O/swap/stage2; mkdir -p $T/drc-s   # the swap pass and the final board (fresh folder after the first restart)
cp -p $W/board-after-swap.kicad_pcb $W/prop-s-swap.json $W/rec-s-swap.json $W/keep-s.json $W/keep-s-79.json $W/open-edges-swap-check.json $W/files-swap.sha256 $T/
cp -p $W/drc-s/drc-summary.json $T/drc-s/; for f in $W/islands-s.json $W/dump-s.json; do gzip -9 -n -c $f > $T/$(basename $f).gz; done
for s3 in jr-pilot6-8l/stage3-after9 jr-pilot6-swap/stage3; do
  Q=$O/$( [[ $s3 == jr-pilot6-8l/* ]] && echo 8l || echo swap )/$(basename $s3); mkdir -p $Q
  (cd $C/$s3 && cp -p --parents ratsnest.json edges.json edges-stage1.json ends.json islands.json figures.json poses.json dangling.json final/drc-summary.json files.sha256 $Q/)
  gzip -9 -n -c $C/$s3/dump.json > $Q/dump.json.gz
done
R=$C/jr-pilot6-r6/stage2; T=$O/replay-class6; mkdir -p $T/drc-6
cp -p $R/prop-6-fanout.json $R/rec-6-fanout.json $R/board-after-6.kicad_pcb $R/joins-6.json $T/; cp -p $R/drc-6/drc-summary.json $T/drc-6/
R=$C/jr-pilot6-rswap/stage2; T=$O/replay-swap; mkdir -p $T/drc-s
cp -p $R/prop-s-swap.json $R/rec-s-swap.json $R/board-after-swap.kicad_pcb $R/keep-s.json $R/keep-s-79.json $T/; cp -p $R/drc-s/drc-summary.json $T/drc-s/
mkdir -p $O/prep $O/8l-copy $O/stage0 $O/logs
cp -p $C/jr-pilot6-prep/stage1/board-stage1.kicad_pcb $C/jr-pilot6-prep/stage1/drc-summary.json $O/prep/
cp -p $C/jr-pilot6-prep/s8/osc-jack-right.kicad_pcb $C/jr-pilot6-prep/s8/s8-make.json $C/jr-pilot6-prep/s8/s8-check.json $O/8l-copy/
cp -p $C/jr-pilot6-s0/out/extras.json $C/jr-pilot6-s0/out/counts.json $C/jr-pilot6-s0/out/drc-base/drc-summary.json $O/stage0/
cp -p $C/jr-pilot6-logs/* $O/logs/
(cd $O && find . -type f ! -path ./SHA256SUMS -printf '%P\n' | LC_ALL=C sort | xargs -d '\n' sha256sum > SHA256SUMS)
cp $O/SHA256SUMS $D/durable-files.sha256
wc -l $D/durable-files.sha256
