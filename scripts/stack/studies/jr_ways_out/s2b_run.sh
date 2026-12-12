#!/usr/bin/env bash
# JR pilot 6b stage 2b (brief Revision 1, DS-321): the refilled clusters and queue of ROUTE_DIR's board after class 9
# (s6b_clusters.py through the oracle), the swap pass (STOP exit 3 when the queue differs from pilot 6's), its application
# (grid_apply.py through the oracle, with the lifted copper removed), the native DRC gate (0 parity, 0 error items), the
# check that every item of classes 1 to 6 and 8 is present and unchanged and that every class 7 and 9 item not lifted is
# present and unchanged, and on the refilled basis: open edges after not above before, and every kept swap closing one
# refilled open edge (its two ends in one cluster after the pass, the lifted net's cluster count unchanged).
# A STOP (exit 1): a DRC error or parity item, classes 1 to 6 or 8 changed, refilled open edges raised; a failed
# closure check exits 4.
# Usage: bash scripts/stack/studies/jr_ways_out/s2b_run.sh ROUTE_DIR BASE_DIR STAGE0.json PILOT6_OPEN_EDGES.json
#        [MAX_EDGES|none]   (repository root). ROUTE_DIR's stage2 must hold board-after-9.kicad_pcb, dump-9.json,
# padshapes.json and the class proposals and records; BASE_DIR holds the project files the run must not change.
# Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
DIR=${1:?route dir}; BASE=${2:?base dir}; ST0=${3:?stage0}; P6OPEN=${4:?pilot 6 open edges}; MAXE=${5:-none}
for x in "$DIR" "$BASE"; do [[ $x == .circuit-cache/jr-ways-out/* ]] || { echo "refusing $x" >&2; exit 2; }; done
D=scripts/stack/studies/jr_ways_out; PY=${PY:-/home/user/venv312/bin/python}
S=$DIR/stage2; PCB=$DIR/osc-jack-right.kicad_pcb
export JR4_STACK=${JR4_STACK:-8l}
q() { grep -v 'Debug:' | tail -${1:-1}; }
cp -p "$S/board-after-9.kicad_pcb" "$PCB"
echo "== refilled clusters of the board after class 9"
bash scripts/kicad/run.sh python3 $D/s6b_clusters.py "$PCB" "$S/clusters-9.json" 2>&1 | q
echo "== stage 2b swap pass"
CK=; [[ $MAXE == none ]] && CK="$S/prop-s-swap-at-50.json"
$PY $D/s2b_swap.py "$S" $ST0 "$S/clusters-9.json" $P6OPEN "$S/prop-s-swap.json" "$S/rec-s-swap.json" "$MAXE" $CK
bash $D/s2_apply.sh "$DIR" "$S/prop-s-swap.json" "$S/dump-s.json" "$BASE" 2>&1 | q
bash $D/s2_drc.sh "$DIR" "$S/drc-s" | tail -2
{ if [[ -n ${JRW_PARITY_PLAN:-} ]]; then python3 -c "import json,sys; sys.exit(1 if json.load(open('$S/drc-s/drc-summary.json'))['rule_errors'] else 0)" && python3 $D/s3m_parity.py "$S/drc-s/drc-summary.json" "$JRW_PARITY_PLAN" "$S/parity-s.json" | tail -3; else python3 -c "import json,sys; s=json.load(open('$S/drc-s/drc-summary.json')); sys.exit(1 if s['rule_errors'] or s['schematic_parity_issues'] else 0)"; fi; } \
  || { echo "STOP: after the swap pass: DRC error or parity items" >&2; exit 1; }
python3 - "$S" <<'PY'
import json, sys
from pathlib import Path
s = Path(sys.argv[1])
gone = set(json.loads((s / 'prop-s-swap.json').read_text())['removed_uuids'])
rows = [r for f in ('prop-7-link.json', 'prop-9-rest.json') for r in json.loads((s / f).read_text())['copper'] if r['uuid'] not in gone]
(s / 'prop-79-not-lifted.json').write_text(json.dumps({'status': 'classes 7 and 9 copper not lifted by the swap pass', 'copper': rows}) + '\n')
PY
$PY $D/s2_keep.py "$S/dump-s.json" "$S/keep-s.json" "$S"/prop-[1-6]-*.json "$S"/prop-8-*.json \
  || { echo "STOP: the swap pass changed classes 1 to 6 or 8" >&2; exit 1; }
$PY $D/s2_keep.py "$S/dump-s.json" "$S/keep-s-79.json" "$S/prop-79-not-lifted.json" \
  || { echo "STOP: the swap pass changed class 7 or 9 copper it did not lift" >&2; exit 1; }
echo "== refilled clusters of the board after the swap pass"
bash scripts/kicad/run.sh python3 $D/s6b_clusters.py "$PCB" "$S/clusters-s.json" 2>&1 | q
set +e
python3 - "$S" <<'PY'
import json, sys
from pathlib import Path
s = Path(sys.argv[1])
b, a = json.loads((s / 'clusters-9.json').read_text()), json.loads((s / 'clusters-s.json').read_text())
rec = json.loads((s / 'rec-s-swap.json').read_text())
def where(cl, net, u):
    return next((k for k, c in enumerate(cl['clusters'].get(net, [])) if u in c['uuids']), None)
rows = []
for sw in rec['swaps']:
    e, l = sw['edge'], sw['lifted']
    ia, ib = where(a, e['net'], e['a_uuid']), where(a, e['net'], e['b_uuid'])
    one = e['net'] not in a['clusters'] or (ia is not None and ia == ib)
    nb, na = len(b['clusters'].get(l['net'], [])) or 1, len(a['clusters'].get(l['net'], [])) or 1
    rows.append({'index': e['index'], 'net': e['net'], 'lifted_net': l['net'], 'ends_in_one_cluster_after': one,
                 'lifted_net_clusters_before_after': [nb, na], 'closed': one and na <= nb})
nb_, na_ = b['native_unconnected_edges'], a['native_unconnected_edges']
out = {'basis': 'refilled (s6b_clusters.py, in-memory refill, planes and fills joined)', 'open_edges_before': nb_, 'open_edges_after': na_,
       'swaps_kept': len(rec['swaps']), 'not_raised': na_ <= nb_, 'every_kept_swap_closes_one_edge': all(r['closed'] for r in rows),
       'after_equals_before_minus_kept': na_ == nb_ - len(rec['swaps']), 'swaps': rows}
(s / 'open-edges-swap-check.json').write_text(json.dumps(out, indent=1) + '\n')
print('refilled open edges before', nb_, 'after', na_, 'kept', len(rows), 'all closed', out['every_kept_swap_closes_one_edge'])
sys.exit(1 if not out['not_raised'] else 4 if not (out['every_kept_swap_closes_one_edge'] and out['after_equals_before_minus_kept']) else 0)
PY
rc=$?
set -e
[[ $rc == 1 ]] && { echo "STOP: the swap pass raised the refilled open edges" >&2; exit 1; }
bash scripts/kicad/run.sh python3 $D/s2_islands.py "$PCB" "$S/islands-s.json" 2>&1 | q
cp -p "$PCB" "$S/board-after-swap.kicad_pcb"
(cd "$S" && sha256sum board-after-swap.kicad_pcb prop-s-swap.json rec-s-swap.json clusters-9.json clusters-s.json > files-swap.sha256)
head -1 "$S/files-swap.sha256"
[[ $rc == 0 ]] || { echo "FAIL: a kept swap does not close one refilled open edge" >&2; exit 4; }
