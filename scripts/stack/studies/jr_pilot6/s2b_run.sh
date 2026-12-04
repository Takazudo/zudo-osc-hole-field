#!/usr/bin/env bash
# JR pilot 6 stage 2b (brief Revision 1, DS-317): the swap pass on ROUTE_DIR's board after class 9, then its application
# (grid_apply.py through the oracle, with the lifted copper removed), the native DRC gate (0 parity, 0 error items), the
# check that every item of classes 1 to 6 and 8 is present and unchanged and that every class 7 and 9 item not lifted is
# present and unchanged, the open edges not above the count before, and the plane areas and islands after a refill.
# A STOP (exit 1): a DRC error or parity item, classes 1 to 6 or 8 changed, open edges raised.
# Usage: bash scripts/stack/studies/jr_pilot6/s2b_run.sh ROUTE_DIR [MAX_TRIAL]   (repository root). ROUTE_DIR's
# stage2 must hold board-after-9.kicad_pcb, dump-9.json, padshapes.json and the class proposals and records.
# Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
DIR=${1:?route dir}; MAXT=${2:-none}
[[ $DIR == .circuit-cache/jr-pilot6-* ]] || { echo "refusing $DIR" >&2; exit 2; }
D=scripts/stack/studies/jr_pilot6; PY=${PY:-/home/user/venv312/bin/python}; ST0=$D/stage0.json
BASE=.circuit-cache/jr-pilot6-base; S=$DIR/stage2; PCB=$DIR/osc-jack-right.kicad_pcb
export JR4_STACK=8l
q() { grep -v 'Debug:' | tail -${1:-1}; }
cp -p "$S/board-after-9.kicad_pcb" "$PCB"
echo "== stage 2b swap pass"
$PY $D/s2b_swap.py "$S" $ST0 "$S/prop-s-swap.json" "$S/rec-s-swap.json" "$MAXT"
bash $D/s2_apply.sh "$DIR" "$S/prop-s-swap.json" "$S/dump-s.json" "$BASE" 2>&1 | q
bash $D/s2_drc.sh "$DIR" "$S/drc-s" | tail -2
python3 -c "import json,sys; s=json.load(open('$S/drc-s/drc-summary.json')); sys.exit(1 if s['rule_errors'] or s['schematic_parity_issues'] else 0)" \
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
$PY - "$S" <<'PY' || { echo "STOP: the swap pass raised the open edges" >&2; exit 1; }
import json, sys
from pathlib import Path
sys.path.insert(0, 'scripts/stack/studies/jr_pilot6')
import s3b_route as B
s = Path(sys.argv[1])
def count(p):
    d = json.loads(p.read_text())
    d['_by'] = {**{x['uuid']: ('pad', x) for x in d['pads']}, **{x['uuid']: ('track', x) for x in d['tracks']}, **{x['uuid']: ('via', x) for x in d['vias']}}
    return sum(len(B.mst(d, n)) for n in sorted(d['islands']))
a, b = count(s / 'dump-9.json'), count(s / 'dump-s.json')
(s / 'open-edges-swap-check.json').write_text(json.dumps({'native_islands_open_edges_after_9': a, 'after_swap': b, 'not_raised': b <= a}) + '\n')
print('open edges (native islands) after 9', a, 'after the swap', b)
sys.exit(0 if b <= a else 1)
PY
bash scripts/kicad/run.sh python3 $D/s2_islands.py "$PCB" "$S/islands-s.json" 2>&1 | q
cp -p "$PCB" "$S/board-after-swap.kicad_pcb"
(cd "$S" && sha256sum board-after-swap.kicad_pcb prop-s-swap.json rec-s-swap.json > files-swap.sha256)
head -1 "$S/files-swap.sha256"
