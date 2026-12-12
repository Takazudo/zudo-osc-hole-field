#!/usr/bin/env bash
# JR pilot 5 stage 2 (brief Revision 1, DS-315): pilot 4's nine classes in order on ROUTE_DIR, a copy of the start board
# of the branch (JR4_STACK=6l: PREP_DIR/stage1/board-stage1.kicad_pcb; 8l: the scratch copy named by JR4_START_BOARD).
#   1 escapes (s2_escapes.py)  2 m1  3 m2 (rungs 1 to 3)  4 m3 (s2_route.py)  5 local (s2_local.py)
#   6 fanout (s2_fanout.py: pilot 4's fan-out with the rail and ground ladder, rungs a to d)  7 link (s2_netroute.py,
#   budget 1,000,000)  8 dist (s2_route.py; on 6L preceded by 8a, -12V routed as a net, s2_netroute.py m12)
#   9 rest (s2_netroute.py, one budget retry)
# After every class: application (grid_apply.py through the oracle), the native DRC gate (0 parity, 0 error items), the
# check that every item of the earlier classes is present and unchanged, and the plane and fill areas and islands after
# a refill (s2_islands.py; no island join). After class 5: the board compared with pilot 4's board after class 5 by its
# hash in pilot 4's durable list (ac4c326b). After class 6: the via-in-pad count (s2_vip.py) and the native check of the
# rung c joins (s2_joins.py). Before class 7: the true pad shapes of the board after class 5 (s2_padshapes.py, oracle) for
# the exact clearance check that classes 7 to 9 apply to every grid-router path (s2_exactclr.py; fix after the 6L class 9
# STOP, manager ruling).
# A STOP (exit 1): a DRC error or parity item, earlier copper changed, classes 1 or 2 incomplete, the board after class 5
# differing from pilot 4's. An incomplete class 3 to 9 is a result.
# Usage: JR4_STACK=6l|8l bash scripts/stack/studies/jr_pilot5/s2_run.sh PREP_DIR ROUTE_DIR [LAST_CLASS] [FROM_CLASS]
# (repository root). FROM_CLASS > 1 resumes from the board after class FROM_CLASS - 1 and its proposals.
# Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
PREP=${1:?prep}; DIR=${2:?route dir}; LAST=${3:-9}; FROM=${4:-1}
for x in "$PREP" "$DIR"; do [[ $x == .circuit-cache/jr-pilot5-* ]] || { echo "refusing $x" >&2; exit 2; }; done
D=scripts/stack/studies/jr_pilot5; PY=${PY:-/home/user/venv312/bin/python}; ST0=$D/stage0.json
BASE=.circuit-cache/jr-pilot5-base
S=$DIR/stage2; PCB=$DIR/osc-jack-right.kicad_pcb
export JR4_STACK=${JR4_STACK:-6l}
START=${JR4_START_BOARD:-$PREP/stage1/board-stage1.kicad_pcb}
[[ $JR4_STACK == 6l || $JR4_STACK == 8l ]] || { echo "bad JR4_STACK" >&2; exit 2; }
[[ $JR4_STACK == 6l && $START != "$PREP/stage1/board-stage1.kicad_pcb" ]] && { echo "6l starts from the stage 1 board" >&2; exit 2; }
P4_AFTER5=$(grep "  $JR4_STACK/stage2/board-after-5.kicad_pcb\$" scripts/stack/studies/jr_pilot4/durable-files.sha256 | cut -d' ' -f1)   # pilot 4 durable list at ac4c326b
[[ ${#P4_AFTER5} == 64 ]] || { echo "no pilot 4 hash for the board after class 5" >&2; exit 2; }
if [[ $FROM == 1 ]]; then
rm -rf "$DIR"; mkdir -p "$DIR/stage2"
for f in fp-lib-table sym-lib-table osc-jack-right.kicad_dru osc-jack-right.kicad_pro osc-jack-right.kicad_sch; do cp -p "$PREP/$f" "$DIR/"; done
cp -a "$PREP/sheets" "$DIR/"
cp -p "$START" "$DIR/osc-jack-right.kicad_pcb"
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
islands() {   # $1 label; recorded only, no island join (DS-313)
  bash scripts/kicad/run.sh python3 $D/s2_islands.py "$PCB" "$S/islands-$1.json" 2>&1 | q
}
addp() {   # $1 record; adds its process time to the running total
  prior=$(python3 -c "import json;r=json.load(open('$1'));print(round($prior + (r.get('process_sec') or 0), 3))")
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
    [[ -f $S/prop-${m}a-m12.json ]] && { APPLIED+=("$S/prop-${m}a-m12.json"); addp "$S/rec-${m}a-m12.json"; }
    APPLIED+=("$S/prop-$m-${names[$m]}.json"); addp "$S/rec-$m-${names[$m]}.json"
  done
  rm -f "$S"/prop-[$FROM-9]* "$S"/rec-[$FROM-9]* 2>/dev/null || true
fi
for n in $(seq "$FROM" "$LAST"); do
  c=${names[$n]}; prev=$S/dump-$((n - 1)).json
  isl=$S/islands-$((n - 1)).json
  echo "== class $n $c"
  if [[ $n -ge 7 && ! -f $S/padshapes.json ]]; then   # true pad shapes for the exact clearance check of classes 7 to 9
    bash scripts/kicad/run.sh python3 $D/s2_padshapes.py "$S/board-after-5.kicad_pcb" "$S/padshapes.json" 2>&1 | q
  fi
  case $c in
    escapes) $PY $D/s2_escapes.py "$prev" $ST0 "$S/prop-$n-$c.json" "$S/rec-$n-$c.json" | grep -v '^FAIL' | tail -3 ;;
    dist)
      if [[ $JR4_STACK == 6l ]]; then
        echo "== class ${n}a -12V as a net"
        $PY $D/s2_netroute.py m12 "$prev" $ST0 "$S/prop-${n}a-m12.json" "$S/rec-${n}a-m12.json" "$prior" none
        bash $D/s2_apply.sh "$DIR" "$S/prop-${n}a-m12.json" "$S/dump-${n}a.json" "$BASE" 2>&1 | q
        gate "${n}a"
        keep "${n}a" "$S/dump-${n}a.json"
        APPLIED+=("$S/prop-${n}a-m12.json")
        islands "${n}a"
        addp "$S/rec-${n}a-m12.json"
        cp -p "$PCB" "$S/board-after-${n}a.kicad_pcb"
        prev=$S/dump-${n}a.json
      fi
      $PY $D/s2_route.py "$c" "$prev" $ST0 "$S/prop-$n-$c.json" "$S/rec-$n-$c.json" ;;
    m1|m2|m3) $PY $D/s2_route.py "$c" "$prev" $ST0 "$S/prop-$n-$c.json" "$S/rec-$n-$c.json" ;;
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
  addp "$S/rec-$n-$c.json"
  cp -p "$PCB" "$S/board-after-$n.kicad_pcb"
  if [[ $c == local ]]; then
    h=$(sha256sum "$S/board-after-$n.kicad_pcb" | cut -d' ' -f1)
    echo "{\"board_after_5_sha256\": \"$h\", \"pilot4_sha256\": \"$P4_AFTER5\", \"equal\": $([[ $h == "$P4_AFTER5" ]] && echo true || echo false)}" > "$S/equality-5.json"
    cat "$S/equality-5.json"
    [[ $h == "$P4_AFTER5" ]] || { echo "STOP: the board after class 5 differs from pilot 4's" >&2; exit 1; }
  fi
  if [[ $c == fanout ]]; then
    $PY $D/s2_vip.py "$S/dump-$n.json" $ST0 "$S/rec-$n-$c.json" "$S/vip-$n.json"
    bash scripts/kicad/run.sh python3 $D/s2_joins.py "$PCB" "$S/rec-$n-$c.json" "$S/joins-$n.json" 2>&1 | q
  fi
  if [[ $c == link || $c == rest || ( $c == dist && -f $S/rec-${n}a-m12.json ) ]]; then
    r=$S/rec-$n-$c.json; [[ $c == dist ]] && r=$S/rec-${n}a-m12.json
    st=$(python3 -c "import json;r=json.load(open('$r'));print('yes' if r['safety_stop_index'] is not None else 'no')")
    [[ $st == yes ]] && { echo "safety stop in class $n"; echo "$n" > "$S/safety-stop-class"; break; }
  fi
done
cp -p "$PCB" "$S/board-stage2.kicad_pcb"
(cd "$S" && sha256sum board-stage2.kicad_pcb prop-*.json rec-*.json $(ls padshapes.json 2>/dev/null) > files.sha256)
head -1 "$S/files.sha256"
