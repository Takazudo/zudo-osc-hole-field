"""DS-351 (brief Addendum 8 items 1 to 6) as a scratch study ahead of 5c. Host python; writes scratch output only.

Usage: python3 scripts/stack/studies/s3_gate4/gate4.py OUT_DIR   (repository root; OUT_DIR under .circuit-cache/)

1. Override: a copy of design/stack/link-electrical/inputs.json with the DS-351 tie-class terms of
   tie-terms-ds351.json merged in (aggressors, victims and one tie_classes rule), written to OUT_DIR. The tracked
   inputs.json is not changed.
2. Baseline: every recorded link of link-gate.json through link_ratios.link_row with the override; each ratio must
   equal the recorded link-ratios.json value (STOP otherwise).
3. Gate check 4 on the seven JR-K links in the A7 order (scripts/stack/studies/s3_a7_dryrun/records/a7-dryrun.json),
   with the TIE_INPUT victim at 100 kOhm and again at 1 kOhm; worst pair per link. A CLIP edge sweep is reported
   beside it.
4. Spacing: a link with a pair above 1.0 gets grounds from its unused positions between that pair (paper trial).
5. Relocated route (item 6): io_partition60.build with the S3 parts assigned to core (source rows unchanged), against
   the source-emulated route of the A7 study; per-net kinds must match and reproduce 22, 15, 4, 30 + 4 and 14.
Paper bounds on ASSUMED terms; nothing is measured. Unvalidated draft tooling.
"""
import collections
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts/checks'))
sys.path.insert(0, str(ROOT / 'scripts/stack/geometry'))
sys.path.insert(0, str(ROOT / 'scripts/stack/link_electrical'))
import link_electrical as le  # noqa: E402
import ds62_table  # noqa: E402
import link_ratios as lr  # noqa: E402

A7 = ROOT / 'scripts/stack/studies/s3_a7_dryrun/records/a7-dryrun.json'
LINKS = ['JR-K-JR-L0%d' % i for i in range(1, 8)]
S3 = ('M4A', 'M4B', 'E5', 'E6', 'E3', 'W1')


def override():
    inp = le.load_inputs()
    terms = json.loads((HERE / 'tie-terms-ds351.json').read_text())
    out = copy.deepcopy(inp)
    out['aggressors'].update(terms['aggressors'])
    out['victims'].update(terms['victims'])
    out['tie_classes']['rules'] = terms['tie_class_rules_first'] + out['tie_classes']['rules']
    return out


def with_tie_input(inp, index):
    x = copy.deepcopy(inp)
    x['victims']['TIE_INPUT']['nominal_index'] = index
    return x


def with_clip_edge(inp, index):
    x = copy.deepcopy(inp)
    x['aggressors']['CLIP']['nominal_index'] = index
    return x


def worst(inp, link, base):
    rows, missing = lr.link_pairs(inp, link, base)
    w = max(rows, key=lambda r: r['ratio'])
    keep = ('pair', 'aggressor', 'aggressor_pos', 'victim', 'victim_pos', 'lies', 'bound_V', 'ratio')
    info = [r for r in rows if 'ratio_vs_harness_analogue' in r]
    wi = max(info, key=lambda r: r['ratio_vs_harness_analogue']) if info else None
    return {'ratio': w['ratio'], 'pair': {k: w[k] for k in keep if k in w},
            'pairs': len(rows), 'above_1': sum(r['ratio'] > 1.0 for r in rows), 'missing': missing,
            'worst_tie_pair': (lambda t: t and {k: t[k] for k in keep + ('limit_V',)})(
                max((r for r in rows if 'limit_V' in r), key=lambda r: r['ratio'], default=None)),
            'info_vs_harness_analogue': wi and {'pair': wi['pair'], 'aggressor': wi['aggressor'], 'victim': wi['victim'],
                                                'lies': wi['lies'], 'ratio': wi['ratio_vs_harness_analogue']}}


def spaced(link, a_pos, v_pos):
    """The link with one unused position (the last) moved as a ground between positions a_pos and v_pos."""
    pos = [dict(p) for p in lr.ordered(link)]
    unused = [i for i, p in enumerate(pos) if p['kind'] == 'unused']
    if not unused:
        return None
    del pos[unused[-1]]
    lo = min(a_pos, v_pos)
    pos.insert(lo, {'kind': 'ground'})
    for n, p in enumerate(pos, 1):
        p['pos'] = n
    return dict(link, positions=pos)


def spacing_trial(inp, link, base):
    trial, steps = link, 0
    while True:
        w = worst(inp, trial, base)
        if w['ratio'] <= 1.0 or steps > 40:
            return {'grounds_added': steps, 'ratio_after': w['ratio'], 'pair_after': w['pair']}
        nxt = spaced(trial, w['pair']['aggressor_pos'], w['pair']['victim_pos'])
        if nxt is None:
            return {'grounds_added': steps, 'ratio_after': w['ratio'], 'pair_after': w['pair'], 'unused_left': 0}
        trial, steps = nxt, steps + 1


def separation(inp, base, gate_link, pairs, max_grounds=12):
    """Ratio of one directed pair on a link of this cable with k grounds between them and grounds everywhere else."""
    out = {}
    n = gate_link['circuits']
    for ag, vic in pairs:
        row = {}
        for k in range(1, max_grounds + 1):
            a = 2
            v = a + k + 1
            if v >= n:
                break
            pos = [{'pos': i, 'kind': 'ground'} for i in range(1, n + 1)]
            pos[a - 1] = {'pos': a, 'kind': 'signal', 'net': 'agg', 'class': ag, 'site': 's'}
            pos[v - 1] = {'pos': v, 'kind': 'signal', 'net': 'vic', 'class': vic, 'site': 's'}
            rows, _ = lr.link_pairs(inp, dict(gate_link, positions=pos), base)
            row[k] = max(r['ratio'] for r in rows if r['aggressor'] == 'agg')
        out[f'{ag}>{vic}'] = row
    return out


def move_clip_pairs(links, src, dst):
    """Paper trial: the CLIP nets of src move to the unused tail of dst as one ground-flanked block; their places on
    src become grounds. Returns (src', dst') or None when dst has too few unused positions."""
    s = [dict(p) for p in lr.ordered(links[src])]
    d = [dict(p) for p in lr.ordered(links[dst])]
    clip = [dict(p) for p in s if p.get('class') == 'CLIP']
    tail = [i for i, p in enumerate(d) if p['kind'] == 'unused']
    need = len(clip) + 2
    if not clip or len(tail) < need + 1:
        return None
    for p in s:
        if p.get('class') == 'CLIP':
            for k in [k for k in p if k not in ('pos',)]:
                del p[k]
            p['kind'] = 'ground'
    start = tail[1]
    block = [{'kind': 'ground'}] + [dict(c) for c in clip] + [{'kind': 'ground'}]
    for i, b in enumerate(block):
        d[start + i] = b
    for lst in (s, d):
        for n, p in enumerate(lst, 1):
            p['pos'] = n
    return dict(links[src], positions=s), dict(links[dst], positions=d)


def relocated_route():
    import io_partition60 as ip
    right = set(json.loads((ROOT / 'design/partition/partition.json').read_text())['jack_split']['right_instances'])
    fam, inst = ip.specification()
    pk = ip.source_data(fam, inst)[0]
    ties = {'kinds': frozenset(ip.PANEL_TIE_KINDS), 'instances': frozenset(S3)}
    moved = {r for r, p in pk.items() if p['instance'] in S3 and p['regions'] == ['jack'] and not p['panel_uid']}
    asg = [{'ref': r, 'region': 'core' if r in moved else p['regions'][0]} for r, p in sorted(pk.items())]
    rep = ip.build(fam, inst, assignments=asg, ties=ties)
    jr = {}
    for x in rep['allowed_crossings']:
        if x['regions'] == ['core', 'jack'] and {pk[m['ref']]['instance'] for m in x['members'] if m['region'] == 'jack'} <= right:
            jr[x['net']] = x['kind']
    a7 = json.loads(A7.read_text())
    kinds = collections.Counter(jr.values())
    return {'route': 'build(assignments=S3 non-panel jack parts on core); source rows unchanged; ties admitted for S3',
            'jr_k_crossings_by_kind': dict(sorted(kinds.items())),
            'forbidden': [f['net'] for f in rep['forbidden_crossings']],
            'errors_by_kind': dict(collections.Counter(e.split(' ')[0] + ' ' + e.split(' ')[1] for e in rep['errors'])),
            'a7_jr_k_crossings_by_kind': a7['jr_k_crossings_by_kind'],
            'same_counts_as_a7': dict(sorted(kinds.items())) == a7['jr_k_crossings_by_kind'],
            'same_nets_as_a7': sorted(jr) == sorted(p['net'] for l in a7['links'] for p in l['positions'] if p['kind'] == 'signal')}


def main(out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    inp = override()
    (out_dir / 'inputs-override.json').write_text(json.dumps(inp, indent=1) + '\n')
    base = ds62_table.build(inp)['baseline']
    gate = {l['id']: l for l in json.loads((ROOT / lr.RECORD).read_text())['links'] if not l.get('gone')}
    recorded = {l['id']: l['ratio'] for l in json.loads((ROOT / 'design/stack/link-electrical/link-ratios.json').read_text())['links']}
    repro = {}
    for lid, l in sorted(gate.items()):
        r = lr.link_row(inp, l, base)['ratio']
        repro[lid] = {'ratio': r, 'recorded': recorded.get(lid),
                      'equal': (r is None and recorded.get(lid) is None) or (r is not None and recorded.get(lid) is not None
                                                                              and round(r, 6) == round(recorded[lid], 6))}
    a7 = json.loads(A7.read_text())
    links = {l['id']: dict(gate[l['id']], positions=l['positions']) for l in a7['links']}
    runs = {}
    for name, idx in (('TIE_INPUT_100k', 0), ('TIE_INPUT_1k', 1)):
        x = with_tie_input(inp, idx)
        runs[name] = {lid: worst(x, links[lid], base) for lid in LINKS}
    def clip_worst(x, lid):
        rows, _ = lr.link_pairs(x, links[lid], base)
        rows = [r for r in rows if r['pair'].startswith('CLIP>')]
        return max((r['ratio'] for r in rows), default=None)
    clip = {f'edge_{e * 1e6:g}us': {lid: clip_worst(with_clip_edge(with_tie_input(inp, 1), i), lid) for lid in LINKS}
            for i, e in enumerate(inp['aggressors']['CLIP']['edge_s'])}
    sep = {'TIE_INPUT_100k': separation(with_tie_input(inp, 0), base, links['JR-K-JR-L06'],
                                        [('TIE_INPUT', 'TIE_INPUT'), ('ANALOGUE', 'TIE_INPUT'), ('LED', 'TIE_INPUT'),
                                         ('TIE_OUTPUT', 'TIE_INPUT'), ('CLIP', 'TIE_INPUT')]),
           'TIE_INPUT_1k': separation(with_tie_input(inp, 1), base, links['JR-K-JR-L06'],
                                      [('TIE_INPUT', 'TIE_INPUT'), ('CLIP', 'TIE_OUTPUT'), ('CLIP', 'TIE_INPUT'),
                                       ('ANALOGUE', 'TIE_OUTPUT')])}
    moved = move_clip_pairs(links, 'JR-K-JR-L06', 'JR-K-JR-L07')
    clip_move = None
    if moved:
        x = with_tie_input(inp, 1)
        clip_move = {'trial': 'CLIP nets of L06 to the unused tail of L07, ground-flanked; their L06 places become grounds',
                     'TIE_INPUT_1k': {'JR-K-JR-L06': worst(x, moved[0], base), 'JR-K-JR-L07': worst(x, moved[1], base)},
                     'L07_order': ''.join('S' if p['kind'] == 'signal' else 'G' if p['kind'] == 'ground' else '.' for p in moved[1]['positions'])}
    spacing = {}
    for name, rows in runs.items():
        x = with_tie_input(inp, 0 if name.endswith('100k') else 1)
        for lid, w in rows.items():
            if w['ratio'] > 1.0:
                spacing.setdefault(name, {})[lid] = spacing_trial(x, links[lid], base)
    res = {'status': 'SCRATCH STUDY (DS-351, Addendum 8); paper bounds on ASSUMED terms; nothing measured; unvalidated',
           'override': 'inputs-override.json (this directory)',
           'baseline_reproduces': all(v['equal'] for v in repro.values()), 'baseline_links': len(repro),
           'baseline_not_equal': {k: v for k, v in repro.items() if not v['equal']},
           'gate4': runs, 'clip_worst_by_edge_TIE_INPUT_1k': clip, 'separation_on_L06_cable': sep, 'clip_move_trial': clip_move,
           'max_ratio': {n: max(v['ratio'] for v in r.values()) for n, r in runs.items()},
           'spacing': spacing, 'relocated_route': relocated_route()}
    (out_dir / 'gate4.json').write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: res[k] for k in ('baseline_reproduces', 'baseline_links', 'max_ratio', 'spacing')}, indent=1))
    for n, r in runs.items():
        for lid, w in r.items():
            p = w['pair']
            print(n, lid, round(w['ratio'], 4), p['pair'], p['aggressor'], '->', p['victim'], p['lies'])
    print(json.dumps(res['relocated_route'], indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
