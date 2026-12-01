"""Step 7 link re-check on the stage 3 boards (DS-248 step 7, DS-287), brief Revision 2 (DS-289).

The rule functions of mc04_k_replace/link_check_ds249.py (`bands`, `end_check`, with `split_zone` and the limits they
use) are imported unchanged; its `main`, which reads fixed board paths, is not used. This script feeds them the placed
FH12 footprints in place of the site boxes:
- the connector rectangle is the footprint courtyard read from the board file (the same reader as the obstacles);
- the cable entry of each connector comes from its pads (mounting pads lie toward the entry, contacts toward the
  leads), not from the link direction;
- a link's own two FH12 footprints are not its obstacles; every other FH12 footprint is.
Pads and nets (stage 2) are own code: no import of pin_order.py, variant.py or the stage 3 board-level check.
Host python with shapely (the study virtual environment), repository root. Read only.

Usage: check.py EXTRACT_DIR OUT.json [--mutations OUT_MUT.json]   (exit 1 on a STOP or a failed row)"""
import copy
import hashlib
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/mc04_k_replace'))
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/front_replace'))
import link_check_2c as lc  # noqa: E402
import link_check_ds249 as l9  # noqa: E402
import heights as H  # noqa: E402
import common as HC  # noqa: E402
from scripts.schgen.verify_netlist import exported_pin_nets  # noqa: E402

KEYS = {'K': 'osc-core', 'JL': 'osc-jack-left', 'JR': 'osc-jack-right', 'P': 'osc-control',
        'EL': 'osc-stage-optical', 'O1': 'osc-octave-1', 'O3': 'osc-octave-3', 'O5': 'osc-octave-5'}
OFFSET = (100.0, 50.0)
GATE = 'design/stack/geometry/links/link-gate.json'
RUN2E = 'scripts/stack/studies/mc04_k_replace/link-resite-run2e.json'
DS269 = '.circuit-cache/front-evict/run270/base/link-resite-ds269.json'
VGATE = '.circuit-cache/fh12-variant/run/link-gate-variant.json'
NETLISTS = '.circuit-cache/fh12-variant/run/netlists'
MASTER = '.circuit-cache/partition/master.net'
ALLOC = 'scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json'
STACK = 'design/stack/geometry/stack-candidate.json'
LOCK = 'design/grid/placements.lock.json'
DURABLE = '/mnt/project-files/osc-fh12-variant/stage3/boards.sha256'
BOX_TOL = 0.05        # brief: footprint against its site box, 0.05 mm and 0 degrees
BODY_MM = 2.0         # FH12 body height, SOURCED (Hirose FH12 catalogue p. 4 Note 5)
L07_L08_MAX = 48.0    # brief: L07 and L08 need at most 48 mm
RAILS = {'AGND', '+12V', '-12V', '+5V'}
CHECK_FILES = ['scripts/stack/studies/mc04_k_replace/link_check_ds249.py',
               'scripts/stack/studies/mc04_k_replace/link_check_2c.py']


def load(p):
    return json.loads((ROOT / p).read_text()) if not str(p).startswith('/') else json.loads(Path(p).read_text())


def sha(p):
    return hashlib.sha256(((ROOT / p) if not str(p).startswith('/') else Path(p)).read_bytes()).hexdigest()


def board_path(key):
    return f'.circuit-cache/fh12s3-{KEYS[key]}/{KEYS[key]}.kicad_pcb'


def input_hashes():
    files = [GATE, RUN2E, DS269, VGATE, MASTER, ALLOC, STACK, LOCK] + CHECK_FILES + \
        [f'{NETLISTS}/{KEYS[k]}.net' for k in KEYS]
    return {f: sha(f) for f in files}


def durable_check():
    """Each file of the eight stage 3 copies against its entry in boards.sha256 of the durable copy (175 entries)."""
    rows = [ln.split(None, 1) for ln in Path(DURABLE).read_text().splitlines() if ln.strip()]
    bad = [p for h, p in rows if not (ROOT / '.circuit-cache' / p).is_file() or sha(f'.circuit-cache/{p}') != h]
    listed = {p for _, p in rows}
    present = {str(f.relative_to(ROOT / '.circuit-cache')) for k in KEYS
               for f in (ROOT / '.circuit-cache' / f'fh12s3-{KEYS[k]}').rglob('*') if f.is_file()}
    return {'entries': len(rows), 'differing_or_missing': sorted(bad), 'unlisted_files': sorted(present - listed),
            'ok': len(rows) == 175 and not bad and not (present - listed)}


def unit(v):
    if abs(v[0]) >= abs(v[1]):
        return (1 if v[0] > 0 else -1, 0)
    return (0, 1 if v[1] > 0 else -1)


def centre(r):
    return ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)


def entry_of(pads):
    sig = [v for k, v in pads.items() if k.isdigit()]
    mp = [pads['MP1'], pads['MP2']]
    s = (sum(v[0] for v in sig) / len(sig), sum(v[1] for v in sig) / len(sig))
    m = ((mp[0][0] + mp[1][0]) / 2, (mp[0][1] + mp[1][1]) / 2)
    e = (m[0] - s[0], m[1] - s[1])
    n = math.hypot(*e)
    exact = abs(abs(e[0]) / n - 1) < 1e-9 or abs(abs(e[1]) / n - 1) < 1e-9
    return unit(e), exact


def record_of(lid, gate, run2e, ds269):
    if lid in ds269:
        return 'DS-269', ds269[lid]
    if lid in run2e:
        return 'run2e', run2e[lid]
    return 'link-gate', gate[lid]


def collect():
    """Everything the check reads, gathered once (the mutation test works on copies of this)."""
    ex = {k: load(f'{EXTRACT}/extract-{k}.json') for k in KEYS}
    obs = {}
    nets = {}
    for k in KEYS:
        if k == 'EL':
            continue
        obs[(k, 'B.Cu')], nets[k] = l9.obstacles(board_path(k), 'B.Cu')
    obs[('K', 'F.Cu')], _ = l9.obstacles(board_path('K'), 'F.Cu')
    fps = {}
    for k in KEYS:
        b = lc.read_board(ROOT / board_path(k))
        fps[k] = {f.props.get('Reference', ''): {'mpn': (f.props.get('MPN') or '').strip(), 'package': f.lib.split(':')[-1],
                                                'side': f.side} for f in b.footprints}
    netlists = {k: exported_pin_nets((ROOT / NETLISTS / f'{KEYS[k]}.net').read_text()) for k in KEYS}
    return {'extract': ex, 'obstacles': obs, 'board_nets': nets, 'footprints': fps, 'netlists': netlists}


def heights_of(refs, fps_board):
    bh, ev = BH
    out = []
    for ref in sorted(refs):
        f = fps_board.get(ref, {'mpn': '', 'package': '?', 'side': '?'})
        mpn, p = f['mpn'], f['package']
        if mpn and mpn in bh:
            k, h, _ = bh[mpn]
        elif mpn and mpn in ev:
            k, h = 'C', ev[mpn]['max_mm']
        elif H.D_PKG.search(p):
            k, h = 'D', None
        else:
            k, h = 'E', None
        out.append({'ref': ref, 'package': p, 'mpn': mpn, 'class': k, 'height_mm': h})
    return out


def run(data):
    gate = {l['id']: l for l in load(GATE)['links']}
    run2e = {l['id']: l for l in load(RUN2E)['links']}
    r269 = load(DS269)
    ds269 = {l['id']: l for l in r269['links']}
    cut = r269['cut_out']
    vgate = {l['id']: l for l in load(VGATE)['links']}
    alloc = load(ALLOC)
    al = {l['id']: l for l in alloc['links']}
    st = load(STACK)['candidate']
    planes, stack = st['planes'], st['stack']
    ex, obs = data['extract'], data['obstacles']
    stops, rows = [], []
    k_rear = planes['K']['rear_z_mm']
    # ---- stage 0: inventory
    inventory = []
    for lid in sorted(vgate):
        v = vgate[lid]
        src, rec = record_of(lid, gate, run2e, ds269)
        cable, length = rec.get('cable'), rec.get('cable_length_mm')
        row = {'id': lid, 'front_board': v['front_board'], 'front_ref': v['front_ref'], 'K_ref': v['K_ref'],
               'size': v['size'], 'circuits': v['circuits'], 'record': src, 'cable': cable, 'cable_length_mm': length,
               'cable_in_allocation': [al[lid]['cable'], al[lid]['cable_length_mm']],
               'cable_in_variant_gate': [v['cable'], v['cable_length_mm']]}
        if not cable or not length:
            stops.append(f'{lid}: cable part or length not on record')
        inventory.append(row)
    by_board = dict(sorted(Counter(r['front_board'] for r in inventory).items()))
    # ---- stage 1 and 2, per link
    for lid in sorted(vgate):
        v = vgate[lid]
        fb, n = v['front_board'], v['circuits']
        src, rec = record_of(lid, gate, run2e, ds269)
        g = rec['geometry']
        d = rec.get('direction', gate[lid]['direction'])
        fx, kx = ex[fb]['fh12'][v['front_ref']], ex['K']['fh12'][v['K_ref']]
        fails = []
        ends = {}
        for name, key, ref, x, box, want in (('front', fb, v['front_ref'], fx, g['front_connector'], lc.toward(d, True)),
                                              ('K', 'K', v['K_ref'], kx, g['K_connector'], lc.toward(d, False))):
            own = [o for o in obs[(key, 'B.Cu')] if o['ref'] == ref and o['kind'] == 'courtyard']
            rect = own[0]['rect'] if len(own) == 1 else None
            pads = {p: [q[0] - OFFSET[0], q[1] - OFFSET[1], q[2]] for p, q in x['pads'].items()}
            u, exact = entry_of(pads)
            ob = x['courtyard_bbox']
            ocent = ((ob[0] + ob[2]) / 2 - OFFSET[0], (ob[1] + ob[3]) / 2 - OFFSET[1])
            c, bc = centre(rect), centre(box)
            dev = max(abs(c[0] - bc[0]), abs(c[1] - bc[1]))
            ends[name] = {'ref': ref, 'board': key, 'layer': x['layer'], 'rect': [round(t, 4) for t in rect],
                          'site_box': box, 'centre_offset_mm': round(dev, 4),
                          'size_difference_mm': round(max(abs((rect[2] - rect[0]) - (box[2] - box[0])),
                                                          abs((rect[3] - rect[1]) - (box[3] - box[1]))), 4),
                          'oracle_courtyard_centre_offset_mm': round(max(abs(ocent[0] - c[0]), abs(ocent[1] - c[1])), 4),
                          'entry': list(u), 'record_entry': list(want), 'entry_axis_exact': exact,
                          'rotation_off_deg': 0 if tuple(u) == tuple(want) and exact else
                          round(math.degrees(math.atan2(u[0] * want[1] - u[1] * want[0], u[0] * want[0] + u[1] * want[1])), 3),
                          'pads': pads}
            if dev > BOX_TOL + 1e-9 or ends[name]['rotation_off_deg'] != 0 or x['layer'] != 'B.Cu':
                stops.append(f'{lid}: {name} footprint {dev:.3f} mm or {ends[name]["rotation_off_deg"]} deg off its site box'
                             f' or not on B.Cu')
        fe, ke = ends['front'], ends['K']
        uf, uk = tuple(fe['entry']), tuple(ke['entry'])
        f_obs = [o for o in obs[(fb, 'B.Cu')] if o['ref'] != v['front_ref']]
        k_obs = [o for o in obs[('K', 'B.Cu')] if o['ref'] != v['K_ref']]
        slot = g['slot']
        fr = l9.end_check(fe['rect'], uf, f_obs, slot, True, l9.LEAD_GAP_FRONT)
        kr = l9.end_check(ke['rect'], uk, k_obs, slot, False, l9.LEAD_GAP_K, cut=cut)
        slot_front = sorted({l9.tag(o) for o in obs[('K', 'F.Cu')] if lc.hit(slot, o['rect'])})
        slot_rear = sorted({l9.tag(o) for o in k_obs if lc.hit(slot, o['rect'])})
        ko = planes['K']['outline']
        slot_in_outline = all(min(p[0] for p in ko) <= x0 and x1 <= max(p[0] for p in ko) for x0, x1 in [(slot[0], slot[2])]) \
            and all(min(p[1] for p in ko) <= y0 and y1 <= max(p[1] for p in ko) for y0, y1 in [(slot[1], slot[3])])
        # cable, from the footprint geometry (the formula of link_check_ds249.main, fed the footprint rectangles)
        sc = centre(slot)
        ax = 0 if uf[0] else 1
        a = abs(sc[ax] - lc.opening_edge(fe['rect'], uf))
        b = abs(sc[ax] - lc.opening_edge(ke['rect'], uk))
        V = planes[fb]['rear_z_mm'] - k_rear
        needed = 2 * lc.INSERTION + a + b + V + (math.pi - 4) * lc.R
        cable, length = rec.get('cable'), rec.get('cable_length_mm')
        loop = length - needed
        lat = 1 - ax
        axis = lambda e: (e['pads']['1'][lat] + e['pads'][str(n)][lat]) / 2  # noqa: E731
        off = abs(axis(fe) - axis(ke))
        parallel = uf[0] * uk[1] - uf[1] * uk[0] == 0
        towards = (uf[0] * (sc[0] - centre(fe['rect'])[0]) + uf[1] * (sc[1] - centre(fe['rect'])[1]) > 0 and
                   uk[0] * (sc[0] - centre(ke['rect'])[0]) + uk[1] * (sc[1] - centre(ke['rect'])[1]) > 0)
        cab = {'cable': cable, 'cable_circuits': lc.CABLE_CIRCUITS.get(cable), 'connector_circuits': n,
               'cable_matches_connector': lc.CABLE_CIRCUITS.get(cable) == n, 'length_mm': length,
               'a_mm': round(a, 3), 'b_mm': round(b, 3), 'vertical_mm': round(V, 3), 'needed_mm': round(needed, 3),
               'loop_mm': round(loop, 3), 'loop_ok': loop >= l9.MIN_LOOP - 1e-6,
               'loop_at_minimum_length_mm': round(loop - l9.TOL(length), 3),
               'tail_offset_mm': round(off, 3), 'offset_ok': off <= l9.MAX_OFFSET + 1e-6,
               'fold': not parallel or not towards or off > l9.MAX_OFFSET + 1e-6,
               'tails_ok': a >= lc.STIFF + lc.R - 1e-6 and b >= lc.STIFF + lc.R - 1e-6,
               'faces': f'front connector on {fb} B.Cu (rear face) with entry {list(uf)}, K connector on K B.Cu (rear '
                        f'face) with entry {list(uk)}; both entries point to the slot and the cable passes it'
                        if towards else 'an entry does not point to the slot'}
        if re.search(r'-L0[78]$', lid) and needed > L07_L08_MAX + 1e-6:
            fails.append(f'needs {needed:.2f} mm, over {L07_L08_MAX} mm')
        mating = {'front_gap_mm': round(planes[fb]['rear_z_mm'] - planes['K']['face_z_mm'], 3),
                  'K_rear_gap_mm': round(k_rear - stack['enclosure_inner_rear_z_mm'], 3),
                  'body_mm': BODY_MM, 'body_basis': 'SOURCED, Hirose FH12 catalogue p. 4 Note 5',
                  'open_actuator_height': 'NOT ESTABLISHED (reported, not judged)'}
        mating['ok'] = BODY_MM <= mating['front_gap_mm'] and BODY_MM <= mating['K_rear_gap_mm']
        # parts under the cable path between connector and slot, both boards
        under = {}
        for name, e, u, o, key in (('front', fe, uf, f_obs, fb), ('K', ke, uk, k_obs, 'K')):
            _, _, zone, _, _ = l9.bands(e['rect'], u, 0)
            hard, _ = l9.split_zone(zone, u, slot)
            refs = {x['ref'] for x in o if lc.hit(hard, x['rect'])}
            hs = heights_of(refs, data['footprints'][key])
            known = [h for h in hs if h['height_mm'] is not None]
            under[name] = {'parts': hs, 'tallest': max(known, key=lambda h: h['height_mm']) if known else None,
                           'without_figure': [h['ref'] for h in hs if h['height_mm'] is None]}
        if not cab['cable_matches_connector']:
            fails.append(f'cable {cable} on a {n}-circuit connector')
        if not cab['loop_ok']:
            fails.append(f'loop {loop:.2f} mm under the {l9.MIN_LOOP} mm minimum')
        if cab['fold']:
            fails.append('fold: entries not parallel, not toward the slot, or tails offset over the limit')
        if not cab['tails_ok']:
            fails.append('a tail is shorter than stiffened straight + bend radius')
        for name, r in ((fb, fr), ('K', kr)):
            if r['body_hits']:
                fails.append(f'{name} connector body on: ' + ', '.join(r['body_hits']))
            if r['latch_margin_fails']:
                fails.append(f'{name} latch margin: ' + ', '.join(r['latch_margin_fails']))
            if r['tail_zone_fails']:
                fails.append(f'{name} tail zone: ' + ', '.join(r['tail_zone_fails']))
            if r.get('tail_zone_in_pd20_cut_out'):
                fails.append(f'{name} tail zone reaches the PD20 cut-out')
        if slot_front:
            fails.append('K front-face parts over the slot: ' + ', '.join(slot_front))
        if slot_rear:
            fails.append('K rear-face parts over the slot: ' + ', '.join(slot_rear))
        if not slot_in_outline or lc.hit(slot, cut):
            fails.append('slot outside the K outline or over the PD20 cut-out')
        if not mating['ok']:
            fails.append('FH12 body over the gap on its side')
        # nets on the board files (the earlier check's net-only test, now on the boards that carry the connectors)
        sig = [p for p in al[lid]['positions'] if p['kind'] == 'signal']
        miss_k = sorted({p['net'] for p in sig if not lc.on_board(p['net'], data['board_nets']['K'])})
        miss_f = sorted({p['net'] for p in sig if not lc.on_board(p['net'], data['board_nets'][fb])})
        if miss_k or miss_f:
            fails.append(f'nets missing: K {miss_k[:3]}, {fb} {miss_f[:3]}')
        # stage 2: pads and nets
        pad_fail = []
        for p in al[lid]['positions']:
            pos = p['pos']
            fpad, kpad = fe['pads'].get(str(pos)), ke['pads'].get(str(n + 1 - pos))
            want = ({p['net'], lc.net_token(p['net'])} if p['kind'] == 'signal' else {'AGND'})
            if fpad is None or kpad is None:
                pad_fail.append(f'{pos}: pad missing')
                continue
            if not fpad[2] or not kpad[2]:
                pad_fail.append(f'{pos}: contact pad without a net')
            if fpad[2] != kpad[2]:
                pad_fail.append(f'{pos}: front {fpad[2]} meets K {n + 1 - pos} {kpad[2]}')
            if fpad[2] not in want or kpad[2] not in want:
                pad_fail.append(f'{pos}: allocation {p.get("net", "AGND")} ({p["kind"]}), boards {fpad[2]} / {kpad[2]}')
            for key, ref, pin, got in ((fb, v['front_ref'], str(pos), fpad[2]), ('K', v['K_ref'], str(n + 1 - pos), kpad[2])):
                nl = data['netlists'][key].get((ref, pin), '<absent>')
                if nl != got:
                    pad_fail.append(f'{ref}.{pin}: board {got}, variant netlist {nl}')
        if len(al[lid]['positions']) != n:
            pad_fail.append(f'{len(al[lid]["positions"])} allocation positions for {n} contacts')
        if pad_fail:
            fails.append('pads: ' + '; '.join(pad_fail[:4]))
            stops.append(f'{lid}: contact pad or net difference: {pad_fail[0]}')
        mounting = {e: {m: ends[e]['pads'][m][2] for m in ('MP1', 'MP2')} for e in ends}
        geo_fail = [f for f in fails if not f.startswith(('pads', 'nets'))]
        if geo_fail:
            stops.append(f'{lid}: geometric failure: {geo_fail[0]}')
        for e in ends.values():
            del e['pads']
        rows.append({'id': lid, 'joint': v.get('joint'), 'front': fb, 'size': v['size'], 'record': src, 'direction': d,
                     'cable': cab, 'mating': mating, 'front_end': {**fr, **{'footprint': fe}},
                     'K_end': {**kr, **{'footprint': ke}}, 'K_front_over_slot': slot_front, 'K_rear_over_slot': slot_rear,
                     'cable_path_parts': under,
                     'nets': {'missing_on_K': miss_k, f'missing_on_{fb}': miss_f, 'pad_failures': pad_fail,
                              'positions': len(al[lid]['positions'])},
                     'mounting_pads': mounting, 'fails': fails,
                     'goals': {'front_beyond_slot': fr['goal_beyond_slot'], 'front_short_ends': fr['goal_short_ends'],
                               'K_beyond_slot': kr['goal_beyond_slot'], 'K_short_ends': kr['goal_short_ends']}})
    # ---- pass-throughs: on connector pads only on the board they pass, continuous through their links
    pts = []
    for pr in alloc['pass_through_pairs']:
        tok = lc.net_token(pr['net'])
        jl, pl = vgate[pr['JL_link']], vgate[pr['P_link']]
        segs = {'JL front': ex['JL']['fh12'][jl['front_ref']]['pads'][str(pr['JL_position'])][2],
                'K at JL link': ex['K']['fh12'][jl['K_ref']]['pads'][str(jl['circuits'] + 1 - pr['JL_position'])][2],
                'K at P link': ex['K']['fh12'][pl['K_ref']]['pads'][str(pl['circuits'] + 1 - pr['P_position'])][2],
                'P front': ex['P']['fh12'][pl['front_ref']]['pads'][str(pr['P_position'])][2]}
        on_k = sum(1 for x in ex['K']['fh12'].values() for q in x['pads'].values() if q[2] == tok)
        ok = all(s == tok for s in segs.values()) and ex['K']['other_pad_nets'].get(tok, 0) == 0 and on_k == 2 \
            and ex['JL']['other_pad_nets'].get(tok, 0) > 0 and ex['P']['other_pad_nets'].get(tok, 0) > 0
        pts.append({'class': 'JL to P through K', 'net': pr['net'], 'segments': segs, 'K_connector_pads': on_k,
                    'K_other_pads': ex['K']['other_pad_nets'].get(tok, 0), 'ok': ok})
    for e in alloc['el_pass_through_via_P']:
        tok = lc.net_token(e['net'])
        lk = vgate[e['link']]
        segs = {'P front': ex['P']['fh12'][lk['front_ref']]['pads'][str(e['pos'])][2],
                'K end': ex['K']['fh12'][lk['K_ref']]['pads'][str(lk['circuits'] + 1 - e['pos'])][2]}
        on_p = sum(1 for x in ex['P']['fh12'].values() for q in x['pads'].values() if q[2] == tok)
        ok = all(s == tok for s in segs.values()) and ex['P']['other_pad_nets'].get(tok, 0) == 0 and on_p == 1 \
            and ex['EL']['other_pad_nets'].get(tok, 0) > 0 and ex['K']['other_pad_nets'].get(tok, 0) > 0
        pts.append({'class': 'EL to K through P', 'net': e['net'], 'segments': segs, 'P_connector_pads': on_p,
                    'P_other_pads': ex['P']['other_pad_nets'].get(tok, 0),
                    'joint': 'EL-to-P segment through the joint placeholders, which have no footprint (stage 2 verifier)',
                    'ok': ok})
    for p in pts:
        if not p['ok']:
            stops.append(f'pass-through {p["net"]} broken')
    mp = [m for r in rows for e in r['mounting_pads'].values() for m in e.values()]
    mp_state = dict(Counter('no net' if not m else 'unconnected-(...) net' if m.startswith('unconnected-(') else 'net'
                            for m in mp))
    # the net-only failures of the earlier check (link_net_alloc/README.md), named and shown cleared
    earlier = {'P pass-through (EL to K via P), after DS-284': sorted({e['link'] for e in alloc['el_pass_through_via_P']}),
               'K pass-through (JL to P), after DS-282 and DS-284': sorted({pr['JL_link'] for pr in alloc['pass_through_pairs']})}
    cleared = {k: {lid: not next(r for r in rows if r['id'] == lid)['fails'] for lid in v} for k, v in earlier.items()}
    s = lambda f: [r['id'] for r in rows if f(r)]  # noqa: E731
    positions = sum(r['nets']['positions'] for r in rows)
    geo_ok = not any(f for r in rows for f in r['fails'] if not f.startswith(('pads', 'nets')))
    box = [(r['id'], e, r[f'{e}_end']['footprint']['centre_offset_mm'], r[f'{e}_end']['footprint']['rotation_off_deg'])
           for r in rows for e in ('front', 'K')]
    acceptance = {
        'geometry_62_of_62': len(rows) == 62 and geo_ok,
        'nets_62_of_62': len(rows) == 62 and not s(lambda r: any(f.startswith(('pads', 'nets')) for f in r['fails']))
        and all(all(v.values()) for v in cleared.values()) and all(p['ok'] for p in pts),
        'pads_1212_and_pairing': positions == 1212 and not s(lambda r: r['nets']['pad_failures']),
        'footprint_against_box': all(d <= BOX_TOL + 1e-9 and a == 0 for _, _, d, a in box),
    }
    goals = [{'id': r['id'], 'where': k, 'part': x,
              'height': heights_of([x.split()[0]], data['footprints'][r['front'] if k.startswith('front') else 'K'])[0]}
             for r in rows for k, xs in r['goals'].items() for x in xs]
    return {
        'status': 'DS-248 step 7 LINK RE-CHECK on the stage 3 boards (DS-287, brief Revision 2, DS-289); courtyard level '
                  'on unvalidated drafts; no routing; physical fit NOT RUN; open-actuator height NOT ESTABLISHED; contact '
                  'numbering DERIVED on UNSOURCED figures with an ASSUMED cable path; nothing adopted; #318 HOLD',
        'stop': stops or None, 'acceptance': acceptance,
        'inventory': {'links_by_front_board': by_board, 'EL_links': by_board.get('EL', 0), 'links': inventory,
                      'site_box_figures_reread': {
                          'front_connector and K_connector boxes': 'rectangle for bands/end_check and the opening edge '
                          '(a, b): re-read from the footprint courtyards',
                          'link direction': 'cable entry of each end: re-read from the footprint pads',
                          'front_tail and K_tail boxes': 'tail lateral offset: re-read from the pad 1 to pad n axes',
                          'slot': 'kept from the link record (a hole in K, not a footprint); checked against K footprints '
                                  'on both faces and the K outline'}},
        'rules': {'source': 'mc04_k_replace/link_check_ds249.py rule functions bands, end_check, split_zone (unchanged); '
                            'DS-248 (a) as corrected by DS-249',
                  'obstacles': "a link's own two FH12 footprints are not its obstacles; every other FH12 footprint is; "
                               'GH parts are absent from the boards',
                  'site_box_limit_mm': BOX_TOL, 'mating_body_mm': BODY_MM, 'l07_l08_max_needed_mm': L07_L08_MAX},
        'summary': {
            'links': len(rows), 'links_failing': len(s(lambda r: r['fails'])),
            'cable_mismatch': s(lambda r: not r['cable']['cable_matches_connector']),
            'loop_under_2mm': s(lambda r: not r['cable']['loop_ok']), 'fold': s(lambda r: r['cable']['fold']),
            'tail_offset_mm_max': max(r['cable']['tail_offset_mm'] for r in rows),
            'loop_mm_min': min(r['cable']['loop_mm'] for r in rows),
            'front_body': s(lambda r: r['front_end']['body_hits']), 'K_body': s(lambda r: r['K_end']['body_hits']),
            'front_latch_margin': s(lambda r: r['front_end']['latch_margin_fails']),
            'K_latch_margin': s(lambda r: r['K_end']['latch_margin_fails']),
            'front_tail_zone': s(lambda r: r['front_end']['tail_zone_fails']),
            'K_tail_zone': s(lambda r: r['K_end']['tail_zone_fails']),
            'K_tail_zone_in_cut_out': s(lambda r: r['K_end'].get('tail_zone_in_pd20_cut_out')),
            'K_over_slot': s(lambda r: r['K_front_over_slot'] or r['K_rear_over_slot']),
            'nets': s(lambda r: any(f.startswith(('pads', 'nets')) for f in r['fails'])),
            'positions': positions, 'pass_throughs': {'checked': len(pts), 'ok': sum(p['ok'] for p in pts)},
            'earlier_net_only_failures_cleared': cleared,
            'footprint_against_box_max_mm': max(d for _, _, d, _ in box),
            'footprint_rotation_off': [b for b in box if b[3] != 0],
            'mounting_pads': {'count': len(mp), 'net_state': mp_state, 'note': 'outside this check (brief Revision 2); '
                              'for the routing briefs to rule on'},
            'geometric_fails_not_against_an_fh12': sorted({f for r in rows for f in r['fails']
                                                           if not f.startswith(('pads', 'nets'))
                                                           and 'Hirose_FH12' not in f}),
            'goal_misses': len(goals), 'leads_to_trim': sorted({x for r in rows for e in ('front_end', 'K_end')
                                                                 for x in r[e]['leads_to_trim']}),
            'physical_fit': 'NOT RUN'},
        'goals': goals, 'pass_throughs': pts, 'links': rows}


def mutations(data):
    """Each mutation must fail: a pad net swapped, a footprint moved 0.1 mm, a spare off AGND, a pass-through broken."""
    out = []
    vgate = {l['id']: l for l in load(VGATE)['links']}
    al = {l['id']: l for l in load(ALLOC)['links']}
    alloc = load(ALLOC)

    base = run(copy.deepcopy(data))
    base_stops = set(base['stop'] or [])

    def verdict(name, d):
        # a mutation fails only by a STOP the unmutated run does not have, or a row that turns false
        r = run(d)
        new = sorted(set(r['stop'] or []) - base_stops)
        rows = sorted(k for k, v in r['acceptance'].items() if base['acceptance'][k] and not v)
        out.append({'mutation': name, 'fails': bool(new or rows), 'new_stop': new[:3], 'rows_turned_false': rows})

    lid = 'JL-K-JL-L01'
    v = vgate[lid]
    d = copy.deepcopy(data)
    pads = d['extract']['JL']['fh12'][v['front_ref']]['pads']
    sig = [p['pos'] for p in al[lid]['positions'] if p['kind'] == 'signal'][:2]
    pads[str(sig[0])][2], pads[str(sig[1])][2] = pads[str(sig[1])][2], pads[str(sig[0])][2]
    verdict(f'{lid}: front pads {sig[0]} and {sig[1]} nets swapped', d)
    d = copy.deepcopy(data)
    ref = v['K_ref']
    for o in d['obstacles'][('K', 'B.Cu')]:
        if o['ref'] == ref:
            o['rect'] = [o['rect'][0] + 0.1, o['rect'][1], o['rect'][2] + 0.1, o['rect'][3]]
    x = d['extract']['K']['fh12'][ref]
    for q in x['pads'].values():
        q[0] += 0.1
    verdict(f'{lid}: K footprint {ref} moved 0.1 mm in x', d)
    d = copy.deepcopy(data)
    lid2 = next(l for l in sorted(al) if any(p['kind'] == 'spare' for p in al[l]['positions']))
    v2 = vgate[lid2]
    pos = next(p['pos'] for p in al[lid2]['positions'] if p['kind'] == 'spare')
    d['extract']['K']['fh12'][v2['K_ref']]['pads'][str(v2['circuits'] + 1 - pos)][2] = '+12V'
    verdict(f'{lid2}: spare position {pos} off AGND on K (+12V)', d)
    d = copy.deepcopy(data)
    pr = alloc['pass_through_pairs'][0]
    tok = lc.net_token(pr['net'])
    d['extract']['K']['other_pad_nets'][tok] = 1
    jl = vgate[pr['JL_link']]
    d['extract']['K']['fh12'][jl['K_ref']]['pads'][str(jl['circuits'] + 1 - pr['JL_position'])][2] = 'AGND'
    verdict(f'pass-through {pr["net"]}: K end of {pr["JL_link"]} set to AGND', d)
    return {'cases': len(out), 'all_fail': all(m['fails'] for m in out), 'rows': out}


EXTRACT = None
BH = None


def main(extract, out, mut_out=None):
    global EXTRACT, BH
    EXTRACT = extract
    BH = (H.bundle_heights(), HC.jload(HC.ROOT / HC.EVIDENCE)['heights'])
    before = input_hashes()
    data = collect()
    res = run(data)
    after = input_hashes()
    res['inputs'] = {
        'sha256': before, 'equal_before_and_after': before == after,
        'first_recorded_here': [VGATE, MASTER, DS269] + [f'{NETLISTS}/{KEYS[k]}.net' for k in KEYS],
        'note': 'the variant netlists, the master netlist, link-gate-variant.json and the DS-269 re-site record have no '
                'hash on a tracked record; their hashes are first recorded here (brief Revision 2)',
        'lock_expected_prefix': '297300b0', 'link_gate_expected_prefix': '793b7f19'}
    if before != after or not before[LOCK].startswith('297300b0') or not before[LOCK].endswith('8dbe8') \
            or not before[GATE].startswith('793b7f19') or not before[GATE].endswith('54c9d'):
        res['stop'] = (res['stop'] or []) + ['an input hash, the lock or link-gate.json differs']
    res['durable_copy'] = durable_check()
    if not res['durable_copy']['ok']:
        res['stop'] = (res['stop'] or []) + ['a stage 3 copy differs from boards.sha256']
    Path(out).write_text(json.dumps(res, indent=1, sort_keys=False) + '\n')
    rc = 1 if res['stop'] or not all(res['acceptance'].values()) else 0
    if mut_out:
        m = mutations(data)
        Path(mut_out).write_text(json.dumps(m, indent=1) + '\n')
        print(f"mutations: {sum(x['fails'] for x in m['rows'])} of {m['cases']} fail as required")
        rc = rc or (0 if m['all_fail'] else 1)
    print(json.dumps(res['acceptance']), 'STOP: ' + '; '.join(res['stop'][:5]) if res['stop'] else 'no STOP')
    return rc


if __name__ == '__main__':
    a = sys.argv[1:]
    m = a[a.index('--mutations') + 1] if '--mutations' in a else None
    sys.exit(main(a[0], a[1], m))
