"""DS-269 front-board eviction study: shared geometry and records (host python with shapely and numpy).
Panel frame = board frame less (100, 50), as in the link checks. The FH12 front connectors stand on the front boards'
rear face (B.Cu), so only rear-face courtyards and through-hole pads of every footprint are in their way."""
import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path

from shapely.geometry import LineString, box
from shapely.ops import polygonize, unary_union

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
MC = ROOT / 'scripts/stack/studies/mc04_k_replace'
sys.path.insert(0, str(MC))
import link_check_2c as lc  # noqa: E402
import link_check_ds249 as l9  # noqa: E402

OFFSET = (100.0, 50.0)
BOARDS = {'JL': 'boards/osc-jack-left/osc-jack-left.kicad_pcb', 'JR': 'boards/osc-jack-right/osc-jack-right.kicad_pcb',
          'P': 'boards/osc-control/osc-control-routed-draft.kicad_pcb'}
GATE = 'design/stack/geometry/links/link-gate.json'
RESITE_IN = 'scripts/stack/studies/mc04_k_replace/link-resite-run2e.json'
IO = 'design/reports/io-partition.json'
K_BOARD = '.circuit-cache/mc04-k-replace/run2h/fixed/board/k-candidate.kicad_pcb'
LOCK = 'design/grid/placements.lock.json'
RAILS = ('+12V', '-12V', '+5V', '+3V3', '+3.3V', '+5VA', '+10V')
GROUND = ('AGND', 'GND', 'DGND')
# DS-269 terms (ASSUMED limits)
CAP = {'JL': 200, 'JR': 140, 'P': 80}
PART_MM = 15.0
BLOCK_MM = 25.0
FACE_CHANGES = 10
P_SHIFT_MM = 2.0
GAP = 0.05          # courtyard bounding boxes kept this far apart (own box test; DRC tests the real courtyards)
EDGE = 0.30         # courtyard to board edge
TH_GROW = 0.20      # through-hole pad box grown on the rear face
EXEMPT = lc.EXEMPT


def sha(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def rot(x, y, a):
    t = math.radians(a)
    c, s = math.cos(t), math.sin(t)
    return x * c + y * s, -x * s + y * c


def rbbox(bb, a):
    pts = [rot(bb[0], bb[1], a), rot(bb[2], bb[1], a), rot(bb[2], bb[3], a), rot(bb[0], bb[3], a)]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return [min(xs), min(ys), max(xs), max(ys)]


def hit(r, s):
    return r[0] < s[2] and r[2] > s[0] and r[1] < s[3] and r[3] > s[1]


def grow(r, g):
    return [r[0] - g, r[1] - g, r[2] + g, r[3] + g]


class Part:
    def __init__(self, f):
        self.f = f
        self.ref = f['ref']
        self.back = f['back']
        self.locked = f['locked']
        self.th = any(p['th'] for p in f['pads'])
        self.cy = f['courtyard']
        self.pkg = f['fpid'].split(':')[-1]
        self.exempt = bool(EXEMPT.search(self.pkg))
        self.pose0 = (f['xy'][0] - OFFSET[0], f['xy'][1] - OFFSET[1], f['angle'])
        self.pose = self.pose0
        self.nets = {p['num']: p['net'] for p in f['pads']}

    def rect(self, pose=None):
        x, y, a = pose or self.pose
        if not self.cy:
            bb = None
            for p in self.f['pads']:
                b = p['bbox']
                bb = b if bb is None else [min(bb[0], b[0]), min(bb[1], b[1]), max(bb[2], b[2]), max(bb[3], b[3])]
            if bb is None:
                return None
            r = rbbox(bb, a)
        else:
            r = rbbox(self.cy, a)
        return [x + r[0], y + r[1], x + r[2], y + r[3]]

    def pads(self, pose=None):
        x, y, a = pose or self.pose
        out = []
        for p in self.f['pads']:
            dx, dy = rot(p['xy'][0], p['xy'][1], a)
            out.append((p['num'], p['net'], (x + dx, y + dy)))
        return out

    def th_rects(self, pose=None):
        x, y, a = pose or self.pose
        out = []
        for p in self.f['pads']:
            if p['th']:
                r = rbbox(p['bbox'], a)
                out.append([x + r[0] - TH_GROW, y + r[1] - TH_GROW, x + r[2] + TH_GROW, y + r[3] + TH_GROW])
        return out

    @property
    def movable(self):
        return not self.locked and not self.th and self.cy is not None


def load_board(extract_path):
    d = json.loads(Path(extract_path).read_text())
    parts = {f['ref']: Part(f) for f in d['footprints'] if f['ref']}
    segs = [LineString([(e['start'][0] - OFFSET[0], e['start'][1] - OFFSET[1]), (e['end'][0] - OFFSET[0], e['end'][1] - OFFSET[1])])
            for e in d['edge_cuts']]
    polys = sorted(polygonize(unary_union(segs)), key=lambda p: -p.area)
    outline = polys[0]
    for h in polys[1:]:
        if outline.contains(h):
            outline = outline.difference(h)
    return d, parts, outline


def load_io():
    io = json.loads((ROOT / IO).read_text())
    return {p['ref']: p for p in io['physical_packages']}


def link_sites(board, resite_path):
    """Placed links of one front board with their geometry (re-site record first), cable and direction."""
    gate = json.loads((ROOT / GATE).read_text())
    rs = {l['id']: l for l in json.loads(Path(resite_path).read_text())['links']}
    out = []
    for l in gate['links']:
        if not l.get('placed') or l['front_board'] != board:
            continue
        r = rs.get(l['id'])
        g = (r or l)['geometry']
        d = r.get('direction', l['direction']) if r else l['direction']
        uf = lc.toward(d, True)
        e, s, zone, margin, ends = l9.bands(g['front_connector'], uf, l9.LEAD_GAP_FRONT)
        hard, beyond = l9.split_zone(zone, uf, g['slot'])
        out.append({'id': l['id'], 'direction': d, 'geometry': g, 'body': g['front_connector'], 'margin': margin, 'hard': hard,
                    'zone': zone, 'beyond': beyond, 'ends': ends, 'cable_length_mm': (r or l)['cable_length_mm'],
                    'resited': bool(r)})
    return out


LINE_HALF = 0.025   # extracted courtyard boxes include half the 0.05 mm line; the link check reads the bare outline
GH_SKIP = set()


def is_gh(p):
    """GH harness headers and jacks named J9xxxxx: fixed (DS-269) and not read by the DS-249 link check."""
    return p.ref.startswith('J9') and (p.pkg.startswith('JST_GH') or p.pkg.startswith('Jack_'))


def seen_skip(parts):
    return {r for r, p in parts.items() if is_gh(p)}


def failures(site, parts):
    """Parts in the way of one front connector, by the DS-249 end check on the rear face."""
    body, margin, zone = [], [], []
    for p in parts.values():
        if not p.back or p.ref in GH_SKIP or p.ref in seen_skip(parts):
            continue
        r = p.rect()
        if r is None:
            continue
        r = grow(r, -LINE_HALF)
        if hit(site['body'], r):
            body.append(p.ref)
        elif hit(site['margin'], r) and not p.exempt:
            margin.append(p.ref)
        if hit(site['hard'], r):
            zone.append(p.ref)
    th = [p.ref for p in parts.values() for t in p.th_rects() if not p.back
          and (hit(site['body'], grow(t, -TH_GROW)))]
    return {'body': sorted(body), 'latch_margin': sorted(margin), 'tail_zone': sorted(set(zone)), 'th_under_body': sorted(set(th))}


def keepouts(sites):
    """Rear-face keep-outs of every link: body (all parts), latch margin (non-exempt parts), hard tail zone (all parts)."""
    allp, nonex = [], []
    for s in sites:
        allp += [s['body'], s['hard']]
        nonex.append(s['margin'])
    return allp, nonex


def sig(net):
    return bool(net) and net not in RAILS and net not in GROUND and not net.startswith('unconnected')


def ownership(parts, io):
    """Owner IC of each passive: its recorded decoupled IC, else the IC with which it shares most signal nets
    (ties: nearest). ICs own themselves."""
    ics = {r: p for r, p in parts.items() if r.startswith('U')}
    net_ics = {}
    for u, p in ics.items():
        for n in set(p.nets.values()):
            if sig(n):
                net_ics.setdefault(n, set()).add(u)
    owner, rule = {}, {}
    for r, p in parts.items():
        if r in ics:
            owner[r], rule[r] = r, 'IC'
            continue
        d = (io.get(r) or {}).get('decouples_ref')
        if d and d in ics:
            owner[r], rule[r] = d, 'decoupling'
            continue
        cnt = {}
        for n in set(p.nets.values()):
            for u in net_ics.get(n, ()):
                cnt[u] = cnt.get(u, 0) + 1
        if cnt:
            c0 = ((lambda r_: ((r_[0] + r_[2]) / 2, (r_[1] + r_[3]) / 2))(p.rect())) if p.rect() else p.pose[:2]
            best = sorted(cnt, key=lambda u: (-cnt[u], math.dist(c0, ics[u].pose[:2]), u))[0]
            owner[r], rule[r] = best, 'shared signal net'
        else:
            owner[r], rule[r] = None, 'no IC'
    return owner, rule


def write(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, indent=1, sort_keys=False) + '\n')


def rule_boxes(path):
    """Rear-face rule areas that keep a footprint out: those that disallow footprints and those named as keep-outs
    (pcbgen ...:keepout:..., which the board's custom rules use), in the panel frame."""
    d = json.loads(Path(path).read_text())['rule_areas']
    out = []
    for r in d:
        if 'B.Cu' in r['layers'] and (r['no_footprints'] or ':keepout:' in r['name']):
            b = r['box']
            out.append([b[0] - OFFSET[0], b[1] - OFFSET[1], b[2] - OFFSET[0], b[3] - OFFSET[1]])
    return out
