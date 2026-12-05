#!/usr/bin/env bash
# JR block relief study (DS-327): stages 2 and 3 (and stage 4's K scratch board) in one run folder, so that a second
# run can be compared byte for byte (Reproducibility). Light host steps run directly; every oracle read, DRC, census and
# trial runs through heavy-guard (one call per step, so other worktrees' heavy runs can interleave).
#   1 levels.py for JR (levels 1 to 3) and K (level 2 carry-over), from the base oracle records and stage 1's demand
#   2 apply_moves.py: JR scratch boards of level 1 and level 2 and the K scratch board of level 2, each from the seeded
#     base copy, project and rule files compared with the base copy
#   3 proof_oracle.sh on the base copies and every scratch board
#   4 trial.sh (pilot 6 preparation and classes 1 to 6) on the JR base and the JR scratch boards
#   5 proof.py for JR (base as level 0, levels 1 and 2 with their trials) and K (level 2)
# Usage: bash scripts/stack/studies/jr_relief_guard/run_stage23.sh RUN DEMAND.json [STEPS]   (repository root; RUN run1|run2;
# STEPS a subset of 12345, default all; KEEP_BASE=1 keeps the run's base proof reads and base trial, whose inputs and
# scripts do not depend on the levels). Unvalidated draft tooling; scratch boards, not candidates.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
RUN=${1:?run}; DEM=${2:?demand}; STEPS=${3:-12345}
D=scripts/stack/studies/jr_relief_guard; PY=${PY:-/home/user/venv312/bin/python}
C=.circuit-cache; W=$C/jr-relief-guard/work/base; R=$C/jr-relief-guard/run/$RUN; SC=$C/jr-relief-guard/scratch/$RUN; PR=$C/jr-relief-guard/proof/$RUN
TR=$C/jr-relief-guard/trial/$RUN
HG="bash $HOME/.claude/scripts/heavy-guard.sh --max-run 10800 --"
export PYTHONDONTWRITEBYTECODE=1
mkdir -p "$R" "$SC" "$PR" "$TR"
has() { [[ $STEPS == *$1* ]]; }
if has 1; then
  $PY $D/levels.py jr "$W" - "$DEM" "$R/levels.json" "$R/moves-jr"
  $PY $D/levels.py k "$W" - - "$R/k-levels.json" "$R/moves-k"
fi
mk() {   # $1 seed copy, $2 board name, $3 moves file, $4 scratch folder
  rm -rf "$4"; cp -a "$1/." "$4/"
  bash scripts/kicad/run.sh python3 $D/apply_moves.py "$1/$2.kicad_pcb" "$3" "$4/$2.kicad_pcb" "$4/apply.json" 2>&1 | grep -v Debug | tail -1
  rm -f "$4/$2.kicad_prl"; [[ -f $1/$2.kicad_prl ]] && cp -p "$1/$2.kicad_prl" "$4/"
  cmp "$1/$2.kicad_pro" "$4/$2.kicad_pro"; cmp "$1/$2.kicad_dru" "$4/$2.kicad_dru"
  printf '%s\n' "scratch, not a candidate (DS-327 JR block relief study, $RUN); unvalidated draft" > "$4/SCRATCH-NOT-A-CANDIDATE.txt"
}
if has 2; then
  mk $C/jr-relief-guard/jr osc-jack-right "$R/moves-jr/moves-L1.json" "$SC/jr-L1"
  mk $C/jr-relief-guard/jr osc-jack-right "$R/moves-jr/moves-L2.json" "$SC/jr-L2"
  mk $C/jr-relief-guard/k osc-core "$R/moves-k/moves-L2.json" "$SC/k-L2"
  [[ ${KEEP_BASE:-0} == 1 ]] || for k in jr k; do rm -rf "$SC/base-$k"; cp -a $C/jr-relief-guard/$k "$SC/base-$k"; done
fi
if has 3; then
  for b in base-jr:osc-jack-right:jr jr-L1:osc-jack-right:jr jr-L2:osc-jack-right:jr base-k:osc-core:k k-L2:osc-core:k; do
    IFS=: read -r n name key <<< "$b"
    [[ ${KEEP_BASE:-0} == 1 && $n == base-* ]] && { echo "base proof of $n kept (KEEP_BASE=1)"; continue; }
    $HG bash $D/proof_oracle.sh "$SC/$n" "$name" "$key" "$PR/$n"
  done
fi
if has 4; then
  for n in base-jr jr-L1 jr-L2; do
    [[ ${KEEP_BASE:-0} == 1 && $n == base-jr ]] && { echo "base trial kept (KEEP_BASE=1)"; continue; }
    # a scratch board with a new DRC error or a parity item against the base gets no trial (its geometry row fails)
    if ! python3 - "$PR/base-jr/drc/drc-summary.json" "$PR/$n/drc/drc-summary.json" <<'PY'
import json, sys
from collections import Counter
a, b = (json.load(open(x)) for x in sys.argv[1:3])
k = lambda s: Counter(json.dumps([e['type'], e['description'], sorted(e['items'])]) for e in s['errors'])
new = k(b) - k(a)
print('new DRC errors', sum(new.values()), 'parity', b['schematic_parity_issues'])
sys.exit(1 if new or b['schematic_parity_issues'] else 0)
PY
    then echo "no trial for $n: new DRC error or parity item" | tee "$TR/$n.skipped"; continue; fi
    $HG bash $D/trial.sh "$SC/$n" "$TR/$n"
  done
fi
if has 5; then
  $PY $D/proof.py jr "$PR/base-jr" "$R/levels.json" "$DEM" "$R/proof-jr.json" \
    "0:$PR/base-jr:-:$TR/base-jr" "1:$PR/jr-L1:$SC/jr-L1/apply.json:$TR/jr-L1" "2:$PR/jr-L2:$SC/jr-L2/apply.json:$TR/jr-L2"
  $PY $D/proof.py k "$PR/base-k" "$R/k-levels.json" - "$R/proof-k.json" "2:$PR/k-L2:$SC/k-L2/apply.json"
fi
echo "run $RUN steps $STEPS done"
