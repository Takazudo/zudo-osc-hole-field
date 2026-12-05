"""DS-282 pre-routing tidy pass on the P candidate (the DS-270 P copy): the gap step only (gaps_282.py), once, with the
terms of mc04-tidy-and-net-allocation-brief-20261130.md (limits ASSUMED). No IC moves and no face changes. Obstacles as
in DS-277 (plan_277.Faces): fixed courtyards, through-hole pads, the P reserves of design/partition/partition.json,
rule areas and the P link sites of the DS-269 re-site record (body and hard tail zone; the latch margin for parts
that are not exempt). Every nudge keeps each M1 pair it met; P has no M2 item.
Writes the poses of the moved parts only (apply270.py voids copper that ends on a moved pad).
Host python. Usage: tidy_p_282.py P_EXTRACT.json RULE_AREAS.json RESITE.json OUT_DIR"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import gaps_282 as GP  # noqa: E402
import plan_277 as P  # noqa: E402

F = C.F
P_RESERVES = ['load-power', 'UNSELECTED-BULK-1', 'UNSELECTED-BULK-2', 'UNSELECTED-BULK-3', 'POWER-AGND-210-179', 'POWER-AGND-227-179']


def main(extract, rule_areas, resite, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    C.BOARDS['P'] = ('boards/osc-control', 'osc-control-routed-draft', 'osc-control')
    C.RESERVES['P'] = P_RESERVES
    C.RESITE = str(Path(resite).resolve())
    d, parts, outline = F.load_board(extract)
    fps0 = [f for f in d['footprints'] if f['ref']]
    FA = P.Faces('P', d, fps0, C.jload(rule_areas)['rule_areas'], outline)
    io = F.load_io()
    mov = {f['ref']: f for f in fps0 if C.movable(f)}
    G = {r: P.Geo(f, {}) for r, f in mov.items()}
    face = {r: G[r].face0 for r in mov}
    pose = {r: G[r].pose0 for r in mov}
    start = dict(pose)
    fixed = {'B': [], 'F': []}
    for f in fps0:
        if f['ref'] not in mov:
            rr = C.rect_panel(f)
            if rr is not None:
                fixed['B' if f['back'] else 'F'].append((f['ref'], list(rr)))
    byp = {}
    for r in sorted(mov):
        u = (io.get(r) or {}).get('decouples_ref')
        if u in mov and not r.startswith('U'):
            byp[r] = u

    def pads(r):
        return G[r].pad_xy(face[r], pose[r])

    def m1_met(c):
        u = byp[c]
        dmin = None
        for _, n1, a in pads(c):
            if not n1 or n1 in F.GROUND:
                continue
            for _, n2, b in pads(u):
                if n2 == n1:
                    dd = math.dist(a, b)
                    dmin = dd if dmin is None or dd < dmin else dmin
        if dmin is None:
            return False
        return dmin <= 3.0 + 1e-9 if face[c] == face[u] else dmin <= 2.0 + 1e-9

    def kept_set(refs):
        refs = set(refs)
        return {c for c in byp if (c in refs or byp[c] in refs) and m1_met(c)}, set()

    def keeps(refs, before):
        a1, _ = kept_set(refs)
        return before[0] <= a1

    def rect_at(r, p):
        return G[r].rect(face[r], p)

    m1_before = sorted(c for c in byp if not m1_met(c))
    pairs_before, gap_log = GP.gap_pass(set(mov), face, pose, rect_at, FA, lambda r: G[r].exempt, fixed,
                                        lambda r: (G[r].cy[face[r]][2] - G[r].cy[face[r]][0]) * (G[r].cy[face[r]][3] - G[r].cy[face[r]][1]),
                                        lambda r: r.startswith('U'), kept_set, keeps)
    pairs_after = GP.under(set(mov), face, lambda r: rect_at(r, pose[r]), fixed)
    moved = sorted(r for r in mov if pose[r] != start[r])
    C.write(out_dir / 'poses.json', {'board': 'P', 'poses': {r: [round(pose[r][0] + F.OFFSET[0], 4), round(pose[r][1] + F.OFFSET[1], 4), pose[r][2]]
                                                             for r in moved}, 'faces': {}})
    res = {'board': 'P', 'decision': 'DS-282', 'rule': __doc__.split('Host python')[0].strip() + ' ' + GP.__doc__.split('Host python')[0].strip(),
           'source': 'DS-270 P candidate', 'status': 'DRAFT tidy pass on a copy; routed copper void where it ends on a moved pad',
           'm1_pairs': len(byp), 'm1_missed_before': m1_before, 'm1_missed_after': sorted(c for c in byp if not m1_met(c)),
           'gaps': {'before': GP.summary(pairs_before), 'after': GP.summary(pairs_after),
                    'nudged': sum(1 for x in gap_log if x.get('moved')), 'log': gap_log,
                    'remaining': [{'gap_mm': g, 'a': a, 'b': b, 'kind': k, 'face': 'rear' if fc == 'B' else 'front'}
                                  for g, a, b, k, fc in pairs_after]},
           'moved_parts': moved}
    C.write(out_dir / 'tidy.json', res)
    print('P gaps', res['gaps']['before'], '->', res['gaps']['after'], 'nudged', res['gaps']['nudged'], 'moved', len(moved),
          'M1 missed', m1_before, '->', res['m1_missed_after'])


if __name__ == '__main__':
    main(*sys.argv[1:5])
