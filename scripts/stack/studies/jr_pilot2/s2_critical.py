"""JR pilot 2 critical copper: record (end of stage 2 and 2b) and check (branches) (brief Revision 2, DS-307).

Host python. Usage:
  s2_critical.py record DUMP.json STAGE2_DIR OUT_CRITICAL.json
      every track and via of the stage 2 proposals (prop-1-escapes ... prop-5-m3), each with UUID, geometry, layer,
      width, net and class, confirmed present in DUMP (grid_dump of the final stage 2 board) with equal geometry
  s2_critical.py check DUMP.json CRITICAL.json OUT.json
      every recorded track and via present in DUMP with unchanged geometry, layer, width and net (exit 1 otherwise)
"""
import hashlib
import json
import sys
from pathlib import Path

CLASSES = [('1', 'escapes', 'FH12 escapes'), ('2', 'm1', 'Bypass (M1)'), ('3', 'taps', 'Rail taps'), ('3j', 'join12', '-12V island joins'),
           ('4', 'm2', 'Inverting nodes (M2)'), ('4j', 'join12', '-12V island joins'), ('5', 'dist', 'Rail distribution'),
           ('5j', 'join12', '-12V island joins'), ('6', 'm3', 'Jack and pot nets (M3)'), ('7', 'prefan', 'Pre-fan (stage 2b)'),
           ('7j', 'join12', '-12V island joins')]
OPTIONAL = ('3j', '4j', '5j', '7', '7j')   # a join only when an island needs it; the stage 2 record has no stage 2b proposal


def key_of(item):
    if 'start_nm' in item:
        return ('segment', item['net'], item['layer'], tuple(item['start_nm']), tuple(item['end_nm']), item['width_nm'])
    return ('via', item['net'], tuple(item['at_nm']), item['diameter_nm'], item['drill_nm'])


def from_dump(d):
    out = {}
    for t in d['tracks']:
        out[t['uuid']] = {'kind': 'segment', 'net': t['net'], 'layer': t['layer'], 'start_nm': t['a'], 'end_nm': t['b'], 'width_nm': t['width']}
    for v in d['vias']:
        out[v['uuid']] = {'kind': 'via', 'net': v['net'], 'at_nm': v['xy'], 'diameter_nm': v['diameter'], 'drill_nm': v['drill']}
    return out


def record(dump_p, s2dir, out_p):
    d = json.loads(Path(dump_p).read_text())
    have = from_dump(d)
    items, missing, changed = [], [], []
    for n, cls, label in CLASSES:
        prop = next(Path(s2dir).glob(f'prop-{n}-*.json'), None)
        if prop is None and n in OPTIONAL:
            continue
        for r in json.loads(prop.read_text())['copper']:
            it = {'uuid': r['uuid'], 'class': label, 'kind': r['kind'], 'net': r['net']}
            if r['kind'] == 'segment':
                it.update({'layer': r['layer'], 'start_nm': r['start_nm'], 'end_nm': r['end_nm'], 'width_nm': r['width_nm']})
            else:
                it.update({'at_nm': r['at_nm'], 'diameter_nm': r['diameter_nm'], 'drill_nm': r['drill_nm'], 'layers': r.get('layers', ['F.Cu', 'B.Cu'])})
            items.append(it)
            h = have.get(r['uuid'])
            if h is None:
                missing.append(r['uuid'])
            elif key_of(h) != key_of(it):
                changed.append(r['uuid'])
    by = {}
    for it in items:
        k = it['class'] + '/' + it['kind']
        by[k] = by.get(k, 0) + 1
    res = {'schema_version': 1, 'status': 'unvalidated draft', 'board_sha256': d['board_sha256'], 'units': 'nm, board frame',
           'count': len(items), 'by_class': by, 'board_tracks': len(d['tracks']), 'board_vias': len(d['vias']),
           'not_in_board': missing, 'changed_in_board': changed,
           'min_width_nm': min(it['width_nm'] for it in items if it['kind'] == 'segment'),
           'layers_used': sorted({it['layer'] for it in items if it['kind'] == 'segment'}), 'items': items}
    res['set_sha256'] = hashlib.sha256(json.dumps(sorted(json.dumps(i, sort_keys=True) for i in items)).encode()).hexdigest()
    Path(out_p).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: res[k] for k in ('count', 'by_class', 'board_tracks', 'board_vias', 'min_width_nm', 'layers_used')}),
          'missing', len(missing), 'changed', len(changed))
    return 1 if missing or changed or len(items) != len(d['tracks']) + len(d['vias']) else 0


def check(dump_p, crit_p, out_p):
    d = json.loads(Path(dump_p).read_text())
    have = from_dump(d)
    crit = json.loads(Path(crit_p).read_text())
    missing = [it['uuid'] for it in crit['items'] if it['uuid'] not in have]
    changed = [it['uuid'] for it in crit['items'] if it['uuid'] in have and key_of(have[it['uuid']]) != key_of(it)]
    # SES import may re-create copper under new UUIDs; report geometry matches for anything missing by UUID
    geo = {key_of(v): u for u, v in have.items()}
    by_geometry = {u: geo.get(key_of(it)) for it in crit['items'] for u in [it['uuid']] if u in missing}
    res = {'dump': dump_p, 'board_sha256': d['board_sha256'], 'critical': crit['count'], 'present_unchanged': crit['count'] - len(missing) - len(changed),
           'missing_by_uuid': missing, 'changed': changed, 'missing_uuid_but_same_geometry': {k: v for k, v in by_geometry.items() if v},
           'board_tracks': len(d['tracks']), 'board_vias': len(d['vias'])}
    res['preserved'] = not missing and not changed
    Path(out_p).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in res.items() if k != 'dump'}))
    return 0 if res['preserved'] else 1


if __name__ == '__main__':
    mode = sys.argv[1]
    sys.exit(record(*sys.argv[2:5]) if mode == 'record' else check(*sys.argv[2:5]))
