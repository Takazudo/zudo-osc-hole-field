#!/usr/bin/env bash
# CLT socket pad shortening (DS-308), stage 3: rebuild the EL variant copies with the trimmed socket footprint.
# Manager clarification (stage 0 accepted, 4c7271ff): run_s4.sh and run_cut.sh rewrite tracked results of earlier
# studies, so this runner calls their tracked oracle scripts (place_joint.py, cut_reserve.py) directly into new cache
# prefixes; earlier trees are only read (hashed before and after).
#   cltpt4-osc-stage-optical    eljs4 equivalent: sockets placed on the stage 3 EL board, beside the eljv schematic,
#                               plus the scoped rule file (rules_trim.py)
#   cltpt4-osc-control          P tabbed copy rebuilt by place_joint.py; must be byte-equal to eljs4-osc-control
#   cltptcut-osc-stage-optical  eljcut equivalent: cut_reserve.py on a copy of cltpt4 (rule file carried by the copy)
#   cltptm-osc-stage-optical    mntp equivalent: the cut board, .kicad_pro and rule file beside the AGND EL schematic
# Baselines are copies of the earlier trees (cltptb4-, cltptbcut-, cltptbm-), so that DRC never runs in an earlier
# tree. Every new and baseline EL copy is also refilled on a further copy (cltptr*, cltptbr*). Native DRC with
# schematic parity on all twelve EL boards, once as KiCad reports by default and once with --all-track-errors.
# Two runs compared (DS-287); check_trim.py writes result.json.
# Usage: run_trim.sh --stage3 [OUT_DIR]   (default .circuit-cache/clt-pad-trim/s3)
set -euo pipefail
if [ "${1:-}" != --stage3 ]; then echo "clt_pad_trim: pass --stage3 to rebuild the EL copies; nothing run"; exit 0; fi
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
S=scripts/stack/studies/clt_pad_trim
J=scripts/stack/studies/el_joint_parts
O=${2:-.circuit-cache/clt-pad-trim/s3}
V=.circuit-cache/el-joint/run
PY=${SHAPELY_PYTHON:-/home/user/venv312/bin/python}
EL=osc-stage-optical
P=osc-control
FIXED="design/grid/placements.lock.json design/stack/geometry/stack-candidate.json
 footprints/kicad/zudo-osc-hole-field.pretty/Samtec_CLT-104-02-xx-D-BE_2x04_P2.00mm_BottomEntry.kicad_mod
 footprints/kicad/zudo-osc-hole-field.pretty/Samtec_TW-04-02-xx-D-170-SM_2x04_P2.00mm.kicad_mod
 .circuit-cache/fh12s3-$EL/$EL.kicad_pcb .circuit-cache/fh12s3-$P/$P.kicad_pcb $V/netlists/$EL.net $V/netlists/$P.net
 $J/stage4-tree.sha256 $J/ds301-cut-tree.sha256 scripts/stack/studies/fh12_mount_agnd/mount-agnd-boards.sha256
 $S/probe.json"
F='/^swig\/python/d;/Debug: Adding duplicate image handler/d'
export PYTHONDONTWRITEBYTECODE=1
oracle() { bash scripts/kicad/run.sh python3 "$@" 2>&1 | sed -e "$F"; return "${PIPESTATUS[0]}"; }
drc() { bash scripts/kicad/run.sh kicad-cli pcb drc --schematic-parity --format json --severity-all -o "$1" "$2" > /dev/null; }
guard() { (cd .circuit-cache && find fh12s3-$EL fh12s3-$P eljv-$EL eljv-$P eljs4-* eljs4base-* eljcut-* mntp-* subm-$EL \
  subs3-$P -type f | sort | xargs sha256sum); }
# the earlier copies must match their hash lists before anything is read from them
(cd .circuit-cache && sha256sum --quiet -c "../$J/stage4-tree.sha256") || { echo "STOP: eljs4 trees differ from stage4-tree"; exit 1; }
(cd .circuit-cache && sha256sum --quiet -c "../$J/ds301-cut-tree.sha256") || { echo "STOP: eljcut differs from its list"; exit 1; }
(cd .circuit-cache && grep " mntp-$EL/" ../scripts/stack/studies/fh12_mount_agnd/mount-agnd-boards.sha256 | sha256sum --quiet -c -) \
  || { echo "STOP: mntp differs from mount-agnd-boards"; exit 1; }
mkdir -p "$(dirname "$O")"
guard > "$O-guard-before.sha256"
NEW="cltpt4-$EL cltpt4-$P cltptcut-$EL cltptm-$EL cltptb4-$EL cltptbcut-$EL cltptbm-$EL cltptr4-$EL cltptrcut-$EL
 cltptrm-$EL cltptbr4-$EL cltptbrcut-$EL cltptbrm-$EL"
one() {
  rm -rf "./$O"; mkdir -p "$O"
  for d in $NEW; do rm -rf "./.circuit-cache/$d"; done
  sha256sum $FIXED > "$O/fixed-inputs.sha256"
  oracle $J/place_joint.py --read .circuit-cache/fh12s3-$P/$P.kicad_pcb "$O/before-$P.json" > /dev/null
  $PY $J/tab_outline.py "$O/before-$P.json" "$O/outline.json" > /dev/null
  for row in EL:$EL P:$P; do
    key=${row%%:*}; id=${row#*:}; T=.circuit-cache/cltpt4-$id
    mkdir -p "$T"
    cp -r .circuit-cache/eljv-$id/$id.kicad_sch .circuit-cache/eljv-$id/sheets .circuit-cache/eljv-$id/sym-lib-table \
      .circuit-cache/eljv-$id/fp-lib-table .circuit-cache/fh12s3-$id/$id.kicad_pro "$T/"
    if [ -f .circuit-cache/fh12s3-$id/$id.kicad_dru ]; then cp .circuit-cache/fh12s3-$id/$id.kicad_dru "$T/"; fi
    extra=""; if [ "$key" = P ]; then extra="$O/outline.json"; fi
    oracle $J/place_joint.py .circuit-cache/fh12s3-$id/$id.kicad_pcb $T/$id.kicad_pcb $key "$V/netlists/$id.net" \
      "$O/place-$key.json" $extra
  done
  $PY $S/rules_trim.py .circuit-cache/cltpt4-$EL > /dev/null
  cp -r .circuit-cache/cltpt4-$EL .circuit-cache/cltptcut-$EL
  oracle $J/cut_reserve.py .circuit-cache/cltpt4-$EL/$EL.kicad_pcb .circuit-cache/cltptcut-$EL/$EL.kicad_pcb "$O/cut.json"
  [ -s "$O/cut.json" ] || { echo "STOP: oracle cut failed"; exit 1; }
  mkdir -p .circuit-cache/cltptm-$EL
  cp -r .circuit-cache/subm-$EL/$EL.kicad_sch .circuit-cache/subm-$EL/sheets .circuit-cache/subm-$EL/sym-lib-table \
    .circuit-cache/subm-$EL/fp-lib-table .circuit-cache/cltptcut-$EL/$EL.kicad_pro .circuit-cache/cltptcut-$EL/$EL.kicad_pcb \
    .circuit-cache/cltptcut-$EL/$EL.kicad_dru .circuit-cache/cltptm-$EL/
  cp -r .circuit-cache/eljs4-$EL .circuit-cache/cltptb4-$EL
  cp -r .circuit-cache/eljcut-$EL .circuit-cache/cltptbcut-$EL
  cp -r .circuit-cache/mntp-$EL .circuit-cache/cltptbm-$EL
  for st in 4 cut m; do
    for b in "" b; do
      src=.circuit-cache/cltpt$b$st-$EL; r=.circuit-cache/cltpt${b}r$st-$EL
      cp -r "$src" "$r"
      oracle scripts/stack/studies/fh12_mount_agnd/renet_mount.py --refill "$r/$EL.kicad_pcb" "$r/$EL.kicad_pcb" > /dev/null
    done
  done
  for d in cltpt4 cltptcut cltptm cltptb4 cltptbcut cltptbm cltptr4 cltptrcut cltptrm cltptbr4 cltptbrcut cltptbrm; do
    drc "$O/drc-$d.json" .circuit-cache/$d-$EL/$EL.kicad_pcb
    # every error of each track (KiCad otherwise reports only the first one per track), to give a cause for a listed
    # difference between the default reports
    bash scripts/kicad/run.sh kicad-cli pcb drc --schematic-parity --all-track-errors --format json --severity-all \
      -o "$O/drc-all-$d.json" .circuit-cache/$d-$EL/$EL.kicad_pcb > /dev/null
    oracle $S/read_trim.py .circuit-cache/$d-$EL/$EL.kicad_pcb "$O/read-$d.json" > /dev/null
  done
  oracle $J/place_joint.py --read .circuit-cache/cltpt4-$P/$P.kicad_pcb "$O/after-$P.json" > /dev/null
  sha256sum $FIXED > "$O/fixed-inputs-after.sha256"
  cmp "$O/fixed-inputs.sha256" "$O/fixed-inputs-after.sha256"
  (cd .circuit-cache && for d in $NEW; do find "$d" -type f; done | sort | xargs sha256sum) > "$O/tree.sha256"
}
one
rm -rf "./$O-a"; cp -a "$O" "$O-a"
one
guard > "$O-guard-after.sha256"
cmp "$O-guard-before.sha256" "$O-guard-after.sha256" || { echo "STOP: an earlier tree changed"; exit 1; }
if diff -rq -I '"date":' "$O-a" "$O" > "$O-repro.txt"; then echo "two runs identical (only the run-date line of native reports left out)"
else echo "two runs differ:"; cat "$O-repro.txt"; fi
python3 $S/check_trim.py "$O" $S/result.json
