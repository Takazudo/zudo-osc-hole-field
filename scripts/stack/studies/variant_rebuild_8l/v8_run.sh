#!/usr/bin/env bash
# Variant rebuild on eight layers (DS-325, brief Revision 2): one conversion run of the three final six-layer variant
# copies mnta-osc-jack-right, mnta-osc-jack-left and mnta-osc-core. All KiCad work through scripts/kicad/run.sh, serial.
#   bash scripts/stack/studies/variant_rebuild_8l/v8_run.sh TAG   (repository root; TAG 1 or 2)
# References: .circuit-cache/v8-ref-<board>/ seeded from /mnt/project-files/osc-fh12-variant/mount-agnd/boards/ and
# checked against mount-agnd-boards.sha256 (before and after); never written. Run 1 builds .circuit-cache/v8-<board>/,
# run 2 .circuit-cache/v8run2-<board>/ (the reproducibility run; v8r2- before DS-328). Records: .circuit-cache/v8-records/run<TAG>/.
# Per board: the transform (v8_make.py, from jr_pilot4/s8_make.py), every non-board file against the reference, the
# oracle item comparison (compare_oracle.py), the classed text diff (compare_text.py), native DRC with schematic
# parity and refill on the copy and on a scratch copy of the reference, plane islands after a refill (islands.py; JR,
# JL), and the FH12 link extract (link_recheck/extract.py) of both. Then K's prepare check on a scratch copy and JR
# against pilot 4's 8L starting copy. Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
TAG=${1:?tag}
S=scripts/stack/studies/variant_rebuild_8l
DUR=/mnt/project-files/osc-fh12-variant
PFX=v8; [ "$TAG" = 1 ] || PFX=v8run$TAG   # DS-328: v8r2- now names the durable revision
R=.circuit-cache/v8-records/run$TAG
F='/^swig\/python/d;/Debug: Adding duplicate image handler/d'
oracle() { bash scripts/kicad/run.sh python3 "$@" 2>&1 | sed -e "$F"; return "${PIPESTATUS[0]}"; }
drc() { bash scripts/kicad/run.sh kicad-cli pcb drc --schematic-parity --refill-zones --format json --severity-all -o "$1" "$2" > /dev/null; [ -s "$1" ]; }
check_refs() {
  for b in osc-jack-right osc-jack-left osc-core; do
    (cd .circuit-cache/v8-ref-$b && sha256sum --quiet -c ../v8-ref-$b.sha256) || { echo "STOP: reference $b differs from its hash line"; exit 1; }
  done
  (cd $DUR/mount-agnd/boards && sha256sum --quiet -c ../mount-agnd-boards.sha256) || { echo "STOP: durable mount-agnd copies changed"; exit 1; }
}
rm -rf "./$R"; mkdir -p "$R"
check_refs
PINS="design/grid/placements.lock.json scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json
 design/boards/osc-jack-right.json design/boards/osc-jack-left.json design/boards/osc-core.json $DUR/mount-agnd/mount-agnd-boards.sha256
 $DUR/jr-pilot4/SHA256SUMS $DUR/jr-pilot4/8l-copy/osc-jack-right.kicad_pcb"
sha256sum $PINS > "$R/pins-before.sha256"
for b in osc-jack-right osc-jack-left osc-core; do
  ref=.circuit-cache/v8-ref-$b; T=.circuit-cache/$PFX-$b; RB=.circuit-cache/v8-refdrc-$b
  rm -rf "./$T"; cp -a "$ref" "$T"; chmod -R u+w "$T"
  mv "$T/$b.kicad_pcb" "$T/v8in.kicad_pcb"; cp "$T/$b.kicad_pro" "$T/v8in.kicad_pro"
  oracle $S/v8_make.py "$T/v8in.kicad_pcb" "$T/$b.kicad_pcb" "$R/make-$b.json" | tail -1 || { echo "STOP: transform on $b" >&2; exit 1; }
  rm -f "$T/v8in.kicad_pcb" "$T/v8in.kicad_pro" "$T/v8in.kicad_prl"
  diff -r -q -x "$b.kicad_pcb" "$ref" "$T" > "$R/files-$b.txt" || { echo "STOP: a non-board file of $b changed"; cat "$R/files-$b.txt"; exit 1; }
  oracle $S/compare_oracle.py "$ref/$b.kicad_pcb" "$T/$b.kicad_pcb" "$R/items-$b.json" | tail -1
  python3 $S/compare_text.py "$ref/$b.kicad_pcb" "$T/$b.kicad_pcb" "$R/text-$b.json" || { echo "STOP: other-class lines on $b"; exit 1; }
  drc "$R/drc-$b.json" "$T/$b.kicad_pcb"
  if [ ! -s ".circuit-cache/v8-records/drc-ref-$b.json" ]; then
    rm -rf "./$RB"; cp -a "$ref" "$RB"; chmod -R u+w "$RB"
    drc ".circuit-cache/v8-records/drc-ref-$b.json" "$RB/$b.kicad_pcb"
  fi
  if [ "$b" != osc-core ]; then
    oracle $S/islands.py "$T/$b.kicad_pcb" "$R/islands-$b.json" | tail -1
    [ -s ".circuit-cache/v8-records/islands-ref-$b.json" ] || oracle $S/islands.py "$ref/$b.kicad_pcb" ".circuit-cache/v8-records/islands-ref-$b.json" | tail -1
  fi
  oracle scripts/stack/studies/link_recheck/extract.py "$T/$b.kicad_pcb" "$R/extract-$b.json" > /dev/null
  [ -s ".circuit-cache/v8-records/extract-ref-$b.json" ] || oracle scripts/stack/studies/link_recheck/extract.py "$ref/$b.kicad_pcb" ".circuit-cache/v8-records/extract-ref-$b.json" > /dev/null
done
# K prepare check: planes from the eight-layer definition on a scratch copy only
KP=.circuit-cache/$PFX-kprep-osc-core
rm -rf "./$KP"; cp -a .circuit-cache/$PFX-osc-core "$KP"
# a refusal of the prepare step is a failed row (recorded), not an abort, so that every other row is still measured
if oracle scripts/pcbgen/prepare_source_planes.py osc-core --board .circuit-cache/$PFX-osc-core/osc-core.kicad_pcb \
  --output "$KP/osc-core.kicad_pcb" --receipt "$R/kprep-receipt.json" > "$R/kprep.log"; then echo accepted > "$R/kprep-status.txt"
else echo refused > "$R/kprep-status.txt"; tail -1 "$R/kprep.log"; fi
# the output is written before the prepare step's own guards run, so the planes are measured either way
oracle $S/islands.py "$KP/osc-core.kicad_pcb" "$R/islands-kprep.json" | tail -1
# JR against pilot 4's 8L starting copy (layer table and plane zones)
# the oracle container sees only the repository, so the pilot copy is seeded into the cache and checked there
P4=.circuit-cache/v8-ref-pilot4; rm -rf "./$P4"; mkdir -p "$P4/8l-copy"; cp $DUR/jr-pilot4/8l-copy/osc-jack-right.kicad_pcb "$P4/8l-copy/"
(cd "$P4" && grep ' 8l-copy/osc-jack-right.kicad_pcb$' $DUR/jr-pilot4/SHA256SUMS | sha256sum --quiet -c) || { echo "STOP: pilot 4 8L copy differs from its hash list"; exit 1; }
oracle $S/compare_oracle.py $P4/8l-copy/osc-jack-right.kicad_pcb .circuit-cache/$PFX-osc-jack-right/osc-jack-right.kicad_pcb "$R/pilot4-jr.json" | tail -1
check_refs
sha256sum $PINS > "$R/pins-after.sha256"
cmp "$R/pins-before.sha256" "$R/pins-after.sha256" || { echo "STOP: a pinned input changed"; exit 1; }
(cd .circuit-cache && find $PFX-osc-jack-right $PFX-osc-jack-left $PFX-osc-core -type f | sort | xargs sha256sum) > "$R/boards.sha256"
echo "== run $TAG done"
