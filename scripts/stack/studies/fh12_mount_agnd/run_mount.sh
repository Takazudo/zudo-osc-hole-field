#!/usr/bin/env bash
# FH12 mounting pads to AGND (DS-304), stage 2: the mounting pads take AGND on new copies of the seven boards that carry
# an FH12 part. Run twice and compared (DS-287).
# - Bases: K and P, the D stage 3 copies .circuit-cache/subs3-<id>/ (checked against the tracked
#   sub_toggle_variant/stage3-tree.sha256); JL, JR, O1, O3, O5 with their rule files, the durable stage 3 copies
#   /mnt/project-files/osc-fh12-variant/stage3-rules/boards/fh12s3r-<id>/ (checked against fh12s3r-boards.sha256).
#   The cut EL copy (.circuit-cache/eljcut-osc-stage-optical/) is only read, for the EL parity row.
# - Schematic: the AGND variant of stage 1 (.circuit-cache/subm-<id>/, netlists in .circuit-cache/mount-agnd/run/).
# - .circuit-cache/mntb-<id>/: the base board beside the AGND schematic (the intermediate parity figure, and the base of
#   every DRC comparison: copper items do not depend on the schematic); .circuit-cache/mnta-<id>/: the new board, the
#   mounting pads re-netted from the AGND netlist, nothing else changed, zones not refilled.
#   Scratch copies with every zone refilled: .circuit-cache/mntrb-<id>/ and mntra-<id>/ (K has no zone: none made).
#   .circuit-cache/mntp-osc-stage-optical/: the cut EL board beside the AGND EL schematic (parity only).
#   Hash list of the new copies: .circuit-cache/mount-agnd-boards.sha256 (tracked copy beside this script).
# - Ends with check_mount.py (result.json); stage0.json and stage1.json come first (stage0.py, stage1.py).
# - KiCad runs are serial (one oracle call at a time).
# Usage: run_mount.sh --stage2 [OUT_DIR]   (default .circuit-cache/mount-agnd/s2)
set -euo pipefail
if [ "${1:-}" != --stage2 ]; then echo "fh12_mount_agnd: pass --stage2 to make the new copies; nothing run"; exit 0; fi
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
S=scripts/stack/studies/fh12_mount_agnd
O=${2:-.circuit-cache/mount-agnd/s2}
V=.circuit-cache/mount-agnd/run
VP=subm-
DUR=/mnt/project-files/osc-fh12-variant
RULES_DIR=$DUR/stage3-rules/boards RULES_LIST=$DUR/stage3-rules/fh12s3r-boards.sha256
S3TREE=scripts/stack/studies/sub_toggle_variant/stage3-tree.sha256
DS269=/mnt/project-files/osc-fh12-variant/link-resite-ds269.json
PY=${SHAPELY_PYTHON:-/home/user/venv312/bin/python}
F='/^swig\/python/d;/Debug: Adding duplicate image handler/d'
export PYTHONDONTWRITEBYTECODE=1
# a base copy differing from its hash list is a STOP
[ "$(grep -c '' "$RULES_LIST")" = 178 ] || { echo "STOP: $RULES_LIST does not hold 178 entries"; exit 1; }
(cd "$RULES_DIR" && sha256sum --quiet -c "$RULES_LIST") || { echo "STOP: a rule copy differs from $RULES_LIST"; exit 1; }
(cd .circuit-cache && sha256sum --quiet -c "../$S3TREE") || { echo "STOP: a D stage 3 copy differs from $S3TREE"; exit 1; }
FIXED="design/grid/placements.lock.json design/stack/geometry/links/link-gate.json design/stack/sub-toggle/spec.json
 design/partition/floorplan-candidate.json scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json
 scripts/stack/studies/link_net_alloc/link-net-allocation-candidate-sub.json .circuit-cache/sub-master/sub-master.net
 $S3TREE $RULES_LIST $DS269 .circuit-cache/eljcut-osc-stage-optical/osc-stage-optical.kicad_pcb
 $V/netlists/osc-core.net $V/netlists/osc-control.net $V/netlists/osc-jack-left.net $V/netlists/osc-jack-right.net
 $V/netlists/osc-octave-1.net $V/netlists/osc-octave-3.net $V/netlists/osc-octave-5.net
 $V/netlists/osc-stage-optical.net $V/link-gate-variant.json"
oracle() { bash scripts/kicad/run.sh python3 "$@" 2>&1 | sed -e "$F"; return "${PIPESTATUS[0]}"; }
drc() { bash scripts/kicad/run.sh kicad-cli pcb drc --schematic-parity --format json --severity-all -o "$1" "$2" > /dev/null; }
guard() { (cd .circuit-cache && find fh12v-* fh12s3-* eljv-* eljs4* eljcut-* subv-* subs3* -type f | sort | xargs sha256sum); }
ROWS="K:osc-core JL:osc-jack-left JR:osc-jack-right P:osc-control O1:osc-octave-1 O3:osc-octave-3 O5:osc-octave-5"
mkdir -p "$(dirname "$O")"
guard > "$O-guard-before.sha256"
one() {
  rm -rf "./$O"; mkdir -p "$O"
  sha256sum $FIXED > "$O/fixed-inputs.sha256"
  for row in $ROWS; do
    key=${row%%:*}; id=${row#*:}
    if [ "$key" = K ] || [ "$key" = P ]; then SRC=.circuit-cache/subs3-$id; else SRC=$RULES_DIR/fh12s3r-$id; fi
    for T in mntb mnta; do
      rm -rf "./.circuit-cache/$T-$id"; mkdir -p ".circuit-cache/$T-$id"
      cp -r .circuit-cache/$VP$id/$id.kicad_sch .circuit-cache/$VP$id/sheets .circuit-cache/$VP$id/sym-lib-table \
        .circuit-cache/$VP$id/fp-lib-table "$SRC/$id.kicad_pro" "$SRC/$id.kicad_dru" ".circuit-cache/$T-$id/"
    done
    cp "$SRC/$id.kicad_pcb" .circuit-cache/mntb-$id/
    oracle $S/renet_mount.py .circuit-cache/mntb-$id/$id.kicad_pcb .circuit-cache/mnta-$id/$id.kicad_pcb \
      $V/netlists/$id.net "$O/renet-$key.json"
    for x in mntb:base mnta:new; do
      oracle scripts/stack/studies/sub_toggle_variant/place_sub.py --read .circuit-cache/${x%%:*}-$id/$id.kicad_pcb \
        "$O/read-$key-${x#*:}.json" > /dev/null
      oracle $S/renet_mount.py --state .circuit-cache/${x%%:*}-$id/$id.kicad_pcb "$O/state-$key-${x#*:}.json" > /dev/null
      drc "$O/drc-$key-${x#*:}.json" .circuit-cache/${x%%:*}-$id/$id.kicad_pcb
    done
    if [ "$key" != K ]; then
      for x in mntb:mntrb:base mnta:mntra:new; do
        a=${x%%:*}; r=${x#*:}; r=${r%%:*}; t=${x##*:}
        rm -rf "./.circuit-cache/$r-$id"; cp -r ".circuit-cache/$a-$id" ".circuit-cache/$r-$id"
        oracle $S/renet_mount.py --refill .circuit-cache/$r-$id/$id.kicad_pcb .circuit-cache/$r-$id/$id.kicad_pcb > /dev/null
        drc "$O/drc-refill-$key-$t.json" .circuit-cache/$r-$id/$id.kicad_pcb
      done
    fi
  done
  # EL: no FH12 part; the cut EL board beside the AGND EL schematic, parity only (the cut copy itself is only read)
  id=osc-stage-optical
  rm -rf "./.circuit-cache/mntp-$id"; mkdir -p ".circuit-cache/mntp-$id"
  cp -r .circuit-cache/$VP$id/$id.kicad_sch .circuit-cache/$VP$id/sheets .circuit-cache/$VP$id/sym-lib-table \
    .circuit-cache/$VP$id/fp-lib-table .circuit-cache/eljcut-$id/$id.kicad_pro .circuit-cache/eljcut-$id/$id.kicad_pcb \
    ".circuit-cache/mntp-$id/"
  drc "$O/drc-EL-new.json" .circuit-cache/mntp-$id/$id.kicad_pcb
  # the whole link_recheck study on the new copies (EL: the stage 3 copy, as in D stage 3)
  for kv in osc-core:K osc-jack-left:JL osc-jack-right:JR osc-control:P osc-stage-optical:EL \
            osc-octave-1:O1 osc-octave-3:O3 osc-octave-5:O5; do
    id=${kv%%:*}; key=${kv##*:}
    B=.circuit-cache/mnta-$id/$id.kicad_pcb
    if [ "$key" = EL ]; then B=.circuit-cache/fh12s3-$id/$id.kicad_pcb; fi
    oracle scripts/stack/studies/link_recheck/extract.py "$B" "$O/extract-$key.json" > /dev/null
    [ -s "$O/extract-$key.json" ] || { echo "STOP: missing oracle extract for $key"; exit 1; }
  done
  $PY $S/recheck_mount.py "$O" "$O/link-check.json" "$O/link-mutations.json" "$DS269" "$V" > "$O/link-check.log" 2>&1 || true
  sha256sum $FIXED > "$O/fixed-inputs-after.sha256"
  cmp "$O/fixed-inputs.sha256" "$O/fixed-inputs-after.sha256"
  (cd .circuit-cache && find mntb-osc-* mnta-osc-* mntrb-osc-* mntra-osc-* mntp-osc-* -type f | sort | xargs sha256sum) \
    > .circuit-cache/mount-agnd-boards.sha256
  cp .circuit-cache/mount-agnd-boards.sha256 "$O/tree.sha256"
}
one
rm -rf "./$O-a"; cp -a "$O" "$O-a"
one
guard > "$O-guard-after.sha256"
cmp "$O-guard-before.sha256" "$O-guard-after.sha256"
if diff -rq -I '"date":' "$O-a" "$O" > "$O-repro.txt"; then echo "two runs identical (only the run-date line of native reports left out)"
else echo "two runs differ:"; cat "$O-repro.txt"; fi
cp .circuit-cache/mount-agnd-boards.sha256 $S/mount-agnd-boards.sha256
# every acceptance row; exits non-zero on a STOP or a failed row
$PY $S/check_mount.py "$O" "$O-a" $S/stage0.json $S/stage1.json $S/result.json "${START_COMMIT:-cbfe062a}"
