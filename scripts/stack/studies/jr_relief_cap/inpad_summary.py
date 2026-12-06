"""Usage: inpad_summary.py OUT.json LABEL:REC6:FP ...   (repository root)
Summarises a class 6 record (rec-6-fanout.json) for Addendum 2 (DS-341): signal pins, sited, unsited, and the
in-pad rung's vias by part type (footprint of the proof read fp.json) with each pin, pad size and via."""
import collections, json, sys

out = {'status': 'UNVALIDATED DRAFT', 'boards': {}}
for arg in sys.argv[2:]:
    label, rec, fp = arg.split(':')
    r = json.load(open(rec))
    fpid = {f['ref']: f['fpid'].split(':')[-1] for f in json.load(open(fp))['footprints']}
    rows = [w for w in r['pins'] if w.get('rung') == 'in-pad']
    by = collections.Counter(fpid.get(w['part'], '?') for w in rows)
    out['boards'][label] = {
        'signal_pins': r['signal']['pins'], 'sited': r['signal']['sited'],
        'unsited_signal_pins': r['signal']['pins'] - r['signal']['sited'],
        'in_pad_rung': r.get('in_pad_rung', {}).get('via_mm'),
        'in_pad_vias': len(rows), 'in_pad_by_part_type': dict(by.most_common()),
        'in_pad_pins': [{'pin': w['pin'], 'part_type': fpid.get(w['part'], '?'), 'face': w['face'],
                         'pad_size_mm': w.get('pad_size_mm'), 'via': w.get('via'),
                         'offset_mm': w.get('via_offset_from_pad_centre_mm')} for w in rows],
        'rail_by_rung': r['rail_and_ground'].get('by_rung')}
json.dump(out, open(sys.argv[1], 'w'), indent=1)
for k, v in out['boards'].items():
    print(k, v['signal_pins'], v['sited'], v['unsited_signal_pins'], v['in_pad_vias'], v['in_pad_by_part_type'])
