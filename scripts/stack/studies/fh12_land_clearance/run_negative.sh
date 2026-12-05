#!/usr/bin/env bash
# FH12 land clearance stage 2 (DS-290): negative and positive tests on scratch copies of K. Each test item goes into
# two scratch trees, .circuit-cache/fh12neg-<test>-without/ (a copy of the stage 3 K copy, its rule file unchanged) and
# .circuit-cache/fh12neg-<test>-with/ (a copy of the rule-bearing copy fh12s3r-osc-core); native DRC on both.
# The scratch trees sit at the depth of the stage 3 copies so that the project-relative library path resolves.
# Usage: run_negative.sh FOOTPRINT TEST...   (a TEST written as name:isolate takes the other FH12 parts off the scratch
# board first, so that the 499-item cap of the native report cannot hide the test item)
set -uo pipefail
cd "$(dirname "$0")/../../../.."
STUDY=scripts/stack/studies/fh12_land_clearance
OUT=.circuit-cache/fh12-land/stage2/negative
mkdir -p "$OUT"
ref=$1; shift
for spec in "$@"; do
  t=${spec%%:*}; iso=""; [ "$spec" != "$t" ] && { iso=isolate; t=$t-isolated; }
  for mode in without with; do
    d=.circuit-cache/fh12neg-$t-$mode
    src=.circuit-cache/fh12s3-osc-core; [ $mode = with ] && src=.circuit-cache/fh12s3r-osc-core
    [ -e "$d" ] && { echo "$d exists; remove it first"; exit 1; }
    cp -a "$src" "$d"
    bash scripts/kicad/run.sh python3 "$STUDY/negative_tests.py" "$src/osc-core.kicad_pcb" "$d/osc-core.kicad_pcb" \
      "$OUT/$t-$mode.json" "${t%-isolated}" "$ref" $iso > "$OUT/$t-$mode.log" 2>&1 || { echo "STOP: oracle failed on $t $mode"; exit 1; }
    bash scripts/kicad/run.sh kicad-cli pcb drc --schematic-parity --format json --severity-all \
      -o "$OUT/drc-$t-$mode.json" "$d/osc-core.kicad_pcb" > "$OUT/drc-$t-$mode.log" 2>&1 \
      || { echo "STOP: oracle DRC failed on $t $mode"; exit 1; }
  done
done
echo done
