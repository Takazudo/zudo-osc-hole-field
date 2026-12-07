#!/usr/bin/env bash
# JR ways out, stage 3 preparation (DS-343, brief Addendum 1): the S3-removed scratch board, its re-placement with the
# DS-340/DS-341 rule (run D's settings) and the trial start board with its stage 0 record, in .circuit-cache/jr-ways-out/s3m/.
#   1 s3m_plan.py; s3m_make.py remove (oracle) on a copy of the base; s3m_site.py (the J702001 site); s3m_make.py add
#     (oracle; the board compared with the base, any difference a STOP)
#   2 the removed base's DRC: no DRC error the base does not have (item nets left out of the comparison); parity against a scratch netlist with the set removed 0
#   3 oracle records of the removed base (relief_oracle, census_oracle, extract_k, metrics); levels.py level 2 with run D's
#     settings (JRC_RULE placement-distance-rule.json, JRD_NO_WINDOW=1, search other instances, slack 0, level 1 not run),
#     capped at 45 min; apply_moves.py; the scratch board's DRC gate as step 2
#   4 the trial preparation of trial.sh (s1_prep_edit.py, s8_ns5.py, project and rule files compared with the base), the
#     start board's extract and metrics, s3m_st0.py, the start DRC: 0 errors, scratch-netlist parity 0
# Light oracle reads; no class runs here (s3m_run.sh, heavy-guard). Usage: bash scripts/stack/studies/jr_ways_out/s3m_prep.sh
# (repository root). Unvalidated draft tooling; scratch boards, not candidates.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
D=scripts/stack/studies/jr_ways_out; PY=${PY:-/home/user/venv312/bin/python}; G=.circuit-cache/jr-ways-out; M=$G/s3m
C4=.circuit-cache/jr-relief-cap/trial/D/jr-L2; RULE=scripts/stack/studies/jr_relief_cap/placement-distance-rule.json
export PYTHONDONTWRITEBYTECODE=1
q() { grep -v 'Debug:\|memory leak' | tail -${1:-1}; }
k() { bash scripts/kicad/run.sh python3 "$@" 2>&1 | q; }
drcgate() {   # $1 board dir, $2 out dir, $3 reference drc-summary (errors may not grow)
  bash $D/s2_drc.sh "$1" "$2" | tail -1
  python3 - "$2/drc-summary.json" "$3" <<'PY'
import json, re, sys
from collections import Counter
b, a = (json.load(open(x)) for x in sys.argv[1:3])
# an item's net in brackets is left out: a planned FH12 land keeps its base keep-out item under its new net
nn = lambda t: re.sub(r'\[[^\]]*\]', '[]', t)
key = lambda s: Counter(json.dumps([e['type'], e['description'], sorted(nn(i) for i in e['items'])]) for e in s['errors'])
new = key(b) - key(a)
print('new DRC errors against the reference', sum(new.values()))
sys.exit(1 if new else 0)
PY
  python3 $D/s3m_parity.py "$2/drc-summary.json" $M/plan.json "$2/parity.json" | tail -2
}
[[ -f $G/jr/osc-jack-right.kicad_pcb ]] || { echo "STOP: no base copy" >&2; exit 1; }
rm -rf ./$M; mkdir -p $M/rm $M/work $M/run
echo "== s3m 1 plan, removal, site, added connector"
$PY $D/s3m_plan.py $M/plan.json
cp -a $G/jr/. $M/rm/; cp -p $M/rm/osc-jack-right.kicad_pcb $M/rm/s3in.kicad_pcb; cp -p $M/rm/osc-jack-right.kicad_pro $M/rm/s3in.kicad_pro
k $D/s3m_make.py remove $M/rm/s3in.kicad_pcb $M/plan.json $M/rm/removed.kicad_pcb $M/site-input.json
$PY $D/s3m_site.py $M/site-input.json $M/site.json
k $D/s3m_make.py add $M/rm/removed.kicad_pcb $M/plan.json $M/site.json $M/rm/added.kicad_pcb $M/make.json $M/rm/s3in.kicad_pcb
python3 -c "import json,sys; sys.exit(0 if json.load(open('$M/make.json'))['verdict']=='PASS' else 1)" || { echo "STOP: removed board differs from the plan" >&2; exit 1; }
mkdir -p $M/base-rm; cp -a $G/jr/. $M/base-rm/; cp -p $M/rm/added.kicad_pcb $M/base-rm/osc-jack-right.kicad_pcb
echo "== s3m 2 removed base DRC against the base"
mkdir -p $M/drc-base; bash $D/s2_drc.sh $G/jr $M/drc-base | tail -1
drcgate $M/base-rm $M/drc-base-rm $M/drc-base/drc-summary.json
echo "== s3m 3 re-placement (level 2, run D settings)"
W=$M/work; B=$M/base-rm/osc-jack-right.kicad_pcb
k $D/relief_oracle.py $B $W/fp-jr.json
k $D/census_oracle.py $B $W/oracle-jr.json
k scripts/stack/studies/mc04_k_replace/extract_k.py $B $W/extract-jr.json
$PY scripts/stack/studies/front_replace/metrics.py $B $W/extract-jr.json $W/metrics.json | tail -1
t0=$(date +%s)
set +e
JRG_GUARD_SLACK_MM=0 JRG_SEARCH_OTHER_INSTANCES=1 JRG_SKIP_LEVEL1=1 JRD_NO_WINDOW=1 JRC_RULE=$RULE \
  timeout 2700 $PY $D/levels.py jr $W - - $M/run/levels.json $M/run/moves-jr > $M/run/levels.out 2> $M/run/levels.err; rc=$?
set -e
echo "{\"rc\": $rc, \"wall_sec\": $(( $(date +%s) - t0 ))}" > $M/run/levels-time.json; tail -1 $M/run/levels.out
[[ $rc == 0 ]] || { echo "STOP: levels.py rc $rc" >&2; exit 1; }
SC=$G/scratch/S3M/jr-L2; rm -rf ./$SC; mkdir -p $SC; cp -a $M/base-rm/. $SC/
k $D/apply_moves.py $B $M/run/moves-jr/moves-L2.json $SC/osc-jack-right.kicad_pcb $SC/apply.json
rm -f $SC/osc-jack-right.kicad_prl; cp -p $G/jr/osc-jack-right.kicad_prl $SC/
cmp $G/jr/osc-jack-right.kicad_pro $SC/osc-jack-right.kicad_pro; cmp $G/jr/osc-jack-right.kicad_dru $SC/osc-jack-right.kicad_dru
printf '%s\n' "scratch, not a candidate (DS-343 JR ways out stage 3, S3 removed); unvalidated draft" > $SC/SCRATCH-NOT-A-CANDIDATE.txt
drcgate $SC $M/drc-scratch $M/drc-base-rm/drc-summary.json
echo "== s3m 4 trial preparation and stage 0"
T=$M/trial; rm -rf ./$T; mkdir -p $T; cp -a $SC/. $T/prep/
PCB=$T/prep/osc-jack-right.kicad_pcb
k $D/s1_prep_edit.py $PCB $T/prep-edit.json
k $D/s8_ns5.py $PCB $T/prep-ns5.json
rm -f $T/prep/osc-jack-right.kicad_prl; cp -p $SC/osc-jack-right.kicad_prl $T/prep/
cmp $G/jr/osc-jack-right.kicad_pro $T/prep/osc-jack-right.kicad_pro; cmp $G/jr/osc-jack-right.kicad_dru $T/prep/osc-jack-right.kicad_dru
cp -p $PCB $T/start.kicad_pcb
k scripts/stack/studies/mc04_k_replace/extract_k.py $T/start.kicad_pcb $T/extract.json
$PY scripts/stack/studies/front_replace/metrics.py $T/start.kicad_pcb $T/extract.json $T/metrics.json | tail -1
$PY $D/s3m_st0.py $C4/stage0.json $M/plan.json $T/extract.json $T/metrics.json $T/stage0.json
bash $D/s2_drc.sh $T/prep $T/drc-start | tail -1
python3 -c "import json,sys; s=json.load(open('$T/drc-start/drc-summary.json')); print('start DRC errors', s['rule_errors']); sys.exit(1 if s['rule_errors'] else 0)" \
  || { echo "STOP: start DRC error" >&2; exit 1; }
python3 $D/s3m_parity.py $T/drc-start/drc-summary.json $M/plan.json $T/drc-start/parity.json | tail -2
(cd $M && sha256sum plan.json site.json make.json run/levels.json run/moves-jr/moves-L2.json ../scratch/S3M/jr-L2/osc-jack-right.kicad_pcb trial/start.kicad_pcb trial/stage0.json > prep-files.sha256)
echo "S3M PREP END ok"
