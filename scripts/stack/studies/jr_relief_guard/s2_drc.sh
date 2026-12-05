#!/usr/bin/env bash
# JR pilot stage 2 class gate: native DRC (kicad-cli pcb drc --schematic-parity --refill-zones through
# scripts/kicad/run.sh, via route.drc) of the preparation board, a summary with per-type counts, the error items, and
# every clearance item naming an FH12 land (J7xxxxx). The board itself is not refilled or saved.
# Usage: bash scripts/stack/studies/jr_relief_guard/s2_drc.sh PREP_DIR OUT_DIR [BOARD_NAME]   (repository root; default osc-jack-right)
set -euo pipefail
cd "$(dirname "$0")/../../../.."
P=$1; OUT=$2; N=${3:-osc-jack-right}
[[ $P == .circuit-cache/jr-relief-guard/* ]] || { echo "refusing $P" >&2; exit 2; }
mkdir -p "$OUT"
python3 - "$P/$N.kicad_pcb" "$OUT" <<'PY'
import json, re, sys
from pathlib import Path
sys.path.insert(0, '.')
from scripts.pcbgen import route
board = Path(sys.argv[1]).resolve(); out = Path(sys.argv[2]).resolve()
data = route.drc(board, out / 'drc.json')
s = route.drc_summary(data); s.pop('unrouted_nets')
s['errors'] = [{'type': v['type'], 'description': v['description'], 'items': [i['description'] for i in v['items']]}
               for v in data['violations'] if v['severity'] == 'error']
s['parity'] = data['schematic_parity']
by = {}
for v in data['violations']:
    by[v['type'] + '/' + v['severity']] = by.get(v['type'] + '/' + v['severity'], 0) + 1
s['per_type'] = dict(sorted(by.items()))
fh = re.compile(r'\bJ7\d{5}\b')
s['fh12_clearance_items'] = [{'severity': v['severity'], 'description': v['description'], 'items': [i['description'] for i in v['items']]}
                             for v in data['violations'] if v['type'] == 'clearance' and any(fh.search(i['description']) for i in v['items'])]
(out / 'drc-summary.json').write_text(json.dumps(s, indent=1) + '\n')
print(json.dumps({k: v for k, v in s.items() if k not in ('errors', 'parity', 'fh12_clearance_items')}))
print('errors', len(s['errors']), 'parity', len(s['parity']) if isinstance(s['parity'], list) else s['parity'], 'fh12 clearance', len(s['fh12_clearance_items']))
for e in s['errors'][:15]:
    print('ERR', e)
PY
