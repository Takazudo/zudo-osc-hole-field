"""JR ways out (DS-342) stage 1a: option 1 (circuits moved from JR to K), desk census. Host python with shapely.

Usage: s1a_census.py OUT.json   (repository root)
Inputs (read only): the C4 trial's start board extract and stage 0 record (.circuit-cache/jr-relief-cap/trial/D/jr-L2/,
run D placement, the board C4 and C6 routed), the proof footprint read of run D (sheet per footprint), the placement lock,
design/stack/geometry/links/link-gate.json (the 7 JR-K FH12-N40 links), design/reports/board-net-tokens.json (source
names), the DS-340 rule file (C2 and C3 rows), the refilled open-edge lists of pilot 6b (jr_pilot6b/open-edges-final.json)
and C6 (jr_relief_cap/c6/open-edges-final.json), and K's run 2h candidate extract with the DS-339 B0 slots.
Per instance (the sheet of each footprint) and per set: a part moves when it is in the instance's sheet, is not in the
placement lock and is not an FH12 land; everything else stays on JR, panel hardware included (stage 3 keeps it).
A net (rails, AGND and unconnected nets left out) with a moved pad and a staying pad other than an FH12 land newly
crosses JR-K ("panel tie" when a staying pad is locked hardware); a net with a moved pad and an FH12 land and no other
staying pad becomes local to K and frees its link position. Grounds are added at the present JR-K ratio (111 per 118).
Capacity: 51 unused positions; at the present pattern a 40-way link carries at most 20 signals (the fullest JR-K links),
so the 7 links take 22 more signals; the rest needs added 40-way links at 20 signals each (ASSUMED pattern).
Fine-pitch: a footprint whose smallest pad-centre spacing is at most 0.65 mm (ASSUMED threshold).
K area: courtyard area of the moved parts per face against K's free area per face: the run 2h candidate outline less the
union of its courtyards on that face and less the 62 DS-339 slot rectangles (gross area, no packing; ASSUMED measure).
Sets: S1 (M4B, M4A), S2 (S1 + E6, E5), S3 (S2 plus the two instances with the most C6 open edges per added link signal
when added to S2; two is ASSUMED). STOP flags: a candidate instance with locked parts; a C2 inverting-node net crossing.
Unvalidated draft tooling.
"""
import collections
import hashlib
import json
import math
import re
import sys
from pathlib import Path

from shapely.geometry import Polygon, box as sbox
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/k_link_slots'))
import b1_census as KB  # noqa: E402  (world_box, outline: panel frame, offset 100, 50)

T = ROOT / '.circuit-cache/jr-relief-cap/trial/D/jr-L2'
FP = ROOT / '.circuit-cache/jr-relief-cap/proof/D/jr-L2/fp.json'
KX = ROOT / '.circuit-cache/mc04-k-replace/run2h/fixed/board/k-after.json'
OPEN = {'6b': ROOT / 'scripts/stack/studies/jr_pilot6b/open-edges-final.json', 'C6': ROOT / 'scripts/stack/studies/jr_relief_cap/c6/open-edges-final.json'}
POWER = {'AGND', '+12V', '-12V', '+5V', ''}
SIG_PER_LINK = 20
GND_RATIO = (111, 118)
FINE = 0.65


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def lock_refs():
    out = set()

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ('ref', 'reference', 'refdes') and isinstance(v, str):
                    out.add(v)
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(json.loads((ROOT / 'design/grid/placements.lock.json').read_text()))
    return out


def main(out_p):
    ext = json.loads((T / 'extract.json').read_text())
    st0 = json.loads((T / 'stage0.json').read_text())
    sheet = {f['ref']: f['sheetfile'] for f in json.loads(FP.read_text())['footprints']}
    tok = json.loads((ROOT / 'design/reports/board-net-tokens.json').read_text())
    rule = json.loads((ROOT / 'scripts/stack/studies/jr_relief_cap/placement-distance-rule.json').read_text())
    gate = json.loads((ROOT / 'design/stack/geometry/links/link-gate.json').read_text())
    LOCK = lock_refs()

    def inst(ref):
        m = re.search(r'_(A0\d|E\d|M4[AB]|N1|W1)_JR\.kicad_sch$', sheet.get(ref, ''))
        return m.group(1) if m else 'interfaces and other'
    fps = {f['ref']: f for f in ext['footprints']}
    fh12 = {r for r, f in fps.items() if 'FH12' in f['fpid']}
    by_inst = collections.defaultdict(list)
    for r in fps:
        by_inst[inst(r)].append(r)
    pads_of_net = collections.defaultdict(list)
    for r, f in fps.items():
        for p in f['pads']:
            if p['net'] and not p['net'].startswith('unconnected-'):
                pads_of_net[p['net']].append((r, p['num']))
    link_nets = {n['net'] for n in st0['item7_critical_nets']['link_nets']['nets']}
    m2 = st0['item7_critical_nets']['inverting_nodes_M2']['pad_sets']
    m2_nets = {s['net']: s for s in m2}

    def pitch(f):
        xy = [p['wxy'] for p in f['pads'] if not p['npth']]
        return min((math.dist(a, b) for i, a in enumerate(xy) for b in xy[i + 1:]), default=None)

    def movable(ref):
        return ref not in LOCK and ref not in fh12 and inst(ref) not in ('interfaces and other',)

    def area(refs):
        out = {'F.Cu': [], 'B.Cu': []}
        for r in refs:
            f = fps[r]
            if f['courtyard']:
                out['B.Cu' if f['back'] else 'F.Cu'].append(KB.world_box(f, f['courtyard']))
        return {k: round(sum(g.area for g in v), 1) for k, v in out.items()}

    def nets_of(refs):
        return {p['net'] for r in refs for p in fps[r]['pads'] if p['net'] and p['net'] not in POWER and not p['net'].startswith('unconnected-')}

    def census(names):
        mv = {r for n in names for r in by_inst[n] if movable(r)}
        new, freed, ties, still = [], [], [], []
        for net in sorted(nets_of(mv)):
            ps = pads_of_net[net]
            stay = {r for r, _ in ps if r not in mv}
            stay_nf = stay - fh12
            on_fh = bool(stay & fh12)
            row = {'net': net, 'source': tok.get(net, net)}
            if stay_nf and not on_fh:
                locked = sorted(r for r in stay_nf if r in LOCK)
                row.update({'staying_pads': sorted(f'{r}.{p}' for r, p in ps if r in stay_nf)[:6], 'locked': locked})
                (ties if locked else new).append(row)
            elif on_fh and not stay_nf:
                freed.append(row)
            elif on_fh:
                still.append(row)
        add = len(new) + len(ties) - len(freed)
        crossing = {r['net'] for r in new + ties}
        m2x = [{'amp': s['amp'] + '.' + s['pin'], 'net': s['net'], 'source': s.get('source_net')} for s in m2
               if s['net'] in crossing]
        sens = []
        for r in rule['rows']:
            if r['class'] not in ('C2', 'C3'):
                continue
            a = r['anchor'].split('.')[0]
            if (a in mv) != (r['part'] in mv):
                pin = r['anchor'] if '.' in r['anchor'] else None
                net = next((p['net'] for p in fps[a]['pads'] if pin and p['num'] == pin.split('.')[1]), None)
                sens.append({'class': r['class'], 'row': f"{r['anchor']} - {r['part']}.{r['pad']}", 'net_source': tok.get(net, net),
                             'moved_end': r['anchor'] if a in mv else f"{r['part']}.{r['pad']}"})
        locked = sorted(r for n in names for r in by_inst[n] if r in LOCK)
        fine = sorted(r for r in mv if (pitch(fps[r]) or 9) <= FINE + 1e-6)
        oe = {}
        for k, p in OPEN.items():
            ed = json.loads(p.read_text())['edges']
            c = collections.Counter(e['sort'] for e in ed if e.get('region') in names)
            oe[k] = {'total': sum(c.values()), **dict(c)}
        return {'instances': list(names), 'parts': len(mv), 'parts_locked_stay': len(locked), 'locked_refs': locked,
                'courtyard_mm2': area(mv), 'fine_pitch_parts': len(fine), 'fine_pitch_refs': fine,
                'panel_ties': len(ties), 'new_crossing_other': len(new), 'link_nets_becoming_local': len(freed),
                'link_nets_still_crossing': len(still), 'added_link_signals': add,
                'added_grounds': math.ceil(max(add, 0) * GND_RATIO[0] / GND_RATIO[1]),
                'sensitive_crossing': sens, 'c2_inverting_node_nets_crossing': m2x, 'open_edges_held': oe,
                'nets': {'panel_ties': ties, 'new_crossing_other': new, 'becoming_local': freed}}

    insts = sorted(n for n in by_inst if n != 'interfaces and other')
    per = {n: census([n]) for n in insts}
    # link capacity
    jl = [l for l in gate['links'] if l['joint'] == 'JR-K' and l['placed']]
    unused = sum(l['unused'] for l in jl)
    spare_sig = sum(max(0, SIG_PER_LINK - l['signals']) for l in jl)
    # K free area
    kx = json.loads(KX.read_text())
    kb, _ = KB.outline(kx['edge_cuts'])
    slots = unary_union([sbox(*r['slot']) for r in json.loads((ROOT / 'scripts/stack/studies/k_link_slots/b0-slots.json').read_text())['slots']])
    kfree = {}
    for face, back in (('F.Cu', False), ('B.Cu', True)):
        cy = unary_union([KB.world_box(f, f['courtyard']) for f in kx['footprints'] if f['courtyard'] and f['back'] == back])
        kfree[face] = round(kb.difference(cy).difference(slots).area, 1)

    def summary(c):
        add = c['added_link_signals']
        pos = add + c['added_grounds']
        extra = max(0, add - spare_sig)
        return {'added_link_signals': add, 'added_grounds': c['added_grounds'], 'positions_needed': pos, 'unused_positions': unused,
                'fits_unused_positions': pos <= unused, 'signal_room_on_present_links_at_20': spare_sig,
                'added_40_way_links': math.ceil(extra / SIG_PER_LINK), 'K_area_needed_mm2': c['courtyard_mm2'], 'K_free_mm2': kfree,
                'K_area_fraction_of_free': {f: round(c['courtyard_mm2'][f] / kfree[f], 3) for f in kfree}}
    S1 = ['M4A', 'M4B']
    S2 = S1 + ['E5', 'E6']
    s2 = census(S2)
    rank = []
    for n in insts:
        if n in S2:
            continue
        c = census(S2 + [n])
        d = c['added_link_signals'] - s2['added_link_signals']
        rank.append({'instance': n, 'c6_open_edges': per[n]['open_edges_held']['C6']['total'], 'incremental_link_signals': d,
                     'open_edges_per_added_signal': round(per[n]['open_edges_held']['C6']['total'] / max(d, 1), 3)})
    rank.sort(key=lambda r: (-r['open_edges_per_added_signal'], r['instance']))
    S3 = S2 + [r['instance'] for r in rank[:2]]
    sets = {}
    for k, v in (('S1', S1), ('S2', S2), ('S3', S3)):
        c = census(v)
        sets[k] = {**{x: c[x] for x in c if x != 'nets'}, **summary(c)}
    stops = {'candidate_instances_with_locked_parts': {k: sorted({inst(r) for r in v['locked_refs']}) for k, v in sets.items() if v['locked_refs']},
             'c2_inverting_node_net_crossing': {k: v['c2_inverting_node_nets_crossing'] for k, v in sets.items() if v['c2_inverting_node_nets_crossing']}}
    out = {'status': 'UNVALIDATED DRAFT', 'rule': __doc__,
           'inputs': {str(p.relative_to(ROOT)): sha(p) for p in (T / 'extract.json', T / 'stage0.json', FP, KX, OPEN['6b'], OPEN['C6'],
                                                                 ROOT / 'design/stack/geometry/links/link-gate.json',
                                                                 ROOT / 'design/grid/placements.lock.json')},
           'jr_k_links': {'links': len(jl), 'signals': sum(l['signals'] for l in jl), 'grounds': sum(l['grounds'] for l in jl),
                          'unused': unused, 'signal_room_at_20_per_link': spare_sig},
           'link_nets_on_jr': len(link_nets), 'K_free_mm2': kfree,
           'per_instance': {n: {x: c[x] for x in c if x != 'nets'} for n, c in per.items()},
           'per_instance_nets': {n: c['nets'] for n, c in per.items()},
           's3_rank': rank, 'sets': sets, 'stops': stops, 'stop': bool(stops['candidate_instances_with_locked_parts'] or stops['c2_inverting_node_net_crossing'])}
    Path(out_p).write_text(json.dumps(out, indent=1) + '\n')
    for n, c in per.items():
        print(n, c['parts'], c['parts_locked_stay'], c['courtyard_mm2'], c['fine_pitch_parts'], c['panel_ties'], c['new_crossing_other'],
              c['link_nets_becoming_local'], c['added_link_signals'], len(c['sensitive_crossing']), len(c['c2_inverting_node_nets_crossing']),
              c['open_edges_held']['6b']['total'], c['open_edges_held']['C6']['total'])
    for k, v in sets.items():
        print(k, v['instances'], v['added_link_signals'], v['positions_needed'], v['added_40_way_links'], v['K_area_needed_mm2'], kfree)
    print('rank', rank[:5])
    print('stops', json.dumps(stops)[:600])


if __name__ == '__main__':
    main(sys.argv[1])
