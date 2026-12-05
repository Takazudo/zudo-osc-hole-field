"""SUB toggle source task, stage 2 Model row (brief D Revision 4): pin-map parity and the gate-level replay, both read
from the exported variant netlists (K and P), never from the transform's own tables.

- Pin-map parity: the SN74HC74DR and SN74HC00DR of each SUB oscillator carry divider.pins and gating.nand_pins pin by
  pin; the seven Schmitt sections of gating.schmitt_sections exist as input/output pairs on SN74HC14DR sections; the
  passive pins equal parts.added_K; the toggle on P equals toggle.pins.
- Gate-level replay: the gate network (HC14 sections, HC00 units, HC74 units with the pin functions of the bundles as
  scripts/stack/sub_toggle uses them) is rebuilt from the netlist pins and simulated with that study's event model
  (Sim, delay_sets, assert_mode) for every row of spec.json state_table, every initial flip-flop state and every delay
  set. Select-line levels of the position rows come from the toggle pins on P and the series resistors on K.
Ideal logic model only; VOL/VOH, bounce and the toggle contact map stay open evidence needs."""
import itertools
import json
import re
import sys
import unittest
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'scripts/stack/sub_toggle'))
sys.path.insert(0, str(ROOT))
import sub_toggle as st  # noqa: E402
import test_sub_toggle as tst  # noqa: E402
from scripts.schgen.verify_cross_board import components  # noqa: E402
from scripts.schgen.verify_netlist import exported_pin_nets  # noqa: E402
from scripts.schgen.core import children  # noqa: E402

HC14 = {('1', '2'), ('3', '4'), ('5', '6'), ('9', '8'), ('11', '10'), ('13', '12')}
INDEX = {'O2': 12, 'O4': 14}
TOGGLE = {'O2': 'SW201', 'O4': 'SW401'}


def value(comp):
    return children(comp, 'value')[0][1]


def strip(net, inst):
    if net is None:
        return None
    return net[len(f'/{inst}/'):] if net.startswith(f'/{inst}/') else net


def board_view(netlists, canon):
    pins, comps = {}, {}
    for data in netlists.values():
        for k, t in exported_pin_nets(data).items():
            pins[k] = canon.get(t, t) if t is not None else None
        comps.update(components(data))
    return pins, comps


def oscillator(pins, comps, inst):
    lo, hi = INDEX[inst] * 100, INDEX[inst] * 100 + 99
    refs = defaultdict(list)
    for r, c in comps.items():
        m = re.fullmatch(r'(U|RB|R|C)(\d+)', r)
        if m and lo <= int(m[2]) <= hi:
            refs[value(c)].append(r)
    p = defaultdict(dict)
    for (r, pin), n in pins.items():
        p[r][pin] = strip(n, inst)
    return refs, p


def parity(pins, comps, inst, spec):
    refs, p = oscillator(pins, comps, inst)
    bad = []
    if len(refs['SN74HC74DR']) != 1 or len(refs['SN74HC00DR']) != 1:
        bad.append(f'{inst}: {len(refs["SN74HC74DR"])} SN74HC74DR, {len(refs["SN74HC00DR"])} SN74HC00DR')
        return bad, {}
    ff, nand = refs['SN74HC74DR'][0], refs['SN74HC00DR'][0]
    for ref, want in ((ff, spec['divider']['pins']), (nand, spec['gating']['nand_pins'])):
        for pin, net in want.items():
            if p[ref].get(pin, '<absent>') != net:
                bad.append(f'{inst} {ref}.{pin}: netlist {p[ref].get(pin)!r}, spec.json {net!r}')
    all_sections = [(r, i, o) for r in refs['SN74HC14DR'] for i, o in sorted(HC14)]
    sections = {(p[r][i], p[r][o]): (r, i, o) for r, i, o in all_sections}
    found = {}
    for s in spec['gating']['schmitt_sections']:
        hit = sections.get((s['in'], s['out']))
        if hit is None:
            bad.append(f'{inst}: Schmitt section {s["in"]} -> {s["out"]} not in the netlist')
        else:
            found[s['out']] = hit
    used = set(found.values())
    spare = [(r, i, o) for (r, i, o) in all_sections if (r, i, o) not in used and p[r][i] == 'AGND' and p[r][o] is None]
    other = [(r, i, o) for (r, i, o) in all_sections if (r, i, o) not in used and (r, i, o) not in spare]
    # the one section in use before this task: the SYNC chain, unit 1 of the SYNC package (output SYNC_GATE)
    if len(other) != 1 or other[0][1:] != ('1', '2') or p[other[0][0]]['2'] != 'SYNC_GATE':
        bad.append(f'{inst}: Schmitt sections outside spec.json and the SYNC chain: {other}')
    if len(spare) != 4:
        bad.append(f'{inst}: {len(spare)} grounded spare Schmitt sections, 4 expected (gating.schmitt_packing)')
    lo = INDEX[inst] * 100
    two_pin = Counter(json.dumps(pp, sort_keys=True) for r, pp in p.items()
                      if re.fullmatch(r'(RB|R|C)(\d+)', r) and lo <= int(re.sub(r'\D', '', r)) <= lo + 99)
    want = Counter(json.dumps(x['pins'], sort_keys=True) for x in spec['parts']['added_K'] if 'pins' in x)
    for k, n in want.items():
        if two_pin[k] < n:
            bad.append(f'{inst}: passive pins {k}: {two_pin[k]} in the netlist, {n} in parts.added_K')
    tg = p.get(TOGGLE[inst], {})
    if tg != spec['toggle']['pins']:
        bad.append(f'{inst} {TOGGLE[inst]}: {tg}, toggle.pins {spec["toggle"]["pins"]}')
    return bad, {'ff': ff, 'nand': nand, 'schmitt_sections': {k: list(v) for k, v in found.items()},
                 'schmitt_spare_sections': [list(x) for x in sorted(spare)], 'sync_chain_section': [list(x) for x in other],
                 'hc14_packages': sorted(refs['SN74HC14DR'])}


def gate_network(pins, comps, inst):
    refs, p = oscillator(pins, comps, inst)
    gates, ffs = [], []
    for r in refs['SN74HC14DR']:
        for i, o in sorted(HC14):
            if p[r][i] not in ('AGND', None) and p[r][o] is not None:
                gates.append({'type': 'INV', 'in': (p[r][i],), 'out': p[r][o]})
    for r in refs['SN74HC00DR']:
        for a, b, y in st.NAND_UNITS:
            gates.append({'type': 'NAND', 'in': (p[r][a], p[r][b]), 'out': p[r][y]})
    for r in refs['SN74HC74DR']:
        for unit in st.FF_UNITS:
            ffs.append({k: p[r][pin] for k, pin in unit.items()})
    return {'gates': gates, 'flipflops': ffs}, p


def select_inputs(p, inst):
    """Toggle positions -> levels at the Schmitt inputs, through the netlist: the closed throw grounds its select
    line; each select line reaches its debounced node through its series resistor."""
    tg = p[TOGGLE[inst]]
    common = tg['2']
    if common != 'AGND':
        return None, f'toggle common is {common}'
    lines = {tg['3']: 'pin 3', tg['1']: 'pin 1'}
    debounced = {}
    for r, pp in p.items():
        if re.fullmatch(r'RB?\d+', r) and len(pp) == 2:
            a, b = pp.get('1'), pp.get('2')
            for x, y in ((a, b), (b, a)):
                if x in lines and y not in ('+5V', 'AGND'):
                    debounced[x] = y
    if set(debounced) != set(lines):
        return None, f'series resistors found for {sorted(debounced)}'
    pos = {'PUL': tg['3'], '-1': None, '-2': tg['1']}
    return {name: {debounced[l]: (0 if l == closed else 1) for l in lines} for name, closed in pos.items()}, debounced


def run(net, levels, init, delays, period=10000, saw_high=3000, cycles=24, pulse_duty=0.5, pulse_phase=1700):
    sim = st.Sim(json.loads(json.dumps(net)), delays, init, {**levels, 'SAW_LOGIC': 0, 'PULSE_LOGIC': 0})
    resets = [1000 + k * period for k in range(cycles)]
    for k, t in enumerate(resets):
        sim.drive(t, 'SAW_LOGIC', 1)
        sim.drive(t + saw_high, 'SAW_LOGIC', 0)
    end = resets[-1] + 2 * period
    t = pulse_phase
    while t < end:
        sim.drive(t, 'PULSE_LOGIC', 1)
        sim.drive(t + int(period * pulse_duty), 'PULSE_LOGIC', 0)
        t += period
    sim.run_until(end)
    sim.resets, sim.end = resets, end
    return sim


def replay(pins, comps, inst, spec):
    net, p = gate_network(pins, comps, inst)
    for g in net['gates']:
        g['in'] = tuple(g['in'])
    positions, debounced = select_inputs(p, inst)
    if positions is None:
        return {'ok': False, 'why': debounced}
    a_node, b_node = debounced.get('SUB_SEL_A'), debounced.get('SUB_SEL_B')
    tc = unittest.TestCase()
    rows, runs, fails = [], 0, []
    names = {'PUL position (pin-3 throw closed)': 'PUL', '-1 position (centre, both open)': '-1',
             '-2 position (pin-1 throw closed)': '-2'}
    for row in spec['state_table']:
        if row['kind'] == 'position':
            levels = positions[names[row['state']]]
            derived = (levels[a_node], levels[b_node])
            if derived != (row['sel_a'], row['sel_b']):
                fails.append(f'{row["state"]}: toggle gives {derived}, the table {(row["sel_a"], row["sel_b"])}')
        else:
            levels = {a_node: row['sel_a'], b_node: row['sel_b']}
        ok = True
        for init in itertools.product((0, 1), repeat=2):
            for delays in st.delay_sets():
                runs += 1
                sim = run(net, levels, list(init), delays)
                try:
                    tc.assertEqual(sim.violations, [])
                    tst.assert_mode(tc, sim, row['mode'], f'{inst} {row["state"]} init={init}')
                except AssertionError as e:
                    ok = False
                    fails.append(str(e)[:200])
        rows.append({'state': row['state'], 'mode': row['mode'], 'sel': [levels[a_node], levels[b_node]], 'ok': ok})
    return {'ok': not fails, 'gates': len(net['gates']), 'flipflops': len(net['flipflops']), 'runs': runs,
            'rows': rows, 'failures': fails[:10], 'debounced_nodes': debounced}
