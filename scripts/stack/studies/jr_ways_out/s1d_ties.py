"""JR ways out (DS-343, brief Addendum 1) stage 1d: tie census for S3 and its link positions. Host python, desk only.

Usage: s1d_ties.py OUT.json   (repository root)
Inputs: s1a-census.json (the 75 panel ties of S3 and the 49 link nets that become local to K), the C4 trial start board
extract (pads and nets), link-gate.json (the 7 JR-K links and their position classes), the TMUX7412FRRPR owner pin map,
and design/reports/current/compact-led-61.json, envelope.json and mix4_vca.json (LED current figures).
Kind per tie: "jack input" (tip to a TMUX7412 S1, the jack-input fault isolation switch), "jack output" (tip to a series
resistor), "LED" (an LED pad of locked hardware); switch contacts and pots: none on JR. "Drives": the moved parts on the net
and the integrated-circuit pins they reach through series two-pad parts (up to three parts away). Node-side check: a jack input whose net reaches an
integrated-circuit pin other than the TMUX7412 S1, or no protection part, is a STOP.
Positions (DS-77 and DS-343): every unused position is AGND and counts as a ground. The 49 freed link nets leave their
positions unused. Existing signals and classes stay where they are. A new tie takes an unused position whose neighbours
are not signals, except an LED net may sit beside its own LED's other net (an LED pair: ground on each outer side, never at
position 1 or 40, no audio or CV tie beside it); a jack input (high impedance) is never at position 1 or 40 (ground on both sides); a jack output
follows the present pattern (no signal beside it). Order: LED pairs, then jack inputs, then jack outputs; each into the
lowest link and position that fits. A tie that does not fit goes to an added 40-way link filled the same way. More than
one added link is a STOP. Unvalidated draft tooling.
"""
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
S3 = ['M4A', 'M4B', 'E5', 'E6', 'E3', 'W1']
T = ROOT / '.circuit-cache/jr-relief-cap/trial/D/jr-L2'


def main(out_p):
    s1 = json.loads((HERE / 's1a-census.json').read_text())
    ext = json.loads((T / 'extract.json').read_text())
    gate = json.loads((ROOT / 'design/stack/geometry/links/link-gate.json').read_text())
    tm = json.loads((ROOT / '.claude/skills/component-ti-tmux7412frrpr/pin-map.json').read_text())['pin_maps'][0]['pins']
    tmux_name = {p['footprint_pad']: p['name'] for p in tm}
    fps = {f['ref']: f for f in ext['footprints']}
    pads = collections.defaultdict(list)
    for f in ext['footprints']:
        for p in f['pads']:
            pads[p['net']].append((f['ref'], p['num']))
    ties = [t for n in S3 for t in s1['per_instance_nets'][n]['panel_ties']]
    freed = {t['source'] for n in S3 for t in s1['per_instance_nets'][n]['becoming_local']}
    rows, stops = [], []
    for t in ties:
        ps = pads[t['net']]
        hw = [(r, p) for r, p in ps if r in t['locked']]
        mv = [(r, p) for r, p in ps if r not in t['locked']]
        fpid = fps[hw[0][0]]['fpid']
        if 'Jack' in fpid:
            tmux = [(r, p) for r, p in mv if 'TMUX7412' in fps[r]['value']]
            kind = 'jack input' if tmux else 'jack output'
        elif 'LED' in fpid:
            kind = 'LED'
        else:
            kind = 'other'
        drives = []
        for r, p in mv:
            far, seen, front = set(), {r}, [(r, p)]
            for _ in range(3):   # through series two-pad parts, up to three parts away
                nxt = []
                for r1, p1 in front:
                    for q in fps[r1]['pads']:
                        if q['num'] in (p1, '') or q['net'] in ('AGND', '+12V', '-12V', '+5V', t['net']):
                            continue
                        for r2, p2 in pads[q['net']]:
                            if r2 in seen:
                                continue
                            seen.add(r2)
                            if r2.startswith('U'):
                                far.add(f'{r2}.{p2}')
                            elif len(fps[r2]['pads']) == 2:
                                nxt.append((r2, p2))
                front = nxt
                if far:
                    break
            far = sorted(far)
            if 'TMUX7412' in fps[r]['value']:   # S1 passes to D1 (pin map); list what D1 reaches instead
                d1 = next(q['net'] for q in fps[r]['pads'] if tmux_name.get(q['num']) == 'D1')
                far = sorted(f'{r2}.{p2}' for r2, p2 in pads[d1] if r2 != r)
            drives.append({'part': f'{r}.{p}', 'value': fps[r]['value'], 'pin_name': tmux_name.get(p) if 'TMUX7412' in fps[r]['value'] else None,
                           'reaches_ic_pins': far[:6]})
        node_side = None
        if kind == 'jack input':
            ics = [(r, p) for r, p in mv if r.startswith('U')]
            node_side = not (ics and all('TMUX7412' in fps[r]['value'] and tmux_name.get(p) == 'S1' for r, p in ics))
            if node_side:
                stops.append(t['source'])
        rows.append({'net': t['net'], 'source': t['source'], 'kind': kind, 'hardware': [f'{r}.{p}' for r, p in hw],
                     'drives': drives, 'stay_on_jr': [f'{r}.{p}' for r, p in hw], 'move_to_k': [f'{r}.{p}' for r, p in mv],
                     'node_side_of_an_input': node_side,
                     'protection_and_input_parts_move': (all(r not in t['locked'] for r, _ in mv) if kind == 'jack input' else None)})
    # LED pairs by hardware part
    led = collections.defaultdict(list)
    for r in rows:
        if r['kind'] == 'LED':
            led[r['hardware'][0].split('.')[0]].append(r)
    # positions
    links = []
    for l in gate['links']:
        if l['joint'] != 'JR-K' or not l['placed']:
            continue
        pos = []
        for p in sorted(l['positions'], key=lambda p: p['pos']):
            if p['kind'] == 'signal' and p['net'] in freed:
                pos.append({'pos': p['pos'], 'kind': 'unused', 'was': p['net']})
            else:
                pos.append({'pos': p['pos'], 'kind': p['kind'], 'net': p.get('net'), 'class': p.get('class')})
        links.append({'id': l['id'], 'positions': pos})
    freed_found = sum(1 for l in links for p in l['positions'] if p.get('was'))

    def free(l, i):
        return 0 <= i < 40 and l['positions'][i]['kind'] == 'unused'

    def not_sig(l, i, partner=None):
        return i < 0 or i >= 40 or l['positions'][i]['kind'] != 'signal' or (partner is not None and l['positions'][i].get('net') == partner)

    def put(l, i, r, cls):
        l['positions'][i] = {'pos': i + 1, 'kind': 'signal', 'net': r['source'], 'class': cls, 'tie': True}

    def place_pair(l, a, b):
        for i in range(1, 38):   # not at position 1 or 40: each LED net keeps a ground beside it
            if free(l, i) and free(l, i + 1) and not_sig(l, i - 1) and not_sig(l, i + 2):
                put(l, i, a, 'LED'); put(l, i + 1, b, 'LED')
                return True
        return False

    def place_one(l, r, cls, inner):
        for i in range(40):
            if inner and i in (0, 39):
                continue
            if free(l, i) and not_sig(l, i - 1) and not_sig(l, i + 1):
                put(l, i, r, cls)
                return True
        return False
    added = []

    def new_link():
        l = {'id': f'JR-K-JR-L{8 + len(added):02d} (added)', 'positions': [{'pos': i + 1, 'kind': 'unused'} for i in range(40)]}
        added.append(l)
        return l
    order = [('pair', v) for _, v in sorted(led.items())] + [('one', r) for r in rows if r['kind'] == 'jack input'] + \
            [('one', r) for r in rows if r['kind'] == 'jack output']
    for how, x in order:
        for l in links + added + [None]:
            if l is None:
                l = new_link()
            if how == 'pair':
                if len(x) == 2:
                    if place_pair(l, *x):
                        break
                elif place_one(l, x[0], 'LED', False):
                    break
            else:
                cls = 'TIE-HIGH-Z' if x['kind'] == 'jack input' else 'TIE-OUTPUT'
                if place_one(l, x, cls, x['kind'] == 'jack input'):
                    break
    cnt = lambda ls, k: sum(1 for l in ls for p in l['positions'] if p['kind'] == k)
    # neighbour audit
    bad = []
    for l in links + added:
        P = l['positions']
        for i, p in enumerate(P):
            if not p.get('tie'):
                continue
            nb = [P[j] for j in (i - 1, i + 1) if 0 <= j < 40]
            if p['class'] == 'TIE-HIGH-Z' and (i in (0, 39) or any(q['kind'] == 'signal' for q in nb)):
                bad.append((l['id'], p['pos']))
            if p['class'] == 'LED' and (any(q['kind'] == 'signal' and q.get('class') != 'LED' for q in nb) or not any(q['kind'] != 'signal' for q in nb)):
                bad.append((l['id'], p['pos']))
    kinds = collections.Counter(r['kind'] for r in rows)
    comp = json.loads((ROOT / 'design/reports/current/compact-led-61.json').read_text())
    env = json.loads((ROOT / 'design/reports/current/envelope.json').read_text())
    mix = json.loads((ROOT / 'design/reports/current/mix4_vca.json').read_text())
    leds = {}
    for ref, v in sorted(led.items()):
        val = fps[ref]['value']
        src = v[0]['source']
        if 'CLIP' in src or 'C8321d8' in src or 'APG1005' in val:
            cur = {'kind': 'pre-level clip LED (red)', 'typical_mA': 0.25, 'planning_mA': 1.1,
                   'source': 'design/reports/current/mix4_vca.json breakdown "pre-level clip LED" (24 V across 22.1 kohm plus LED)'}
        elif any(d['value'].startswith('BAS16') for x in v for d in x['drives']):
            cur = {'kind': 'magnitude LED (white, diode-steered)', 'typical_mA': 0.25, 'planning_mA': 1.25,
                   'worst_mA': comp['branches']['magnitude_white']['worst_zero_diode_drop_mA'],
                   'source': 'design/reports/current/: envelope.json "Three magnitude LEDs", mix4_vca.json "magnitude indicators", '
                             'wavefolder.json "Three magnitude LEDs" (each 0.25 typical, 1.25 planning per rail); compact-led-61.json '
                             'magnitude_white worst case'}
        else:
            cur = 'NOT AVAILABLE'
        leds[ref] = {'value': val, 'nets': [x['source'] for x in v], 'current': cur}
    out = {'status': 'UNVALIDATED DRAFT', 'rule': __doc__, 'set': S3, 'ties': len(rows), 'kinds': dict(kinds),
           'node_side_stops': stops, 'led_parts': len(led), 'led_nets': kinds['LED'],
           'freed_positions_found': freed_found, 'freed_expected': len(freed),
           'positions': {'present_links_after': {'signals': cnt(links, 'signal'), 'grounds': cnt(links, 'ground'), 'unused': cnt(links, 'unused')},
                         'added_links': len(added),
                         'added_links_detail': [{'id': l['id'], 'signals': cnt([l], 'signal'), 'unused_as_ground': cnt([l], 'unused')} for l in added],
                         'ties_placed': sum(1 for l in links + added for p in l['positions'] if p.get('tie')),
                         'neighbour_rule_breaches': bad},
           'links_after': [{'id': l['id'], 'positions': [(p['pos'], p['kind'], p.get('class'), p.get('net')) for p in l['positions']]} for l in links + added],
           'led_currents': leds, 'stop': bool(stops) or len(added) > 1,
           'rows': rows}
    Path(out_p).write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n')
    print(json.dumps({k: out[k] for k in ('ties', 'kinds', 'node_side_stops', 'led_parts', 'freed_positions_found', 'freed_expected', 'stop')}))
    print(json.dumps(out['positions']))
    print(collections.Counter(json.dumps(v['current'])[:60] for v in leds.values()))


if __name__ == '__main__':
    main(sys.argv[1])
