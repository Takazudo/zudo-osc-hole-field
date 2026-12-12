"""JR ways out (DS-343, brief Addendum 1) stage 3: the stage 0 record of the S3-removed start board. Host python.

Usage: s3m_st0.py C4_STAGE0.json PLAN.json EXTRACT.json METRICS.json OUT_STAGE0.json   (repository root)
Starts from the C4 trial's stage 0 record (trial_st0.py on run D) and applies the plan:
- item 6: every land of the seven links takes its planned net and kind (signal, or ground for AGND); J702001 (link
  JR-K-JR-L08) is added with its lands and mounting pads from the extract; the land counts are recounted.
- item 7: the link nets are the signal nets of all eight links (so the 75 ties are link nets, routed in class 7); M1 pairs
  and M2 node pad sets whose capacitor, IC or amplifier is removed are dropped, an M2 pad of a removed part is dropped;
  M3 nets and local reference nets not on the board are dropped. Positions of the kept M1 pairs and M2 pads are
  recomputed from the start board's extract and metrics with trial_st0.py's rules (closest non-ground shared-net pad pair;
  centre distance to the amplifier pin).
- item 4, exposed pads, footprint sheets: S3 instances and removed parts dropped; nets not on the board dropped from the
  net-to-instance map; J702001 added with an empty sheet file (as the seven links).
Every other item is carried unchanged. Unvalidated draft tooling.
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
GROUND = ('AGND', 'GND')


def main(st0_p, plan_p, ex_p, met_p, out_p):
    st0 = json.loads(Path(st0_p).read_text())
    plan = json.loads(Path(plan_p).read_text())
    exl = json.loads(Path(ex_p).read_text())['footprints']
    ex = {f['ref']: f for f in exl if f['ref']}
    nets = {p['net'] for f in exl for p in f['pads'] if p['net']}
    gone = set(plan['removed_refs'])
    face = {r: ('B' if f['back'] else 'F') for r, f in ex.items()}
    src = {}
    for c in st0['item6_fh12']['connectors']:
        for l in c['land_nets']:
            src.setdefault(l['net'], l['source_net'])
    tie_src = {}
    for s_, lands in plan['tie_lands'].items():
        for k in lands:
            tie_src[k] = s_
    i6 = st0['item6_fh12']
    tmpl = i6['connectors'][0]
    out_c = []
    for ref, c in plan['connectors'].items():
        old = next((x for x in i6['connectors'] if x['ref'] == ref), None)
        row = dict(old) if old else {k: v for k, v in tmpl.items()}
        row['ref'], row['link'] = ref, c['link']
        ln = []
        for p in sorted(c['pads'], key=int):
            n = c['pads'][p]
            kind = 'ground' if n == 'AGND' else 'signal'
            ln.append({'land': int(p), 'net': n, 'source_net': 'AGND' if n == 'AGND' else tie_src.get(f'{ref}.{p}', src.get(n, n)), 'kind': kind})
        row['land_nets'] = ln
        row['lands'] = len(ln)
        row['signal_lands'] = sum(l['kind'] == 'signal' for l in ln)
        row['agnd_lands'] = sum(l['kind'] == 'ground' for l in ln)
        row['allocation_mismatches'] = []
        row['ds343_note'] = 'land nets from the S3 plan (s3m_plan.py)' + ('; added link' if c['added'] else '')
        if c['added']:
            row['mounting_pads'] = [{'pad': p['num'], 'net': p['net'], 'attr': 'SMD', 'layers': ['B.Cu'], 'xy': p['wxy']}
                                    for p in ex[ref]['pads'] if p['num'].startswith('MP')]
            row['unused_positions_on_agnd'] = row['agnd_lands'] - (len(ln) // 2)
        out_c.append(row)
    i6['connectors'] = out_c
    i6['signal_lands_total'] = sum(c['signal_lands'] for c in out_c)
    i6['mounting_pads_total'] = sum(len(c['mounting_pads']) for c in out_c)
    if 'counts' in st0 and isinstance(st0['counts'], dict) and 'fh12_link_contacts' in st0['counts']:
        st0['counts']['fh12_link_contacts'] = {c['ref']: c['signal_lands'] for c in out_c}
    i7 = st0['item7_critical_nets']
    sig = {}
    for c in out_c:
        for l in c['land_nets']:
            if l['kind'] == 'signal':
                sig.setdefault(l['net'], l['source_net'])
    i7['link_nets']['nets'] = [{'net': n, 'source_net': s_} for n, s_ in sorted(sig.items())]
    i7['link_nets']['signal_lands'] = i6['signal_lands_total']
    i7['link_nets']['distinct_nets'] = len(sig)
    met = json.loads(Path(met_p).read_text())
    m1met = {(x['cap'], x['ic']): x['met'] for x in met['M1']['rows']}
    m1 = i7['bypass_pairs_M1']
    m1['pairs'] = [p for p in m1['pairs'] if p['cap'] not in gone and p['ic'] not in gone]
    for pr in m1['pairs']:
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
        pr['metrics_met'] = m1met.get((pr['cap'], pr['ic']))
    m1['same_face'] = sum(p['faces'] == 'same' for p in m1['pairs'])
    m1['opposite_face'] = sum(p['faces'] == 'opposite' for p in m1['pairs'])
    m2 = i7['inverting_nodes_M2']
    sets = []
    for s_ in m2['pad_sets']:
        if s_['amp'] in gone:
            continue
        s_['pads'] = [p for p in s_['pads'] if p['ref'] not in gone]
        amp = {p['num']: p for p in ex[s_['amp']]['pads']}[s_['pin']]
        s_['amp_face'] = face[s_['amp']]
        for p in s_['pads']:
            q = [x for x in ex[p['ref']]['pads'] if x['num'] == p['pad']][0]
            d = math.dist(q['wxy'], amp['wxy'])
            p['distance_mm'] = round(d, 3)
            p['face'] = face[p['ref']]
            p['within_5mm_same_face'] = d <= 5.0 and p['face'] == s_['amp_face']
        sets.append(s_)
    m2['pad_sets'] = sets
    m3 = i7['jack_pot_nets_M3']
    m3['nets'] = [n for n in m3['nets'] if n['net'] in nets and not set(n.get('parts') or []) <= gone]
    lr = i7['rails']['local_reference_nets']
    lr['nets'] = [n for n in lr['nets'] if n['net'] in nets]
    i4 = st0['item4_regions']
    i4['instances_in_file_order'] = [r for r in i4['instances_in_file_order'] if r['instance'] not in plan['instances']]
    i4['instance_count'] = len(i4['instances_in_file_order'])
    i4['net_block'] = {n: b for n, b in i4['net_block'].items() if n in nets and b not in plan['instances']}
    ep = st0['exposed_pads']
    ep['pads'] = [p for p in ep['pads'] if p['pad'].split('.')[0] not in gone]
    st0['footprint_sheets'] = {r: s_ for r, s_ in st0['footprint_sheets'].items() if r not in gone}
    st0['footprint_sheets'][plan['new_ref']] = ''
    st0['metrics_path'] = str(Path(met_p).resolve().relative_to(ROOT))
    missing = sorted(set(st0['footprint_sheets']) ^ set(ex))
    st0['ds343_note'] = ('DS-343 stage 3: S3 removed (357 parts), ties on link lands, J702001 added (JR-K-JR-L08); '
                         'built by s3m_st0.py from the C4 trial stage 0 record')
    st0['ds343_counts'] = {'lands': sum(c['lands'] for c in out_c), 'signal_lands': i6['signal_lands_total'],
                           'link_nets': len(sig), 'm1_pairs': len(m1['pairs']), 'm2_sets': len(sets), 'm3_nets': len(m3['nets']),
                           'instances': i4['instance_count'], 'exposed_pads': len(ep['pads']),
                           'footprint_sheet_mismatch_with_extract': missing}
    Path(out_p).write_text(json.dumps(st0, indent=1) + '\n')
    print(json.dumps(st0['ds343_counts']))
    sys.exit(1 if missing else 0)


if __name__ == '__main__':
    main(*sys.argv[1:6])
