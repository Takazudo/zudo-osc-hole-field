#!/usr/bin/env bash
# SUB toggle source task stage 3 (brief D Revision 5, DS-300): the SUB parts on new copies of the K and tabbed P boards,
# DRC with the rule files, and the whole link_recheck study on the new copies. Run twice and compared (DS-287).
# - K: the stage 3 K candidate with its rule file (first worktree .circuit-cache/fh12s3r-osc-core/, read only);
#   P: the tabbed P copy of the EL joint parts task (.circuit-cache/eljs4-osc-control/, read only) with the P rule
#   file of the first worktree (.circuit-cache/fh12s3r-osc-control/osc-control.kicad_dru).
# - Each copy goes to .circuit-cache/subs3-<id>/ beside the SUB variant schematic (.circuit-cache/subv-<id>/) for
#   native parity; the same unmodified board beside the same schematic (.circuit-cache/subs3base-<id>/) is the
#   baseline. Hash list of the new trees: .circuit-cache/subs3-boards.sha256.
# - KiCad runs are serial (one oracle call at a time).
# - DS-304 stage 0: the K source board and the rule files come by argument (no path into another worktree's cache),
#   default the durable copies /mnt/project-files/osc-fh12-variant/stage3-rules/boards/fh12s3r-<id>/, checked first
#   against fh12s3r-boards.sha256 (178 entries); the durable stage3/ copies are checked against boards.sha256 (175).
# Usage: run_sub_s3.sh --stage3 [OUT_DIR] [--rules-dir DIR] [--rules-list FILE] [--stage3-dir DIR] [--stage3-list FILE]
#   (OUT_DIR default .circuit-cache/sub-toggle/s3)
set -euo pipefail
if [ "${1:-}" != --stage3 ]; then echo "sub_toggle_variant: pass --stage3 to place the SUB parts; nothing run"; exit 0; fi
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
S=scripts/stack/studies/sub_toggle_variant
shift
O=.circuit-cache/sub-toggle/s3
DUR=/mnt/project-files/osc-fh12-variant
RULES_DIR=$DUR/stage3-rules/boards RULES_LIST=$DUR/stage3-rules/fh12s3r-boards.sha256
S3_DIR=$DUR/stage3/boards S3_LIST=$DUR/stage3/boards.sha256
while [ $# -gt 0 ]; do
  case "$1" in
    --rules-dir) RULES_DIR=$2; shift 2 ;;
    --rules-list) RULES_LIST=$2; shift 2 ;;
    --stage3-dir) S3_DIR=$2; shift 2 ;;
    --stage3-list) S3_LIST=$2; shift 2 ;;
    -*) echo "unknown option $1"; exit 2 ;;
    *) O=$1; shift ;;
  esac
done
# the source copies against their hash lists before anything runs (a differing base copy is a STOP)
[ "$(grep -c '' "$RULES_LIST")" = 178 ] || { echo "STOP: $RULES_LIST does not hold 178 entries"; exit 1; }
[ "$(grep -c '' "$S3_LIST")" = 175 ] || { echo "STOP: $S3_LIST does not hold 175 entries"; exit 1; }
(cd "$RULES_DIR" && sha256sum --quiet -c "$RULES_LIST") || { echo "STOP: a rule copy differs from $RULES_LIST"; exit 1; }
(cd "$S3_DIR" && sha256sum --quiet -c "$S3_LIST") || { echo "STOP: a stage 3 copy differs from $S3_LIST"; exit 1; }
V=.circuit-cache/sub-toggle/run
WA=$RULES_DIR
PY=${SHAPELY_PYTHON:-/home/user/venv312/bin/python}
# DS-303 (3): the DS-269 re-site record, by argument to recheck_sub.py (durable copy; no path into another worktree)
DS269=${SUB_DS269_RECORD:-/mnt/project-files/osc-fh12-variant/link-resite-ds269.json}
F='/^swig\/python/d;/Debug: Adding duplicate image handler/d'
export PYTHONDONTWRITEBYTECODE=1
FIXED="design/grid/placements.lock.json design/stack/geometry/links/link-gate.json design/stack/sub-toggle/spec.json
 design/partition/floorplan-candidate.json scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json
 scripts/stack/studies/link_net_alloc/link-net-allocation-candidate-sub.json .circuit-cache/partition/master.net
 .circuit-cache/eljs4-osc-control/osc-control.kicad_pcb $WA/fh12s3r-osc-core/osc-core.kicad_pcb
 $WA/fh12s3r-osc-core/osc-core.kicad_dru $WA/fh12s3r-osc-core/osc-core.kicad_pro
 $WA/fh12s3r-osc-control/osc-control.kicad_dru $DS269
 $V/netlists/osc-core.net $V/netlists/osc-control.net $V/link-gate-variant.json .circuit-cache/sub-master/sub-master.net
 scripts/stack/studies/el_joint_parts/joint-pin-tables.json .circuit-cache/el-joint/run/link-gate-variant.json"
oracle() { bash scripts/kicad/run.sh python3 "$@" 2>&1 | sed -e "$F"; return "${PIPESTATUS[0]}"; }
guard() { (cd .circuit-cache && find fh12v-* fh12s3-* eljv-* eljs4* subv-* -type f | sort | xargs sha256sum); }
mkdir -p "$(dirname "$O")"
guard > "$O-guard-before.sha256"
one() {
  rm -rf "./$O"; mkdir -p "$O"
  sha256sum $FIXED > "$O/fixed-inputs.sha256"
  for row in K:osc-core P:osc-control; do
    key=${row%%:*}; id=${row#*:}
    if [ "$key" = K ]; then SRC=$WA/fh12s3r-$id; PRO=$WA/fh12s3r-$id/$id.kicad_pro
    else SRC=.circuit-cache/eljs4-$id; PRO=.circuit-cache/eljs4-$id/$id.kicad_pro; fi
    for T in .circuit-cache/subs3-$id .circuit-cache/subs3base-$id; do
      rm -rf "./$T"; mkdir -p "$T"
      cp -r .circuit-cache/subv-$id/$id.kicad_sch .circuit-cache/subv-$id/sheets .circuit-cache/subv-$id/sym-lib-table \
        .circuit-cache/subv-$id/fp-lib-table "$T/"
      cp "$PRO" "$T/"
      cp "$WA/fh12s3r-$id/$id.kicad_dru" "$T/"
    done
    cp "$SRC/$id.kicad_pcb" .circuit-cache/subs3base-$id/
    oracle $S/place_sub.py --read .circuit-cache/subs3base-$id/$id.kicad_pcb "$O/read-$key-before.json"
  done
  oracle $S/place_sub.py --probe "$O/probe.json"
  $PY $S/plan_sub.py "$O/read-K-before.json" "$O/read-P-before.json" "$O/probe.json" $V/netlists/osc-core.net \
    "$O/plan.json" > "$O/plan.log"
  for row in K:osc-core P:osc-control; do
    key=${row%%:*}; id=${row#*:}
    SRC=.circuit-cache/subs3base-$id
    oracle $S/place_sub.py "$SRC/$id.kicad_pcb" .circuit-cache/subs3-$id/$id.kicad_pcb $key $V/netlists/$id.net \
      "$O/plan.json" "$O/place-$key.json"
    oracle $S/place_sub.py --read .circuit-cache/subs3-$id/$id.kicad_pcb "$O/read-$key-after.json"
    for x in "subs3-$id:drc-$key" "subs3base-$id:drc-base-$key"; do
      bash scripts/kicad/run.sh kicad-cli pcb drc --schematic-parity --format json --severity-all -o "$O/${x#*:}.json" \
        ".circuit-cache/${x%%:*}/$id.kicad_pcb" > /dev/null
    done
  done
  # DS-301 (3): a scratch copy of the new P with every zone refilled, DRC with the rule file
  rm -rf ./.circuit-cache/subs3refill-osc-control
  cp -r .circuit-cache/subs3-osc-control .circuit-cache/subs3refill-osc-control
  oracle $S/place_sub.py --refill .circuit-cache/subs3refill-osc-control/osc-control.kicad_pcb \
    .circuit-cache/subs3refill-osc-control/osc-control.kicad_pcb
  bash scripts/kicad/run.sh kicad-cli pcb drc --schematic-parity --format json --severity-all -o "$O/drc-refill-P.json" \
    .circuit-cache/subs3refill-osc-control/osc-control.kicad_pcb > /dev/null
  # the whole link_recheck study: oracle extract of all eight boards, then check.py through recheck_sub.py
  for kv in osc-core:K osc-jack-left:JL osc-jack-right:JR osc-control:P osc-stage-optical:EL \
            osc-octave-1:O1 osc-octave-3:O3 osc-octave-5:O5; do
    id=${kv%%:*}; key=${kv##*:}
    B=.circuit-cache/fh12s3-$id/$id.kicad_pcb
    if [ "$key" = K ] || [ "$key" = P ]; then B=.circuit-cache/subs3-$id/$id.kicad_pcb; fi
    oracle scripts/stack/studies/link_recheck/extract.py "$B" "$O/extract-$key.json" > /dev/null
    [ -s "$O/extract-$key.json" ] || { echo "STOP: missing oracle extract for $key"; exit 1; }
  done
  $PY $S/recheck_sub.py "$O" "$O/link-check.json" "$O/link-mutations.json" "$DS269" > "$O/link-check.log" 2>&1 || true
  # control (DS-301): the same study on the unmodified K and tabbed P copies with the inputs of the variant before task D
  mkdir -p "$O/base"
  cp "$O"/extract-{JL,JR,EL,O1,O3,O5}.json "$O/base/"
  oracle scripts/stack/studies/link_recheck/extract.py .circuit-cache/subs3base-osc-core/osc-core.kicad_pcb "$O/base/extract-K.json" > /dev/null
  oracle scripts/stack/studies/link_recheck/extract.py .circuit-cache/subs3base-osc-control/osc-control.kicad_pcb "$O/base/extract-P.json" > /dev/null
  SUB_RECHECK_BASE=1 $PY $S/recheck_sub.py "$O/base" "$O/base/link-check.json" "$O/base/link-mutations.json" "$DS269" > "$O/base/link-check.log" 2>&1 || true
  # DS-301 (4): every attribute of every undeclared part against the variant before task D
  python3 $S/undeclared_check.py "$O/undeclared.json" > "$O/undeclared.log" 2>&1 || true
  sha256sum $FIXED > "$O/fixed-inputs-after.sha256"
  cmp "$O/fixed-inputs.sha256" "$O/fixed-inputs-after.sha256"
  (cd .circuit-cache && find subs3-osc-* subs3base-osc-* subs3refill-osc-* -type f | sort | xargs sha256sum) > .circuit-cache/subs3-boards.sha256
  cp .circuit-cache/subs3-boards.sha256 "$O/tree.sha256"
}
one
rm -rf "./$O-a"; cp -a "$O" "$O-a"
one
guard > "$O-guard-after.sha256"
cmp "$O-guard-before.sha256" "$O-guard-after.sha256"
# DS-287: every file but the native DRC reports must match byte for byte; check_sub_s3.py compares those by parity
# items, courtyard items, per-type counts and unconnected counts (KiCad picks one item of equal violations)
if diff -rq -I '"date":' "$O-a" "$O" > "$O-repro.txt"; then echo "two runs identical (only the run-date line of native reports left out)"
else echo "two runs differ:"; cat "$O-repro.txt"; fi
$PY $S/check_sub_s3.py "$O" "$O-a" $S/result-stage3.json
