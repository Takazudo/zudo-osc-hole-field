#!/usr/bin/env bash
# JR pilot 2 stage 2 (brief Revision 2, DS-307): the critical classes in order on the preparation copy, each followed by
# its application (grid_apply.py through the oracle), the native DRC gate and the scope check of every class so far.
#   1 FH12 escapes (s2_escapes.py)   2 Bypass M1   3 Rails   4 Inverting nodes M2   5 Jack and pot nets M3
# Then critical.json (s2_critical.py record). Stops at the first class whose DRC shows an error or parity item.
# The -12V In3.Cu fill islands are counted after orders 3 and 4 (s2_islands.py).
# Usage: bash scripts/stack/studies/jr_pilot2/s2_run.sh PREP_DIR BASE_DIR [FROM_ORDER]   (repository root; order 1
# first restores the stage 1 board). Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
P=${1:?prep}; BASE=${2:?base}; FROM=${3:-1}
[[ $P == .circuit-cache/jr-pilot2-* ]] || { echo "refusing $P" >&2; exit 2; }
D=scripts/stack/studies/jr_pilot2; S=$P/stage2; PY=${PY:-/home/user/venv312/bin/python}
ST0=$D/stage0.json
mkdir -p "$S"
names=(x escapes m1 rails m2 m3)
scopes=(x "escapes" "escapes m1" "escapes m1 rails" "escapes m1 rails m2" "escapes m1 rails m2 m3")
if [[ $FROM == 1 ]]; then
  cp -p "$P/stage1/board-stage1.kicad_pcb" "$P/osc-jack-right.kicad_pcb"
  bash scripts/kicad/run.sh python3 scripts/pcbgen/grid_dump.py "$P/osc-jack-right.kicad_pcb" "$S/dump-0.json"
else
  cp -p "$S/board-after-$((FROM - 1)).kicad_pcb" "$P/osc-jack-right.kicad_pcb"
fi
for n in $(seq "$FROM" 5); do
  c=${names[$n]}; prev=$S/dump-$((n - 1)).json
  echo "== order $n $c"
  if [[ $n == 1 ]]; then
    $PY $D/s2_escapes.py "$prev" $ST0 "$S/prop-1-escapes.json" "$S/rec-1-escapes.json"
  else
    $PY $D/s2_route.py "$c" "$prev" $ST0 "$S/prop-$n-$c.json" "$S/rec-$n-$c.json"
  fi
  bash $D/s2_apply.sh "$P" "$S/prop-$n-$c.json" "$S/dump-$n.json" "$BASE"
  cp -p "$P/osc-jack-right.kicad_pcb" "$S/board-after-$n.kicad_pcb"
  bash $D/s2_drc.sh "$P" "$S/drc-$n" | tail -2
  python3 -c "import json,sys; s=json.load(open('$S/drc-$n/drc-summary.json')); sys.exit(1 if s['rule_errors'] or s['schematic_parity_issues'] else 0)" \
    || { echo "order $n: DRC errors or parity items; stage 2 stops" >&2; exit 1; }
  $PY $D/s2_scope.py "$S/dump-$n.json" $ST0 "$S" "$S/scope-$n-$c.json" ${scopes[$n]}
  if [[ $n == 3 || $n == 4 ]]; then bash scripts/kicad/run.sh python3 $D/s2_islands.py "$P/osc-jack-right.kicad_pcb" "$S/islands-$n.json" 2>&1 | grep -v Debug: | tail -1; fi
done
cp -p "$P/osc-jack-right.kicad_pcb" "$S/board-stage2.kicad_pcb"
$PY $D/s2_critical.py record "$S/dump-5.json" "$S" "$S/critical.json"
sha256sum "$S/board-stage2.kicad_pcb" "$P/osc-jack-right.kicad_dru" "$P/osc-jack-right.kicad_pro" > "$S/files.sha256"
cat "$S/files.sha256"
