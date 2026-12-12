#!/usr/bin/env bash
# JR pilot 3 stage 2 (brief Revision 1, DS-312): the nine classes in order on ROUTE_DIR, a copy of the stage 1 board.
#   1 escapes (s2_escapes.py)  2 m1  3 m2 (rungs 1 to 3)  4 m3 (s2_route.py)  5 local (s2_local.py)
#   6 fanout (s2_fanout.py)  7 link (s2_netroute.py)  8 dist (s2_route.py)  9 rest (s2_netroute.py, one budget retry)
# After every class: application (grid_apply.py through the oracle), the native DRC gate (0 parity, 0 error items), the
# check that every item of the earlier classes is present and unchanged, the -12V In3.Cu islands after a refill (an
# island holding -12V copper is joined, s2_join12.py, then gated and checked the same way) and the main fill area.
# A STOP (exit 1): a DRC error or parity item, earlier copper changed, classes 1 or 2 incomplete. An incomplete class 3
# to 9 is a result. Usage: bash scripts/stack/studies/jr_pilot3/s2_run.sh PREP_DIR ROUTE_DIR [LAST_CLASS]
# [FROM_CLASS] (repository root; PREP_DIR holds stage1/board-stage1.kicad_pcb). FROM_CLASS > 1 resumes an interrupted
# run from the board after class FROM_CLASS - 1 and its proposals. Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
PREP=${1:?prep}; DIR=${2:?route dir}; LAST=${3:-9}; FROM=${4:-1}
for x in "$PREP" "$DIR"; do [[ $x == .circuit-cache/jr-pilot3-* ]] || { echo "refusing $x" >&2; exit 2; }; done
D=scripts/stack/studies/jr_pilot3; PY=${PY:-/home/user/venv312/bin/python}; ST0=$D/stage0.json
BASE=.circuit-cache/jr-pilot3-base
S=$DIR/stage2; PCB=$DIR/osc-jack-right.kicad_pcb
if [[ $FROM == 1 ]]; then
rm -rf "$DIR"; mkdir -p "$DIR/stage2"
for f in fp-lib-table sym-lib-table osc-jack-right.kicad_dru osc-jack-right.kicad_pro osc-jack-right.kicad_sch; do cp -p "$PREP/$f" "$DIR/"; done
cp -a "$PREP/sheets" "$DIR/"
cp -p "$PREP/stage1/board-stage1.kicad_pcb" "$DIR/osc-jack-right.kicad_pcb"
fi
export JR3_S2=$S
q() { grep -v 'Debug:' | tail -${1:-1}; }
gate() {   # $1 label
  bash $D/s2_drc.sh "$DIR" "$S/drc-$1" | tail -2
  python3 -c "import json,sys; s=json.load(open('$S/drc-$1/drc-summary.json')); sys.exit(1 if s['rule_errors'] or s['schematic_parity_issues'] else 0)" \
    || { echo "STOP: after $1: DRC error or parity items" >&2; exit 1; }
}
keep() {   # $1 label, $2 dump; earlier proposals are every prop-* applied before this label
  local earlier=(); for p in "${APPLIED[@]}"; do earlier+=("$p"); done
  if ((${#earlier[@]})); then
    $PY $D/s2_keep.py "$2" "$S/keep-$1.json" "${earlier[@]}" || { echo "STOP: after $1: earlier copper changed or missing" >&2; exit 1; }
  fi
}
islands() {   # $1 label
  bash scripts/kicad/run.sh python3 $D/s2_islands.py "$PCB" "$S/islands-$1.json" 2>&1 | q
  if python3 -c "import json,sys; sys.exit(0 if json.load(open('$S/islands-$1.json'))['needing_join'] else 1)"; then
    $PY $D/s2_join12.py "$S/dump-$1.json" "$S/islands-$1.json" "jr-pilot3-s2-join12-$1" "$S/prop-${1}j-join12.json" "$S/rec-${1}j-join12.json"
    cp -p "$S/dump-$1.json" "$S/dump-$1-before-join.json"
    bash $D/s2_apply.sh "$DIR" "$S/prop-${1}j-join12.json" "$S/dump-$1.json" "$BASE" 2>&1 | q
    gate "${1}j"
    keep "${1}j" "$S/dump-$1.json"
    APPLIED+=("$S/prop-${1}j-join12.json")
    bash scripts/kicad/run.sh python3 $D/s2_islands.py "$PCB" "$S/islands-${1}j.json" 2>&1 | q
  fi
}
names=(x escapes m1 m2 m3 local fanout link dist rest)
APPLIED=()
prior=0
if [[ $FROM == 1 ]]; then
  bash scripts/kicad/run.sh python3 scripts/pcbgen/grid_dump.py "$PCB" "$S/dump-0.json" 2>&1 | q
  bash scripts/kicad/run.sh python3 $D/s2_islands.py "$PCB" "$S/islands-0.json" 2>&1 | q
else
  cp -p "$S/board-after-$((FROM - 1)).kicad_pcb" "$PCB"
  for m in $(seq 1 $((FROM - 1))); do
    APPLIED+=("$S/prop-$m-${names[$m]}.json"); [[ -f $S/prop-${m}j-join12.json ]] && APPLIED+=("$S/prop-${m}j-join12.json")
    prior=$(python3 -c "import json;r=json.load(open('$S/rec-$m-${names[$m]}.json'));print(round($prior + (r.get('process_sec') or 0), 3))")
  done
  rm -f "$S"/prop-[$FROM-9]* "$S"/rec-[$FROM-9]* 2>/dev/null || true
fi
for n in $(seq "$FROM" "$LAST"); do
  c=${names[$n]}; prev=$S/dump-$((n - 1)).json
  [[ -f $S/islands-$((n - 1))j.json ]] && isl=$S/islands-$((n - 1))j.json || isl=$S/islands-$((n - 1)).json
  echo "== class $n $c"
  case $c in
    escapes) $PY $D/s2_escapes.py "$prev" $ST0 "$S/prop-$n-$c.json" "$S/rec-$n-$c.json" | grep -v '^FAIL' | tail -3 ;;
    m1|m2|m3|dist) $PY $D/s2_route.py "$c" "$prev" $ST0 "$S/prop-$n-$c.json" "$S/rec-$n-$c.json" ;;
    local) $PY $D/s2_local.py "$prev" $ST0 "$S/prop-$n-$c.json" "$S/rec-$n-$c.json" ;;
    fanout) $PY $D/s2_fanout.py "$prev" $ST0 "$isl" "$S/prop-$n-$c.json" "$S/rec-$n-$c.json" ;;
    link|rest) $PY $D/s2_netroute.py "$c" "$prev" $ST0 "$S/prop-$n-$c.json" "$S/rec-$n-$c.json" "$prior" none ;;
  esac
  bash $D/s2_apply.sh "$DIR" "$S/prop-$n-$c.json" "$S/dump-$n.json" "$BASE" 2>&1 | q
  gate "$n"
  keep "$n" "$S/dump-$n.json"
  APPLIED+=("$S/prop-$n-$c.json")
  if [[ $n -le 2 ]]; then
    python3 - "$S/rec-$n-$c.json" "$c" <<'PY' || { echo "STOP: class $n incomplete" >&2; exit 1; }
import json, sys
r = json.load(open(sys.argv[1]))
if sys.argv[2] == 'escapes':
    ok = not r['failed'] and len(r['lands']) == 280 and sum(1 for l in r['lands'] if l['kind'] == 'signal' and l.get('via')) == 118
else:
    ok = not r['link_failed'] and not r['via_failed'] and len(r['pairs']) == 194
print('class complete' if ok else 'class INCOMPLETE')
sys.exit(0 if ok else 1)
PY
  fi
  islands "$n"
  prior=$(python3 -c "import json;r=json.load(open('$S/rec-$n-$c.json'));print(round($prior + (r.get('process_sec') or 0), 3))")
  cp -p "$PCB" "$S/board-after-$n.kicad_pcb"
  if [[ $c == link || $c == rest ]]; then
    st=$(python3 -c "import json;r=json.load(open('$S/rec-$n-$c.json'));print('yes' if r['safety_stop_index'] is not None else 'no')")
    [[ $st == yes ]] && { echo "safety stop in class $n"; echo "$n" > "$S/safety-stop-class"; break; }
  fi
done
cp -p "$PCB" "$S/board-stage2.kicad_pcb"
(cd "$S" && sha256sum board-stage2.kicad_pcb prop-*.json rec-*.json > files.sha256)
head -1 "$S/files.sha256"
