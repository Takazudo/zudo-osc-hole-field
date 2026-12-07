"""K link slot preparation, step B5 (DS-340 addendum 1): the slot field on a scratch copy of osc-core.json.

Host python (the loader is dependency-free; the keep-out areas use shapely). Tracked design/boards/osc-core.json is read,
never written.
Usage: b5_definition.py EXTRACT.json B3_DEF_SLOTS.json B3.json OUT_DIR   (repository root)
S2 (DS-345) runs it with s2-def-slots.json and s2-slots.json in place of the B3 files (corner-fillet form).
The scratch copy OUT_DIR/osc-core.json carries:
- the DS-256 cut-out: the K candidate's outline (its Edge.Cuts, one loop);
- the candidate's hole set (its MH_* footprints: K-SERVICE dropped, K-SUP-1 re-sited);
- the 62 cut-outs of B3 (61 slots and the JL-K-JL-L05 notch), with the nine cuts through keep-out
  future-rail-and-octave-protection as listed exceptions.
Every check failure of scripts/pcbgen/definition.py slot_findings is listed, not waived; load_definition is then run and
its outcome recorded. Writes OUT_DIR/b5-definition.json. Unvalidated draft tooling.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen.definition import load_definition, slot_findings, validate_slots  # noqa: E402


def main(extract_p, slots_p, b3_p, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    src = ROOT / 'design/boards/osc-core.json'
    data = json.loads(src.read_text())
    ex = json.loads(Path(extract_p).read_text())
    slots = json.loads(Path(slots_p).read_text())
    b3 = json.loads(Path(b3_p).read_text())
    ring = ex['outline'][0]['outer']
    if ring[0] == ring[-1]:
        ring = ring[:-1]
    data['outline'] = [[round(x, 4), round(y, 4)] for x, y in ring]
    data['mounting_holes'] = [{'id': h['id'], 'center': [round(h['center'][0], 4), round(h['center'][1], 4)], 'diameter_mm': h['diameter_mm']}
                              for h in ex['mounting_holes']]
    data['slots'] = slots
    (out / 'osc-core.json').write_text(json.dumps(data, indent=1) + '\n')
    validate_slots(slots)
    findings = slot_findings(slots, [tuple(p) for p in data['outline']], data['mounting_holes'], data['keepouts'])
    try:
        load_definition(out / 'osc-core.json')
        load = 'loads'
    except ValueError as error:
        load = f'refused: {str(error)[:300]}...' if len(str(error)) > 300 else f'refused: {error}'
    exc = [(i['id'], k) for i in slots['items'] for k in i.get('keepout_exceptions', [])]
    rec = {'status': 'UNVALIDATED DRAFT; scratch definition only, tracked osc-core.json unchanged',
           'rule': __doc__.split('\n\n', 1)[1].strip(),
           'scratch_definition': str(out / 'osc-core.json'),
           'source_definition_sha256': __import__('hashlib').sha256(src.read_bytes()).hexdigest(),
           'outline': data['outline'], 'mounting_holes': [h['id'] for h in data['mounting_holes']],
           'items': len(slots['items']), 'notches': sum(i['kind'] == 'notch' for i in slots['items']),
           'listed_exceptions': [{'item': i, 'keepout': k} for i, k in exc],
           'keepout_area_lost_mm2': b3['summary']['keepout_area_lost_mm2'],
           'keepout_area_lost_by_item_mm2': {t['link']: t['keepouts'][0]['area_mm2'] for t in b3['slots'] if t['keepouts']},
           'findings': findings, 'findings_count': len(findings), 'load_definition': load,
           'note_collar': 'keep-out COLLAR-K-SUP-1 stays at the old K-SUP-1 site, inside the DS-256 cut-out; not cut by any slot'}
    (out / 'b5-definition.json').write_text(json.dumps(rec, indent=1) + '\n')
    print('findings', len(findings))
    for f in findings:
        print(' ', f)
    print('load_definition', load[:200])
    print('keep-out area lost', rec['keepout_area_lost_mm2'])


if __name__ == '__main__':
    main(*sys.argv[1:5])
