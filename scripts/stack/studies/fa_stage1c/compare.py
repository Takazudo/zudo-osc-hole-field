#!/usr/bin/env python3
"""FA1 structure and FA1p pads: compare the oracle extract of each FA board with its target, item for item.

  compare.py RUN_EXTRACT.json TARGET_EXTRACT.json [--tol MM]

Boards pair by file name. FA1: footprint set, library ids, pad nets, Edge.Cuts items, layer table. FA1p: every
pad centre, angle and layer set. Positions agree within --tol (default 0.0005 mm). Prints a JSON report.
"""
import json
import sys
from pathlib import Path


def close(a, b, tol):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def angle_eq(a, b):
    return abs(((a - b) + 180) % 360 - 180) < 1e-3


def edges_eq(a, b, tol):
    if len(a) != len(b):
        return False
    rest = list(b)
    for e in a:
        for i, f in enumerate(rest):
            if e[0] == f[0] and close(sum((x if isinstance(x, list) else [x] for x in e[1:]), []),
                                       sum((x if isinstance(x, list) else [x] for x in f[1:]), []), tol):
                del rest[i]
                break
        else:
            return False
    return True


def compare_board(run, tgt, tol):
    rf, tf = run['footprints'], tgt['footprints']
    out = {'only_run': sorted(set(rf) - set(tf)), 'only_target': sorted(set(tf) - set(rf)),
           'fpid': [], 'pad_set': [], 'pad_net': [], 'pad_xy': [], 'pad_angle': [], 'pad_layers': [],
           'fp_pose': []}
    for ref in sorted(set(rf) & set(tf)):
        a, b = rf[ref], tf[ref]
        if a['fpid'] != b['fpid']:
            out['fpid'].append([ref, a['fpid'], b['fpid']])
        if not (close(a['xy'], b['xy'], tol) and angle_eq(a['angle'], b['angle']) and a['layer'] == b['layer']):
            out['fp_pose'].append([ref, [a['xy'], a['angle'], a['layer']], [b['xy'], b['angle'], b['layer']]])
        pa = [(p['number'], p) for p in a['pads']]
        pb = [(p['number'], p) for p in b['pads']]
        if [n for n, _ in pa] != [n for n, _ in pb]:
            out['pad_set'].append([ref, [n for n, _ in pa], [n for n, _ in pb]])
            continue
        for (n, p), (_, q) in zip(pa, pb):
            if p['net'] != q['net']:
                out['pad_net'].append([ref, n, p['net'], q['net']])
            if not close(p['xy'], q['xy'], tol):
                out['pad_xy'].append([ref, n, p['xy'], q['xy']])
            if not angle_eq(p['angle'], q['angle']):
                out['pad_angle'].append([ref, n, p['angle'], q['angle']])
            if p['layers'] != q['layers']:
                out['pad_layers'].append([ref, n, p['layers'], q['layers']])
    out['edges_equal'] = edges_eq(run['edges'], tgt['edges'], tol)
    out['edges'] = {'run': len(run['edges']), 'target': len(tgt['edges'])}
    out['layers_equal'] = run['layers'] == tgt['layers']
    if not out['layers_equal']:
        out['layers'] = {'run': run['layers'], 'target': tgt['layers']}
    out['copper'] = {'run': {k: (v if k != 'zones' else len(v)) for k, v in run['copper'].items()},
                     'target': {k: (v if k != 'zones' else len(v)) for k, v in tgt['copper'].items()},
                     'zone_names_only_run': sorted(set(run['copper']['zones']) - set(tgt['copper']['zones'])),
                     'zone_names_only_target': sorted(set(tgt['copper']['zones']) - set(run['copper']['zones']))}
    keys = ('only_run', 'only_target', 'fpid', 'pad_set', 'pad_net')
    out['FA1'] = not any(out[k] for k in keys) and out['edges_equal'] and out['layers_equal']
    out['FA1p'] = not any(out[k] for k in ('pad_xy', 'pad_angle', 'pad_layers', 'pad_set')) and not out['only_run'] \
        and not out['only_target']
    out['counts'] = {k: len(out[k]) for k in keys + ('pad_xy', 'pad_angle', 'pad_layers', 'fp_pose')}
    return out


def main(argv):
    tol = float(argv[argv.index('--tol') + 1]) if '--tol' in argv else 0.0005
    run, tgt = json.loads(Path(argv[0]).read_text()), json.loads(Path(argv[1]).read_text())
    by = lambda d: {Path(p).name: v for p, v in d.items()}
    run, tgt = by(run), by(tgt)
    # review of e1b21029 item C: a run board without a target, or a target without a run board, is a failure,
    # never a silent skip
    missing, unrun = sorted(set(run) - set(tgt)), sorted(set(tgt) - set(run))
    if missing:
        print('compare.py: run boards without a target: %s' % ', '.join(missing), file=sys.stderr)
    if unrun:
        print('compare.py: target boards without a run board: %s' % ', '.join(unrun), file=sys.stderr)
    if missing or unrun:
        return 2
    report = {name: compare_board(run[name], tgt[name], tol) for name in sorted(run)}
    print(json.dumps(report, indent=1, sort_keys=True))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
