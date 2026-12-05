"""EL joint parts brief Revision 2 (DS-293), stage 0 inventory, read only. Reads the records and the oracle part
extracts of the stage 3 copies (.circuit-cache/stage0-cd/parts-<id>.json, from extract_parts.py) and writes the
figures of stage 0 items 3, 4, 5 and 7. Panel (lock) frame: board frame minus (100, 50).
Usage: stage0.py OUT.json   (needs shapely: /home/user/venv312/bin/python)"""
import hashlib
import json
import sys
from pathlib import Path

from shapely.geometry import Polygon, box

ROOT = Path(__file__).resolve().parents[4]
OFF = (100.0, 50.0)
STACK = 'design/stack/geometry/stack-candidate.json'
RAILS = {'AGND', '+12V', '-12V', '+5V'}


def sha(p):
    return hashlib.sha256((ROOT / p).read_bytes()).hexdigest()


def parts(bid):
    return json.loads((ROOT / f'.circuit-cache/stage0-cd/parts-{bid}.json').read_text())


def lock_box(b):
    return [b[0] - OFF[0], b[1] - OFF[1], b[2] - OFF[0], b[3] - OFF[1]]


def outline_poly(d):
    segs = [((round(e['start'][0] - OFF[0], 4), round(e['start'][1] - OFF[1], 4)),
             (round(e['end'][0] - OFF[0], 4), round(e['end'][1] - OFF[1], 4))) for e in d['edge_cuts']]
    from shapely.ops import polygonize
    polys = list(polygonize(segs))
    return max(polys, key=lambda p: p.area)


def main(out):
    c = json.loads((ROOT / STACK).read_text())['candidate']
    sites = [p for p in c['pairs'] if p['id'].startswith('EL-P-E')]
    item4 = []
    for p in sites:
        item4.append({'id': p['id'], 'pin_map': p['pin_map'],
                      'signals': sum(n not in RAILS for n in p['pin_map']),
                      'AGND': p['pin_map'].count('AGND'), 'rails': sum(n in RAILS - {'AGND'} for n in p['pin_map']),
                      'EL_B.Cu_centre': p['sites']['front']['center'], 'EL_envelope': p['sites']['front']['envelope'],
                      'EL_replaces': p['sites']['front']['replaces'],
                      'P_F.Cu_centre': p['sites']['back']['center'], 'P_envelope': p['sites']['back']['envelope'],
                      'mated_height_mm': p['mated_height_mm'],
                      'relief_holes': [[h['pin'], h['center'], h['diameter_mm']] for h in p['relief_holes']]})
    tot = {k: sum(r[k] for r in item4) for k in ('signals', 'AGND', 'rails')}
    planes = {k: Polygon(v['outline']) for k, v in c['planes'].items()}
    pcopy = outline_poly(parts('osc-control'))
    tabs = []
    for t in c['tabs']:
        r = box(*t['rect'])
        row = {'id': t['id'], 'rect': t['rect'], 'board': t['board'], 'basis': t['basis'],
               'carried_posts': t.get('carried_posts', []),
               'inside_P_candidate_outline': pcopy.buffer(1e-6).contains(r),
               'area_outside_P_candidate_outline_mm2': round(r.difference(pcopy).area, 3),
               'touches_P_candidate_outline': r.intersects(pcopy)}
        for k in ('O1', 'O3', 'O5', 'EL'):
            row[f'plan_gap_to_{k}_mm'] = round(r.distance(planes[k]), 3)
            row[f'plan_overlap_with_{k}_mm2'] = round(r.intersection(planes[k]).area, 3)
        tabs.append(row)
    p_rec = planes['P']
    el = parts('osc-stage-optical')
    item5_el = []
    for p in sites:
        env = box(*p['sites']['front']['envelope'])
        inside = []
        for f in el['footprints']:
            hits = {}
            for name, b in [(f'courtyard_{k}', v) for k, v in f['courtyard'].items()] + \
                    [('pads', f['pads_bbox']), ('footprint_bbox', f['bbox_no_text'])]:
                if b and box(*lock_box(b)).intersects(env):
                    hits[name] = round(box(*lock_box(b)).intersection(env).area, 3)
            if hits:
                inside.append({'ref': f['ref'], 'value': f['value'], 'layer': f['layer'],
                               'has_courtyard': bool(f['courtyard']), 'overlap_mm2': hits})
        item5_el.append({'id': p['id'], 'envelope': p['sites']['front']['envelope'], 'parts': inside,
                         'inside_EL_outline': outline_poly(el).buffer(1e-6).contains(env)})
    no_cy = sorted(f['ref'] for f in el['footprints'] if not f['courtyard'])
    item7 = [{'site': p['id'], 'EL_ref': f'J6{i + 1:02d}01', 'P_ref': f'J6{i + 1:02d}02',
              'pin_map': {str(k + 1): n for k, n in enumerate(p['pin_map'])}} for i, p in enumerate(sites)]
    lp = json.loads((ROOT / 'design/stack/geometry/land-pattern.json').read_text())
    par = json.loads((ROOT / 'design/stack/geometry/parameters.json').read_text())
    res = {'status': 'EL joint parts brief Revision 2, stage 0, read only; unvalidated drafts; nothing adopted; '
                     '#318 HOLD',
           'inputs_sha256': {p: sha(p) for p in (STACK, 'design/stack/geometry/land-pattern.json',
                                                 'design/stack/geometry/parameters.json',
                                                 'design/stack/connectors/land-patterns.json')},
           'item3': {'parameters_el_relief_holes': par.get('el_relief_holes'),
                     'stack_candidate_relief_hole_diameters': sorted({h['diameter_mm'] for p in sites
                                                                      for h in p['relief_holes']}),
                     'land_pattern_json_mentions_6_42_x_8_70': '6.42' in json.dumps(lp) and '8.7' in json.dumps(lp),
                     'stack_candidate_front_envelope_sizes': sorted({(round(p['sites']['front']['envelope'][2] -
                                                                           p['sites']['front']['envelope'][0], 3),
                                                                     round(p['sites']['front']['envelope'][3] -
                                                                           p['sites']['front']['envelope'][1], 3))
                                                                    for p in sites})},
           'item4': {'sites': item4, 'totals': tot},
           'item5': {'P_candidate_outline_lock_frame': [list(map(lambda v: round(v, 3), xy))
                                                        for xy in pcopy.exterior.coords],
                     'P_record_plane_equals_candidate_outline': p_rec.symmetric_difference(pcopy).area < 1e-6,
                     'P_record_plane_vs_candidate_outline_difference_mm2': round(p_rec.symmetric_difference(pcopy).area, 3),
                     'tabs': tabs, 'EL_envelopes': item5_el,
                     'EL_footprints_without_courtyard': no_cy},
           'item7': item7}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({'totals': tot, 'tabs': [(t['id'], t['inside_P_candidate_outline'], t['plan_gap_to_O1_mm'],
                                               t['plan_gap_to_O3_mm'], t['plan_gap_to_O5_mm'], t['plan_gap_to_EL_mm'],
                                               t['plan_overlap_with_EL_mm2']) for t in tabs],
                      'el': [(e['id'], [(x['ref'], x['layer'], list(x['overlap_mm2'])) for x in e['parts']],
                              e['inside_EL_outline']) for e in item5_el],
                      'P_rec_eq': res['item5']['P_record_plane_equals_candidate_outline'],
                      'item3': res['item3']['stack_candidate_relief_hole_diameters'],
                      'env': res['item3']['stack_candidate_front_envelope_sizes'], 'no_cy': len(no_cy)}, indent=0))


if __name__ == '__main__':
    main(sys.argv[1])
