"""Addendum 11 T5 (DS-404 (1), (2)): add the DS-404 rows to the T5 compromise records.

Usage (repository root): python3 write_ds404.py BYPASS_RECORD.json JR_MOVES.json JR_ORACLE.json JR_ROW.json
BYPASS_RECORD is bypass_opposite.py's record on the synced K board. It writes, into design/partition/t5-k-compromises.json,
the "bypass on the opposite face" rows (part, capacitor, in-plane distance to the IC supply pad against 3.0 mm, one
via, same-face term waived for these rows only) and, per returned part (U2115, U2316), its bypass status and its open
C2 rows with their measured distances as named blocking items for gate E. It writes design/partition/t5-jr-compromises.json
for JR D4415 from the JR oracle record and its measured C2 row (JR_ROW: partner, pin, distance on the oracle pads).
Electrical effect NOT RUN; T9 reports the routed lengths. Scratch study writer; unvalidated draft.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
K_RECORD = ROOT / 'design/partition/t5-k-compromises.json'
JR_RECORD = ROOT / 'design/partition/t5-jr-compromises.json'
bypass_path, jr_moves_path, jr_oracle_path, jr_row_path = sys.argv[1:]
rel = lambda p: str(Path(p).resolve().relative_to(ROOT))  # noqa: E731
bypass = json.loads(Path(bypass_path).read_text())
doc = json.loads(K_RECORD.read_text())

opposite = []
for r in bypass['rows']:
    if r['result'] != 'bypass on the opposite face':
        continue
    if not (r['face'] != r['ic_face'] and r['in_plane_mm'] <= 3.0 and r['vias'] == 1):
        raise SystemExit(f'STOP: {r["cap"]} is not an opposite-face bypass within 3.0 mm with one via')
    opposite.append({'part': r['part'], 'cap': r['cap'], 'net': r['net'], 'ic_face': r['ic_face'], 'cap_face': r['face'],
                     'in_plane_mm': r['in_plane_mm'], 'cap_mm': 3.0, 'vias': r['vias'],
                     'before_mm': r['before_mm'], 'same_face_term_waived': True,
                     'compromise': 'bypass on the opposite face'})
by_part = {}
for r in bypass['rows']:
    by_part.setdefault(r['part'], []).append(
        {'cap': r['cap'], 'net': r['net'], 'status': r['result'],
         **({'in_plane_mm': r['in_plane_mm'], 'vias': r['vias']} if 'in_plane_mm' in r else {'distance_mm': r['before_mm']})})
for row in doc['returned_alone']:
    part = row['part']
    if part not in by_part:
        continue
    c2 = bypass['c2_rows'][part]
    row['ds404'] = {
        'decision': 'DS-404 (1)',
        'status': 'returned part at its fallback site; counts under gate K1',
        'bypass': by_part[part],
        'c2_rows_open': [{'partner': c['partner'], 'pin': c['pin'], 'distance_mm': c['distance_mm'], 'cap_mm': 5.0,
                          'same_face': c['same_face']} for c in c2 if not c['met']],
        'c2_rows_met': [{'partner': c['partner'], 'pin': c['pin'], 'distance_mm': c['distance_mm']} for c in c2 if c['met']],
        'gate_e_blocking': True,
        'gate_e_item': f'{part}: open C2 rows at the fallback site (DS-404 (1)); named blocking item for gate E',
    }
doc['bypass_opposite_face'] = opposite
doc['bypass_opposite_face_rule'] = ('DS-404 (1): at the fallback site of a returned part, a bypass capacitor whose C1 row '
                                    'is not met may sit on the opposite face within 3.0 mm in plane of its IC supply pad, '
                                    'joined by one via; the same-face term is waived for these rows only')
doc['source']['bypass_opposite'] = rel(bypass_path)
doc['decision'] = 'DS-401 (1), DS-401 (2), DS-340, DS-404 (1)'
doc['counts']['bypass_opposite_face'] = len(opposite)
doc['counts']['gate_e_blocking'] = sum(1 for r in doc['returned_alone'] if r.get('ds404', {}).get('gate_e_blocking'))
K_RECORD.write_text(json.dumps(doc, indent=1) + '\n')

moves = json.loads(Path(jr_moves_path).read_text())
oracle = json.loads(Path(jr_oracle_path).read_text())
row = json.loads(Path(jr_row_path).read_text())
if oracle['fails'] or set(oracle['moved']) != set(moves['moves']):
    raise SystemExit('STOP: JR oracle record and moves differ or fail')
g = oracle['moved']['D4415']
jr = {
    'schema_version': 1,
    'kind': 'T5 compromise record',
    'board': 'JR',
    'decision': 'DS-404 (2)',
    'status': 'recorded compromise for the E20 package; electrical effect NOT RUN; T9 reports the routed lengths; '
              'unvalidated draft; #318 HOLD',
    'package': 'E20',
    'rule': 'D4415 leaves the JR-K-JR-L03 front connector field for F.Cu; its same-face term is waived and its in-plane '
            'distance to the U4448 pin is measured against 5.0 mm',
    'source': {'moves': rel(jr_moves_path), 'oracle': rel(jr_oracle_path)},
    'compromises': [{
        'part': 'D4415', 'from': row['from'], 'to': {'side': g['side'], 'xy': g['xy'], 'kicad_orientation_deg': g['rot']},
        'partner': row['partner'], 'pin': row['pin'], 'partner_face': row['partner_face'],
        'distance_mm': row['distance_mm'], 'cap_mm': 5.0, 'same_face': False, 'same_face_on_base': True,
        'face_rule_waived': True, 'closes': 'LIST-JR-K-JR-L03 case D4415 (front connector field)'}],
    'counts': {'compromises': 1, 'max_row_mm': row['distance_mm']},
}
JR_RECORD.write_text(json.dumps(jr, indent=1) + '\n')
print(doc['counts'], jr['counts'])
