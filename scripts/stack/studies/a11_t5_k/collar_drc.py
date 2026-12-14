"""Addendum 11 T5 (DS-405 (1)): per sleeve collar zone, the board DRC against the fixings verdict.

Usage (repository root): python3 collar_drc.py OUT.json BOARD=DRC.json ...
BOARD is K, JL, JR or P; DRC.json is the CI DRC (kicad-cli pcb drc --schematic-parity --refill-zones --format json
--severity-all) of that board. For every active ruled sleeve on the board and each copper face, it records the
items_not_allowed violations the DRC reports in the zone COLLAR-<board>-<sleeve>:<face> and the parts fixings.py
reports inside that sleeve's keep-out circle on that board (fixing-sites.json part_moves, in_keepout). Scratch study
writer; unvalidated draft.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
out_path, *pairs = sys.argv[1:]
sites = json.loads((ROOT / 'design/stack/fixings/fixing-sites.json').read_text())
sleeves = [f for f in sites['fixings'] if f['active'] and f['kind'] == 'sleeve added']
rows = []
drc_src = {}
for pair in pairs:
    board, path = pair.split('=', 1)
    drc = json.loads(Path(path).read_text())
    drc_src[board] = {'path': str(Path(path)), 'sha256': hashlib.sha256(Path(path).read_bytes()).hexdigest()}
    hits = {}
    for v in drc.get('violations', []):
        if v.get('type') != 'items_not_allowed':
            continue
        m = re.search(r"keepout:(COLLAR-[^:']+):([FB]\.Cu)", v.get('description', ''))
        if m:
            hits.setdefault((m.group(1), m.group(2)), []).append(
                sorted({i.get('description', '') for i in v.get('items', [])}))
    for f in sleeves:
        if board not in f['boards']:
            continue
        zone = f'COLLAR-{board}-{f["id"]}'
        inside = sorted(m['ref'] for m in f.get('part_moves', ()) if m['board'] == board and m['in_keepout'])
        for face in ('F.Cu', 'B.Cu'):
            items = hits.get((zone, face), [])
            rows.append({'board': board, 'sleeve': f['id'], 'zone': zone, 'face': face,
                         'keepout_radius_mm': f['keepout_radius_mm'][board], 'drc_items_not_allowed': len(items),
                         'drc_items': items, 'fixings_in_keepout': inside,
                         'agree': (len(items) == 0) == (len(inside) == 0)})
doc = {'decision': 'DS-405 (1)', 'status': 'unvalidated drafts; KiCad 10.0.6 CI DRC',
       'rule': 'a sleeve collar zone is the ruled keep-out circle (circumscribed 128-gon); the fixings verdict for a '
               'sleeve on a board agrees with the board DRC for that zone',
       'drc': drc_src, 'drc_note': 'CI DRC JSON in a scratch run directory, not retained; sha256 recorded', 'rows': rows,
       'counts': {'zones': len(rows), 'disagree': sum(not r['agree'] for r in rows),
                  'drc_errors_in_sleeve_zones': sum(r['drc_items_not_allowed'] for r in rows)}}
Path(out_path).write_text(json.dumps(doc, indent=1) + '\n')
print(doc['counts'])
