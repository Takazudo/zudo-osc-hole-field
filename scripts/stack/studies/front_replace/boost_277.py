"""Quota factors for the next DS-277 plan round: a function whose parts spilled or stayed unplaced in this round gets
its factor raised by 2.0 x (their courtyard area x 1.05) / its need on that face; every other factor is kept.
Host python. Usage: boost_277.py PLAN.json PLACEMENT.json OUT.json"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

GAIN = 2.0


def main(plan_p, placement_p, out):
    plan, pl = C.jload(plan_p), C.jload(placement_p)
    prev = plan['quota_boost']
    need = {(p['function'], nm): p['need_mm2'] for nm in ('rear', 'front') for p in plan['faces'][nm]['patches']}
    extra = {}
    for x in pl['spills'] + pl['unplaced_detail']:
        k = (x['function'], x['face'])
        extra[k] = extra.get(k, 0.0) + x['courtyard_mm2'] * C.NEED_FACTOR
    boost = {nm: dict(prev.get(nm, {})) for nm in ('rear', 'front')}
    for (fn, nm), a in sorted(extra.items()):
        f0 = boost[nm].get(fn, 1.0)
        boost[nm][fn] = round(f0 * (1.0 + GAIN * a / need[(fn, nm)]), 4)
    boost = {nm: dict(sorted(v.items())) for nm, v in boost.items()}
    C.write(out, {'rule': __doc__.split('Host python')[0].strip(), 'boost': boost,
                  'spilled_or_unplaced_need_mm2': {f'{fn} ({nm})': round(a, 3) for (fn, nm), a in sorted(extra.items())}})


if __name__ == '__main__':
    main(*sys.argv[1:4])
