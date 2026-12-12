"""DS-352 (brief Addendum 9) gate check 4 rerun as a scratch study ahead of 5c; first run under DS-351 (Addendum 8).
Host python; writes scratch output only.

Usage: python3 scripts/stack/studies/s3_gate4/gate4.py OUT_DIR   (repository root; OUT_DIR under .circuit-cache/)

1. Override: a copy of design/stack/link-electrical/inputs.json with the tie-class terms of tie-terms-ds351.json
   merged in, written to OUT_DIR. The tracked inputs.json is not changed.
2. Baseline: every recorded link of link-gate.json through link_ratios.link_row with the override; each ratio must
   equal the recorded link-ratios.json value. A mismatch is a STOP: the record is written and the exit status is 2.
3. Gate check 4 on the seven JR-K links of the A7 order (scripts/stack/studies/s3_a7_dryrun/records/a7-dryrun.json)
   after the DS-352 clip move (L06 clip pair to L07; then L04's as well if T5 still fails; a move that finds no
   place is a STOP, exit status 2), per TIE_INPUT victim case
   of tie-terms-ds351.json (0.05 Ohm unpatched with TN to AGND, 1 kOhm gate, 10 and 25 kOhm reported, 100 kOhm open
   TN for reference), at the nominal 0.3 us CLIP edge and at 0.1 us. T1 to T4 (links_gate.allocation_errors) and T5
   (this study's reading, not in links_gate) per link. Gate: every pair <= 1.0 in cases 0 and 1 at 0.3 us.
4. Spacing on paper for any link still above 1.0 in a gate case.
5. Relocated route: io_partition60.build with the S3 parts assigned to core; per-net kinds must match the A7 route
   (22, 15, 4, 30 + 4 and 14). A mismatch is a STOP (exit status 2).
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
import links_gate as lg  # noqa: E402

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
    keep = ('pair', 'aggressor', 'aggressor_pos', 'victim', 'victim_pos', 'lies', 'bound_V', 'ratio', 'reference')
    w = max(rows, key=lambda r: r['ratio'], default=None)
    wt = max((r for r in rows if 'limit_V' in r), key=lambda r: r['ratio'], default=None)
    wl = max((r for r in rows if 'ratio_vs_limit' in r), key=lambda r: r['ratio_vs_limit'], default=None)
    wi = max((r for r in rows if r['pair'].endswith('>TIE_INPUT')), key=lambda r: r['ratio'], default=None)
    wc = max((r for r in rows if r['pair'].startswith('CLIP>')), key=lambda r: r['ratio'], default=None)
    return {'ratio': w and w['ratio'], 'pair': w and {k: w[k] for k in keep if k in w},
            'pairs': len(rows), 'above_1': sum(r['ratio'] > 1.0 for r in rows), 'missing': missing,
            'worst_tie_input_victim_pair': wi and {k: wi[k] for k in keep if k in wi},
            'worst_clip_aggressor_pair': wc and {k: wc[k] for k in keep if k in wc},
            'worst_limit_scored_pair': wt and {k: wt[k] for k in keep + ('limit_V',) if k in wt},
            'info_tie_aggressor_vs_victim_limit': wl and {'pair': wl['pair'], 'aggressor': wl['aggressor'],
                                                          'victim': wl['victim'], 'lies': wl['lies'],
                                                          'ratio_vs_limit': wl['ratio_vs_limit']}}


def spaced(link, a_pos, v_pos):
    """The link with one unused position (the last) moved as a ground between positions a_pos and v_pos."""
    pos = [dict(p) for p in lr.ordered(link)]
    unused = [i for i, p in enumerate(pos) if p['kind'] == 'unused']
    if not unused:
        return None
    u = unused[-1]
    del pos[u]
    lo = min(a_pos, v_pos)
    # insert after the lower signal of the pair; it moved up one index when the deleted position was before it
    pos.insert(lo - 1 if u < lo - 1 else lo, {'kind': 'ground'})
    for n, p in enumerate(pos, 1):
        p['pos'] = n
    return dict(link, positions=pos)


def spacing_trial(inp, link, base):
    trial, steps = link, 0
    while True:
        w = worst(inp, trial, base)
        if w['ratio'] is None or w['ratio'] <= 1.0 or steps > 40:
            return {'grounds_added': steps, 'ratio_after': w['ratio'], 'pair_after': w['pair']}
        nxt = spaced(trial, w['pair']['aggressor_pos'], w['pair']['victim_pos'])
        if nxt is None:
            return {'grounds_added': steps, 'ratio_after': w['ratio'], 'pair_after': w['pair'], 'unused_left': 0}
        trial, steps = nxt, steps + 1


T5_GAP = 3
CLEAR = ('ground', 'unused', 'spare')  # as links_gate.tie_term_errors counts clear spacing
DS78 = 'the preference of DS-78'  # links_gate.allocation_errors wording for the outer-position preference


def t5_errors(positions):
    """DS-352 term T5 (study reading): a CLIP net has at least three ground or unused positions between it and any
    signal that is neither LED nor CLIP."""
    pos = sorted(positions, key=lambda p: p['pos'])
    errs = []
    for i, c in enumerate(pos):
        if c.get('class') != 'CLIP':
            continue
        for j, o in enumerate(pos):
            if o['kind'] != 'signal' or o['class'] in ('LED', 'CLIP'):
                continue
            lo, hi = sorted((i, j))
            gap = sum(p['kind'] in CLEAR for p in pos[lo + 1:hi])
            if gap < T5_GAP:
                errs.append('T5: %s (CLIP) has %d ground or unused positions to %s (%s)' % (c['net'], gap, o['net'], o['class']))
    return errs


def rule_errors(positions):
    return lg.allocation_errors(positions) + t5_errors(positions)


def move_clip_pairs(links, src, dst):
    """Paper trial: the CLIP nets of src move into one contiguous unused run of dst; their places on src become
    grounds. The first place where dst gains no rule error (T1 to T4 and the rest of links_gate.allocation_errors)
    and meets T5 is taken; failing that, the first place whose only new error is the DS-78 outer-position
    preference, which is then returned for the report. Raises ValueError when no contiguous unused run of dst can
    take them. Returns (src', dst', new DS-78 preference errors)."""
    s = [dict(p) for p in lr.ordered(links[src])]
    d = [dict(p) for p in lr.ordered(links[dst])]
    clip = [dict(p) for p in s if p.get('class') == 'CLIP']
    if not clip:
        raise ValueError(f'{src}: no CLIP nets to move')
    before = set(lg.allocation_errors(d))
    k = len(clip)
    preference_only = None
    for start in range(len(d) - k + 1):
        if not all(d[start + i]['kind'] == 'unused' for i in range(k)):
            continue
        trial = [dict(p) for p in d]
        for i, c in enumerate(clip):
            trial[start + i] = dict(c, pos=start + i + 1)
        if t5_errors(trial):
            continue
        new = sorted(set(lg.allocation_errors(trial)) - before)
        if not new:
            preference_only = (trial, [])
            break
        if preference_only is None and all(DS78 in e for e in new):
            preference_only = (trial, new)
    if preference_only is None:
        raise ValueError(f'{dst}: no contiguous run of {k} unused positions meets T1 to T5 for the CLIP nets of {src}')
    for p in s:
        if p.get('class') == 'CLIP':
            for key in [key for key in p if key != 'pos']:
                del p[key]
            p['kind'] = 'ground'
    trial, new = preference_only
    return dict(links[src], positions=s), dict(links[dst], positions=trial), new


def order_string(link):
    return ''.join({'signal': 'S', 'ground': '_', 'unused': '.', 'spare': ','}[p['kind']] for p in lr.ordered(link))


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


GATE_CASES = ('0', '1')
CLIP_NOMINAL, CLIP_FAST = 1, 0


def scored(inp, links, base, cases, clip_index):
    x = with_clip_edge(inp, clip_index)
    return {c: {lid: worst(with_tie_input(x, int(c)), links[lid], base) for lid in LINKS} for c in cases}


def max_ratio(rows):
    """Largest worst-pair ratio over links; a link without a scored pair (ratio None) is left out."""
    return max((w['ratio'] for w in rows.values() if w['ratio'] is not None), default=None)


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
        r, rec = lr.link_row(inp, l, base)['ratio'], recorded.get(lid)
        # link-ratios.json keeps 6 decimals
        repro[lid] = {'ratio': r, 'recorded': rec,
                      'equal': (r is None and rec is None) or (r is not None and rec is not None
                                                               and round(r, 6) == rec)}
    a7 = json.loads(A7.read_text())
    a7_links = {l['id']: dict(gate[l['id']], positions=l['positions']) for l in a7['links']}
    cases = inp['victims']['TIE_INPUT']['cases']
    rules_a7 = {lid: rule_errors(a7_links[lid]['positions']) for lid in LINKS}
    scenarios = {}
    links = dict(a7_links)
    moves, prefs = [], []
    stops = []
    for src in ('JR-K-JR-L06', 'JR-K-JR-L04'):
        if src != 'JR-K-JR-L06' and not any(e.startswith('T5') for e in t5_errors(links[src]['positions'])):
            continue
        try:
            links[src], links['JR-K-JR-L07'], pref = move_clip_pairs(links, src, 'JR-K-JR-L07')
        except ValueError as e:
            stops.append(f'clip move failed: {e}')
            break
        moves.append(src)
        prefs.extend(pref)
        rules = {lid: rule_errors(links[lid]['positions']) for lid in LINKS}
        scenarios['clip_to_L07_from_' + '_'.join(m[-3:] for m in moves)] = {
            'moves': [f'CLIP nets of {m} to L07; their {m} places become grounds' for m in moves],
            'orders': {lid: order_string(links[lid]) for lid in ('JR-K-JR-L04', 'JR-K-JR-L06', 'JR-K-JR-L07')},
            'clip_positions_L07': [p['pos'] for p in lr.ordered(links['JR-K-JR-L07']) if p.get('class') == 'CLIP'],
            'ds78_preference_not_met_by_the_move': sorted(set(prefs)),
            'rule_errors': {lid: e for lid, e in rules.items() if e},
            'new_rule_errors_vs_a7': {lid: sorted(set(rules[lid]) - set(rules_a7[lid])) for lid in LINKS
                                      if set(rules[lid]) - set(rules_a7[lid])},
            't5_clear': not any(e.startswith('T5') for v in rules.values() for e in v),
            'links': dict(links)}
    for sc in scenarios.values():
        lk = sc.pop('links')
        sc['gate4_clip_0.3us'] = scored(inp, lk, base, list(cases), CLIP_NOMINAL)
        sc['gate4_clip_0.1us'] = scored(inp, lk, base, GATE_CASES, CLIP_FAST)
        sc['max_ratio_clip_0.3us'] = {c: max_ratio(r) for c, r in sc['gate4_clip_0.3us'].items()}
        sc['max_ratio_clip_0.1us'] = {c: max_ratio(r) for c, r in sc['gate4_clip_0.1us'].items()}
        sc['gate_pass'] = all(sc['max_ratio_clip_0.3us'][c] is None or sc['max_ratio_clip_0.3us'][c] <= 1.0
                              for c in GATE_CASES)
        sc['spacing'] = {c: {lid: spacing_trial(with_tie_input(inp, int(c)), lk[lid], base)
                             for lid, w in sc['gate4_clip_0.3us'][c].items() if (w['ratio'] or 0.0) > 1.0}
                         for c in GATE_CASES}
    final = list(scenarios)[-1] if scenarios else None
    route = relocated_route()
    if not all(v['equal'] for v in repro.values()):
        stops.append('baseline ratios do not reproduce')
    if not (route['same_counts_as_a7'] and route['same_nets_as_a7']):
        stops.append('relocated route differs from the A7 route')
    res = {'status': 'SCRATCH STUDY (DS-352, Addendum 9; first run DS-351, Addendum 8); paper bounds on ASSUMED terms; '
                     'nothing measured; unvalidated',
           'override': 'inputs-override.json (this directory)',
           'tie_input_victim_cases': {c: {'source_ohm': inp['victims']['TIE_INPUT']['source_ohm'][int(c)], 'case': t}
                                      for c, t in cases.items()},
           'gate': 'every pair <= 1.0 in cases %s at the nominal CLIP edge (0.3 us), on the final scenario' % ', '.join(GATE_CASES),
           'baseline_reproduces': all(v['equal'] for v in repro.values()), 'baseline_links': len(repro),
           'baseline_not_equal': {k: v for k, v in repro.items() if not v['equal']},
           'rule_errors_a7_order': {lid: e for lid, e in rules_a7.items() if e},
           'scenarios': scenarios, 'final_scenario': final, 'gate_pass': bool(final) and not stops and scenarios[final]['gate_pass'],
           'relocated_route': route, 'stop': stops}
    (out_dir / 'gate4.json').write_text(json.dumps(res, indent=1) + '\n')
    for name, sc in scenarios.items():
        print(name, 'T5 clear', sc['t5_clear'], 'gate', sc['gate_pass'], sc['orders'])
        print(' new rule errors', sc['new_rule_errors_vs_a7'])
        for tag in ('gate4_clip_0.3us', 'gate4_clip_0.1us'):
            for c, r in sc[tag].items():
                for lid, w in r.items():
                    p = w['pair']
                    if p is None:
                        print(tag, c, lid, 'no scored pair')
                        continue
                    print(tag, c, lid, round(w['ratio'], 4), w['above_1'], p['pair'], p['aggressor'], '->', p['victim'], p['lies'])
    print('relocated', route['jr_k_crossings_by_kind'], route['same_counts_as_a7'], route['same_nets_as_a7'])
    if stops:
        print('STOP:', '; '.join(stops), file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main(sys.argv[1])
