#!/usr/bin/env bash
# Native DRC with schematic parity on the base (six-layer) JR, JL and K boards, each with its whole project
# folder (sheets, library tables), so parity compares like with like. The tracked reports at the base commit
# predate the boards' last commits and cannot serve as the "before" report. Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
base=${BASE:-39b23683}
work=.circuit-cache/el8-before
for board in ${BOARDS:-osc-jack-right osc-jack-left osc-core}; do
  rm -rf "${work:?}/$board"; mkdir -p "$work/$board"
  git archive "$base" "boards/$board" | tar -x -C "$work/$board" --strip-components=2
  bash scripts/kicad/run.sh kicad-cli pcb drc --schematic-parity --refill-zones --format json --severity-all \
    -o "$work/$board/drc.json" "$work/$board/$board.kicad_pcb" | grep -E "Found|Saved" || true
done
