"""Addendum 11 T6 preparation (DS-385, DS-389, DS-391): ST-08 and ST-03 on the applied sleeve holes, and the
corner-strain convergence study of the four-sleeve set, run against any tree (`--root`, default this tree).

The screens are the T1 ones (scripts/stack/studies/a11_site_plan/fixings_plan.py of the TARGET tree, so the target's
own ST-08 parameters and boards are used); nothing is re-implemented. Differences from T1:
- sleeve positions are read from the applied hole footprints `MH_<board>-<sleeve id>` on the target boards, not from
  the ruled list, and each sleeve's own holes are excluded from its keep-out hits (they are the fixing itself);
- posts come from the target's fixing-sites.json (the applied post lands).
Study and measurement only: no tracked board, pose, definition or partition is written (DS-391).
Courtyard level; paper figures on ASSUMED models; unvalidated drafts.
"""
import argparse
import hashlib
import importlib
import json
import math
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]

SLEEVES = ('SLV-R1', 'SLV-U2', 'SLV-L1', 'SLV-L2')   # DS-385 accepted set
HOLE_BOARDS = ('K', 'JL', 'JR', 'P')
GRIDS_MM = (0.5, 0.25)                               # DS-385: corner strain at 0.5 and 0.25 mm grids
GROWTH_LIMIT = 0.10                                  # DS-385: growth over 10 % (ASSUMED) returns for a ruling
COINCIDE_MM = 0.001
REFERENCE_05 = {'strain_microstrain': 423.1, 'max_movement_mm': 0.919, 'at': [98.0, 118.5],
                'source': 'scripts/stack/studies/a11_site_plan/site-plan.json sleeves.sets[2].st03 (T1, DS-385)'}


def load_target(root):
    """Import the target tree's T1 screens (its own fixings, geometry, mechanics and power-post modules)."""
    root = Path(root).resolve()
    for name in ('fixings_plan', 'fixings', 'power_posts', 'stackgeom', 'stack_mechanics', 'stack_mechanics_a5',
                 'stack_mechanics_a6', 'stack_mechanics_a3'):
        sys.modules.pop(name, None)
    sys.path.insert(0, str(root / 'scripts/stack/studies/a11_site_plan'))
    return importlib.import_module('fixings_plan')


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def commit_of(root):
    try:
        return subprocess.run(['git', '-C', str(root), 'rev-parse', 'HEAD'], capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def applied_holes(scr):
    """{sleeve id: {board: [x, y]}} from the hole footprints `MH_<board>-<sleeve id>` on the target boards."""
    out = {}
    for b, fps in scr.inp['boards'].items():
        for f in fps:
            ref = f['ref']
            for sid in SLEEVES:
                if ref == 'MH_%s-%s' % (b, sid):
                    out.setdefault(sid, {})[b] = [round(float(v), 3) for v in f['origin']]
    return out


def hole_table(holes, sites):
    """Per sleeve: the applied holes, whether they coincide across boards, and the difference to fixing-sites.json.
    A board crossed through a DS-76 access hole (fixing-sites.json access_holes) needs no sleeve hole of its own; the
    access hole is reported by access_table()."""
    rows = []
    listed = {f['id']: f for f in sites['fixings']}
    access = {(a['for'], a['board']) for a in sites.get('access_holes', [])}
    for sid in SLEEVES:
        h = holes.get(sid, {})
        pts = list(h.values())
        coincide = bool(pts) and all(math.dist(p, pts[0]) <= COINCIDE_MM for p in pts)
        lst = listed.get(sid)
        want = sorted(b for b in lst['boards'] if (sid, b) not in access) if lst else None
        rows.append({'id': sid, 'holes': h, 'boards_with_hole': sorted(h), 'boards_needing_a_hole': want,
                     'boards_by_access_hole': sorted(b for b in (lst['boards'] if lst else []) if (sid, b) in access),
                     'all_boards_have_a_hole': want is not None and sorted(h) == want,
                     'holes_coincide': coincide, 'xy': pts[0] if coincide else None,
                     'listed_xy': lst['xy'] if lst else None,
                     'listed_minus_applied_mm': (round(math.dist(lst['xy'], pts[0]), 3) if lst and coincide else None)})
    return rows


def access_table(root, sites):
    """DS-76 access holes of fixing-sites.json against the target board definitions' mounting_holes and board files
    (a footprint or circle at the centre is looked for by reference `MH_<board>-<id>`)."""
    import fixings as fx
    rows = []
    for a in sites.get('access_holes', []):
        bid = {'EL': 'osc-stage-optical', 'P': 'osc-control', 'K': 'osc-core', 'JL': 'osc-jack-left',
               'JR': 'osc-jack-right'}[a['board']]
        d = json.loads((Path(root) / ('design/boards/%s.json' % bid)).read_text())
        in_def = [m for m in d.get('mounting_holes', []) if math.dist(m['center'], a['xy']) <= COINCIDE_MM]
        board_text = (Path(root) / fx.sg.BOARD_FILES[a['board']]).read_text()
        ref = 'MH_%s-%s' % (a['board'], a['id'][len(a['board']) + 1:] if a['id'].startswith(a['board'] + '-') else a['id'])
        rows.append({'id': a['id'], 'board': a['board'], 'for': a['for'], 'xy': a['xy'], 'diameter_mm': a['diameter_mm'],
                     'in_definition': [m['id'] for m in in_def], 'reference_looked_for': ref,
                     'in_board': ('"Reference" "%s"' % ref) in board_text,
                     'applied': bool(in_def) and ('"Reference" "%s"' % ref) in board_text})
    return rows


def posts_from_sites(fp, scr, sites):
    return [fp.post_entry(f['id'], f['xy'], f.get('front_xy', f['xy']), f['front_board'], scr)
            for f in sites['fixings'] if f['kind'] == 'post' and f.get('active', True)]


def st08_applied(fp, scr, posts, table, gate=None):
    """ST-08 screens (fixings_plan.sleeve_point) at each applied hole, its own MH holes excluded."""
    rows = []
    members = [(r['id'], tuple(r['xy']), next(f for f in fp_sites(scr) if f['id'] == r['id'])['front_board'])
               for r in table if r['xy'] is not None]
    original = scr.point
    for i, (sid, xy, front) in enumerate(members):
        own = {'MH_%s-%s' % (b, sid) for b in scr.inp['boards']}
        others = posts + [{'id': j, 'xy': list(x2), 'keepout_radius_mm': {b: scr.radius(b) for b in fp.fx.pierced(list(x2), f2, scr.ol)}}
                          for k, (j, x2, f2) in enumerate(members) if k != i]
        scr.point = lambda *a, _own=own, **k: original(*a, own_refs=tuple(_own) + tuple(k.pop('own_refs', ())), **k)
        try:
            rows.append(fp.sleeve_point(scr, sid, xy, front, others, gate))
        finally:
            scr.point = original
    return rows


def fp_sites(scr):
    return scr.stored['fixings']


def corner_strain(fp, mech, fixings_xy, grids=GRIDS_MM, attempt=GRIDS_MM):
    """DS-385 convergence: ST-03's strain figure and movement on each covering grid with the same fixings. A grid
    not in `attempt`, or one whose model cannot be built, is NOT RUN with its reason."""
    c, a, a6 = mech
    pts = tuple((n, tuple(xy)) for n, xy in a.p['check_points_xy'].items())
    rows = []
    for step in grids:
        row = {'grid_mm': step}
        if step not in attempt:
            row.update({'status': 'NOT RUN', 'reason': 'not requested on this run (--grid)'})
            rows.append(row)
            continue
        try:
            m = a6.movement_for(a.outline, step, tuple(tuple(map(float, p)) for p in fixings_xy), a.bending, False,
                                a.a3.weight_pressure(a.hg), a.a5.t, pts, a.post_rows('ruled'))
        except (MemoryError, SystemError, RuntimeError) as e:
            row.update({'status': 'NOT RUN', 'reason': '%s: %s' % (type(e).__name__, e)})
            rows.append(row)
            continue
        row.update({'status': 'RUN', 'nodes': m['nodes'], 'grid_covers_outline': m['covers'],
                    'strain_microstrain': round(m['strain']['eps'] * 1e6, 1), 'strain_at': m['strain']['at'],
                    'strain_at_fixing_node': m['strain']['pinned'], 'max_movement_mm': round(m['max']['w'], 3),
                    'movement_at': m['max']['at']})
        rows.append(row)
    return {'rows': rows, **growth_verdict(rows)}


def growth_verdict(rows):
    """DS-385: growth of the strain figure from the 0.5 to the 0.25 mm grid; over 10 % (ASSUMED) returns for a ruling
    on an inner corner radius. Without both figures the verdict is NOT RUN."""
    by = {r['grid_mm']: r for r in rows}
    a, b = by.get(0.5), by.get(0.25)
    if not (a and b and a.get('status') == 'RUN' and b.get('status') == 'RUN'):
        return {'growth': None, 'limit': GROWTH_LIMIT, 'verdict': 'NOT RUN',
                'returns_for_ruling': None, 'why': 'both the 0.5 and the 0.25 mm figures are needed'}
    g = (b['strain_microstrain'] - a['strain_microstrain']) / a['strain_microstrain']
    over = g > GROWTH_LIMIT
    return {'growth': round(g, 4), 'limit': GROWTH_LIMIT, 'verdict': 'RETURNS' if over else 'WITHIN',
            'returns_for_ruling': 'DS-385: inner corner radius at %s' % (b['strain_at'],) if over else None,
            'why': 'growth %.1f %% against %.0f %% (ASSUMED)' % (100 * g, 100 * GROWTH_LIMIT)}


def outline_check(scr, mech):
    """The mechanics K outline (stackups.json a6 k_outline) against the target's K outline used by the screens."""
    _, a, _ = mech
    mo = [list(map(float, v)) for v in a.outline]
    bo = [list(map(float, v)) for v in scr.ol['K']]
    same = sorted(map(tuple, mo)) == sorted(map(tuple, bo))
    return {'mechanics_k_outline': mo, 'screens_k_outline': bo, 'same_vertex_set': same}


def run(root, grids_attempt=(0.5,)):
    fp = load_target(root)
    scr = fp.Screens(root)
    sites = scr.stored
    holes = applied_holes(scr)
    table = hole_table(holes, sites)
    posts = posts_from_sites(fp, scr, sites)
    st08 = st08_applied(fp, scr, posts, table, None)
    mech = fp.mechanics()
    complete = all(r['xy'] is not None and r['all_boards_have_a_hole'] for r in table)
    access = access_table(root, sites)
    fixings_xy = [p['xy'] for p in posts] + [r['xy'] for r in st08]
    st03 = fp.st03(mech, fixings_xy, st08) if complete else None
    conv = corner_strain(fp, mech, fixings_xy, attempt=tuple(grids_attempt)) if complete else None
    rel = lambda p: Path(p).relative_to(Path(root).resolve()).as_posix()  # noqa: E731
    inputs = [fp.fx.SITES_JSON] + [Path(root) / fp.sg.BOARD_FILES[b] for b in HOLE_BOARDS]
    return {
        'task': 'Addendum 11 T6 preparation: ST-08 and ST-03 on the applied sleeve holes; corner-strain convergence (DS-385)',
        'status': 'STUDY RECORD on unvalidated drafts; courtyard-level screens; paper figures on ASSUMED models; nothing adopted',
        'target': {'commit': commit_of(root), 'inputs_sha256': {rel(p): sha(p) for p in inputs}},
        'holes': table,
        'holes_complete': complete,
        'access_holes': access,
        'link_fields': 'NOT RUN: link-field clearance is the T1 links gate (site_plan.py); not loaded by this preparation',
        'st08': {'sleeves': st08, 'passed': complete and all(r['st08_passed'] for r in st08),
                 'note': 'each sleeve excludes only its own MH holes; posts from fixing-sites.json'},
        'st03': st03,
        'outline': outline_check(scr, mech),
        'convergence': conv,
        'reference_0_5_mm': REFERENCE_05,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--root', default=str(ROOT))
    ap.add_argument('--grid', type=float, action='append', help='grids to attempt (default 0.5); 0.25 needs >15 GB')
    ap.add_argument('--out')
    a = ap.parse_args(argv)
    rec = run(a.root, tuple(a.grid or (0.5,)))
    text = json.dumps(rec, indent=1, sort_keys=False) + '\n'
    if a.out:
        Path(a.out).write_text(text)
    else:
        sys.stdout.write(text)


if __name__ == '__main__':
    main()
