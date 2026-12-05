#!/usr/bin/env bash
# Step 7 link re-check on the stage 3 boards (DS-248 step 7, DS-287, brief Revision 2, DS-289).
# Reads the existing stage 3 copies in .circuit-cache/fh12s3-*/ (does not run run_s3.sh or regen-all.sh).
# Two full runs (oracle extract + check), byte comparison, mutation record. Exit non-zero on any STOP or failed row.
set -uo pipefail
cd "$(dirname "$0")/../../../.."
PY=${LINK_RECHECK_PY:-/home/user/venv312/bin/python}
STUDY=scripts/stack/studies/link_recheck
OUT=.circuit-cache/link-recheck
LOCK_BEFORE=$(sha256sum design/grid/placements.lock.json | cut -d' ' -f1)
rc=0
for run in 1 2; do
  d=$OUT/run$run
  mkdir -p "$d"
  for kv in osc-core:K osc-jack-left:JL osc-jack-right:JR osc-control:P osc-stage-optical:EL \
            osc-octave-1:O1 osc-octave-3:O3 osc-octave-5:O5; do
    id=${kv%%:*}; key=${kv##*:}
    rm -f "$d/extract-$key.json"
    bash scripts/kicad/run.sh python3 "$STUDY/extract.py" ".circuit-cache/fh12s3-$id/$id.kicad_pcb" \
      "$d/extract-$key.json" || { echo "STOP: oracle extract failed on $key"; exit 1; }
    [ -s "$d/extract-$key.json" ] || { echo "STOP: missing oracle output for $key"; exit 1; }
  done
  "$PY" "$STUDY/check.py" "$d" "$d/link-check-stage3.json" --mutations "$d/mutations.json" || rc=1
done
for f in extract-K.json extract-JL.json extract-JR.json extract-P.json extract-EL.json extract-O1.json \
         extract-O3.json extract-O5.json link-check-stage3.json mutations.json; do
  cmp -s "$OUT/run1/$f" "$OUT/run2/$f" || { echo "NOT REPRODUCIBLE: $f"; rc=1; }
done
[ "$(sha256sum design/grid/placements.lock.json | cut -d' ' -f1)" = "$LOCK_BEFORE" ] || { echo "STOP: lock changed"; rc=1; }
cp "$OUT/run1/link-check-stage3.json" "$STUDY/link-check-stage3.json"
cp "$OUT/run1/mutations.json" "$STUDY/mutations.json"
echo "exit $rc"
exit $rc
