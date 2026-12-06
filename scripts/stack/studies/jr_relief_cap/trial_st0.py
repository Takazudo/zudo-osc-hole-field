"""JR block relief study (DS-327): the stage 0 record a fan-out trial reads, for one start board. Host python.

Usage: trial_st0.py EXTRACT.json METRICS.json OUT_STAGE0.json
Pilot 6's stage0.json at d23e1bc1 (git show) is the template; the class scripts read from it the FH12 lands (item 6),
the class vias (item 3), the regions and net blocks (item 4), the exposed pads, the sheet files, and the critical nets
of item 7. Item 7 holds positions: the M1 bypass pairs (pad pair, distance, faces, met) and the M2 node pad sets
(distance and face of each pad, the amplifier face), and metrics_path names the board's M3 metrics. Those are
recomputed here from the trial start board's own extract (mc04_k_replace/extract_k.py) and metrics
(front_replace/metrics.py), with the same sets: the M1 pad pair is the closest pair of pads of cap and IC on a shared
net other than ground, rounded to 0.0001 mm; an M2 pad distance is the centre distance to the amplifier pin, rounded
to 0.001 mm. Everything else is carried unchanged, since no footprint identity, net or pad changes. On the unchanged
base the recomputed values must equal pilot 6's (the trial wrapper checks it). Unvalidated draft tooling.
"""
import copy
import json
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
GROUND = ('AGND', 'GND')


def main(ex_p, met_p, out_p):
    st0 = json.loads(subprocess.run(['git', 'show', 'd23e1bc1:scripts/stack/studies/jr_pilot6/stage0.json'], cwd=ROOT,
                                    capture_output=True, check=True).stdout)
    p6 = copy.deepcopy(st0)
    ex = {f['ref']: f for f in json.loads(Path(ex_p).read_text())['footprints'] if f['ref']}
    met = json.loads(Path(met_p).read_text())
    m1met = {(x['cap'], x['ic']): x['met'] for x in met['M1']['rows']}
    face = {r: ('B' if f['back'] else 'F') for r, f in ex.items()}
    i7 = st0['item7_critical_nets']
    for pr in i7['bypass_pairs_M1']['pairs']:
        best = None
        for a in ex[pr['cap']]['pads']:
            if not a['net'] or a['net'] in GROUND:
                continue
            for b in ex[pr['ic']]['pads']:
                if b['net'] == a['net']:
                    d = math.dist(a['wxy'], b['wxy'])
                    if best is None or d < best[0] - 1e-12:
                        best = (d, a['num'], b['num'], a['net'])
        pr['cap_pad'], pr['ic_pad'], pr['net'] = best[1], best[2], best[3]
        pr['distance_mm'] = round(best[0], 4)
        pr['cap_face'], pr['ic_face'] = face[pr['cap']], face[pr['ic']]
        pr['faces'] = 'same' if pr['cap_face'] == pr['ic_face'] else 'opposite'
        pr['metrics_met'] = m1met[(pr['cap'], pr['ic'])]
    ps = i7['bypass_pairs_M1']['pairs']
    i7['bypass_pairs_M1']['same_face'] = sum(p['faces'] == 'same' for p in ps)
    i7['bypass_pairs_M1']['opposite_face'] = sum(p['faces'] == 'opposite' for p in ps)
    for s in i7['inverting_nodes_M2']['pad_sets']:
        amp = {p['num']: p for p in ex[s['amp']]['pads']}[s['pin']]
        s['amp_face'] = face[s['amp']]
        for p in s['pads']:
            q = [x for x in ex[p['ref']]['pads'] if x['num'] == p['pad']][0]
            d = math.dist(q['wxy'], amp['wxy'])
            p['distance_mm'] = round(d, 3)
            p['face'] = face[p['ref']]
            p['within_5mm_same_face'] = d <= 5.0 and p['face'] == s['amp_face']
    st0['metrics_path'] = str(Path(met_p).resolve().relative_to(ROOT))
    st0['relief_study_note'] = ('DS-327: item 7 positions and metrics_path recomputed for this start board by trial_st0.py; '
                                'every other item carried from pilot 6 stage0.json at d23e1bc1')
    diff = {'M1_rows_changed': sum(1 for a, b in zip(p6['item7_critical_nets']['bypass_pairs_M1']['pairs'], ps) if a != b),
            'M2_pads_changed': sum(1 for a, b in zip(p6['item7_critical_nets']['inverting_nodes_M2']['pad_sets'], i7['inverting_nodes_M2']['pad_sets'])
                                   for x, y in zip(a['pads'], b['pads']) if x != y)
            + sum(1 for a, b in zip(p6['item7_critical_nets']['inverting_nodes_M2']['pad_sets'], i7['inverting_nodes_M2']['pad_sets']) if a['amp_face'] != b['amp_face'])}
    st0['relief_study_item7_differences_from_pilot6'] = diff
    Path(out_p).write_text(json.dumps(st0, indent=1) + '\n')
    print(json.dumps(diff))


if __name__ == '__main__':
    main(*sys.argv[1:4])
