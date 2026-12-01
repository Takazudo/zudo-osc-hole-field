#!/usr/bin/env bash
# EL joint parts task stage 3 (brief C Revision 4, DS-297): build the FH12 variant with the joint parts twice, into
# .circuit-cache/<prefix><board>/ and OUT, and compare the runs (DS-287). The seed tree .circuit-cache/fh12v-* and the
# stage 3 copies are hashed before and after and must not change. The switch is the explicit --variant argument.
# Usage: run_joint.sh --variant [OUT_DIR] [PREFIX]   (defaults .circuit-cache/el-joint/run, eljv-)
set -euo pipefail
if [ "${1:-}" != --variant ]; then echo "el_joint_parts: pass --variant to build the variant; nothing run"; exit 0; fi
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
S=scripts/stack/studies/el_joint_parts
O=${2:-.circuit-cache/el-joint/run}
P=${3:-eljv-}
FIXED="design/stack/geometry/links/link-gate.json design/partition/partition.json design/stack/geometry/stack-candidate.json
 design/grid/placements.lock.json design/reports/board-erc.json scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json
 scripts/stack/studies/mc04_k_replace/link-resite-run2e.json design/connectors/samtec-el-joint.json
 design/stack/connectors/land-patterns.json design/stack/geometry/land-pattern.json design/stack/geometry/parameters.json
 .circuit-cache/partition/master.net"
export PYTHONDONTWRITEBYTECODE=1
guard() { (cd .circuit-cache && find fh12v-* fh12s3-* -type f | sort | xargs sha256sum); }
guard > "$O-guard-before.sha256"
one() {
  rm -rf "$O"; mkdir -p "$O"
  sha256sum $FIXED > "$O/fixed-inputs.sha256"
  python3 $S/variant_joint.py --variant "$O" --prefix "$P" > "$O/variant.log" 2>&1
  sha256sum $FIXED > "$O/fixed-inputs-after.sha256"
  cmp "$O/fixed-inputs.sha256" "$O/fixed-inputs-after.sha256"
  (cd .circuit-cache && find "$P"* -type f | sort | xargs sha256sum) > "$O/tree.sha256"
}
one
rm -rf "$O-a"; cp -a "$O" "$O-a"
one
diff -r -x erc "$O-a" "$O"
guard > "$O-guard-after.sha256"
cmp $O-guard-before.sha256 $O-guard-after.sha256
echo "two runs identical (native ERC receipts excluded: they carry the run date); fh12v-* and fh12s3-* unchanged"
tail -1 "$O/variant.log"
