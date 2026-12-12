#!/usr/bin/env bash
# JR ways out, stage 3 (DS-343, brief Addendum 1): classes 1 to 9 with the in-pad rung (JRD_INPAD=1, as C4), the swap pass
# on the refilled basis and stage 3 with its sort, on the S3-removed start board that s3m_prep.sh made (eight layers),
# within a 6 h wall budget counted from the start of class 1, as C6 and the stage 2 runner. Every oracle step runs through
# heavy-guard, so the run queues behind stage 2 on the heavy slot; host python for the sorts.
# The 75 ties are link nets in stage 0 item 7, so class 7 routes them with the other link nets. The gate after every class,
# after the swap pass and at stage 3 is: 0 DRC errors, and parity against a scratch netlist with the set removed 0
# (JRW_PARITY_PLAN: s3m_parity.py; the board is compared with the unchanged JR schematic, every item must be one of the
# plan's differences). A DRC error or unexplained parity item is a STOP; so is a moved locked part (s3_poses against the
# start board, footprints in the placement lock).
#   0 check s2_run.sh carries the DS-343 gate and the prep hash list; 1 classes 1 to 9; 2 stage 3 after class 9 and its
#   sort; 3 the swap pass, its safety stop the budget left less 1,800 s (ASSUMED split); 4 final stage 3 and sort; gate C
#   at most 140 open edges (ASSUMED)
# Resumable (manager decision after the 08:58 UTC container restart): classes run one per s2_run.sh call (FROM_CLASS =
# LAST_CLASS, so it resumes from the board after the class before); a step that ends writes a marker in $T/done/ with the
# sha256 of its board, and a relaunch skips marked steps, checking each marked board against its hash. An unmarked step is
# redone from its start (a class from the previous class's board, the swap pass from a fresh copy). Wall time is the sum
# of the launches' wall time ($T/wall-used, written every 30 s), so the 6 h budget spans restarts; downtime between
# launches is not counted.
# Usage: bash scripts/stack/studies/jr_ways_out/s3m_run.sh   (repository root). Unvalidated draft tooling; scratch boards.
set -uo pipefail
cd "$(dirname "$0")/../../../.."
D=scripts/stack/studies/jr_ways_out; PY=${PY:-/home/user/venv312/bin/python}; G=.circuit-cache/jr-ways-out; M=$G/s3m
T=$M/trial; OUT=$D/s3m; BUDGET=21600; RESERVE=1800
export PYTHONDONTWRITEBYTECODE=1 JR4_STACK=8l JRD_INPAD=1 JRW_PARITY_PLAN=$M/plan.json
# manager rulings for the stage 3 measurement run (not DS rows): a class 1 or 2 shortfall of at most 3 items is accepted
export JRW_SHORT_MAX=3
HG() { bash $HOME/.claude/scripts/heavy-guard.sh --max-run "$1" -- "${@:2}"; }
el() { echo $(( used0 + $(date +%s) - t0 )); }
stop() { echo "STOP: $*"; echo "S3M END stop wall $(el)"; exit 1; }
t0=$(date +%s); mkdir -p "$OUT" "$T/done"
used0=$(cat "$T/wall-used" 2>/dev/null || echo 0)
( while :; do echo $(( used0 + $(date +%s) - t0 )) > "$T/wall-used.tmp" && mv "$T/wall-used.tmp" "$T/wall-used"; sleep 30; done ) & HB=$!
trap 'kill $HB 2>/dev/null; echo $(( used0 + $(date +%s) - t0 )) > "$T/wall-used"' EXIT
echo "S3M launch $(date -u +%FT%TZ) wall used before $used0"
mark() { sha256sum "$2" | cut -d' ' -f1 > "$T/done/$1"; }
done_ok() { [[ -f $T/done/$1 ]] && [[ $(sha256sum "$2" 2>/dev/null | cut -d' ' -f1) == $(cat "$T/done/$1") ]]; }
grep -q JRW_PARITY_PLAN $D/s2_run.sh && grep -q JRW_PARITY_PLAN $D/s2b_run.sh || stop "the DS-343 gate is not applied (apply_changes.py)"
(cd $M && sha256sum -c --quiet prep-files.sha256) || stop "prep outputs differ from their hash list"
gate3() {   # $1 summary, $2 label
  python3 -c "import json,sys; s=json.load(open('$1')); print('$2 refill DRC errors', s['rule_errors']); sys.exit(1 if s['rule_errors'] else 0)" \
    && python3 $D/s3m_parity.py "$1" $M/plan.json "$OUT/parity-$2.json" | tail -2
}
locked() {   # $1 poses.json: no footprint in the placement lock moved
  python3 - "$1" <<'PY'
import json, sys
p = json.load(open(sys.argv[1]))
lk = json.load(open('design/grid/placements.lock.json'))
refs = set()
def walk(x):
    if isinstance(x, dict):
        for k, v in x.items():
            if k == 'ref' and isinstance(v, str):
                refs.add(v)
            walk(v)
    elif isinstance(x, list):
        for v in x:
            walk(v)
walk(lk)
ref = lambda r: r if isinstance(r, str) else (r.get('ref') if isinstance(r, dict) else r[0])
mv = [ref(r) for k in ('moved_rotated_or_flipped', 'missing', 'added') for r in p[k]]
moved = [r for r in mv if r in refs or r.startswith('J70')]
print('locked or FH12 parts moved', len(moved), 'footprints moved, missing or added', len(mv))
sys.exit(1 if moved else 0)
PY
}
echo "== S3M step 1 classes 1 to 9 (budget from here; resumable per class)"
S2=$T/route/stage2
for n in $(seq 1 9); do
  if done_ok class-$n $S2/board-after-$n.kicad_pcb; then echo "class $n done (marker)"; continue; fi
  [[ -f $S2/safety-stop-class ]] && break
  (( n == 1 )) || done_ok class-$((n - 1)) $S2/board-after-$((n - 1)).kicad_pcb || stop "class $((n - 1)) board differs from its marker"
  (( n >= 7 )) && [[ ! -f $T/done/padshapes ]] && rm -f $S2/padshapes.json
  rest=$(( BUDGET - $(el) )); (( rest > 600 )) || stop "budget spent before class $n"
  echo "== S3M class $n (wall $(el))"
  HG $rest env JR_ST0=$T/stage0.json JR4_START_BOARD=$T/start.kicad_pcb bash $D/s2_run.sh $T/prep $T/route $n $n \
    || stop "class $n (see the lines above)"
  [[ -f $S2/padshapes.json ]] && mark padshapes $S2/padshapes.json
  [[ -f $S2/board-after-$n.kicad_pcb && ! -f $S2/safety-stop-class ]] || { echo "safety stop in class $n"; break; }
  mark class-$n $S2/board-after-$n.kicad_pcb
done
echo "classes 1 to 9 done wall $(el)"
echo "== S3M step 2 stage 3 after class 9 (wall $(el))"
if done_ok after9 $OUT/open-edges-after-9.json; then echo "after 9 done (marker)"; else
HG 7200 env S3_START_BOARD=$T/start.kicad_pcb bash $D/s3_run.sh $T/prep $T/route stage2/board-after-9.kicad_pcb stage3-after9 $T/start.kicad_pcb \
  || stop "stage 3 after class 9"
gate3 $T/route/stage3-after9/final/drc-summary.json after9 || stop "after class 9 refill DRC error or parity item"
locked $T/route/stage3-after9/poses.json || stop "a locked part moved"
$PY $D/s3_sort.py $T/route $T/stage0.json $OUT/open-edges-after-9.json $OUT/open-edges-after-9.svgz $OUT/copper-use-after-9.json stage3-after9 | tail -3
mark after9 $OUT/open-edges-after-9.json
fi
left=$(( BUDGET - $(el) - RESERVE ))
echo "== S3M step 3 swap pass, safety stop $left s process time (wall $(el))"
if (( left < 600 )); then
  echo "swap pass NOT RUN: $left s left in the 6 h budget"; echo "$left" > $OUT/swap-not-run
else
  W=$T/swap
  if done_ok swap $W/stage2/board-after-swap.kicad_pcb; then echo "swap done (marker)"; else
  rm -rf ./$T/swap; cp -a $T/route $T/swap
  HG $(( left + 3600 )) env JRC_SWAP_SAFETY_SEC=$left bash $D/s2b_run.sh $W $G/jr $T/stage0.json $OUT/open-edges-after-9.json none
  rc=$?; echo "swap rc $rc wall $(el)"
  [[ $rc == 1 ]] && stop "swap pass: DRC error, parity item, changed copper or raised open edges"
  [[ $rc == 3 ]] && stop "swap queue differs from the after-class-9 list"
  [[ $rc == 0 || $rc == 4 ]] || stop "swap pass exit $rc"
  mark swap $W/stage2/board-after-swap.kicad_pcb
  fi
  echo "== S3M step 4 final stage 3 (wall $(el))"
  HG 7200 env S3_START_BOARD=$T/start.kicad_pcb bash $D/s3_run.sh $T/prep $W stage2/board-after-swap.kicad_pcb stage3 $T/start.kicad_pcb \
    || stop "final stage 3"
  gate3 $W/stage3/final/drc-summary.json final || stop "final refill DRC error or parity item"
  locked $W/stage3/poses.json || stop "a locked part moved"
  $PY $D/s3_sort.py $W $T/stage0.json $OUT/open-edges-final.json $OUT/open-edges-final.svgz $OUT/copper-use.json stage3 | tail -3
  cp -p $W/stage2/open-edges-swap-check.json $OUT/
fi
echo "S3M END ok wall $(el)"
