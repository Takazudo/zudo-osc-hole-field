#!/usr/bin/env bash
# K link slot preparation, step B6: scratch K candidate with the cut-outs, extract and native DRC (no schematic parity:
# the scratch folder holds no schematic), beside the same DRC of the unchanged candidate copy.
# Usage: bash scripts/stack/studies/k_link_slots_prep/b6_run.sh OUT_DIR [SCRATCH_DEFINITION]   (repository root; oracle through
# run.sh). SCRATCH_DEFINITION defaults to the B5 scratch osc-core.json; S2 (DS-345) passes its own.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
OUT=${1:?out}; DEF=${2:-.circuit-cache/k-slots-prep/b5/osc-core.json}; [[ $OUT == .circuit-cache/k-slots-prep/* ]] || { echo "refusing $OUT" >&2; exit 2; }
D=scripts/stack/studies/k_link_slots_prep; CAND=.circuit-cache/mc04-k-replace/run2h/fixed/board/k-candidate.kicad_pcb
echo "c12c16161c26b7686b1bbc8baa32d5262c3a9cdd795ce68ebf8bf7b015e3f21f  $CAND" | sha256sum -c --quiet
for v in base slots; do
  mkdir -p "$OUT/$v"
  cp -p boards/osc-core/osc-core.kicad_pro "$OUT/$v/k-$v.kicad_pro"; cp -p boards/osc-core/osc-core.kicad_dru "$OUT/$v/k-$v.kicad_dru"
done
cp -p "$CAND" "$OUT/base/k-base.kicad_pcb"
bash scripts/kicad/run.sh python3 $D/b6_apply.py "$CAND" "$DEF" "$OUT/slots/k-slots.kicad_pcb" 2>&1 | grep -v Debug | tail -2
for v in base slots; do
  bash scripts/kicad/run.sh python3 $D/k_extract.py "$OUT/$v/k-$v.kicad_pcb" "$OUT/$v/extract.json" 2>&1 | grep -v Debug | tail -1
  bash scripts/kicad/run.sh kicad-cli pcb drc --format json --severity-all -o "$OUT/$v/drc.json" "$OUT/$v/k-$v.kicad_pcb" 2>&1 | grep -v Debug | tail -2
done
