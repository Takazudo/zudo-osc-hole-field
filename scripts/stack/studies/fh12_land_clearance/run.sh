#!/usr/bin/env bash
# FH12 land clearance (DS-287, brief Revision 2, DS-289), stages 0 and 1, read only. Reads the existing stage 3 copies
# and DRC reports (does not run run_s3.sh or regen-all.sh). Run probe_rule.sh once before (stage 0 item 4).
# Two runs (oracle land extract + breakdown), byte comparison. Exit non-zero on a STOP or a difference.
set -uo pipefail
cd "$(dirname "$0")/../../../.."
STUDY=scripts/stack/studies/fh12_land_clearance
OUT=.circuit-cache/fh12-land
rc=0
for run in 1 2; do
  d=$OUT/run$run
  mkdir -p "$d"
  for kv in osc-core:K osc-jack-left:JL osc-jack-right:JR osc-control:P osc-stage-optical:EL \
            osc-octave-1:O1 osc-octave-3:O3 osc-octave-5:O5; do
    id=${kv%%:*}; key=${kv##*:}
    bash scripts/kicad/run.sh python3 "$STUDY/extract_lands.py" ".circuit-cache/fh12s3-$id/$id.kicad_pcb" \
      "$d/lands-$key.json" > "$d/extract-$key.log" 2>&1 || { echo "STOP: oracle extract failed on $key"; exit 1; }
    [ -s "$d/lands-$key.json" ] || { echo "STOP: missing oracle output for $key"; exit 1; }
  done
  python3 "$STUDY/breakdown.py" "$d" "$d/breakdown.json" "$d/result.json" || rc=1
done
for f in lands-K.json lands-JL.json lands-JR.json lands-P.json lands-EL.json lands-O1.json lands-O3.json lands-O5.json \
         breakdown.json result.json; do
  cmp -s "$OUT/run1/$f" "$OUT/run2/$f" || { echo "NOT REPRODUCIBLE: $f"; rc=1; }
done
cp "$OUT/run1/breakdown.json" "$OUT/run1/result.json" "$STUDY/"
echo "exit $rc"
exit $rc
