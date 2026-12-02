#!/usr/bin/env bash
# copy pilot 4 records to the durable folder and write SHA256SUMS; run from the repository root
set -euo pipefail
cd /home/user/wt-a
T=/mnt/project-files/osc-fh12-variant/jr-pilot4
mkdir -p "$T"
S=scripts/stack/studies/jr_pilot4
c() { mkdir -p "$T/$(dirname "$2")"; cp -p "$1" "$T/$2"; }
for b in 6l 8l; do
  R=.circuit-cache/jr-pilot4-$b
  for f in $R/stage2/board-after-*.kicad_pcb $R/stage2/board-stage2.kicad_pcb $R/stage2/prop-*.json $R/stage2/rec-*.json $R/stage2/keep-*.json \
           $R/stage2/islands-*.json $R/stage2/vip-6.json $R/stage2/files.sha256 $R/stage2/equality-6.json; do
    [[ -f $f ]] && c "$f" "$b/stage2/$(basename "$f")"
  done
  for d in $R/stage2/drc-*/; do l=$(basename "$d"); [[ -f $d/drc-summary.json ]] && c "$d/drc-summary.json" "$b/stage2/$l-summary.json"; done
  for f in ratsnest.json edges.json edges-stage1.json ends.json islands.json figures.json poses.json m12.json files.sha256; do
    [[ -f $R/stage3/$f ]] && c "$R/stage3/$f" "$b/stage3/$f"
  done
  c "$R/stage3/final/drc-summary.json" "$b/stage3/final-drc-summary.json"
done
P=.circuit-cache/jr-pilot4-prep
c $P/stage1/board-stage1.kicad_pcb prep/board-stage1.kicad_pcb
c $P/stage1/drc-summary.json prep/stage1-drc-summary.json
for f in osc-jack-right.kicad_pcb s8-make.json s8-check.json poses.json islands.json files.sha256; do c "$P/s8/$f" "8l-copy/$f"; done
c $P/s8/drc/drc-summary.json 8l-copy/drc-summary.json
for f in .circuit-cache/jr-pilot4-8l-superseded-filled/s8/osc-jack-right.kicad_pcb .circuit-cache/jr-pilot4-8l-superseded-filled/s8/s8-make.json; do
  c "$f" "superseded-8l-filled-copy/$(basename "$f")"; done
c .circuit-cache/jr-pilot4-8l-superseded-filled/route/stage2/rec-6-fanout.json superseded-8l-filled-copy/rec-6-fanout.json
for d in .circuit-cache/jr-pilot4-r2/s8 .circuit-cache/jr-pilot4-r1/stage2; do
  [[ -d $d ]] || continue
  n=$( [[ $d == *r2/s8 ]] && echo replay-8l-copy || echo replay-8l-classes-1-6 )
  for f in $d/osc-jack-right.kicad_pcb $d/s8-make.json $d/files.sha256 $d/board-after-*.kicad_pcb $d/prop-*.json $d/rec-*.json; do [[ -f $f ]] && c "$f" "$n/$(basename "$f")"; done
  [[ -f $d/drc-6/drc-summary.json ]] && c $d/drc-6/drc-summary.json "$n/drc-6-summary.json"
done
for f in .circuit-cache/jr-pilot4-logs/*.log; do c "$f" "logs/$(basename "$f")"; done
for f in $S/stage0.json $S/prep.json $S/route-6l.json $S/route-8l.json $S/open-edges-6l.json $S/open-edges-8l.json $S/copper-use-6l.json \
         $S/copper-use-8l.json $S/result.json $S/README.md; do [[ -f $f ]] && c "$f" "$(basename "$f")"; done
for f in $S/wrappers/*; do c "$f" "wrappers/$(basename "$f")"; done
for f in $S/dangling-vias.json; do [[ -f $f ]] && c "$f" "$(basename "$f")"; done
(cd "$T" && find . -type f ! -name SHA256SUMS | LC_ALL=C sort | sed 's#^\./##' | xargs sha256sum > SHA256SUMS)
wc -l "$T/SHA256SUMS"; du -sh "$T"
