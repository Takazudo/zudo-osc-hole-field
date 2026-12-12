"""JR relief analysis (DS-314), measure 6: the via-site census of one bare board with trial Default vias. Host python.

Usage: sizes_census.py CENSUS_DIR KEY ORACLE.json KICAD_PRO KICAD_DRU CENSUS_PINS.json OUT.json [JOBS]
CENSUS_DIR is scripts/stack/studies/via_site_census (its via_legality module is used as it is). ORACLE.json is that
study's census_oracle.py record of the seeded bare copy; CENSUS_PINS.json its retained per-pin record of the same board.
For each Default via (0.6/0.3, 0.5/0.25 and 0.45/0.20 mm; Rails and Ground unchanged) the census's free and greedy
site counts at 1.0, 2.0 and 3.0 mm, with the census's own set, order, search and rules. Only the Default class's via
diameter and drill are replaced in the rules read from the board's .kicad_pro. At 0.6/0.3 mm every pin's free and
greedy result must equal the retained census record, or the script stops. Unvalidated draft tooling.
"""
import json
import multiprocessing as mp
import sys
from pathlib import Path

SIZES = ((0.6, 0.3), (0.5, 0.25), (0.45, 0.20))
REACHES = (1.0, 2.0, 3.0)
_G = {}


def key(r):
    return f'{r:.1f}'


def _free(idx):
    s = _G['site']
    return [(i, s.free(_G['pins'][i], REACHES)[0]) for i in idx]


def _greedy(reach):
    return reach, [g['placed'] for g in _G['site'].greedy(_G['pins'], reach)]


def main(census_dir, bkey, oracle_p, pro_p, dru_p, cpins_p, out_p, jobs='4'):
    sys.path.insert(0, str(Path(census_dir).resolve()))
    import via_legality as V
    jobs = int(jobs)
    dump = json.loads(Path(oracle_p).read_text())
    census = json.loads(Path(cpins_p).read_text())
    if census['board_sha256'] != dump['board_sha256']:
        raise SystemExit('STOP: census record and oracle record are of different boards')
    out = {'board': bkey, 'board_sha256': dump['board_sha256'], 'sizes': {}}
    base = None
    for vd, dr in SIZES:
        rules = V.Rules.load(pro_p, dru_p)
        d0 = dict(rules.classes['Default'])
        rules.classes['Default'] = {**d0, 'via_diameter_mm': vd, 'via_drill_mm': dr}
        site = V.Site(dump, rules)
        pins = site.set_pins()[1]
        _G['site'], _G['pins'] = site, pins
        n = len(pins)
        chunks = [list(range(i, n, jobs * 8)) for i in range(jobs * 8)]
        with mp.get_context('fork').Pool(jobs) as pool:
            free = {}
            for part in pool.map(_free, chunks):
                for i, best in part:
                    free[i] = best
            greedy = dict(pool.map(_greedy, REACHES))
        names = [f"{p['ref']}.{p['pad']}" for p in pins]
        cls = [site.cls(p['net'])[0] for p in pins]
        per = {key(r): {'free': [free[i] is not None and free[i][0] <= r + 1e-9 for i in range(n)], 'greedy': greedy[r]} for r in REACHES}
        res = {'default_class_as_read': d0, 'set_size': n, 'default_pins': sum(c == 'Default' for c in cls),
               'free': {key(r): sum(per[key(r)]['free']) for r in REACHES}, 'greedy': {key(r): sum(per[key(r)]['greedy']) for r in REACHES}}
        if (vd, dr) == (0.6, 0.3):
            if [r['pin'] for r in census['pins']] != names:
                raise SystemExit('STOP: the set differs from the census record')
            for r in REACHES:
                cf = [x['free'][key(r)]['site'] for x in census['pins']]
                cg = [x['greedy'][key(r)]['placed'] for x in census['pins']]
                if cf != per[key(r)]['free'] or cg != per[key(r)]['greedy']:
                    raise SystemExit(f'STOP: 0.6/0.3 mm differs from the census record at {r} mm')
            if abs(d0['via_diameter_mm'] - 0.6) > 1e-9 or abs(d0['via_drill_mm'] - 0.3) > 1e-9:
                raise SystemExit('STOP: the board Default via is not 0.6/0.3 mm')
            res['equals_census_record'] = True
            base = per
        else:
            res['freed_against_0.6/0.3'] = {k: sum(1 for a, b in zip(base[k]['free'], per[k]['free']) if b and not a) for k in per}
            res['lost_against_0.6/0.3'] = {k: sum(1 for a, b in zip(base[k]['free'], per[k]['free']) if a and not b) for k in per}
            res['greedy_freed_against_0.6/0.3'] = {k: sum(1 for a, b in zip(base[k]['greedy'], per[k]['greedy']) if b and not a) for k in per}
            res['greedy_lost_against_0.6/0.3'] = {k: sum(1 for a, b in zip(base[k]['greedy'], per[k]['greedy']) if a and not b) for k in per}
        res['pins_no_free_site_3.0'] = [names[i] for i in range(n) if not per['3.0']['free'][i]]
        out['sizes'][f'{vd}/{dr}'] = res
        print(bkey, f'{vd}/{dr}', 'free', [res['free'][key(r)] for r in REACHES], 'greedy', [res['greedy'][key(r)] for r in REACHES], flush=True)
    Path(out_p).write_text(json.dumps(out, sort_keys=True) + '\n')


if __name__ == '__main__':
    main(*sys.argv[1:])
