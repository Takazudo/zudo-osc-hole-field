"""Addendum 11 T5 (DS-404 (1), (2); DS-405 (2)-(4), (6)): the DS-404 rows of the T5 compromise records.

Usage (repository root):
  python3 write_compromises.py PLAN_K AUDIT_ROWS_K MOVES_JL MOVES_JR MOVES_P BASE.json
  python3 write_ds404.py BASE.json BYPASS_RECORD.json K_ROWS.json JR_MOVES.json JR_ORACLE.json JR_ROW.json
BASE is write_compromises.py's record. BYPASS_RECORD is bypass_opposite.py's record; K_ROWS holds every DS-339 row of
U2115 and U2316 measured on the synced K board after step 06 (records/ds404-k-rows.json). Writes
design/partition/t5-k-compromises.json with:
  - the "bypass on the opposite face" rows (C1 within 3.0 mm in plane of the IC supply pad, one via, same-face term
    waived for these rows only);
  - U2316 seated: its C1 and C2 rows met on the same face except U2307, which is a DS-340 row (base + 1.0 mm);
  - U2115 the only part returned under gate K1: both C1 rows met as opposite-face rows, every open C2 row with its
    measured distance as a named gate E blocker, with the T6 group re-seat remedy;
and design/partition/t5-jr-compromises.json for JR D4415. Electrical effect NOT RUN; T9 reports the routed lengths.
Scratch study writer; unvalidated draft.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
K_RECORD = ROOT / 'design/partition/t5-k-compromises.json'
JR_RECORD = ROOT / 'design/partition/t5-jr-compromises.json'
base_path, bypass_path, rows_path, jr_moves_path, jr_oracle_path, jr_row_path = sys.argv[1:]
rel = lambda p: str(Path(p).resolve().relative_to(ROOT))  # noqa: E731
doc = json.loads(Path(base_path).read_text())
bypass = json.loads(Path(bypass_path).read_text())
measured = json.loads(Path(rows_path).read_text())
rows = {}
for r in measured['rows']:
    rows.setdefault(r['ic'], []).append(r)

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
by_cap = {(o['part'], o['cap']): o for o in opposite}
for r in measured['rows']:
    if r['class'] == 'C1' and not r['same_face'] and (r['ic'], r['part']) in by_cap:
        if abs(by_cap[(r['ic'], r['part'])]['in_plane_mm'] - r['distance_mm']) > 1e-6:
            raise SystemExit(f'STOP: {r["part"]} measured {r["distance_mm"]} differs from the bypass record')


def c1_met(r):
    return r['distance_mm'] <= r['cap_mm'] and (r['same_face'] or (r['ic'], r['part']) in by_cap)


def row_out(r):
    return {k: r[k] for k in ('class', 'pin', 'part', 'distance_mm', 'cap_mm', 'same_face', 'base_mm')}


# U2316: seated on the same face with its rows met; U2307 was already 46.064 mm on the base (DS-340, base + 1.0 mm)
u2316 = rows['U2316']
over = [r for r in u2316 if r['distance_mm'] > r['cap_mm']]
if any(r['class'] == 'C1' for r in over) or [r['part'] for r in over] != ['U2307']:
    raise SystemExit('STOP: U2316 has an over-cap row other than the DS-340 row to U2307')
u2307 = over[0]
bound = round(u2307['base_mm'] + 1.0, 3)
if u2307['distance_mm'] > bound:
    raise SystemExit('STOP: U2316 to U2307 exceeds the DS-340 bound')
doc['returned_alone'] = [r for r in doc['returned_alone'] if r['part'] != 'U2316']
doc['compromises'].append({
    'part': 'U2316', 'group': ['U2316', 'C2345', 'C2346'], 'followers': [],
    'seated_by': 'DS-405 (4): the planner fallback site, measured on the synced K board after step 06; moved 0.25 mm on '
                 'the same face; C1 and C2 met except the DS-340 row to U2307',
    'worst_overage_mm': 0.0, 'rows_over_cap': [],
    'rows_met': [row_out(r) for r in u2316 if r['distance_mm'] <= r['cap_mm']]})
doc['ds340_rows'].append({'class': 'C2', 'part': 'U2307', 'partner': 'U2316', 'pin': u2307['pin'],
                          'distance_mm': u2307['distance_mm'], 'cap_mm': 5.0, 'base_mm': u2307['base_mm'],
                          'same_face': u2307['same_face'], 'same_face_on_base': True, 'ds340_bound_mm': bound})

# U2115: the one part returned under gate K1
u2115 = rows['U2115']
if not all(c1_met(r) for r in u2115 if r['class'] == 'C1'):
    raise SystemExit('STOP: a U2115 C1 row is not met (DS-405 (2): U2115 must not merge with open C1 rows)')
ret = next(r for r in doc['returned_alone'] if r['part'] == 'U2115')
ret.pop('rows_not_met', None)
ret.update({
    'reason': 'no legal site with every C2 row within 10.0 mm on the same face (DS-401); returned alone at the planner '
              'fallback site with both bypass capacitors on the opposite face (DS-404 (1))',
    'c1_rows': [{**row_out(r), 'met_as': 'bypass on the opposite face', 'vias': 1} for r in u2115 if r['class'] == 'C1'],
    'rows_open': [row_out(r) for r in u2115 if r['class'] == 'C2' and r['distance_mm'] > r['cap_mm']],
    'gate_e_blocking': True,
    'gate_e_item': 'U2115: 10 open C2 rows at the fallback site (24.427 to 43.976 mm against 5.0 mm)',
    'remedy': 'DS-405 (2): re-seat the U2115 block (U2115, C2143, C2144 and the C2 partners) as a group in T6, before T7',
    'row_count_reconciliation': (
        'DS-339 gives U2115 12 rows: 2 C1 (C2143, C2144; met as opposite-face rows) and 10 C2 (open), one per '
        'partner part of inverting pins 6, 9 and 13. A count of 11 C2 rows counts RV2113 twice: two of its pads are on '
        'the pin 13 net, and the row is one per partner part, measured to its farthest pad on that net (row_dist). '
        'RV2113 already missed its cap on the base (37.090 mm). Corrects the reason given in 0247088b. Separately, pin 2 '
        'shares its net with output pin 1 (a follower), so its partner R2197 has no C2 row (excluded_follower_pair in '
        '%s, %.3f mm).' % (rel(rows_path), measured['excluded_follower_pair']['distance_mm'])),
    'via_in_pad': 'T9-VIA-IN-PAD-U2115 (fa-open-findings.json t9_open): the C2143 via at 0.25 mm offset is effectively '
                  'a via-in-pad (filled and capped); NOT RUN',
})
doc['k1_returned'] = [r['part'] for r in doc['returned_alone']]
doc['bypass_opposite_face'] = opposite
doc['bypass_opposite_face_rule'] = ('DS-404 (1): at the fallback site of a returned part, a bypass capacitor whose C1 row '
                                    'is not met on the same face may sit on the opposite face within 3.0 mm in plane of '
                                    'its IC supply pad, joined by one via; the same-face term is waived for these rows only')
doc['corrections'] = [{
    'decision': 'DS-405 (6)',
    'corrects': 'commit cde63ff9 message "no connector moves"',
    'note': 'J700702 and J700802 moved to their link records in step 05 (DS-395), on K at (54.67, 131.61) and '
            '(129.74, 109.0), both on B.Cu'}]
doc['source'].update({'bypass_opposite': rel(bypass_path), 'ds404_rows': rel(rows_path)})
doc['decision'] = 'DS-401 (1), DS-401 (2), DS-340, DS-404 (1), DS-405 (2), DS-405 (4)'
doc['counts'].update({'seated_compromises': len(doc['compromises']), 'returned_alone': len(doc['returned_alone']),
                      'ds340_rows': len(doc['ds340_rows']), 'bypass_opposite_face': len(opposite),
                      'k1_returned': len(doc['k1_returned']),
                      'gate_e_blocking': sum(1 for r in doc['returned_alone'] if r.get('gate_e_blocking'))})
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
    'source': {'moves': rel(jr_moves_path), 'oracle': rel(jr_oracle_path), 'row': rel(jr_row_path)},
    'compromises': [{
        'part': 'D4415', 'from': row['from'], 'to': {'side': g['side'], 'xy': g['xy'], 'kicad_orientation_deg': g['rot']},
        'partner': row['partner'], 'pin': row['pin'], 'partner_face': row['partner_face'],
        'distance_mm': row['distance_mm'], 'cap_mm': 5.0, 'same_face': False, 'same_face_on_base': True,
        'face_rule_waived': True, 'closes': 'LIST-JR-K-JR-L03 case D4415 (front connector field)'}],
    'counts': {'compromises': 1, 'max_row_mm': row['distance_mm']},
}
JR_RECORD.write_text(json.dumps(jr, indent=1) + '\n')
print(doc['counts'], jr['counts'])
