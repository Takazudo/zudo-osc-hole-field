#!/usr/bin/env bash
# DS-294: export the master netlist twice (the command of scripts/partition/regen.sh) into the study cache, never over
# .circuit-cache/partition/master.net, and show that the two exports differ only in the (date "...") line.
set -uo pipefail
cd "$(dirname "$0")/../../../.."
OUT=.circuit-cache/link-recheck/master-export
mkdir -p "$OUT"
for x in a b; do
  rm -f "$OUT/master-$x.net"
  bash scripts/kicad/run.sh kicad-cli sch export netlist --format kicadsexpr -o "$OUT/master-$x.net" \
    schematic/zudo-osc-hole-field.kicad_sch > "$OUT/export-$x.log" 2>&1 || { echo "STOP: oracle export failed"; exit 1; }
done
diff "$OUT/master-a.net" "$OUT/master-b.net" > "$OUT/diff-a-b.txt"
echo "diff exit $?"
cat "$OUT/diff-a-b.txt"
