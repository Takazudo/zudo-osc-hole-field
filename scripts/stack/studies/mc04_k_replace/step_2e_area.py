"""Run 2e step 1 (DS-256), before any placement: the run 2e inputs derived from run 2d's, the links that meet the new
strip of the cut-out (x 4 to 98, y 110.5 to 118.5), and the measured free area and fill per face with the run 2c
driver's fill rule (need with bands over the usable free area of the function rectangles), with no move and with the
recorded H1 face move. Writes link-resite-run2e.json (step 1 input: K-SUP-1 and the affected links are NOT yet
re-sited), area-plan-run2e-layout.json and run2e-step1.json. STOP (DS-256) when a face is above 0.97.
Host python with shapely, repository root. Usage: step_2e_area.py WORK_DIR"""
import json
import os
import sys
from pathlib import Path

os.environ['KR_RUN2E'] = '1'
os.environ['KR_RUN2D'] = '1'
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import link_check_2c as lc  # noqa: E402
import link_check_ds249 as l9  # noqa: E402

STRIP = (4.0, 110.5, 98.0, 118.5)
CUT = [4.0, 8.0, 98.0, 118.5]
SHIFT = 8.0
FILL_TARGET = 0.96   # DS-256, ASSUMED
FILL_STOP = 0.97     # DS-256 STOP at the area step


def hit(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def fills(work, lay):
    import run2c as R
    rows = {}
    for mv in ([], list(lay['hand_face_moves']['moves'])):
        tag = '-'.join(mv) or 'none'
        inp = R.inputs(mv, work / f'map-{tag}')
        L = json.loads(json.dumps(lay))
        R.prune_and_add(L, inp, [])
        plan = R.draft(L, work / f'map-{tag}' / 'plan-inputs.json', work, f'fill-{tag}')
        nb = {'F': 0.0, 'B': 0.0}
        uf = {'F': 0.0, 'B': 0.0}
        for a in plan['functions']:
            nb[a['face']] += a['need_mm2']
            uf[a['face']] += a['free_mm2']
        rows[tag] = {f: {'need_mm2': round(nb[f], 1), 'usable_free_mm2': round(uf[f], 1), 'fill': round(nb[f] / uf[f], 4)} for f in 'FB'}
        rows[tag]['problems'] = plan.get('problems', [])
    return rows


def measure(work, tag):
    """Fill per face on the current link-resite-run2e.json and area-plan-run2e-layout.json (after the step 2 re-sites)."""
    work = Path(work) / tag
    work.mkdir(parents=True, exist_ok=True)
    lay = json.loads((HERE / 'area-plan-run2e-layout.json').read_text())
    rows = fills(work, lay)
    after = rows['-'.join(lay['hand_face_moves']['moves'])]
    stop = [f for f in 'FB' if after[f]['fill'] > FILL_STOP]
    res = {'status': 'RUN 2E FILL AFTER THE RE-SITES (DS-256), before placement', 'fill': rows, 'fill_target': FILL_TARGET,
           'stop_above': FILL_STOP, 'stop': ({'faces': stop, 'reason': 'a face above 0.97 after the re-sites (DS-256)'} if stop else None)}
    (HERE / 'run2e-fill-after-resites.json').write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps(res, indent=1))
    if stop:
        raise SystemExit('STOP: a face above 0.97')
    return res


def main(work):
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    rs = json.loads((HERE / 'link-resite-run2d.json').read_text())
    gate = {l['id']: l for l in json.loads((lc.ROOT / lc.GATE).read_text())['links'] if l.get('placed')}
    by = {l['id']: l for l in rs['links']}
    affected = []
    for lid, l in gate.items():
        e = by.get(lid) or l
        g = e['geometry']
        d = by[lid].get('direction', l['direction']) if lid in by else l['direction']
        _, _, zone, margin, _ = l9.bands(g['K_connector'], lc.toward(d, False), l9.LEAD_GAP_K)
        parts = {'K_connector': g['K_connector'], 'K_tail': g.get('K_tail'), 'slot': g['slot'], 'K_tail_zone': zone, 'K_latch_margin': margin}
        meets = sorted(k for k, r in parts.items() if r and hit(r, STRIP))
        if meets:
            affected.append({'id': lid, 'resited_in_run2d': lid in by, 'meets': meets,
                             'K_connector': g['K_connector'], 'slot': g['slot']})
    r2 = json.loads(json.dumps(rs))
    r2['status'] = ('RUN 2E STEP 1 INPUT (DS-256): run 2d re-site record with the cut-out x 4 to 98, y 8 to 118.5 and PE-J67 moved '
                    '8 mm down; K-SUP-1 and the links that meet y 110.5 to 118.5 are NOT yet re-sited (step 2)')
    r2['cut_out'] = CUT
    r2['outline'] = [[98, 8], [314, 8], [314, 246], [258, 246], [258, 292], [4, 292], [4, 118.5], [98, 118.5]]
    for e in r2['power_entry']:
        e['rect'] = [e['rect'][0], e['rect'][1] + SHIFT, e['rect'][2], e['rect'][3] + SHIFT]
        e['status'] = e['status'] + '; DS-256: moved with B20 to y 86 to 106'
    r2['run2e'] = {'decision': 'DS-256', 'affected_links_pending': [a['id'] for a in affected], 'k_sup_1_pending': True}
    (HERE / 'link-resite-run2e.json').write_text(json.dumps(r2, indent=1) + '\n')
    lay = json.loads((HERE / 'area-plan-run2d-layout.json').read_text())
    changes = []
    for face in ('F', 'B'):
        for b in lay['faces'][face]:
            if b['band'][1] == 111.0 and b['band'][0] < 98.0:
                old = list(b['band'])
                b['band'][1] = 119.0
                changes.append({'band': b['name'], 'from': old, 'to': list(b['band'])})
    lay['run2e_band_changes'] = changes
    lay['note_run2e'] = ('DS-256: run 2d candidate hand layout (N1 and H1 hand decisions, H1 1.13 / M4A 1.25) with only the bands at '
                         "the cut-out's lower edge moved from y 111 to y 119")
    (HERE / 'area-plan-run2e-layout.json').write_text(json.dumps(lay, indent=1) + '\n')
    rows = fills(work, lay)
    after = rows['-'.join(lay['hand_face_moves']['moves'])]
    stop = [f for f in 'FB' if after[f]['fill'] > FILL_STOP]
    res = {'status': 'RUN 2E STEP 1 (DS-256), before placement; unvalidated; nothing adopted; #318 stays HOLD',
           'strip': list(STRIP), 'cut_out': CUT, 'affected_links': affected, 'k_sup_1': [e for e in rs['fixings'] if e['id'] == 'K-SUP-1'][0],
           'k_sup_1_in_new_strip': True, 'band_changes': changes, 'fill': rows, 'fill_target': FILL_TARGET, 'stop_above': FILL_STOP,
           'stop': ({'faces': stop, 'reason': 'a face above 0.97 at the area step (DS-256)'} if stop else None),
           'reading': ('fill = need with bands over the usable free area of the function rectangles (run 2c rule), on run 2d positions of '
                       'every link and fixing outside the new strip; the affected links and K-SUP-1 are not yet re-sited, so their new '
                       'sites will take some of this free area')}
    (HERE / 'run2e-step1.json').write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({'affected': [(a['id'], a['meets']) for a in affected], 'fill': rows, 'stop': res['stop']}, indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
