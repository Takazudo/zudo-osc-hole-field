"""Step 7 link re-check on the stage 3 boards (DS-248 step 7, DS-287), brief Revision 2 (DS-289).

The rule functions of mc04_k_replace/link_check_ds249.py (`bands`, `end_check`, with `split_zone` and the limits they
use) are imported unchanged; its `main`, which reads fixed board paths, is not used. This script feeds them the placed
FH12 footprints in place of the site boxes:
- the connector rectangle is the footprint courtyard read from the board file (the same reader as the obstacles);
- the cable entry of each connector comes from its pads (mounting pads lie toward the entry, contacts toward the
  leads), not from the link direction;
- a link's own two FH12 footprints are not its obstacles; every other FH12 footprint is.
DS-301 amendment: each EL net through P has, on P, its FH12 link pad plus exactly the one TW stacker pin that
el_joint_parts/joint-pin-tables.json gives for its site and net (zero, two or the wrong pin fails); the JL-to-P nets
through K keep "connector pads only"; two mutations cover the amended term.
DS-302: the joint rule is read from the P board. With stacker footprints (the J6i02 of joint-pin-tables.json) on P,
the DS-301 term, its two mutations and the pin table's hash apply and the result names the mode; with none, the
original stage 2 rule ("connector pads only") and its record are kept byte for byte.
DS-304: the expected FH12 mounting net is read from the board netlists (pins MP1 and MP2). When every mounting pin
there sits on one net, each mounting pad of every FH12 on the boards must carry it: the result gets a mounting row and
one mutation (a mounting pad on another net). When the netlists leave the pins unconnected, nothing changes and the
record stays byte for byte.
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
JOINT_PINS = 'scripts/stack/studies/el_joint_parts/joint-pin-tables.json'
LOCK = 'design/grid/placements.lock.json'
DURABLE = '/mnt/project-files/osc-fh12-variant/stage3/boards.sha256'
BOX_TOL = 0.05        # brief: footprint against its site box, 0.05 mm and 0 degrees
BODY_MM = 2.0         # FH12 body height, SOURCED (Hirose FH12 catalogue p. 4 Note 5)
L07_L08_MAX = 48.0    # brief: L07 and L08 need at most 48 mm
RAILS = {'AGND', '+12V', '-12V', '+5V'}
# DS-290: between two FH12 footprints only, T1 to T3 replace the DS-249 latch-margin and tail-zone terms
FH12_REF = re.compile(r'^J7\d{5}$')
T1_LIST_MM = 0.35     # T1: courtyard gaps under this are listed for the first article (ASSUMED, DS-290)
T2_SIDE_MM = 0.5      # T2: cable width on record plus this each side (ASSUMED, DS-290)
T3_EDGE_MM = 1.0      # T3: facing opposite-entry connectors with cable-side edges within this (DS-290)
# LX PH0.5 same-side FFC generic drawing A1 (circuit-dev-resources lx/ffc-0.5mm-same-side/..., SHA-256 1866c1e6...30d62a8),
# specification table row 'Total Width W: 0.5*(N+1) +/- 0.08'; the maximum is used
LX_DRAWING = {'path': 'circuit-dev-resources:lx/ffc-0.5mm-same-side/lx-ffc-0.5mm-same-side-generic-drawing-a1-2023-04-12-'
                      'lcsc-mirror.pdf', 'sha256': '1866c1e6ca5591efe2aa1d1ccfcf58a3384c620ee7db50b9019a2974d30d62a8',
              'row': 'Total Width W: 0.5*(N+1) +/- 0.08 (single sheet, specification table)',
              'cables': 'C29534, C81339 (8), C68390 (14), C32128 (26), C26618 (40): LX same-side, owner bundle '
                        'component-hirose-fh12-0-5sh sources src-fh12-*-lx-ffc'}


def cable_width_max(n):
    return 0.5 * (n + 1) + 0.08


# Hirose FH12 catalogue (circuit-dev-resources hirose/fh12/fh12-catalog-pdf-2016-11-19-lcsc-mirror.pdf, SHA-256
# 9f056f58...3f55bac5) p. 4 dimension table; DS-291 restates T3 on column C, the overall length (8.1 mm on 8 circuits),
# placed on the courtyard centre. The actuator length stays NOT ESTABLISHED (the drawing letters do not render).
ACTUATOR = 'NOT ESTABLISHED'
# DS-291: the three K facing pairs are accepted as recorded compromises, latch access stays on the first-article list
T3_RECORDED_COMPROMISES = {('K', 'J703002', 'J703302'), ('K', 'J703202', 'J703302'), ('K', 'J702902', 'J705802')}
CATALOGUE_P4_ROWS = {8: {'A': 3.5, 'B': 7.1, 'C': 8.1, 'D': 4.57}, 14: {'A': 6.5, 'B': 10.1, 'C': 11.1, 'D': 7.57},
                     26: {'A': 12.5, 'B': 16.1, 'C': 17.1, 'D': 13.57}, 40: {'A': 19.5, 'B': 23.1, 'C': 24.1, 'D': 20.57}}


def fh12_table(data):
    """Every FH12 footprint per board: courtyard rectangle (the obstacle reader), cable entry from the pads, cable-side
    edge, lateral centre and contact count."""
    out = {}
    for key in KEYS:
        if (key, 'B.Cu') not in data['obstacles']:
            continue
        rects = {o['ref']: o['rect'] for o in data['obstacles'][(key, 'B.Cu')]
                 if FH12_REF.match(o['ref']) and o['kind'] == 'courtyard'}
        for ref, x in data['extract'][key]['fh12'].items():
            pads = {p: [q[0] - OFFSET[0], q[1] - OFFSET[1], q[2]] for p, q in x['pads'].items()}
            u, _ = entry_of(pads)
            r = rects[ref]
            out[(key, ref)] = {'rect': r, 'entry': u, 'n': sum(1 for p in pads if p.isdigit()),
                               'edge': (r[2] if u[0] > 0 else r[0]) if u[0] else (r[3] if u[1] > 0 else r[1])}
    return out


def rect_gap(a, b):
    dx = max(b[0] - a[2], a[0] - b[2], 0)
    dy = max(b[1] - a[3], a[1] - b[3], 0)
    return math.hypot(dx, dy)


def overlap(a, b):
    return min(a[2], b[2]) - max(a[0], b[0]) > 1e-9 and min(a[3], b[3]) - max(a[1], b[1]) > 1e-9


def fh12_terms(board, ref, e, n, slot, table):
    """T1, T2 and T3 of DS-290 for one connector end against every other FH12 on its board."""
    me = table[(board, ref)]
    r, u = e['rect'], me['entry']
    ax = 0 if u[0] else 1
    lat = 1 - ax
    c = (e['pads']['1'][lat] + e['pads'][str(n)][lat]) / 2
    hw = cable_width_max(n) / 2 + T2_SIDE_MM
    edge = me['edge']
    far = (slot[2] if u[ax] > 0 else slot[0]) if ax == 0 else (slot[3] if u[ax] > 0 else slot[1])
    lo, hi = min(edge, far), max(edge, far)
    corridor = [lo, c - hw, hi, c + hw] if ax == 0 else [c - hw, lo, c + hw, hi]
    t1, t2, t3, fails, stops = [], [], [], [], []
    for (b, oref), o in sorted(table.items()):
        if b != board or oref == ref:
            continue
        g = rect_gap(r, o['rect'])
        if overlap(r, o['rect']):
            fails.append(f'T1 courtyard overlaps FH12 {oref}')
            t1.append({'other': oref, 'gap_mm': 0.0, 'overlap': True})
        elif g < T1_LIST_MM - 1e-9:
            t1.append({'other': oref, 'gap_mm': round(g, 4), 'overlap': False, 'first_article': True})
        if overlap(corridor, o['rect']):
            fails.append(f'T2 cable corridor holds FH12 {oref}')
            t2.append({'other': oref, 'in_corridor': True})
        else:
            ax_over = min(corridor[2 + ax], o['rect'][2 + ax]) - max(corridor[ax], o['rect'][ax])
            if ax_over > 1e-9:
                side = max(o['rect'][lat] - corridor[2 + lat], corridor[lat] - o['rect'][2 + lat])
                t2.append({'other': oref, 'in_corridor': False, 'clear_of_corridor_mm': round(side, 4)})
        ou = o['entry']
        lat_over = min(r[2 + lat], o['rect'][2 + lat]) - max(r[lat], o['rect'][lat])
        off = abs((r[lat] + r[2 + lat]) / 2 - (o['rect'][lat] + o['rect'][2 + lat]) / 2)
        gap = off - (CATALOGUE_P4_ROWS[n]['C'] + CATALOGUE_P4_ROWS[o['n']]['C']) / 2
        if (ou[0], ou[1]) == (-u[0], -u[1]) and abs(edge - o['edge']) <= T3_EDGE_MM + 1e-9 and (lat_over > 1e-9
                                                                                               or gap <= 1e-9):
            row = {'other': oref, 'cable_side_edges_apart_mm': round(abs(edge - o['edge']), 4),
                   'courtyard_lateral_overlap_mm': round(max(lat_over, 0), 4), 'lateral_centre_offset_mm': round(off, 4),
                   'overall_length_C_mm': [CATALOGUE_P4_ROWS[n]['C'], CATALOGUE_P4_ROWS[o['n']]['C']],
                   'overall_length_lateral_gap_mm': round(gap, 4), 'actuator_length': ACTUATOR,
                   'recorded_compromise_DS291': (board, *sorted([ref, oref])) in T3_RECORDED_COMPROMISES}
            if gap <= 1e-9:
                stops.append(f'T3 facing FH12 {oref}: overall lengths overlap laterally by {-gap:.3f} mm')
            t3.append(row)
    return {'corridor': [round(t, 4) for t in corridor], 'cable_width_max_mm': round(cable_width_max(n), 3),
            'T1': t1, 'T2': t2, 'T3': t3, 'fails': fails, 'stops': stops}
CHECK_FILES = ['scripts/stack/studies/mc04_k_replace/link_check_ds249.py',
               'scripts/stack/studies/mc04_k_replace/link_check_2c.py']


def load(p):
    return json.loads((ROOT / p).read_text()) if not str(p).startswith('/') else json.loads(Path(p).read_text())


def sha(p):
    return hashlib.sha256(((ROOT / p) if not str(p).startswith('/') else Path(p)).read_bytes()).hexdigest()


def board_path(key):
    return f'.circuit-cache/fh12s3-{KEYS[key]}/{KEYS[key]}.kicad_pcb'


JOINT_MODE = None   # set by main() from the P extract: 'stacker' or 'connector pads only'
MOUNT_NET = None    # set by main() from the netlists: the FH12 mounting net, or None (pins unconnected)


def read_mount_net(netlists):
    """The one net of every FH12 mounting pin in the board netlists; None when they are unconnected; a mix is an error."""
    nets = {n for k in netlists for (r, p), n in netlists[k].items() if re.fullmatch(r'J7\d{5}', r) and p in ('MP1', 'MP2')}
    if nets == {None}:
        return None
    if len(nets) != 1 or None in nets:
        raise SystemExit(f'STOP: FH12 mounting pins on more than one net in the netlists: {sorted(map(str, nets))[:4]}')
    return next(iter(nets))


def stacker_refs():
    return sorted(f"J6{int(site[-1]):02d}02" for site in load(JOINT_PINS))


def read_joint_mode(extract_dir):
    p_refs = set(json.loads((Path(extract_dir) / 'extract-P.json').read_text()).get('other_refs', []))
    found = [r for r in stacker_refs() if r in p_refs]
    return ('stacker' if found else 'connector pads only'), found


def input_hashes():
    files = [GATE, RUN2E, DS269, VGATE, MASTER, ALLOC, STACK, LOCK] + \
        ([JOINT_PINS] if JOINT_MODE == 'stacker' else []) + CHECK_FILES + \
        [f'{NETLISTS}/{KEYS[k]}.net' for k in KEYS]
    return {f: sha(f) for f in files}


DATE_LINE = re.compile(rb'^\s*\(date "[^"]*"\)\s*$')


def stripped_sha(p):
    """DS-293/DS-294: a KiCad netlist export carries its export time on one (date "...") line; the hash compared is
    the one with that line removed (empty (date) title-block lines stay)."""
    lines = ((ROOT / p).read_bytes()).splitlines(keepends=True)
    kept = [ln for ln in lines if not DATE_LINE.match(ln)]
    return hashlib.sha256(b''.join(kept)).hexdigest(), len(lines) - len(kept)


def timestamped_hashes():
    out = {}
    for f in [MASTER] + [f'{NETLISTS}/{KEYS[k]}.net' for k in KEYS]:
        h, n = stripped_sha(f)
        out[f] = {'raw': sha(f), 'date_stripped': h, 'date_lines_removed': n}
    return out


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
    data['fh12'] = fh12_table(data)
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
        f_all = [o for o in obs[(fb, 'B.Cu')] if o['ref'] != v['front_ref']]
        k_all = [o for o in obs[('K', 'B.Cu')] if o['ref'] != v['K_ref']]
        # DS-290: DS-249 terms against every part except another FH12; T1 to T3 against another FH12
        f_obs = [o for o in f_all if not FH12_REF.match(o['ref'])]
        k_obs = [o for o in k_all if not FH12_REF.match(o['ref'])]
        slot = g['slot']
        fr = l9.end_check(fe['rect'], uf, f_obs, slot, True, l9.LEAD_GAP_FRONT)
        kr = l9.end_check(ke['rect'], uk, k_obs, slot, False, l9.LEAD_GAP_K, cut=cut)
        # the DS-249 terms against other FH12 footprints alone, kept to name the first-article pairs (not a gate)
        fr_fh = l9.end_check(fe['rect'], uf, [o for o in f_all if FH12_REF.match(o['ref'])], slot, True, l9.LEAD_GAP_FRONT)
        kr_fh = l9.end_check(ke['rect'], uk, [o for o in k_all if FH12_REF.match(o['ref'])], slot, False, l9.LEAD_GAP_K)
        tf = fh12_terms(fb, v['front_ref'], fe, n, slot, data['fh12'])
        tk = fh12_terms('K', v['K_ref'], ke, n, slot, data['fh12'])
        slot_front = sorted({l9.tag(o) for o in obs[('K', 'F.Cu')] if lc.hit(slot, o['rect'])})
        slot_rear = sorted({l9.tag(o) for o in k_all if lc.hit(slot, o['rect'])})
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
        for name, t in ((fb, tf), ('K', tk)):
            fails += [f'{name} {x}' for x in t['fails']]
            for x in t['stops']:
                stops.append(f'{lid}: {name} {x}')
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
                     'fh12_terms': {'front': tf, 'K': tk},
                     'ds249_terms_against_fh12_only': {
                         'front': {k: fr_fh[k] for k in ('latch_margin_fails', 'tail_zone_fails', 'body_hits')},
                         'K': {k: kr_fh[k] for k in ('latch_margin_fails', 'tail_zone_fails', 'body_hits')}},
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
    # DS-301: the EL-to-P joint has real parts on P (the TW stackers J6i02 of site EL-P-Ei): on P, an EL net through P
    # sits on its FH12 link pad and on exactly the one stacker pin that joint-pin-tables.json gives for the site and net
    stacker_pin = {}
    if JOINT_MODE == 'stacker':
        joint = load(JOINT_PINS)
        stacker_pin = {r['net']: (f"J6{int(site[-1]):02d}02", str(r['stacker_pin']), site)
                       for site, t in joint.items() for r in t['rows'] if r['net'].startswith('/E')}
    for e in alloc['el_pass_through_via_P']:
        tok = lc.net_token(e['net'])
        lk = vgate[e['link']]
        segs = {'P front': ex['P']['fh12'][lk['front_ref']]['pads'][str(e['pos'])][2],
                'K end': ex['K']['fh12'][lk['K_ref']]['pads'][str(lk['circuits'] + 1 - e['pos'])][2]}
        on_p = sum(1 for x in ex['P']['fh12'].values() for q in x['pads'].values() if q[2] == tok)
        if JOINT_MODE != 'stacker':
            ok = all(s == tok for s in segs.values()) and ex['P']['other_pad_nets'].get(tok, 0) == 0 and on_p == 1 \
                and ex['EL']['other_pad_nets'].get(tok, 0) > 0 and ex['K']['other_pad_nets'].get(tok, 0) > 0
            pts.append({'class': 'EL to K through P', 'net': e['net'], 'segments': segs, 'P_connector_pads': on_p,
                        'P_other_pads': ex['P']['other_pad_nets'].get(tok, 0),
                        'joint': 'EL-to-P segment through the joint placeholders, which have no footprint (stage 2 verifier)',
                        'ok': ok})
            continue
        want = stacker_pin.get(e['net'])
        p_other = sorted(ex['P'].get('other_pads', {}).get(tok, []))
        want_pads = [f'{want[0]}.{want[1]}'] if want else None
        ok = all(s == tok for s in segs.values()) and on_p == 1 and want_pads is not None and p_other == want_pads \
            and ex['P']['other_pad_nets'].get(tok, 0) == 1 \
            and ex['EL']['other_pad_nets'].get(tok, 0) > 0 and ex['K']['other_pad_nets'].get(tok, 0) > 0
        pts.append({'class': 'EL to K through P', 'net': e['net'], 'segments': segs, 'P_connector_pads': on_p,
                    'P_other_pads': ex['P']['other_pad_nets'].get(tok, 0), 'P_other_pad_list': p_other,
                    'joint_stacker_pin': want_pads, 'joint_site': want[2] if want else None,
                    'joint': 'DS-301: on P the FH12 link pad plus exactly the stacker pin of joint-pin-tables.json',
                    'ok': ok})
    for p in pts:
        if not p['ok']:
            stops.append(f'pass-through {p["net"]} broken')
    # DS-290 first-article list, as ruled: latch access on the facing pairs (T3), courtyard gaps under T1_LIST_MM (T1),
    # and a cable run beside another FH12 whose courtyard is closer to the corridor than T2_SIDE_MM (listing criterion
    # of this study, so that the corridor margin is not counted twice); every FH12 pair the DS-249 terms flagged is kept
    # with the term that now governs it
    fa = {}

    def add(board, me, o, link, item):
        key = (board, *sorted([me, o]))
        x = fa.setdefault(key, {'board': board, 'pair': list(key[1:]), 'links': set(), 'items': set()})
        x['links'].add(link)
        x['items'].add(item)
    flagged = {}
    for r in rows:
        for e, board in (('front', r['front']), ('K', 'K')):
            t = r['fh12_terms'][e]
            me = r[f'{e}_end']['footprint']['ref']
            for x in t['T3']:
                add(board, me, x['other'], r['id'], 'latch access, facing actuators (T3)')
            for x in t['T1']:
                if not x['overlap']:
                    add(board, me, x['other'], r['id'], f'courtyard gap {x["gap_mm"]:.3f} mm, under {T1_LIST_MM} mm (T1)')
            for x in t['T2']:
                if not x['in_corridor'] and x['clear_of_corridor_mm'] < T2_SIDE_MM - 1e-9:
                    add(board, me, x['other'], r['id'],
                        f'cable run beside this connector, corridor clear by {x["clear_of_corridor_mm"]:.3f} mm (T2)')
            old = r['ds249_terms_against_fh12_only'][e]
            for tagged in old['latch_margin_fails'] + old['tail_zone_fails'] + old['body_hits']:
                o = tagged.split()[0]
                flagged.setdefault((board, *sorted([me, o])), set()).add(r['id'])
    first_article = [{'board': v['board'], 'pair': v['pair'], 'links': sorted(v['links']), 'items': sorted(v['items'])}
                     for _, v in sorted(fa.items())]
    flagged_rows = [{'board': k[0], 'pair': list(k[1:]), 'links': sorted(v),
                     'first_article': k in fa} for k, v in sorted(flagged.items())]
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
    mount_row = None
    if MOUNT_NET is not None:
        pads_all = [(k, ref, m, x['pads'][m][2]) for k in ex for ref, x in ex[k]['fh12'].items() for m in ('MP1', 'MP2')]
        off = [f'{k} {ref}.{m}: {n}' for k, ref, m, n in pads_all if n != MOUNT_NET]
        mount_row = {'net_from_netlists': MOUNT_NET, 'pads': len(pads_all),
                     'on_the_net': sum(n == MOUNT_NET for *_, n in pads_all), 'elsewhere': off,
                     'per_board': {k: sum(1 for b, *_ in pads_all if b == k) for k in KEYS}}
    acceptance = {
        'geometry_62_of_62': len(rows) == 62 and geo_ok,
        'nets_62_of_62': len(rows) == 62 and not s(lambda r: any(f.startswith(('pads', 'nets')) for f in r['fails']))
        and all(all(v.values()) for v in cleared.values()) and all(p['ok'] for p in pts),
        'pads_1212_and_pairing': positions == 1212 and not s(lambda r: r['nets']['pad_failures']),
        'footprint_against_box': all(d <= BOX_TOL + 1e-9 and a == 0 for _, _, d, a in box),
        'fh12_terms_T1_T3': not any(('T1' in f or 'T2' in f) for r in rows for f in r['fails'])
        and not any(' T3 ' in x for x in stops),
    }
    if mount_row is not None:
        acceptance['mounting_pads_on_the_netlist_net'] = not mount_row['elsewhere'] and mount_row['pads'] == 248
    goals = [{'id': r['id'], 'where': k, 'part': x,
              'height': heights_of([x.split()[0]], data['footprints'][r['front'] if k.startswith('front') else 'K'])[0]}
             for r in rows for k, xs in r['goals'].items() for x in xs]
    res = {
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
        'fh12_terms_DS290': {
            'scope': 'between two FH12 footprints only; every other part keeps the DS-249 terms unchanged',
            'T1': f'courtyards never overlap; gaps under {T1_LIST_MM} mm listed for the first article (ASSUMED)',
            'T2': f'cable width on record (maximum) plus {T2_SIDE_MM} mm each side, cable-side edge to the slot far edge, '
                  'centred on the contact row, holds no other FH12 courtyard',
            'T3': f'DS-291: opposite-entry connectors with cable-side edges within {T3_EDGE_MM} mm pass when their overall '
                  'lengths (catalogue column C, both on the courtyard centre) do not overlap laterally; the gap is '
                  'reported; the three K pairs are recorded compromises; latch access stays on the first-article list',
            'cable_width_source': LX_DRAWING, 'actuator_length_mm': ACTUATOR,
            'T3_recorded_compromises_DS291': sorted(T3_RECORDED_COMPROMISES),
            'catalogue_p4_rows_as_printed': CATALOGUE_P4_ROWS,
            'catalogue_note': 'A = (n-1) x 0.5 contact span and C = overall length are identified; the drawing letters '
                              'of B and D do not render in the retained copy and neither is named as the actuator',
            'goal_misses_note': 'goal misses went from 157 to 127 because the DS-290 amendment took the other FH12 '
                                'footprints out of the DS-249 goal lists (T1 to T3 govern them)',
            'T1_fails': s(lambda r: any('T1' in f for f in r['fails'])),
            'T2_fails': s(lambda r: any('T2' in f for f in r['fails'])),
            'T3_facing_pairs': sorted({(r['front'] if e == 'front' else 'K', *sorted([r[f'{e}_end']['footprint']['ref'],
                                       x['other']]), x['lateral_centre_offset_mm'], x['cable_side_edges_apart_mm'],
                                       x['overall_length_lateral_gap_mm'], x['recorded_compromise_DS291'])
                                       for r in rows for e in ('front', 'K') for x in r['fh12_terms'][e]['T3']}),
            'first_article': first_article, 'pairs_the_ds249_terms_flagged': flagged_rows},
        'goals': goals, 'pass_throughs': pts, 'links': rows}
    if mount_row is not None:
        res['mounting_DS304'] = mount_row
    return res


def stacker_mutations(data, alloc, verdict):
    joint = load(JOINT_PINS)
    e0 = alloc['el_pass_through_via_P'][0]
    tok0 = lc.net_token(e0['net'])
    row0 = next((site, r) for site, t in joint.items() for r in t['rows'] if r['net'] == e0['net'])
    ref0, pin0 = f"J6{int(row0[0][-1]):02d}02", str(row0[1]['stacker_pin'])
    d = copy.deepcopy(data)
    op = d['extract']['P'].setdefault('other_pads', {})
    nb = str(int(pin0) + 1 if int(pin0) < 8 else int(pin0) - 1)
    op[tok0] = sorted(x if x != f'{ref0}.{pin0}' else f'{ref0}.{nb}' for x in op.get(tok0, []))
    verdict(f'pass-through {e0["net"]}: stacker pin {ref0}.{pin0} moved to the neighbouring pin {ref0}.{nb}', d)
    d = copy.deepcopy(data)
    op = d['extract']['P'].setdefault('other_pads', {})
    op[tok0] = sorted(op.get(tok0, []) + ['R9999.1'])
    d['extract']['P']['other_pad_nets'][tok0] = d['extract']['P']['other_pad_nets'].get(tok0, 0) + 1
    verdict(f'pass-through {e0["net"]}: a second P pad (R9999.1) on the net', d)


def mutations(data):
    """Each mutation must fail: a pad net swapped, a footprint moved 0.1 mm, a spare off AGND, a pass-through broken."""
    out = []
    vgate = {l['id']: l for l in load(VGATE)['links']}
    al = {l['id']: l for l in load(ALLOC)['links']}
    alloc = load(ALLOC)

    base = run(copy.deepcopy(data))
    base_stops = set(base['stop'] or [])

    def verdict(name, d, term=None):
        # a mutation fails only by a STOP the unmutated run does not have, or a row that turns false; a DS-290 term
        # mutation fails only by a new STOP of that term
        r = run(d)
        new = sorted(set(r['stop'] or []) - base_stops)
        rows = sorted(k for k, v in r['acceptance'].items() if base['acceptance'][k] and not v)
        hit = [x for x in new if term in x] if term else new
        out.append({'mutation': name, 'fails': bool(hit) if term else bool(new or rows),
                    'new_stop': (hit or new)[:3], 'rows_turned_false': rows})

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
    # DS-301: the stacker pin of one EL net through P moved to a neighbouring pin; a second P pad on one of those nets
    if JOINT_MODE == 'stacker':
        stacker_mutations(data, alloc, verdict)
    # DS-304: one mounting pad on another net
    if MOUNT_NET is not None:
        d = copy.deepcopy(data)
        k0 = next(k for k in KEYS if d['extract'][k]['fh12'])
        r0 = sorted(d['extract'][k0]['fh12'])[0]
        d['extract'][k0]['fh12'][r0]['pads']['MP1'][2] = '+5V'
        verdict(f'mounting pad {k0} {r0}.MP1 set to +5V', d)
    # DS-290: one mutation per term
    def shift(d, board, ref, dx, dy):
        for o in d['obstacles'][(board, 'B.Cu')]:
            if o['ref'] == ref:
                o['rect'] = [o['rect'][0] + dx, o['rect'][1] + dy, o['rect'][2] + dx, o['rect'][3] + dy]
        for q in d['extract'][board]['fh12'][ref]['pads'].values():
            q[0] += dx
            q[1] += dy

    def towards(d, board, ref, other, mm):
        a = next(o['rect'] for o in d['obstacles'][(board, 'B.Cu')] if o['ref'] == ref and o['kind'] == 'courtyard')
        b = next(o['rect'] for o in d['obstacles'][(board, 'B.Cu')] if o['ref'] == other and o['kind'] == 'courtyard')
        sx = 1 if (b[0] + b[2]) > (a[0] + a[2]) else -1
        shift(d, board, ref, sx * mm, 0)
    d = copy.deepcopy(data)
    towards(d, 'P', 'J704401', 'J704001', 0.1)
    verdict('T1: P J704401 moved 0.1 mm toward J704001 (courtyards overlap)', d, ' T1 ')
    d = copy.deepcopy(data)
    towards(d, 'P', 'J702901', 'J703101', 0.2)
    verdict('T2: P J702901 moved 0.2 mm into the cable corridor of P-K-P-L04.01.02.01', d, ' T2 ')
    d = copy.deepcopy(data)
    a = next(o['rect'] for o in d['obstacles'][('K', 'B.Cu')] if o['ref'] == 'J703302' and o['kind'] == 'courtyard')
    b = next(o['rect'] for o in d['obstacles'][('K', 'B.Cu')] if o['ref'] == 'J703002' and o['kind'] == 'courtyard')
    lat = 1 - (0 if fh12_table(d)[('K', 'J703302')]['entry'][0] else 1)
    sg = 1 if (b[lat] + b[2 + lat]) > (a[lat] + a[2 + lat]) else -1
    shift(d, 'K', 'J703302', sg * 0.5 if lat == 0 else 0, sg * 0.5 if lat == 1 else 0)
    verdict('T3: K J703302 moved 0.5 mm laterally toward J703002 (overall lengths overlap by 0.1 mm)', d,
            'overall lengths overlap')
    return {'cases': len(out), 'all_fail': all(m['fails'] for m in out), 'rows': out}


EXTRACT = None
BH = None


def main(extract, out, mut_out=None):
    global EXTRACT, BH
    EXTRACT = extract
    BH = (H.bundle_heights(), HC.jload(HC.ROOT / HC.EVIDENCE)['heights'])
    global JOINT_MODE
    JOINT_MODE, found = read_joint_mode(extract)
    before = input_hashes()
    data = collect()
    global MOUNT_NET
    MOUNT_NET = read_mount_net(data['netlists'])
    res = run(data)
    after = input_hashes()
    res['inputs'] = {
        'sha256': before, 'equal_before_and_after': before == after,
        'timestamped_exports': timestamped_hashes(),
        'timestamp_rule': 'DS-293/DS-294: cache exports with a time stamp are hashed raw and with the (date "...") line '
                          'removed; the date-stripped hash is the one compared',
        'master_net_lost_copy': {'sha256_raw': 'ce4e5f9c790e3bafa9335dea7921274f355e6be4e23ad2fbf3f0c3347af7195a',
                                 'recorded_by': '10791711', 'status': 'not comparable: that export was overwritten '
                                 'by a later regen-all.sh and no copy was kept (DS-293)'},
        'first_recorded_here': [VGATE, MASTER, DS269] + [f'{NETLISTS}/{KEYS[k]}.net' for k in KEYS],
        'note': 'the variant netlists, the master netlist, link-gate-variant.json and the DS-269 re-site record have no '
                'hash on a tracked record; their hashes are first recorded here (brief Revision 2)',
        'lock_expected_prefix': '297300b0', 'link_gate_expected_prefix': '793b7f19'}
    if before != after or not before[LOCK].startswith('297300b0') or not before[LOCK].endswith('8dbe8') \
            or not before[GATE].startswith('793b7f19') or not before[GATE].endswith('54c9d'):
        res['stop'] = (res['stop'] or []) + ['an input hash, the lock or link-gate.json differs']
    if JOINT_MODE == 'stacker':
        res['joint_rule'] = {'mode': JOINT_MODE, 'read_from': 'extract-P.json other_refs',
                             'stacker_footprints_on_P': found,
                             'term': 'DS-301/DS-302: each EL net through P on its FH12 link pad plus exactly the one '
                                     'stacker pin of joint-pin-tables.json'}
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
