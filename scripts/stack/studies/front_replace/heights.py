"""Height classes A to E (brief Revision 3, "Height basis") for every movable SMD part of JL or JR, with one record per
part. A: owner bundle, maximum height recorded (SOURCED). B: owner bundle, nominal plus tolerance. C: the latch-height
study evidence (max_mm; registered: false is flagged). D: no exact record and the package is a 0603 chip, a 1210 chip
resistor, SOD-123, SOT-23, SOT-363, SOIC-8, SOIC-14 or TSSOP-14: ASSUMED under 3.0 mm as a package class, and no figure
is recorded. E: anything else. A footprint without a part number is class D by its package and is flagged "identity
unbound". The classes are study inputs only; nothing is written to an owner bundle.
Host python. Usage: heights.py BOARD EXTRACT.json OUT.json"""
import glob
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

D_PKG = re.compile(r'^(R|C)0603$|^R_1210_3225Metric$|^SOD-123$|^SOT-23$|^SOT-363$|^SOIC-8_|^SOIC-14_|^TSSOP-14_')
TOL_KEYS = ('each_dimension_tolerance', 'T_tolerance_mm', 'height_tolerance', 'general_tolerance')


def _num(v):
    if isinstance(v, (int, float)):
        return float(v), None
    m = re.match(r'^\s*([0-9.]+)\s*\+/-\s*([0-9.]+)\s*$', str(v))
    return (float(m.group(1)), float(m.group(2))) if m else (None, None)


def bundle_heights():
    """{mpn: (class, height_mm, basis)} from the owner bundles' facts (record mpn from manifest.json)."""
    out = {}
    for man in sorted(glob.glob(str(C.ROOT / '.claude/skills/component-*/manifest.json'))):
        skill = Path(man).parent
        recs = {r['record_id']: r.get('mpn') for r in C.jload(man).get('records', [])}
        fp = skill / 'facts.json'
        if not fp.exists():
            continue
        for x in C.jload(fp).get('facts', []):
            v, mpn = x.get('value'), recs.get(x.get('record_id'))
            if not mpn or not isinstance(v, dict):
                continue
            src = {'skill': skill.name, 'fact_id': x['fact_id']}
            if 'height_max_mm' in v:
                cand = ('A', float(v['height_max_mm']), dict(src, basis=f"height_max_mm {v['height_max_mm']}"))
            else:
                hk = next((k for k in ('height', 'T_mm', 'height_nominal') if k in v), None)
                if hk is None:
                    continue
                h, t = _num(v[hk])
                if t is None:
                    tk = next((k for k in TOL_KEYS if k in v), None)
                    t = float(v[tk]) if tk else None
                if h is None or t is None:
                    continue
                cand = ('B', round(h + t, 4), dict(src, basis=f'{hk} {h} + tolerance {t}'))
            old = out.get(mpn)
            if old is None or cand[0] < old[0]:
                out[mpn] = cand
    return out


def classify(f, bh, ev):
    mpn = (f['fields'].get('MPN') or '').strip()
    p = C.pkg(f)
    rec = {'ref': f['ref'], 'mpn': mpn, 'package': p, 'face_today': 'rear' if f['back'] else 'front', 'flags': []}
    if mpn and mpn in bh:
        k, h, src = bh[mpn]
        rec.update({'class': k, 'height_mm': h, 'counts_as': 'SOURCED' if k == 'A' else 'nominal plus tolerance', 'source': src})
    elif mpn and mpn in ev:
        e = ev[mpn]
        rec.update({'class': 'C', 'height_mm': e['max_mm'], 'counts_as': 'study evidence',
                    'source': {'path': C.EVIDENCE, 'mpn': mpn, 'basis': e.get('basis')}})
        if e.get('registered') is False:
            rec['flags'].append('unregistered (evidence registered: false)')
    elif D_PKG.search(p):
        rec.update({'class': 'D', 'height_mm': None, 'counts_as': 'ASSUMED under 3.0 mm as a package class; no figure recorded'})
    else:
        rec.update({'class': 'E', 'height_mm': None, 'counts_as': 'no basis: rear only unless on the front today'})
    if not mpn:
        rec['flags'].append('identity unbound')
    h = rec['height_mm']
    rec['front_allowed'] = (rec['face_today'] == 'front' or (rec['class'] in 'ABC' and h is not None and h <= C.FRONT_MAX_H)
                            or rec['class'] == 'D')
    rec['adoption_gate_if_front'] = (rec['class'] in 'DE' or 'unregistered (evidence registered: false)' in rec['flags']
                                     or not mpn)
    return rec


def main(board, extract, out):
    bh = bundle_heights()
    ev = C.jload(C.ROOT / C.EVIDENCE)['heights']
    fps = [f for f in C.jload(extract)['footprints'] if C.movable(f)]
    rows = [classify(f, bh, ev) for f in sorted(fps, key=lambda f: f['ref'])]
    cnt = {}
    for r in rows:
        k = r['class'] + (' (unregistered)' if any(x.startswith('unregistered') for x in r['flags']) else '')
        c = cnt.setdefault(k, {'parts': 0, 'front_today': 0})
        c['parts'] += 1
        c['front_today'] += r['face_today'] == 'front'
    C.write(out, {
        'board': board, 'rule': __doc__.split('Host python')[0].strip(),
        'bundle_heights': {m: {'class': k, 'height_mm': h, **s} for m, (k, h, s) in sorted(bh.items())},
        'counts': dict(sorted(cnt.items())), 'movable_smd_parts': len(rows),
        'identity_unbound': sum('identity unbound' in r['flags'] for r in rows),
        'front_face_parts': [{'ref': r['ref'], 'class': r['class'], 'mpn': r['mpn'], 'flags': r['flags']}
                             for r in rows if r['face_today'] == 'front'],
        'adoption_gate_parts_on_the_front_today': sorted({r['mpn'] or f"(unbound {r['package']})" for r in rows
                                                          if r['face_today'] == 'front' and r['adoption_gate_if_front']}),
        'parts': rows})
    print(board, len(rows), {k: v['parts'] for k, v in sorted(cnt.items())})


if __name__ == '__main__':
    main(*sys.argv[1:4])
