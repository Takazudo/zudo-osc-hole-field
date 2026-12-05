#!/usr/bin/env bash
# FH12 source task stage 2 (DS-285): build the flat-link variant into the ignored candidate tree, verify it, run board
# ERC and the independent pin-order test, twice, and compare the two runs. The switch is the explicit --variant
# argument of variant.py; with no argument this script does nothing. Tracked boards and reports are not written.
# Usage: run_variant.sh --variant [OUT_DIR]   (default .circuit-cache/fh12-variant/run)
set -euo pipefail
if [ "${1:-}" != --variant ]; then echo "fh12_variant: pass --variant to build the variant; nothing run"; exit 0; fi
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
S=scripts/stack/studies/fh12_variant
O=${2:-.circuit-cache/fh12-variant/run}
RESITE=.circuit-cache/front-evict/run270/base/link-resite-ds269.json
FIXED="design/stack/geometry/links/link-gate.json design/partition/partition.json design/stack/geometry/stack-candidate.json
 design/grid/placements.lock.json design/reports/board-erc.json scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json
 scripts/stack/studies/mc04_k_replace/link-resite-run2e.json $RESITE .circuit-cache/partition/master.net"
export PYTHONDONTWRITEBYTECODE=1
one() {
  rm -rf "$O"; mkdir -p "$O"
  sha256sum $FIXED > "$O/fixed-inputs.sha256"
  python3 $S/variant.py --variant "$O" > "$O/variant.log" 2>&1
  python3 $S/pin_order_test.py "$O/link-gate-variant.json" "$O/pin-order-test.json" "$RESITE" > "$O/pin-order-test.log" 2>&1
  python3 $S/verifier_mutation_test.py "$O" "$O/verifier-mutation-test.json" > "$O/verifier-mutation-test.log" 2>&1
  sha256sum $FIXED > "$O/fixed-inputs-after.sha256"
  cmp "$O/fixed-inputs.sha256" "$O/fixed-inputs-after.sha256"
  # native ERC receipts carry the run date; everything else must match byte for byte
  (cd .circuit-cache && find fh12v-* -type f | sort | xargs sha256sum) > "$O/tree.sha256"
}
one
rm -rf "$O-a"; cp -a "$O" "$O-a"
one
diff -r -x erc "$O-a" "$O"
echo "two runs identical (native ERC receipts excluded: they carry the run date)"
tail -1 "$O/variant.log"; cat "$O/pin-order-test.log" "$O/verifier-mutation-test.log"
python3 $S/summarize.py "$O" $S
