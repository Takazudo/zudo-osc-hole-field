#!/usr/bin/env bash
# JR relaxed-guard relief study (DS-337): one run (R0 to R4) of level 2 on JR, its scratch board, the stage 2 oracle
# reads and gates, and the stage 3 trial (classes 1 to 6), each in .circuit-cache/jr-relief-guard/. Level 1 is not run.
#   1 levels.py jr with JRG_GUARD_SLACK_MM and JRG_SEARCH_OTHER_INSTANCES, capped at 45 min (timeout 2700 s): at the cap
#     the run is NOT RUN (search time) and stops here
#   2 apply_moves.py: the level 2 scratch board from the seeded base copy (project and rule files compared)
#   3 proof_oracle.sh on the scratch board (heavy-guard)
#   4 the gate of the block relief study (no new DRC error against the base, parity 0); then trial.sh (heavy-guard),
#     unless the scratch board equals an earlier run's by hash (then the trial is skipped and the earlier one named)
#   5 proof.py jr: the base (its proof reads and trial, copied from the block relief study's durable copy) as level 0
#     and this run's board as level 2; cost.py: the distance cost and seat-search figures
# Usage: bash scripts/stack/studies/jr_relief_guard/run_one.sh RUN SLACK OTHER [STEPS]   (repository root; OTHER 0|1)
# Unvalidated draft tooling; scratch boards, not candidates.
set -uo pipefail
cd "$(dirname "$0")/../../../.."
RUN=${1:?run}; SLACK=${2:?slack}; OTHER=${3:?other}; STEPS=${4:-12345}
D=scripts/stack/studies/jr_relief_guard; PY=${PY:-/home/user/venv312/bin/python}
G=.circuit-cache/jr-relief-guard; W=$G/work/base; DEM=$G/work/demand.json
R=$G/run/$RUN; SC=$G/scratch/$RUN/jr-L2; PR=$G/proof/$RUN/jr-L2; TR=$G/trial/$RUN/jr-L2
HG="bash $HOME/.claude/scripts/heavy-guard.sh --max-run 10800 --"
export PYTHONDONTWRITEBYTECODE=1 JRG_GUARD_SLACK_MM=$SLACK JRG_SEARCH_OTHER_INSTANCES=$OTHER JRG_SKIP_LEVEL1=1
has() { [[ $STEPS == *$1* ]]; }
mkdir -p "$R" "$(dirname "$SC")" "$(dirname "$PR")" "$(dirname "$TR")"
echo "run $RUN slack $SLACK other $OTHER steps $STEPS start $(date -u +%FT%TZ)"
if has 1; then
  t0=$(date +%s)
  timeout 2700 $PY $D/levels.py jr "$W" - "$DEM" "$R/levels.json" "$R/moves-jr" 2> "$R/levels.err"; rc=$?
  t1=$(date +%s)
  echo "{\"run\": \"$RUN\", \"slack_mm\": $SLACK, \"search_other_instances\": $OTHER, \"rc\": $rc, \"wall_sec\": $((t1 - t0))}" > "$R/levels-time.json"
  tail -3 "$R/levels.err"
  if [[ $rc == 124 ]]; then echo "NOT RUN (search time): level search reached the 45 min cap" | tee "$R/NOT-RUN-search-time.txt"; exit 0; fi
  [[ $rc == 0 ]] || { echo "levels.py failed rc $rc"; exit 1; }
fi
if has 2; then
  rm -rf "$SC"; mkdir -p "$SC"; cp -a $G/jr/. "$SC/"
  bash scripts/kicad/run.sh python3 $D/apply_moves.py "$G/jr/osc-jack-right.kicad_pcb" "$R/moves-jr/moves-L2.json" "$SC/osc-jack-right.kicad_pcb" "$SC/apply.json" 2>&1 | grep -v Debug | tail -1
  rm -f "$SC/osc-jack-right.kicad_prl"; [[ -f $G/jr/osc-jack-right.kicad_prl ]] && cp -p "$G/jr/osc-jack-right.kicad_prl" "$SC/"
  cmp "$G/jr/osc-jack-right.kicad_pro" "$SC/osc-jack-right.kicad_pro" && cmp "$G/jr/osc-jack-right.kicad_dru" "$SC/osc-jack-right.kicad_dru" || exit 1
  printf '%s\n' "scratch, not a candidate (DS-337 JR relaxed-guard study, $RUN); unvalidated draft" > "$SC/SCRATCH-NOT-A-CANDIDATE.txt"
fi
if has 3; then
  $HG bash $D/proof_oracle.sh "$SC" osc-jack-right jr "$PR" || exit 1
fi
if has 4; then
  h=$(sha256sum "$SC/osc-jack-right.kicad_pcb" | cut -d' ' -f1)
  for o in $G/scratch/R*/jr-L2/osc-jack-right.kicad_pcb; do
    r=$(echo "$o" | sed 's#.*/scratch/\(R[0-9]*\)/.*#\1#')
    if [[ $r != "$RUN" && -f $G/trial/$r/jr-L2/wall.txt && $(sha256sum "$o" | cut -d' ' -f1) == "$h" ]]; then
      echo "trial skipped: scratch board equals $r's by hash ($h)" | tee "$R/trial-skipped.txt"; echo "$r" > "$R/trial-same-as"; STEPS=${STEPS//5/}; break
    fi
  done
  if [[ ! -f $R/trial-skipped.txt ]]; then
    if ! python3 - "$G/base/proof/drc/drc-summary.json" "$PR/drc/drc-summary.json" <<'PY'
import json, sys
from collections import Counter
a, b = (json.load(open(x)) for x in sys.argv[1:3])
k = lambda s: Counter(json.dumps([e['type'], e['description'], sorted(e['items'])]) for e in s['errors'])
new = k(b) - k(a)
print('new DRC errors', sum(new.values()), 'parity', b['schematic_parity_issues'])
sys.exit(1 if new or b['schematic_parity_issues'] else 0)
PY
    then echo "no trial for $RUN: new DRC error or parity item" | tee "$R/trial-gate-failed.txt"; exit 0; fi
    $HG bash $D/trial.sh "$SC" "$TR" || { echo "trial failed for $RUN" | tee "$R/trial-failed.txt"; }
  fi
fi
if has 5; then
  TRU=$TR; [[ -f $R/trial-same-as ]] && TRU=$G/trial/$(cat "$R/trial-same-as")/jr-L2
  $PY $D/proof.py jr "$G/base/proof" "$R/levels.json" "$DEM" "$R/proof-jr.json" "0:$G/base/proof:-:$G/base/trial" "2:$PR:$SC/apply.json:$TRU" | tail -2
  $PY $D/cost.py "$W" "$R/levels.json" "$R/moves-jr/moves-L2.json" "$R/cost.json" | tail -1
fi
echo "run $RUN done $(date -u +%FT%TZ)"
