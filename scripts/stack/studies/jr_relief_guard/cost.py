"""JR relaxed-guard relief study (DS-337) stage 1 figures of one run: seat-search outcome and the distance cost.

Usage: cost.py WORK_BASE_DIR LEVELS.json MOVES_L2.json OUT.json   (host python, study venv; JRG_GUARD_SLACK_MM as for the run)
From the level record: parts moved, face changes, parts without a seat as entries and as distinct parts, split into
searched with no legal seat, unsearched (pad in another instance's reserve, search off) and already moved once; of the
searched parts with no seat, those whose every tried seat on each face tried was rejected by "guard (pad centres)" or
"guard"; the courtyard area of the searched parts with no seat (distinct parts) with their count.
Distance cost: the base model with the level 2 moves applied (rb_lib.State, as levels.py writes them), measured with
front_evict/metrics_front.py against the base: every M1 pair and M2 row whose distance grew (base and new), the count,
median and largest growth, the largest absolute M1 and M2 distances after the moves (all rows, and the grown rows),
met flags lost (M1 and M2) and M3 met flag changes (front_replace/metrics.py m3), and rb_lib.guards at the run's slack.
Unvalidated draft tooling.
"""
import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rb_lib as L  # noqa: E402
import levels as LV  # noqa: E402


def main(work, levels_p, moves_p, out_p):
    work = Path(work)
    lv = json.loads(Path(levels_p).read_text())
    l2 = lv['levels']['2']
    entries, moved, flips = [], {}, {}
    for fam, f in l2['detail'].items():
        for inst, v in f['instances'].items():
            for r, u in v['unseated'].items():
                entries.append({'part': r, 'family': fam, 'instance': inst, **u})
            moved.update(v['seated'])
            flips.update(v['face_changes'])
    searched = [e for e in entries if e['reason'] == 'no legal seat on either face']
    unsearched = [e for e in entries if e['reason'].startswith('pad in the reserve but the part belongs')]
    already = [e for e in entries if 'already moved' in e['reason']]

    def guard_only(e):
        faces = [t for t in (e.get('rejections_own_face'), e.get('rejections_other_face')) if t]
        return bool(faces) and all(t.get('seats', 0) == t.get('guard (pad centres)', 0) + t.get('guard', 0) for t in faces)
    sp = {}
    for e in searched:
        sp.setdefault(e['part'], e)
    go = sorted({e['part'] for e in searched if guard_only(e)}, key=L.natural)
    mv = json.loads(Path(moves_p).read_text())['moves']
    # distance cost on the written moves
    B = L.Board('osc-jack-right', LV.C / 'jr-relief-guard/jr', work / 'fp-jr.json', work / 'oracle-jr.json', work / 'extract-jr.json',
                LV.ROOT / 'design/grid/placements.lock.json')
    S = L.State(B)
    for r, m in mv.items():
        S.apply(r, L.moved_part(B.parts[r], m['dx'], m['dy'], flip=m['flip']), m['dx'], m['dy'], flip=m['flip'])
    io = LV.FE.load_io()
    fb = [f for f in B.extract['footprints'] if f['ref']]
    fv = [f for f in S.extract_view()['footprints'] if f['ref']]
    m1a, m2a, _, _ = LV.MF.measure(fb, io)
    m1b, m2b, _, _ = LV.MF.measure(fv, io)
    a1 = {x['cap']: x for x in m1a}
    a2 = {(x['amp'], x['pin'], x['part'], x['pad']): x for x in m2a}
    g1, g2, lost = [], [], []
    for x in m1b:
        y = a1.get(x['cap'])
        if y and x['distance_mm'] is not None and y['distance_mm'] is not None and x['distance_mm'] > y['distance_mm'] + 1e-9:
            g1.append({'cap': x['cap'], 'ic': x['ic'], 'base_mm': y['distance_mm'], 'new_mm': x['distance_mm'], 'growth_mm': round(x['distance_mm'] - y['distance_mm'], 4),
                       'met_base': y['met'], 'met_new': x['met']})
        if y and y['met'] and not x['met']:
            lost.append({'guard': 'M1', 'cap': x['cap'], 'ic': x['ic']})
    for x in m2b:
        k = (x['amp'], x['pin'], x['part'], x['pad'])
        y = a2.get(k)
        if y and x['distance_mm'] > y['distance_mm'] + 1e-9:
            g2.append({'amp': x['amp'], 'pin': x['pin'], 'pad': f"{x['part']}.{x['pad']}", 'base_mm': y['distance_mm'], 'new_mm': x['distance_mm'],
                       'growth_mm': round(x['distance_mm'] - y['distance_mm'], 4), 'met_base': y['met'], 'met_new': x['met']})
        if y and y['met'] and not x['met']:
            lost.append({'guard': 'M2', 'amp': x['amp'], 'pin': x['pin'], 'pad': f"{x['part']}.{x['pad']}"})
    m3a = {x['ref']: x['met'] for x in LV.FRM.m3(fb)['parts']}
    m3b = {x['ref']: x['met'] for x in LV.FRM.m3(fv)['parts']}
    m3 = sorted(r for r in m3b if r in m3a and m3a[r] != m3b[r])
    ok, fails, fig = L.guards(B.extract, S.extract_view(), io, LV.MF.measure, LV.FRM.m3)
    gr = [x['growth_mm'] for x in g1 + g2]

    def mx(rows, key='new_mm'):
        v = [x[key] for x in rows if x.get(key) is not None]
        return max(v) if v else None
    out = {'status': 'UNVALIDATED DRAFT', 'rule': __doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(), 'slack_mm': L.GUARD_SLACK_MM,
           'parts_moved': len(mv), 'face_changes': sum(1 for m in mv.values() if m['flip']),
           'other_instance_parts_moved': sorted([r for r, v in {**moved, **flips}.items() if v.get('other_instance')], key=L.natural),
           'without_seat': {'entries': len(entries), 'distinct_parts': len({e['part'] for e in entries}),
                            'searched_no_legal_seat': {'entries': len(searched), 'distinct_parts': len(sp)},
                            'unsearched_other_instance': {'entries': len(unsearched), 'distinct_parts': len({e['part'] for e in unsearched})},
                            'already_moved_still_in_a_reserve': {'entries': len(already), 'distinct_parts': len({e['part'] for e in already})}},
           'searched_no_seat_guard_only': {'parts': len(go), 'of': len(sp), 'list': go,
                                           'rule': 'every tried seat on each face tried rejected by "guard (pad centres)" or "guard"'},
           'courtyard_area_searched_no_seat_mm2': {'area': round(sum(e.get('courtyard_mm2', 0.0) for e in sp.values()), 4), 'parts': len(sp)},
           'distance_cost': {'m1_grown': len(g1), 'm2_grown': len(g2), 'grown_total': len(gr),
                             'median_growth_mm': round(statistics.median(gr), 4) if gr else 0.0, 'largest_growth_mm': max(gr) if gr else 0.0,
                             'largest_m1_mm_all': mx([{'new_mm': x['distance_mm']} for x in m1b]), 'largest_m2_mm_all': mx([{'new_mm': x['distance_mm']} for x in m2b]),
                             'largest_m1_mm_grown': mx(g1), 'largest_m2_mm_grown': mx(g2),
                             'base_largest_m1_mm': mx([{'new_mm': x['distance_mm']} for x in m1a]), 'base_largest_m2_mm': mx([{'new_mm': x['distance_mm']} for x in m2a]),
                             'm1_rows': sorted(g1, key=lambda x: (-x['growth_mm'], x['cap'])), 'm2_rows': sorted(g2, key=lambda x: (-x['growth_mm'], x['amp'], x['pin'], x['pad']))},
           'met_flags_lost': lost, 'm3_changes': m3, 'guards_at_slack': {'ok': ok, 'failures': fails, 'figures': fig}}
    Path(out_p).write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps({'moved': out['parts_moved'], 'flips': out['face_changes'], 'without_seat': out['without_seat'], 'guard_only': len(go),
                      'grown': len(gr), 'largest_growth': out['distance_cost']['largest_growth_mm'], 'met_lost': len(lost), 'm3': len(m3), 'guards_ok': ok}))


if __name__ == '__main__':
    main(*sys.argv[1:5])
