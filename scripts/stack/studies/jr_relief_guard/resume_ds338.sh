#!/usr/bin/env bash
# JR relaxed-guard relief study, resumed under DS-338 (steps 2 and 3): stage 2 and stage 3 on one run whose stage 1
# (level search and scratch board) was done before the DS-336 stop. Stage 2: proof_oracle.sh on the scratch board
# (heavy-guard), then proof.py without a trial (geometry, guards at the run's slack, native DRC against the base) and a
# gate: no fixed part in the move list, no unmoved part changed, FH12 identical, no new courtyard overlap, guards pass,
# no met flag lost and no M3 change (cost.json), no new DRC error and parity 0; a failing gate records the run as stopped
# and the trial is not run. Stage 3: trial.sh (classes 1 to 6, DRC gate after each class inside s2_run.sh) through
# heavy-guard, then proof.py with the trial and cost.py. The scratch board is checked against its recorded hash first.
# Usage: bash scripts/stack/studies/jr_relief_guard/resume_ds338.sh RUN SLACK BOARD_SHA256   (repository root)
# Unvalidated draft tooling; scratch boards, not candidates.
set -uo pipefail
cd "$(dirname "$0")/../../../.."
RUN=${1:?run}; SLACK=${2:?slack}; WANT=${3:?board sha256}
D=scripts/stack/studies/jr_relief_guard; PY=${PY:-/home/user/venv312/bin/python}
G=.circuit-cache/jr-relief-guard; R=$G/run/$RUN; SC=$G/scratch/$RUN/jr-L2; PR=$G/proof/$RUN/jr-L2; TR=$G/trial/$RUN/jr-L2
HG="bash $HOME/.claude/scripts/heavy-guard.sh --max-run 10800 --"
export PYTHONDONTWRITEBYTECODE=1 JRG_GUARD_SLACK_MM=$SLACK JRG_SEARCH_OTHER_INSTANCES=1 JRG_SKIP_LEVEL1=1
stop() { echo "STOPPED $RUN: $1" | tee "$R/stopped-ds338.txt"; exit 0; }
echo "resume $RUN slack $SLACK start $(date -u +%FT%TZ)"
[[ $(sha256sum "$SC/osc-jack-right.kicad_pcb" | cut -d' ' -f1) == "$WANT" ]] || stop "scratch board differs from its recorded hash"
mkdir -p "$(dirname "$PR")" "$(dirname "$TR")"
$HG bash $D/proof_oracle.sh "$SC" osc-jack-right jr "$PR" || stop "proof oracle failed"
$PY $D/proof.py jr "$G/base/proof" "$R/levels.json" "$G/work/demand.json" "$R/stage2-jr.json" "2:$PR:$SC/apply.json" | tail -1
$PY - "$R/stage2-jr.json" "$R/cost.json" "$G/base/proof/drc/drc-summary.json" "$PR/drc/drc-summary.json" "$R/stage2-gate.json" <<'PY' || stop "stage 2 gate failed (see stage2-gate.json)"
import json, sys
from collections import Counter
s, c, a, b = (json.load(open(x)) for x in sys.argv[1:5])
g = s['levels']['2']['geometry']; gu = s['levels']['2']['guards']
k = lambda d: Counter(json.dumps([e['type'], e['description'], sorted(e['items'])]) for e in d['errors'])
new = k(b) - k(a)
chk = {'fixed_parts_in_move_list': g['fixed_parts_in_move_list'] == [], 'unmoved_parts_changed': g['unmoved_parts_changed'] == [],
       'fh12_identical_to_base': g['fh12_identical_to_base'] is True, 'new_courtyard_overlaps': g['new_courtyard_overlaps'] == [],
       'moved_parts_region_worse': g['moved_parts_region_worse'] == [], 'guards_pass_at_slack': gu['pass'] is True,
       'met_flags_lost': c['met_flags_lost'] == [], 'm3_changes': c['m3_changes'] == [],
       'drc_new_errors_vs_base': sum(new.values()) == 0, 'drc_parity_0': b['schematic_parity_issues'] == 0}
json.dump({'pass': all(chk.values()), 'checks': chk, 'guards_failures': gu['failures'], 'new_drc_errors': sorted(new)}, open(sys.argv[5], 'w'), indent=1)
print('stage 2 gate', 'PASS' if all(chk.values()) else 'FAIL', {x: v for x, v in chk.items() if not v})
sys.exit(0 if all(chk.values()) else 1)
PY
$HG bash $D/trial.sh "$SC" "$TR" || echo "trial exited non-zero for $RUN (a class DRC gate or a failure); see the trial log" | tee "$R/trial-failed.txt"
$PY $D/proof.py jr "$G/base/proof" "$R/levels.json" "$G/work/demand.json" "$R/proof-jr.json" "0:$G/base/proof:-:$G/base/trial" "2:$PR:$SC/apply.json:$TR" | tail -2
$PY $D/cost.py "$G/work/base" "$R/levels.json" "$R/moves-jr/moves-L2.json" "$R/cost.json" | tail -1
echo "resume $RUN done $(date -u +%FT%TZ)"
