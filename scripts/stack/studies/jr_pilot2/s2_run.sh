#!/usr/bin/env bash
# JR pilot 2 stage 2 (brief Revision 3, DS-309): the critical classes in order on the preparation copy, each followed by
# its application (grid_apply.py through the oracle), the native DRC gate and the scope check of every class so far.
#   1 FH12 escapes (s2_escapes.py)  2 Bypass M1  3 Rail taps  4 Inverting nodes M2  5 Rail distribution  6 Jack and pot M3
# After classes 3, 4 and 5 the -12V In3.Cu fill islands are counted (s2_islands.py); an island holding -12V copper is
# joined (s2_join12.py, proposal prop-<n>j-join12) and counted again. After class 4 every pad left open gets the
# any-path diagnostic (s2_m2diag.py). Stops (exit 1) only on a DRC error-severity or parity item, or when class 1 or 2
# is incomplete; an incomplete class 3 to 6 is recorded and the run goes on. Then critical.json (s2_critical.py).
# Usage: bash scripts/stack/studies/jr_pilot2/s2_run.sh PREP_DIR BASE_DIR [FROM_ORDER]   (repository root; order 1
# first restores the stage 1 board). Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
P=${1:?prep}; BASE=${2:?base}; FROM=${3:-1}
[[ $P == .circuit-cache/jr-pilot2-* ]] || { echo "refusing $P" >&2; exit 2; }
D=scripts/stack/studies/jr_pilot2; S=$P/stage2; PY=${PY:-/home/user/venv312/bin/python}
ST0=$D/stage0.json
export JR2_S2=$S
mkdir -p "$S"
names=(x escapes m1 taps m2 dist m3)
scopes=(x "escapes" "escapes m1" "escapes m1 taps" "escapes m1 taps m2" "escapes m1 taps m2 dist" "escapes m1 taps m2 dist m3")
q() { grep -v 'Debug:' | tail -${1:-1}; }
gate() {   # DRC gate on the board as it stands; $1 = label
  bash $D/s2_drc.sh "$P" "$S/drc-$1" | tail -2
  python3 -c "import json,sys; s=json.load(open('$S/drc-$1/drc-summary.json')); sys.exit(1 if s['rule_errors'] or s['schematic_parity_issues'] else 0)" \
    || { echo "after $1: DRC errors or parity items; STOP" >&2; exit 1; }
}
if [[ $FROM == 1 ]]; then
  rm -f "$S"/prop-* "$S"/rec-* "$S"/dump-* "$S"/scope-* "$S"/islands-* "$S"/board-after-*
  cp -p "$P/stage1/board-stage1.kicad_pcb" "$P/osc-jack-right.kicad_pcb"
  bash scripts/kicad/run.sh python3 scripts/pcbgen/grid_dump.py "$P/osc-jack-right.kicad_pcb" "$S/dump-0.json" 2>&1 | q
else
  cp -p "$S/board-after-$((FROM - 1)).kicad_pcb" "$P/osc-jack-right.kicad_pcb"
fi
for n in $(seq "$FROM" 6); do
  c=${names[$n]}; prev=$S/dump-$((n - 1)).json
  echo "== order $n $c"
  if [[ $n == 1 ]]; then
    $PY $D/s2_escapes.py "$prev" $ST0 "$S/prop-1-escapes.json" "$S/rec-1-escapes.json" | grep -v '^FAIL'
  else
    $PY $D/s2_route.py "$c" "$prev" $ST0 "$S/prop-$n-$c.json" "$S/rec-$n-$c.json"
  fi
  bash $D/s2_apply.sh "$P" "$S/prop-$n-$c.json" "$S/dump-$n.json" "$BASE" 2>&1 | q
  gate "$n"
  if [[ $n == 3 || $n == 4 || $n == 5 ]]; then
    bash scripts/kicad/run.sh python3 $D/s2_islands.py "$P/osc-jack-right.kicad_pcb" "$S/islands-$n.json" 2>&1 | q
    if python3 -c "import json,sys; sys.exit(0 if json.load(open('$S/islands-$n.json'))['needing_join'] else 1)"; then
      $PY $D/s2_join12.py "$S/dump-$n.json" "$S/islands-$n.json" "jr-pilot2-s2-join12-$n" "$S/prop-${n}j-join12.json" "$S/rec-${n}j-join12.json"
      cp -p "$S/dump-$n.json" "$S/dump-$n-before-join.json"
      bash $D/s2_apply.sh "$P" "$S/prop-${n}j-join12.json" "$S/dump-$n.json" "$BASE" 2>&1 | q
      gate "${n}j"
      bash scripts/kicad/run.sh python3 $D/s2_islands.py "$P/osc-jack-right.kicad_pcb" "$S/islands-${n}j.json" 2>&1 | q
    fi
  fi
  if [[ $n == 4 ]]; then $PY $D/s2_m2diag.py "$S/dump-4.json" "$S/rec-4-m2.json" "$S/m2diag.json" | tail -20; fi
  cp -p "$P/osc-jack-right.kicad_pcb" "$S/board-after-$n.kicad_pcb"
  $PY $D/s2_scope.py "$S/dump-$n.json" $ST0 "$S" "$S/scope-$n-$c.json" ${scopes[$n]}
  if [[ $n -le 2 ]]; then
    python3 -c "import json,sys; s=json.load(open('$S/scope-$n-$c.json')); sys.exit(0 if all(s[k]['complete'] for k in ('escapes','m1') if k in s) else 1)" \
      || { echo "order $n: class incomplete; STOP" >&2; exit 1; }
  fi
done
cp -p "$P/osc-jack-right.kicad_pcb" "$S/board-stage2.kicad_pcb"
$PY $D/s2_critical.py record "$S/dump-6.json" "$S" "$S/critical.json"
sha256sum "$S/board-stage2.kicad_pcb" "$P/osc-jack-right.kicad_dru" "$P/osc-jack-right.kicad_pro" > "$S/files.sha256"
cat "$S/files.sha256"
