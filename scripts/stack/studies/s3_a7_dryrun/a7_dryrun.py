"""DS-348 / DS-349 (brief Addenda 5 and 6): 5c run A7 as a dry run. Host python, desk only; writes scratch output only.

Usage: python3 scripts/stack/studies/s3_a7_dryrun/a7_dryrun.py OUT_DIR   (repository root; OUT_DIR under .circuit-cache/)

What it does, in scratch memory only (no tracked file is written):
1. Emulates the S3 move at the source: every non-panel part of M4A, M4B, E5, E6, E3 and W1 in the jack region takes the
   core region; panel parts stay. The relocation file is not edited and no K pose is used (no K part seat is needed).
2. Runs io_partition60.build with all four panel-tie kinds admitted for those six instances, and takes the JR-K
   crossings (jack region members only on JR instances of partition.json jack_split).
3. Classes: the tracked rules (inputs.json tie_classes, then classes), with one scratch rule first for LED way B
   (DS-348 item 3): kind indicator_led_bridge_one_span -> LED. 'led' and 'gate' come from link_net_allocation.spec_fields.
4. Allocation A7 on L01 to L07 only (40 positions each, ids unchanged): nets that still cross stay on their link; an LED
   pair split over two links joins the link of its lower-sorted net; each new unit (an LED or CLIP pair, or one net)
   goes, in the order TIE_INPUT, LED/CLIP pairs, TIE_OUTPUT, other, to the nearest link (straight line from its JR
   panel part to the link centre) whose fresh links_gate.allocation() layout has 0 allocation_errors (rule a8 with
   T1 to T4). A unit that fits nowhere is listed. Every link is laid out fresh by links_gate.allocation().
5. Distances: straight line from the panel part's locked position (placements.lock.json, by ref) to the JR link centre
   (link-gate.json), for A7 and for the stage 1d order (scripts/stack/studies/jr_ways_out/s1d-ties.json links_after).
6. Gate check 4 (link_ratios.link_row) has pair terms only for LOGIC, ANALOGUE, PRECISION, WIPER and STATIC, so the ruled
   check cannot be run on tie classes. With --check4 the script reproduces the recorded ratios of the seven baseline
   links and then screens the A7 links with an ASSUMED proxy (PROXY below); the screen is not gate check 4.
Unvalidated draft tooling.
"""
import collections
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts/checks'))
sys.path.insert(0, str(ROOT / 'scripts/stack/geometry'))
import io_partition60 as ip  # noqa: E402
import links_gate as lg  # noqa: E402
import link_net_allocation as lna  # noqa: E402

S3 = ('M4A', 'M4B', 'E5', 'E6', 'E3', 'W1')
LINKS = ['JR-K-JR-L0%d' % i for i in range(1, 8)]
WAY_B_RULE = {'class': 'LED', 'kind': 'indicator_led_bridge_one_span'}
# ASSUMED proxy for the check-4 screen only: no pair terms exist for the tie classes
PROXY = {'LED': 'ANALOGUE', 'CLIP': 'ANALOGUE', 'TIE_OUTPUT': 'ANALOGUE', 'TIE_INPUT': 'WIPER'}
UNIT_ORDER = {'TIE_INPUT': 0, 'LED': 1, 'CLIP': 1, 'TIE_OUTPUT': 2}


def moved_source(orig):
    def source_data(families=None, instances=None):
        pk, nets, sens, units = orig(families, instances)
        mv = {r for r, p in pk.items() if p['instance'] in S3 and p['regions'] == ['jack'] and not p['panel_uid']}
        for r in mv:
            pk[r]['regions'] = ['core']
        for rows in nets.values():
            for m in rows:
                if m['ref'] in mv:
                    m['region'] = 'core'
        for u in units:
            if u['ref'] in mv:
                u['region'] = 'core'
        return pk, nets, sens, units
    return source_data


def check4(gate_links, a7_links):
    sys.path.insert(0, str(ROOT / 'scripts/stack/link_electrical'))
    import link_electrical as le
    import ds62_table
    import link_ratios as lr
    inp = le.load_inputs()
    base = ds62_table.build(inp)['baseline']
    recorded = {l['id']: l['ratio'] for l in json.loads((ROOT / 'design/stack/link-electrical/link-ratios.json').read_text())['links']}
    out = {'proxy_ASSUMED': PROXY, 'baseline': {}, 'a7_screen': {}}
    for lid in LINKS:
        r = lr.link_row(inp, gate_links[lid], base)
        out['baseline'][lid] = {'ratio': r['ratio'], 'recorded': recorded.get(lid)}
    for l in a7_links:
        link = dict(gate_links[l['id']])
        link['positions'] = [{**p, 'class': PROXY.get(p['class'], p['class'])} if p['kind'] == 'signal' else p for p in l['positions']]
        led = {p['net']: p.get('led') for p in l['positions'] if p['kind'] == 'signal' and p.get('led')}
        rows, missing = lr.link_pairs(inp, link, base)
        # the two nets of one LED are one circuit, not an aggressor and a victim of each other (ASSUMED reading)
        rows = [r for r in rows if not (led.get(r['aggressor']) and led.get(r['aggressor']) == led.get(r['victim']))]
        w = max(rows, key=lambda r: r['ratio']) if rows else None
        out['a7_screen'][l['id']] = {'ratio': w and w['ratio'], 'largest_pair': w and {
            k: w[k] for k in ('pair', 'aggressor', 'aggressor_pos', 'victim', 'victim_pos', 'lies', 'ratio')},
            'pairs_above_1': sum(r['ratio'] > 1.0 for r in rows), 'pairs_without_reference': missing}
    return out


def main(out_dir, with_check4=False):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ip.source_data = moved_source(ip.source_data)
    fam, inst = ip.specification()
    packages, spec_nets, _s, units = ip.source_data(fam, inst)
    rep = ip.build(fam, inst, ties={'kinds': frozenset(ip.PANEL_TIE_KINDS), 'instances': frozenset(S3)})
    part = json.loads((ROOT / 'design/partition/partition.json').read_text())
    right = set(part['jack_split']['right_instances'])
    jr = {}
    for x in rep['allowed_crossings']:
        if x['regions'] != ['core', 'jack']:
            continue
        insts = {packages[m['ref']]['instance'] for m in x['members'] if m['region'] == 'jack'}
        if insts <= right:
            jr[x['net']] = x
    kinds = {n: {x['kind']} for n, x in jr.items()}
    inp = lg.load_inputs()
    rules = [WAY_B_RULE] + lg.class_rule_list(inp)
    cls = {n: lg.classify(n, kinds, rules) for n in jr}
    fields = {n: f for n in jr if (f := lna.spec_fields(n, cls[n], packages, spec_nets, units))}

    lock = {p['ref']: (p['x_mm'], p['y_mm']) for p in json.loads((ROOT / 'design/grid/placements.lock.json').read_text())['placements']}
    gate = json.loads((ROOT / 'design/stack/geometry/links/link-gate.json').read_text())
    centre = {l['id']: tuple(l['centre']) for l in gate['links'] if l['id'] in LINKS}

    def panel_part(n):
        refs = sorted({m['ref'] for m in jr[n]['members'] if m['region'] == 'jack' and m.get('uid')}) if n in jr else []
        return refs[0] if len(refs) == 1 else None

    def dist(n, lid):
        r = panel_part(n)
        if r is None or r not in lock or lid not in centre:
            return None
        return round(math.dist(lock[r], centre[lid]), 2)

    alloc = json.loads((ROOT / 'design/stack/geometry/links/link-net-allocation.json').read_text())
    before = {l['id']: [p['net'] for p in l['positions'] if p['kind'] == 'signal'] for l in alloc['links'] if l['id'] in LINKS}
    home = {n: lid for lid, ns in before.items() for n in ns}
    on = {lid: [n for n in ns if n in jr] for lid, ns in before.items()}
    freed = sorted(n for n in home if n not in jr)
    moved = []
    pairs = collections.defaultdict(list)
    for n in jr:
        if cls[n] in lg.LED_CLASSES and fields.get(n, {}).get('led'):
            pairs[fields[n]['led']].append(n)
    for led, ns in pairs.items():
        held = sorted(n for n in ns if n in home)
        if len(held) == 2 and home[held[0]] != home[held[1]]:
            on[home[held[1]]].remove(held[1])
            on[home[held[0]]].append(held[1])
            moved.append({'net': held[1], 'from': home[held[1]], 'to': home[held[0]], 'reason': 'T2: joins the other net of LED %s' % led})

    def sig(n):
        return (n, cls[n], 'netlist', fields.get(n, {}))

    def layout(ns):
        try:
            pos = lg.allocation([sig(n) for n in sorted(ns, key=lambda n: (cls[n], n))], 40)
        except ValueError as e:
            return None, [str(e)]
        return pos, lg.allocation_errors(pos)

    kept_errors = {lid: layout(ns)[1] for lid, ns in on.items()}
    new = sorted(n for n in jr if n not in home)
    unit_of, todo = {}, []
    for n in new:
        led = fields.get(n, {}).get('led') if cls[n] in lg.LED_CLASSES else None
        key = ('led', led) if led else ('net', n)
        if key not in unit_of:
            unit_of[key] = []
            todo.append(unit_of[key])
        unit_of[key].append(n)
    for u in todo:
        u.sort()
    todo.sort(key=lambda u: (UNIT_ORDER.get(cls[u[0]], 3), u[0]))
    added, missing = [], []
    for u in todo:
        tries = sorted(LINKS, key=lambda lid: (max((dist(n, lid) or 0) for n in u), lid))
        for lid in tries:
            pos, errs = layout(on[lid] + u)
            if pos is not None and not errs:
                on[lid] += u
                added += [{'net': n, 'class': cls[n], 'link': lid, 'distance_mm': dist(n, lid), **fields.get(n, {})} for n in u]
                break
        else:
            missing += [{'net': n, 'class': cls[n], 'nearest_link': tries[0], 'why_nearest': layout(on[tries[0]] + u)[1][:3]} for n in u]

    links_out, per_class, led_pairs, errors = [], {}, {}, {}
    for lid in LINKS:
        pos, errs = layout(on[lid])
        errors[lid] = errs
        per_class[lid] = dict(sorted(collections.Counter(p['class'] for p in pos or [] if p['kind'] == 'signal').items()))
        per_class[lid]['ground'] = sum(p['kind'] == 'ground' for p in pos or [])
        per_class[lid]['unused'] = sum(p['kind'] == 'unused' for p in pos or [])
        led_pairs[lid] = sorted({fields[n]['led'] for n in on[lid] if cls[n] in lg.LED_CLASSES and fields.get(n, {}).get('led')})
        links_out.append({'id': lid, 'centre': centre[lid], 'positions': pos})

    s1d = json.loads((ROOT / 'scripts/stack/studies/jr_ways_out/s1d-ties.json').read_text())
    s1d_dist = []
    for l in s1d['links_after']:
        lid = l['id'].split(' ')[0]
        for p in l['positions']:
            if p[1] == 'signal' and p[3] in jr and p[3] not in home:
                s1d_dist.append({'net': p[3], 'link': l['id'], 'distance_mm': dist(p[3], lid)})
    a7_known = [x for x in added if x['distance_mm'] is not None]
    s1d_known = [x for x in s1d_dist if x['distance_mm'] is not None]
    res = {
        'status': 'SCRATCH DRY RUN (DS-349); unvalidated; nothing adopted; no tracked output written',
        'emulation': 'S3 non-panel jack-region parts set to core at the source in memory; relocation file and K poses not used',
        'cut': {'source_cut_accepted': rep['source_cut_accepted'], 'errors': rep['errors'],
                'forbidden': [f['net'] for f in rep['forbidden_crossings']]},
        'jr_k_crossings_by_kind': dict(sorted(collections.Counter(x['kind'] for x in jr.values()).items())),
        'jr_k_classes': dict(sorted(collections.Counter(cls.values()).items())),
        'gate_outputs': sorted(n for n, f in fields.items() if f.get('gate')),
        'freed_link_nets': len(freed), 'kept': sum(1 for n in home if n in jr), 'new': len(new),
        'kept_layout_errors_before_adding': {k: v for k, v in kept_errors.items() if v},
        'moved_between_links': moved,
        'added': added, 'no_fit': missing,
        'allocation_errors': errors, 'total_allocation_errors': sum(len(v) for v in errors.values()),
        'positions_per_class': per_class, 'led_pairs': led_pairs,
        'longest_added_distance_mm': {
            'A7': max(a7_known, key=lambda x: x['distance_mm']) if a7_known else None,
            'stage_1d': max(s1d_known, key=lambda x: x['distance_mm']) if s1d_known else None,
            'stage_1d_on_added_L08_without_centre': sorted(x['net'] for x in s1d_dist if x['distance_mm'] is None),
            'A7_without_locked_part': sorted(x['net'] for x in added if x['distance_mm'] is None)},
        'kept_nets_whose_position_changed_within_their_link': sum(1 for l in links_out for p in l['positions'] or [] if p['kind'] == 'signal'
                                                 and p['net'] in home and home[p['net']] == l['id']
                                                 and p['pos'] != next(q['pos'] for x in alloc['links'] if x['id'] == l['id']
                                                                      for q in x['positions'] if q.get('net') == p['net'])),
        'links': links_out,
    }
    if with_check4:
        res['check4'] = check4({l['id']: l for l in gate['links']}, links_out)
    (out_dir / 'a7-dryrun.json').write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: res[k] for k in ('jr_k_crossings_by_kind', 'jr_k_classes', 'freed_link_nets', 'kept', 'new',
                                         'total_allocation_errors', 'positions_per_class', 'longest_added_distance_mm')}, indent=1))
    print('moved', len(moved), 'added', len(added), 'no_fit', len(missing))
    for x in missing[:20]:
        print(' no fit', x)


if __name__ == '__main__':
    main(sys.argv[1], '--check4' in sys.argv[2:])
