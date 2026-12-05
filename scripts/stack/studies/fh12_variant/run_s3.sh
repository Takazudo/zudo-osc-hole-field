#!/usr/bin/env bash
# FH12 source task stage 3 (DS-285, DS-286): connectors on copies of the candidate boards, behind the explicit
# --stage3 argument (no argument: nothing run). Needs the stage 2 run (run_variant.sh --variant) in VARIANT_RUN.
# Each board copy goes to .circuit-cache/fh12s3-<id>/ beside a copy of its variant schematic, so that the native
# DRC schematic-parity check compares the two. The same unmodified board beside today's schematic
# (.circuit-cache/fh12s3base-<id>/) gives the baseline. Tracked boards are only read.
# Usage: run_s3.sh --stage3 [OUT_DIR] [VARIANT_RUN] [REF_DIR]
# REF_DIR: an earlier stage 3 run (run/ and boards/) to compare poses, records, board content less UUIDs and DRC counts.
# Raw native DRC reports of both runs stay in OUT_DIR-a and OUT_DIR.
set -euo pipefail
if [ "${1:-}" != --stage3 ]; then echo "fh12_variant: pass --stage3 to place the connectors; nothing run"; exit 0; fi
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
S=scripts/stack/studies/fh12_variant
O=${2:-.circuit-cache/fh12-stage3/run}
V=${3:-.circuit-cache/fh12-variant/run}
REF=${4:-}
RESITE=.circuit-cache/front-evict/run270/base/link-resite-ds269.json
FR=.circuit-cache/front-replace/run282
K=.circuit-cache/mc04-k-replace/run2h/fixed/board
# key board-id source-directory source-basename
BOARDS="K:osc-core:$K:k-candidate JL:osc-jack-left:$FR/JL/board:osc-jack-left JR:osc-jack-right:$FR/JR/board:osc-jack-right
P:osc-control:$FR/P/board:osc-control-routed-draft EL:osc-stage-optical:boards/osc-stage-optical:osc-stage-optical
O1:osc-octave-1:boards/osc-octave-1:osc-octave-1 O3:osc-octave-3:boards/osc-octave-3:osc-octave-3
O5:osc-octave-5:boards/osc-octave-5:osc-octave-5"
FIXED="design/grid/placements.lock.json design/stack/geometry/links/link-gate.json design/partition/partition.json
 scripts/stack/studies/mc04_k_replace/link-resite-run2e.json $RESITE $V/link-gate-variant.json"
export PYTHONDONTWRITEBYTECODE=1
tree() {  # tree DIR SCHEMATIC_DIR ID SRC_DIR SRC_BASE
  rm -rf "$1"; mkdir -p "$1"
  cp -r "$2/$3.kicad_sch" "$2/sheets" "$2/sym-lib-table" "$2/fp-lib-table" "$1/"
  cp "$4/$5.kicad_pro" "$1/$3.kicad_pro"
  if [ -f "$4/$5.kicad_dru" ]; then cp "$4/$5.kicad_dru" "$1/$3.kicad_dru"; fi
}
one() {
  rm -rf "$O"; mkdir -p "$O"
  sha256sum $FIXED > "$O/fixed-inputs.sha256"
  for row in $BOARDS; do
    IFS=: read -r key id src base <<< "$row"
    sha256sum "$src/$base.kicad_pcb" >> "$O/fixed-inputs.sha256"
    T=.circuit-cache/fh12s3-$id; B=.circuit-cache/fh12s3base-$id
    tree "$T" ".circuit-cache/fh12v-$id" "$id" "$src" "$base"
    tree "$B" "boards/$id" "$id" "$src" "$base"
    cp "$src/$base.kicad_pcb" "$B/$id.kicad_pcb"
    bash scripts/kicad/run.sh python3 $S/place_s3.py "$src/$base.kicad_pcb" "$T/$id.kicad_pcb" "$key" "$V/netlists/$id.net" \
      "$V/link-gate-variant.json" "$O/place-$key.json" "$RESITE" 2>&1 | sed -e '/^swig\/python/d' -e '/Debug: Adding duplicate image handler/d'
    bash scripts/kicad/run.sh python3 $S/place_s3.py --poses "$T/$id.kicad_pcb" "$O/poses-$key.json" "$O/pads-$key.json" 2>&1 | sed -e '/^swig\/python/d' -e '/Debug: Adding duplicate image handler/d'
    for x in "$T:drc-$key" "$B:drc-base-$key"; do
      bash scripts/kicad/run.sh kicad-cli pcb drc --schematic-parity --format json --severity-all -o "$O/${x#*:}.json" "${x%%:*}/$id.kicad_pcb" > /dev/null
    done
  done
  sha256sum $FIXED > "$O/fixed-inputs-after.sha256"
  for row in $BOARDS; do IFS=: read -r key id src base <<< "$row"; sha256sum "$src/$base.kicad_pcb" >> "$O/fixed-inputs-after.sha256"; done
  cmp "$O/fixed-inputs.sha256" "$O/fixed-inputs-after.sha256"
  (cd .circuit-cache && find fh12s3-* -type f | sort | xargs sha256sum) > "$O/tree.sha256"
}
one
rm -rf "$O-a"; cp -a "$O" "$O-a"
one
# list every file that differs beyond the run-date line; s3_check.py requires all but the native DRC reports to
# match byte for byte and compares those by parity, courtyard items and counts (DS-287)
if diff -rq -I '"date":' "$O-a" "$O" > "$O-repro.txt"; then echo "two runs identical (only the run-date line of native reports left out)"
else echo "two runs differ:"; cat "$O-repro.txt"; fi
python3 $S/s3_check.py "$O" "$V" $S $REF
