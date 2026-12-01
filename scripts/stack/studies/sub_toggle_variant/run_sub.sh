#!/usr/bin/env bash
# SUB toggle source task stage 2 (brief D Revision 4, DS-297): build the SUB variant twice into
# .circuit-cache/<prefix><board>/ and OUT and compare the runs (DS-287). The trees of the earlier runs (fh12v-*,
# fh12s3-*, eljv-*, eljs4*) and .circuit-cache/partition/master.net are hashed before and after and must not change.
# The switch is the explicit --variant argument.
# DS-304: MOUNT is the FH12 mounting net, AGND (default) or none (the earlier tree).
# Usage: run_sub.sh --variant [OUT_DIR] [PREFIX] [MOUNT]   (defaults .circuit-cache/sub-toggle/run, subv-, AGND)
set -euo pipefail
if [ "${1:-}" != --variant ]; then echo "sub_toggle_variant: pass --variant to build the SUB variant; nothing run"; exit 0; fi
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
S=scripts/stack/studies/sub_toggle_variant
O=${2:-.circuit-cache/sub-toggle/run}
P=${3:-subv-}
MOUNT=${4:-AGND}
FIXED="design/grid/placements.lock.json design/partition/floorplan-candidate.json design/partition/partition.json
 design/stack/sub-toggle/spec.json design/stack/geometry/stack-candidate.json design/stack/geometry/links/link-gate.json
 scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json design/spec/modules/oscillator.py
 design/spec/instrument.py design/spec/modules/io_partition.py .circuit-cache/partition/master.net"
export PYTHONDONTWRITEBYTECODE=1
mkdir -p "$(dirname "$O")"
guard() { (cd .circuit-cache && find fh12v-* fh12s3-* eljv-* eljs4* -type f | sort | xargs sha256sum); }
guard > "$O-guard-before.sha256"
one() {
  rm -rf "$O"; mkdir -p "$O"
  sha256sum $FIXED > "$O/fixed-inputs.sha256"
  status=0
  python3 $S/variant_sub.py --variant "$O" --prefix "$P" --mount-net "$MOUNT" > "$O/variant.log" 2>&1 || status=$?
  sha256sum $FIXED > "$O/fixed-inputs-after.sha256"
  cmp "$O/fixed-inputs.sha256" "$O/fixed-inputs-after.sha256"
  cp scripts/stack/studies/link_net_alloc/link-net-allocation-candidate-sub.json "$O/"
  (cd .circuit-cache && find "$P"* sub-master -type f | sort | xargs sha256sum) > "$O/tree.sha256"
  echo "$status" > "$O/exit-status"
}
one
rm -rf "$O-a"; cp -a "$O" "$O-a"
one
diff -r -x erc "$O-a" "$O"
guard > "$O-guard-after.sha256"
cmp "$O-guard-before.sha256" "$O-guard-after.sha256"
echo "two runs identical (native ERC receipts excluded: they carry the run date); earlier trees and master.net unchanged"
tail -1 "$O/variant.log"
exit "$(cat "$O/exit-status")"
