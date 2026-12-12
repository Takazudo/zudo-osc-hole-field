"""Run 2c driver (DS-245): face moves to 0.95 usable fill, up to three plan rounds, then the edge-overlap allowance.

Order as DS-245: (1) U6101 is fixed by hand in k_rows (HAND_FIXED); (2) bands on supply-pin sides only, sized to the
bypass parts and released once placed (k_rows BAND_SPEC); (3) the run 2 hand layout re-cut from measured need plus 5 %,
whole functions moved to the front until the rear is at or below 0.95 usable fill, channels 3 mm aim and 2 mm minimum;
(4) only after three rounds, an IC may cross its own rectangle edge by at most 1.5 mm (at most 15 ICs).
Usage: run2c.py OUTDIR   (host Python; writes only under OUTDIR)
"""
import copy
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter, minimum_filter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PY = sys.executable
EXTRACT = ROOT / '.circuit-cache/mc04-k-replace/k-before.json'
FILL_MAX = 0.95          # DS-245 (3), ASSUMED designer allowance
FILL_STOP = 1.00
CH_AIM, CH_MIN = 3.0, 2.0
USABLE_MM = 8.0          # as draft_plan2.py


def env(moves, overlap=False):
    e = dict(os.environ, KR_RUN2C='1', PYTHONDONTWRITEBYTECODE='1', KR_MOVE=','.join(moves))
    e.pop('KR_RUN2', None)
    e.pop('KR_RUN2B', None)
    if overlap:
        e['KR_OVERLAP'] = '1'
    else:
        e.pop('KR_OVERLAP', None)
    return e


def run(args, e):
    return subprocess.run([PY, '-u'] + [str(a) for a in args], env=e, capture_output=True, text=True, cwd=ROOT)


def usable_free(moves):
    """Usable free area per face (free raster opened by an 8 mm square), with U6101 fixed."""
    os.environ.update(env(moves))
    sys.path.insert(0, str(HERE))
    import k_rows as K
    c = K.setup(EXTRACT, K.HERE / K.RESITE)
    k = int(round(USABLE_MM / K.RES))
    out = {}
    for face in 'FB':
        free = (~c['base'][face]).astype(np.uint8)
        op = maximum_filter(minimum_filter(free, size=k, mode='constant', cval=0), size=k, mode='constant', cval=0) > 0
        out[face] = float(op.sum()) * K.RES * K.RES
    return out


def inputs(moves, d):
    r = run([HERE / 'plan_map.py', EXTRACT, d], env(moves))
    if r.returncode:
        raise SystemExit(r.stderr[-2000:])
    return json.loads((Path(d) / 'plan-inputs.json').read_text())


def need_by_face(inp):
    t = {'F': 0.0, 'B': 0.0}
    for f in inp['functions']:
        t[f['face']] += f['need_with_bands_mm2']
    return t


def nodes(layout, face):
    """(parent, item) for every function name in the face's tree."""
    out = []

    def walk(node):
        for it in node['functions']:
            if isinstance(it, str):
                out.append((node, it))
            else:
                walk(it)
    for band in layout['faces'][face]:
        walk(band)
    return out


def prune_and_add(layout, inp, edits):
    need = {(f['function'], f['face']): f['need_with_bands_mm2'] for f in inp['functions']}
    for face in 'FB':
        def prune(node):
            keep = []
            for it in node['functions']:
                if isinstance(it, str):
                    if need.get((it, face), 0.0) > 0:
                        keep.append(it)
                    else:
                        edits.append({'edit': f'{it} removed from the {face} layout', 'why': 'no part of it left on that face'})
                else:
                    prune(it)
                    if it['functions']:
                        keep.append(it)
            node['functions'] = keep
        for band in layout['faces'][face]:
            prune(band)
        layout['faces'][face] = [b for b in layout['faces'][face] if b['functions']]
        have = {fn for _, fn in nodes(layout, face)}
        for (fn, fc), v in sorted(need.items()):
            if fc == face and v > 0 and fn not in have and (fn, fc) not in {tuple(x) for x in layout.get('no_area', [])}:
                # a function moved to this face goes beside the function on it whose parts sit nearest today
                cen = {(f['function'], f['face']): f['today_centroid'] for f in inp['functions']}
                src = cen.get((fn, 'B' if face == 'F' else 'F'), cen[(fn, fc)])
                near = min(nodes(layout, face), key=lambda pi: ((cen.get((pi[1], face), [1e9, 1e9])[0] - src[0]) ** 2
                                                                + (cen.get((pi[1], face), [1e9, 1e9])[1] - src[1]) ** 2))
                near[0]['functions'].append(fn)
                have.add(fn)
                edits.append({'edit': f'{fn} added to the {face} layout beside {near[1]}', 'why': 'whole function moved to this face'})


def set_weight(layout, face, fn, factor):
    for parent, it in nodes(layout, face):
        if it == fn:
            w = parent.setdefault('weights', {})
            w[fn] = round(w.get(fn, 1.0) * factor, 3)
            return


def band_of(layout, face, fn):
    for band in layout['faces'][face]:
        for parent, it in nodes({'faces': {face: [band]}}, face):
            if it == fn:
                return band
    return None


def draft(layout, inp_path, d, tag):
    lp = Path(d) / f'layout-{tag}.json'
    lp.write_text(json.dumps(layout, indent=1) + '\n')
    out = Path(d) / f'area-plan-{tag}.json'
    r = run([HERE / 'draft_plan2.py', lp, inp_path, out, Path(d) / f'plan-{tag}.png'], env([]))
    if r.returncode:
        raise SystemExit(r.stderr[-2000:])
    return json.loads(out.read_text())


def fix_short_sides(layout, inp_path, d, tag, moves, edits):
    for it in range(6):
        plan = draft(layout, inp_path, d, tag)
        probs = plan.get('problems', [])
        if not probs:
            return plan
        for p in probs:
            fn, face = p.split()[0], p.split()[1]
            set_weight(layout, face, fn, 1.2)
            edits.append({'edit': f'{fn} {face} weight x1.2', 'why': p})
    return plan


def main(outdir):
    od = Path(outdir)
    od.mkdir(parents=True, exist_ok=True)
    log = {'rounds': [], 'face_moves': [], 'edits': [], 'channels_narrowed': []}
    moves = []
    # run 2d (KR_RUN2D, DS-250): the same hand layout with the four bands that border the cut-out re-cut to it
    # run 2f (KR_RUN2F with KR_RUN2E, DS-262): the run 2e hand layout after the one re-balance pass
    base_layout = json.loads((HERE / ('area-plan-run2f-layout.json' if os.environ.get('KR_RUN2F') and os.environ.get('KR_RUN2E') else
                                      'area-plan-run2e-layout.json' if os.environ.get('KR_RUN2E') else 'area-plan-run2d-layout.json'
                                      if os.environ.get('KR_RUN2D') else 'area-plan-run2-layout.json')).read_text())
    # run 2d records: KR_RUN2D_LAYOUT names another run 2d hand layout in this folder (the third pass,
    # area-plan-run2d-third-layout.json); unset, the candidate layout is read
    if os.environ.get('KR_RUN2D') and os.environ.get('KR_RUN2D_LAYOUT') and not os.environ.get('KR_RUN2E'):
        base_layout = json.loads((HERE / os.environ['KR_RUN2D_LAYOUT']).read_text())
    # DS-254: a hand layout may record the whole-function face moves as a hand decision ('hand_face_moves'), like the
    # hand placements U6101 and U219; the automatic rule below is then not run

    def fill_of(mv, tag):
        """Usable fill per face as in the run 2b STOP: need with bands plus 5 % over the usable free area of the
        function rectangles (channels taken out), for the run 2 hand layout pruned to the faces after the moves."""
        inp_ = inputs(mv, od / f'map-{tag}')
        lay = copy.deepcopy(base_layout)
        prune_and_add(lay, inp_, [])
        plan_ = draft(lay, od / f'map-{tag}' / 'plan-inputs.json', od, f'fill-{tag}')
        nb_ = {'F': 0.0, 'B': 0.0}
        uf_ = {'F': 0.0, 'B': 0.0}
        for a in plan_['functions']:
            nb_[a['face']] += a['need_mm2']
            uf_[a['face']] += a['free_mm2']
        return inp_, nb_, uf_

    inp, nb, uf = fill_of(moves, '0')
    log['usable_free_mm2'] = {f: round(v, 1) for f, v in uf.items()}
    log['fill_before_moves'] = {f: round(nb[f] / uf[f], 4) for f in 'FB'}
    # (3) whole functions to the front until the rear is at or below 0.95: each step tries every rear function and takes the
    # move that lowers the higher of the two face fills most, never letting the front pass 1.00; it ends when no move helps
    hand = base_layout.get('hand_face_moves')
    if hand:
        moves = list(hand['moves'])
        inp, nb, uf = fill_of(moves, str(len(moves)))
        log['face_moves'].append({'hand_decision': hand['decision'], 'moves': moves, 'fill_after': {f: round(nb[f] / uf[f], 4) for f in 'FB'}})
    while nb['B'] / uf['B'] > FILL_MAX and not hand:
        nf = {(f['function'], f['face']): f['need_with_bands_mm2'] for f in inp['functions']}
        cands = sorted({fn for (fn, fc) in nf if fc == 'B' and fn not in moves and nf[(fn, 'B')] > 0})
        cur = max(nb[f] / uf[f] for f in 'FB')
        best = None
        for fn in cands:
            trial = moves + [fn]
            inp2, nb2, uf2 = fill_of(trial, 'try')
            fl = {f: round(nb2[f] / uf2[f], 4) for f in 'FB'}
            if fl['F'] > FILL_STOP:
                log['face_moves'].append({'function': fn, 'refused': 'front would exceed 1.00', 'fill_would_be': fl})
                continue
            if max(fl.values()) < cur and (best is None or max(fl.values()) < best[0]):
                best = (max(fl.values()), fn, trial, inp2, nb2, uf2)
        if best is None:
            log['face_moves'].append({'note': 'no further whole-function move lowers the higher face fill',
                                      'fill': {f: round(nb[f] / uf[f], 4) for f in 'FB'}})
            break
        _, fn, moves, inp, nb, uf = best
        fill_of(moves, str(len(moves)))
        log['face_moves'].append({'function': fn, 'fill_after': {f: round(nb[f] / uf[f], 4) for f in 'FB'}})
    fill = {f: round(nb[f] / uf[f], 4) for f in 'FB'}
    log['moves'] = moves
    log['fill_after_moves'] = fill
    log['usable_free_after_moves_mm2'] = {f: round(v, 1) for f, v in uf.items()}
    inp_path = od / f'map-{len(moves)}' / 'plan-inputs.json'
    if any(v > FILL_STOP for v in fill.values()):
        log['stop'] = {'reason': 'a face above 1.00 after the band correction and the face moves (DS-245)', 'fill': fill,
                       'need_mm2': nb, 'usable_free_mm2': uf}
        (od / 'run2c-log.json').write_text(json.dumps(log, indent=1) + '\n')
        return 3
    layout = copy.deepcopy(base_layout)
    layout['edits'] = []
    layout['note'] = 'Run 2c (DS-245): the run 2 hand layout re-cut from measured need plus 5 %, after the face moves.'
    prune_and_add(layout, inp, log['edits'])
    last = None
    for rnd in (1, 2, 3, 4):
        overlap = rnd == 4
        tag = f'r{min(rnd, 3)}'
        plan = fix_short_sides(layout, inp_path, od, tag, moves, log['edits']) if rnd < 4 else last['plan']
        rd = od / (f'round{rnd}' if rnd < 4 else 'round3-overlap')
        rd.mkdir(exist_ok=True)
        r = run([HERE / 'k_rows.py', '--run2', EXTRACT, rd, od / f'area-plan-{tag}.json'], env(moves, overlap))
        stop = json.loads((rd / 'stop.json').read_text()) if r.returncode == 3 and (rd / 'stop.json').exists() else None
        info = {'round': rnd if rnd < 4 else '3 with edge overlap', 'plan': str(od / f'area-plan-{tag}.json'),
                'out': str(rd), 'stop': stop, 'returncode': r.returncode}
        if r.returncode not in (0, 3):
            info['stderr'] = r.stderr[-3000:]
        log['rounds'].append(info)
        last = {'plan': plan, 'stop': stop, 'dir': rd, 'tag': tag}
        if r.returncode == 0:
            log['result_dir'] = str(rd)
            log['plan_file'] = str(od / f'area-plan-{tag}.json')
            break
        if not stop or 'ics' not in stop:
            log['stop'] = {'reason': 'placer stopped', 'detail': stop, 'stderr': r.stderr[-3000:]}
            break
        if rnd == 4:
            break
        if rnd < 3:
            # a plan round: each function with an IC short of room grows by 8 % per IC; in round 3 its band also
            # narrows its channels to the 2 mm minimum
            cnt = {}
            for x in stop['ics']:
                cnt[(x['function'], x['face'])] = cnt.get((x['function'], x['face']), 0) + 1
            for (fn, face), n in sorted(cnt.items()):
                set_weight(layout, face, fn, 1 + 0.08 * n)
                log['edits'].append({'edit': f'{fn} {face} weight x{1 + 0.08 * n:.2f} (round {rnd + 1})',
                                     'why': f'{n} IC(s) without room in round {rnd}'})
                if rnd == 2:
                    band = band_of(layout, face, fn)
                    if band is not None and band.get('channel_mm', CH_AIM) > CH_MIN:
                        band['channel_mm'] = CH_MIN
                        log['channels_narrowed'].append({'band': band['name'], 'face': face, 'from_mm': CH_AIM,
                                                         'to_mm': CH_MIN, 'why': f'{fn} short of room in round 2'})
    if 'result_dir' not in log and 'stop' not in log:
        st = last['stop']
        ap = {(a['function'], a['face']): a for a in last['plan']['functions']}
        per_fn = {}
        for x in st['ics']:
            a = ap.get((x['function'], x['face']))
            k = f"{x['function']} {x['face']}"
            per_fn.setdefault(k, {'ics': [], 'need_with_bands_mm2': a['need_mm2'] if a else None,
                                  'usable_free_mm2': a['free_mm2'] if a else None})
            per_fn[k]['ics'].append(x['ic'])
        for k, v in per_fn.items():
            if v['need_with_bands_mm2'] is not None:
                v['shortfall_mm2'] = round(max(0.0, v['need_with_bands_mm2'] - v['usable_free_mm2']), 1)
        log['stop'] = {'reason': 'a part unplaced after three plan rounds and the edge-overlap allowance (DS-245)',
                       'per_function': per_fn, 'per_face_fill': fill, 'per_face_need_mm2': nb, 'per_face_usable_free_mm2': uf}
    (od / 'run2c-log.json').write_text(json.dumps(log, indent=1) + '\n')
    (od / 'layout-final.json').write_text(json.dumps(layout, indent=1) + '\n')
    return 0 if 'result_dir' in log else 3


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
