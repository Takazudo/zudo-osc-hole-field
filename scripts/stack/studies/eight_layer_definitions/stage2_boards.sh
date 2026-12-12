#!/usr/bin/env bash
# DS-318 stage 2: regenerate JR, JL and K on their eight-layer definitions by the tracked entry points
# (sync.py, prepare_source_planes.py, neckdown_areas.py, check.sh), with before/after measurements.
# Run from the repository root through heavy-guard. KiCad only through scripts/kicad/run.sh. Unvalidated draft.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
study=scripts/stack/studies/eight_layer_definitions
work=.circuit-cache/el8-stage2
base=${BASE:-HEAD}
mkdir -p "$work" "$study/receipts"
k() { bash scripts/kicad/run.sh "$@"; }
for board in ${BOARDS:-osc-jack-right osc-jack-left osc-core}; do
  dir=boards/$board
  # Resumable: a board is done once its copper receipt exists; an interrupted board restarts from the base bytes.
  if [[ -f $study/receipts/$board-copper.json ]]; then echo "== $board: done, skipped"; continue; fi
  git checkout "$base" -- "$dir"
  rm -rf "$work/$board"
  mkdir -p "$work/$board/before"
  git show "$base:$dir/$board.kicad_pcb" > "$work/$board/before/$board.kicad_pcb"
  for f in kicad_pro kicad_dru kicad_sch; do git show "$base:$dir/$board.$f" > "$work/$board/before/$board.$f"; done
  echo "== $board: before measurements"
  k kicad-cli pcb drc --schematic-parity --refill-zones --format json --severity-all \
    -o "$work/$board/before-drc.json" "$work/$board/before/$board.kicad_pcb" >/dev/null || true
  k python3 "$study/rails_planes.py" "$work/$board/before/$board.kicad_pcb" --out "$study/receipts/$board-before-rails.json"
  echo "== $board: sync (layer count and thickness from the definition)"
  k python3 scripts/pcbgen/sync.py "$board"
  echo "== $board: owned planes"
  k python3 scripts/pcbgen/prepare_source_planes.py "$board" --board "$dir/$board.kicad_pcb" \
    --output "$work/$board/planes.kicad_pcb" --receipt "$study/receipts/$board-planes.json"
  cp "$work/$board/planes.kicad_pcb" "$dir/$board.kicad_pcb"
  echo "== $board: neck-down areas"
  # JL and JR: design/partition/neckdown-areas.json names ICs that the K block move took off these boards, so the
  # generator refuses before saving and the tracked areas stay as they are (reported, not hand-edited).
  # DS-320: K (stage 3) runs with NECKDOWN=0, so In6 neck-down areas stay NOT RUN on all three boards alike.
  if [[ ${NECKDOWN:-1} == 0 ]]; then echo "== $board: neck-down areas NOT RUN (DS-320: In6 neck-down areas and source lists are out of scope)"
  else
  k python3 scripts/pcbgen/neckdown_areas.py "$board" 2>&1 | grep -v "memory leak" \
    || echo "== $board: neck-down areas NOT RUN (source list names ICs absent from the board)"
  fi
  echo "== $board: native DRC with parity"
  bash scripts/pcbgen/check.sh "$board" || true
  k python3 "$study/rails_planes.py" "$dir/$board.kicad_pcb" --out "$study/receipts/$board-after-rails.json"
  python3 "$study/copper_identity.py" "$work/$board/before/$board.kicad_pcb" "$dir/$board.kicad_pcb" \
    --out "$study/receipts/$board-copper.json"
done
