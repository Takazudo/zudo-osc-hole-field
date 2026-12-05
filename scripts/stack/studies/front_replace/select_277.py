"""The best of the DS-277 plan rounds for one board (brief: "the best round is recorded"): fewest unplaced parts, then
fewest spills, then the earlier round. Host python. Usage: select_277.py OUT.json ROUND_DIR..."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402


def main(out, *dirs):
    rows = []
    for k, d in enumerate(dirs, 1):
        pl = C.jload(Path(d) / 'place' / 'placement.json')
        pn = C.jload(Path(d) / 'plan.json')
        rows.append({'round': k, 'dir': Path(d).name, 'unplaced': len(pl['unplaced']), 'spills': pl['spill_count'],
                     'spills_per_face': pl['spills_per_face'], 'passes': pl['passes'], 'quota_boost': pn['quota_boost'],
                     'patch_fill': {nm: pn['fills'][nm]['patch_fill'] for nm in ('rear', 'front')}})
    best = min(rows, key=lambda r: (r['unplaced'], r['spills'], r['round']))
    C.write(out, {'rule': __doc__.split('Host python')[0].strip(), 'rounds': rows, 'best_round': best['round'], 'best_dir': best['dir']})
    print('rounds', [(r['round'], r['unplaced'], r['spills']) for r in rows], 'best', best['round'])


if __name__ == '__main__':
    main(*sys.argv[1:])
