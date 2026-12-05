#!/usr/bin/env bash
# DS-294 (2): P scratch check. The P rule copy .circuit-cache/fh12s3r-osc-control/ is copied twice; in both copies the
# board has every track, via and zone removed (strip_copper.py). "without" carries the stage 3 rule file, "with" the
# rule copy's. Native DRC on both. The P rule copy is checked against fh12s3r-boards.sha256 before and after.
set -uo pipefail
cd "$(dirname "$0")/../../../.."
STUDY=scripts/stack/studies/fh12_land_clearance
OUT=.circuit-cache/fh12-land/stage2/p-strip
mkdir -p "$OUT"
chk() { (cd .circuit-cache && grep ' fh12s3r-osc-control/' fh12s3r-boards.sha256 | sha256sum --quiet -c -); }
chk || { echo "STOP: P rule copy differs from the hash list"; exit 1; }
for mode in without with; do
  d=.circuit-cache/fh12pstrip-$mode
  [ -e "$d" ] && { echo "$d exists; remove it first"; exit 1; }
  cp -a .circuit-cache/fh12s3r-osc-control "$d"
  [ $mode = without ] && cp .circuit-cache/fh12s3-osc-control/osc-control.kicad_dru "$d/osc-control.kicad_dru"
  bash scripts/kicad/run.sh python3 "$STUDY/strip_copper.py" .circuit-cache/fh12s3r-osc-control/osc-control.kicad_pcb \
    "$d/osc-control.kicad_pcb" "$OUT/strip-$mode.json" > "$OUT/strip-$mode.log" 2>&1 || { echo "STOP: oracle failed ($mode)"; exit 1; }
  bash scripts/kicad/run.sh kicad-cli pcb drc --schematic-parity --format json --severity-all \
    -o "$OUT/drc-$mode.json" "$d/osc-control.kicad_pcb" > "$OUT/drc-$mode.log" 2>&1 || { echo "STOP: oracle DRC failed ($mode)"; exit 1; }
done
cmp -s "$OUT/strip-without.json" "$OUT/strip-with.json" || { echo "STOP: the two stripped boards differ in counts"; exit 1; }
cmp -s .circuit-cache/fh12pstrip-without/osc-control.kicad_pcb .circuit-cache/fh12pstrip-with/osc-control.kicad_pcb \
  || echo "note: the two stripped board files are not byte-identical"
chk || { echo "STOP: P rule copy changed"; exit 1; }
echo done
