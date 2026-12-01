#!/usr/bin/env bash
# FH12 land clearance stage 2 (DS-291): full-board native DRC of the eight rule copies .circuit-cache/fh12s3r-<id>/,
# twice, into .circuit-cache/fh12-land/stage2/full/run1 and run2 (DS-287 reproducibility is judged by stage2.py).
# Checks the rule copies against .circuit-cache/fh12s3r-boards.sha256 before and after. Read only on the copies.
set -uo pipefail
cd "$(dirname "$0")/../../../.."
OUT=.circuit-cache/fh12-land/stage2/full
(cd .circuit-cache && sha256sum --quiet -c fh12s3r-boards.sha256) || { echo "STOP: rule copies differ from the hash list"; exit 1; }
for run in 1 2; do
  d=$OUT/run$run
  mkdir -p "$d"
  for kv in osc-core:K osc-jack-left:JL osc-jack-right:JR osc-control:P osc-stage-optical:EL \
            osc-octave-1:O1 osc-octave-3:O3 osc-octave-5:O5; do
    id=${kv%%:*}; key=${kv##*:}
    rm -f "$d/drc-$key.json"
    bash scripts/kicad/run.sh kicad-cli pcb drc --schematic-parity --format json --severity-all \
      -o "$d/drc-$key.json" ".circuit-cache/fh12s3r-$id/$id.kicad_pcb" > "$d/drc-$key.log" 2>&1 \
      || { echo "STOP: oracle DRC failed on $key"; exit 1; }
    [ -s "$d/drc-$key.json" ] || { echo "STOP: missing DRC report for $key"; exit 1; }
  done
done
(cd .circuit-cache && sha256sum --quiet -c fh12s3r-boards.sha256) || { echo "STOP: rule copies changed during DRC"; exit 1; }
echo done
