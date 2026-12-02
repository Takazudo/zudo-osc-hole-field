#!/usr/bin/env bash
# JR pilot 5 durable copy: per branch the final board, the boards after classes 5 and 6, every class proposal and record,
# the DRC summaries, keep, islands, joins and equality records and stage 3; the class 6 replays; stage 0, prep and the 8L
# copy records; the superseded first 6L class 6; the 6L classes 7 to 9 stopped by the class 9 STOP; the logs and wrappers' logs. Then SHA256SUMS over every file (sorted paths) and its tracked copy
# durable-files.sha256. Usage: durable.sh
cd /home/user/wt-a
D=scripts/stack/studies/jr_pilot5; C=.circuit-cache; O=/mnt/project-files/osc-fh12-variant/jr-pilot5
mkdir -p $O
for b in 6l 8l; do
  S=$C/jr-pilot5-$b/stage2; T=$O/$b/stage2; mkdir -p $T
  cp -p $S/board-stage2.kicad_pcb $S/board-after-5.kicad_pcb $S/board-after-6.kicad_pcb $S/prop-*.json $S/rec-*.json $S/keep-*.json \
        $S/equality-5.json $S/joins-6.json $S/vip-6.json $S/padshapes.json $S/files.sha256 $T/ 2>/dev/null
  for d in $S/drc-*; do mkdir -p $T/$(basename $d); cp -p $d/drc-summary.json $T/$(basename $d)/; done
  for f in $S/islands-*.json; do gzip -9 -n -c $f > $T/$(basename $f).gz; done
  mkdir -p $O/$b/stage3; (cd $C/jr-pilot5-$b/stage3 && cp -p --parents ratsnest.json edges.json edges-stage1.json ends.json islands.json figures.json poses.json dangling.json final/drc-summary.json files.sha256 $O/$b/stage3/ && [[ -f m12.json ]] && cp -p m12.json $O/$b/stage3/ ; true)
  R=$C/jr-pilot5-r$b/stage2; T=$O/replay-$b-class6; mkdir -p $T/drc-6
  cp -p $R/prop-6-fanout.json $R/rec-6-fanout.json $R/board-after-6.kicad_pcb $R/joins-6.json $T/ 2>/dev/null; cp -p $R/drc-6/drc-summary.json $T/drc-6/ 2>/dev/null
done
mkdir -p $O/prep $O/8l-copy $O/stage0 $O/logs $O/superseded-6l-class6/drc-6
X=$C/jr-pilot5-6l-superseded-class6; cp -p $X/prop-6-fanout.json $X/rec-6-fanout.json $X/board-after-6.kicad_pcb $X/joins-6.json $X/vip-6.json $O/superseded-6l-class6/; cp -p $X/drc-6/drc-summary.json $O/superseded-6l-class6/drc-6/
Y=$C/jr-pilot5-6l-stopped-class9; mkdir -p $O/stopped-6l-classes7-9; cp -p $Y/prop-* $Y/rec-* $Y/board-after-*.kicad_pcb $O/stopped-6l-classes7-9/
for d in $Y/drc-*; do mkdir -p $O/stopped-6l-classes7-9/$(basename $d); cp -p $d/drc-summary.json $O/stopped-6l-classes7-9/$(basename $d)/; done
cp -p $C/jr-pilot5-prep/stage1/board-stage1.kicad_pcb $C/jr-pilot5-prep/stage1/drc-summary.json $C/jr-pilot5-prep/stage1/neckdown-removed.json $O/prep/
cp -p $C/jr-pilot5-prep/s8/osc-jack-right.kicad_pcb $C/jr-pilot5-prep/s8/s8-make.json $C/jr-pilot5-prep/s8/s8-check.json $O/8l-copy/
cp -p $C/jr-pilot5-s0/out/extras.json $C/jr-pilot5-s0/out/counts.json $C/jr-pilot5-s0/out/drc-base/drc-summary.json $O/stage0/
cp -p $C/jr-pilot5-logs/* $O/logs/
(cd $O && find . -type f ! -path ./SHA256SUMS -printf '%P\n' | LC_ALL=C sort | xargs -d '\n' sha256sum > SHA256SUMS)
cp $O/SHA256SUMS $D/durable-files.sha256
wc -l $D/durable-files.sha256
