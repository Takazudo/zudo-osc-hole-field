"""DS-248 (d): regenerate the flat-link net allocation from the current board netlists.

For each front board F the nets to carry are the nets present on both F and the tracked K board (rails and AGND excluded;
DS-346);
the JL-P pass-through links carry the nets present on both JL and P. Positions of nets that still cross on that board
stay; positions of nets that no longer cross on that board are freed; the SUB_SEL_A/B planning positions become
labelled spares; each newly crossing net takes a free position on one of its own board's links where the DS-62 order
(rule a8, links_gate.allocation_errors) still holds. A net with no such position is listed under no_free_position.
The link sites, sizes and geometry of link-gate.json are unchanged; this writes a separate allocation record.
Run from the repository root: python3 scripts/stack/geometry/link_net_allocation.py [--check]
Every input must exist, or the run exits non-zero before reading anything."""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/stack/geometry'))
sys.path.insert(0, str(ROOT))
import links_gate as lg  # noqa: E402
from design.spec.modules.io_partition import AMP_MAPS  # noqa: E402
from scripts.schgen.project_boards import project, interface_family  # noqa: E402

GATE = 'design/stack/geometry/links/link-gate.json'
OUT = 'design/stack/geometry/links/link-net-allocation.json'
# DS-346 (STOP item 3): the tracked K board is the allocation source; an untracked candidate is no longer read.
K_FILE = 'boards/osc-core/osc-core.kicad_pcb'
# DS-350 (3), review of e1b21029 item A: P is the synced layout board (the routed draft carries no FH12 part)
FRONT = {'JL': 'boards/osc-jack-left/osc-jack-left.kicad_pcb', 'JR': 'boards/osc-jack-right/osc-jack-right.kicad_pcb',
         'P': 'boards/osc-control/osc-control-layout.kicad_pcb', 'O1': 'boards/osc-octave-1/osc-octave-1.kicad_pcb',
         'O3': 'boards/osc-octave-3/osc-octave-3.kicad_pcb', 'O5': 'boards/osc-octave-5/osc-octave-5.kicad_pcb'}
RAILS = {'AGND', '+12V', '-12V', '+5V', '+12V_IN', '-12V_IN', '+5V_IN'}
SPARE = re.compile(r'SUB_SEL_[AB] \(planning\)$')


def sha(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def nets(path):
    return {n for n in re.findall(r'\(net "([^"]+)"\)', (ROOT / path).read_text()) if not n.startswith('unconnected-')}


PARTITION = 'design/partition/partition.json'
GATE_OPTIONS = 'design/stack/geometry/links/link-gate-options.json'
CLASSES = 'design/stack/link-electrical/inputs.json'


def inputs():
    """The files this generator reads directly, then every file links_gate.load_inputs() reads. Not listed: the
    schematic specification (spec modules, symbols and footprints) that spec_source() reads through
    io_partition60.source_data() when a target net has a tie class."""
    return list(dict.fromkeys([GATE, K_FILE, *FRONT.values(), PARTITION, GATE_OPTIONS, CLASSES, *lg.load_input_files()]))


# exact logic MPNs of the specification; a tie output whose op-amp follows one of them is a gate output (T4)
LOGIC_MPNS = {'CD74HC221M96', 'SN74HC00DR', 'SN74HC14DR', 'SN74HC74DR'}


def spec_source():
    """(packages, nets, units) of the specification, read only when a target net has a tie class."""
    sys.path.insert(0, str(ROOT / 'scripts/checks'))
    import io_partition60 as ip
    packages, spec_nets, _sensitive, units = ip.source_data()
    return packages, spec_nets, units


def gate_output(net, packages, spec_nets, units):
    """The tie output's R_ISO_B, R_ISO_A and output op-amp lead to the plus input; a logic output there is a gate."""
    pins = {}
    for u in units:
        pins.setdefault((u['ref'], u['unit']), {}).update(u['pins'])
    flat = {}
    for (ref, _unit), ps in pins.items():
        flat.setdefault(ref, {}).update(ps)

    def far(m):
        return [n for p, n in flat.get(m['ref'], {}).items() if p != m['pin'] and n]

    for b in (m for m in spec_nets.get(net, ()) if m['role'] == 'general_output:R_ISO_B'):
        for mid in far(b):
            for a in (m for m in spec_nets.get(mid, ()) if m['role'] == 'general_output:R_ISO_A'):
                for drive in far(a):
                    for o in (m for m in spec_nets.get(drive, ()) if m['role'] == 'general_output:A'):
                        for out, _minus, plus in AMP_MAPS:
                            if o['pin'] != out:
                                continue
                            plus_net = pins.get((o['ref'], o.get('unit', 1)), {}).get(plus)
                            return any(m['type'] == 'output' and packages.get(m['ref'], {}).get('mpn') in LOGIC_MPNS
                                       for m in spec_nets.get(plus_net, ()))
    return False


def spec_fields(net, c, packages, spec_nets, units):
    """DS-346 T2/T4 fields from the specification roles: 'led' names the one panel LED on an LED or CLIP net,
    'gate' marks a TIE_OUTPUT driven from a logic output. An LED net with no single LED gets no field (T2 then fails)."""
    if c in lg.LED_CLASSES:
        led = lg.led_identity([net], spec_nets).get(net)
        return {'led': led} if led else {}
    if c == 'TIE_OUTPUT':
        return {'gate': gate_output(net, packages, spec_nets, units)}
    return {}


def place_nets(pos, todo, cls, fields, order):
    """Place each net of todo on a free position of one link where rule a8 holds. Both nets of one LED (same
    'led') form one unit and take two adjacent positions together, so T2 can hold. When one net of an LED is
    already held on a link, the new one takes a free position next to it; failing that, the held net is freed and
    both are placed together (its entry in `added` names where it came from). An LED named by more than two nets is
    refused with a reason. Returns (pos, added, missing)."""
    units, pairs = [], {}
    for n in sorted(todo, key=lambda n: (cls(n), n)):
        led = fields.get(n, {}).get('led')
        if cls(n) in lg.LED_CLASSES and led:
            if led not in pairs:
                pairs[led] = []
                units.append(pairs[led])
            pairs[led].append(n)
        else:
            units.append([n])
    held_by_led = {}
    for lid, ps in pos.items():
        for p in ps:
            if p['kind'] == 'signal' and p.get('class') in lg.LED_CLASSES and p.get('led'):
                held_by_led.setdefault(p['led'], []).append((lid, p['pos'], p['net']))

    def signal(s, n):
        return {'pos': s, 'kind': 'signal', 'net': n, 'class': cls(n), 'site': 'netlist', **fields.get(n, {})}

    def fits(lid, slots, unit):
        ps = pos[lid]
        if any(s < 1 or s > len(ps) or ps[s - 1]['kind'] != 'unused' for s in slots):
            return None
        trial = [dict(q) for q in ps]
        for s, n in zip(slots, unit):
            trial[s - 1] = signal(s, n)
        if all(cls(n) != 'UNCLASSIFIED' for n in unit) and not lg.allocation_errors(trial, adapter_order=order):
            return trial
        return None

    def anywhere(unit):
        for lid in sorted(pos, key=lambda i: -sum(1 for p in pos[i] if p['kind'] == 'unused')):
            for p in pos[lid]:
                slots = [p['pos'] + k for k in range(len(unit))]
                trial = fits(lid, slots, unit)
                if trial is not None:
                    pos[lid] = trial
                    return lid, slots
        return None

    added, missing = [], []
    for unit in units:
        led = fields.get(unit[0], {}).get('led') if cls(unit[0]) in lg.LED_CLASSES else None
        held = held_by_led.get(led, []) if led else []
        if led and len(unit) + len(held) > 2:
            why = 'LED %s is named by %d nets; one LED pairs two' % (led, len(unit) + len(held))
            missing += [{'net': n, 'class': cls(n), 'reason': why} for n in unit]
            continue
        placed, moved = None, None
        if held:
            lid, hp, hn = held[0]
            for s in (hp + 1, hp - 1):
                trial = fits(lid, [s], unit)
                if trial is not None:
                    pos[lid] = trial
                    placed = (lid, [s])
                    break
            if placed is None:
                saved = pos[lid][hp - 1]
                pos[lid][hp - 1] = {'pos': hp, 'kind': 'unused'}
                unit = sorted(unit + [hn], key=lambda n: (cls(n), n))
                placed = anywhere(unit)
                if placed is None:
                    pos[lid][hp - 1] = saved
                    unit = [n for n in unit if n != hn]
                else:
                    moved = (hn, {'link': lid, 'pos': hp})
        else:
            placed = anywhere(unit)
        if placed:
            added += [{'link': placed[0], 'pos': s, 'net': n, 'class': cls(n), **fields.get(n, {}),
                       **({'moved_from': moved[1]} if moved and n == moved[0] else {})}
                      for s, n in zip(placed[1], unit)]
        else:
            missing += [{'net': n, 'class': cls(n)} for n in unit]
    return pos, added, missing


def kept_after_moves(kept, added):
    """A held LED net moved to sit with its new mate is reported once, in added (with moved_from), not as kept."""
    moved = {x['net'] for x in added if 'moved_from' in x}
    return [n for n in kept if n not in moved]


def build():
    """The allocation record from the current boards, without writing it (DS-377 (2) fresh evaluation reads it)."""
    missing = [p for p in inputs() if not (ROOT / p).is_file()]
    if missing:
        raise SystemExit('link net allocation: missing input ' + ', '.join(missing))
    gate = json.loads((ROOT / GATE).read_text())
    k_path = K_FILE
    part, _sf, _si, _s2i, _fam, _inst, canon = project()
    for b in ('JL', 'JR', 'P', 'O1', 'O3', 'O5', 'K'):
        interface_family(b, part, canon)
    name = lambda t: canon.get(t, t)  # noqa: E731
    inp = lg.load_inputs()
    rules = lg.class_rule_list(inp)
    kinds = lg.partition_kinds(inp['partition'])
    order = list(inp['gopts']['adapters']['order'])

    def cls(n):
        try:
            return lg.classify(n, kinds, rules)
        except ValueError:
            return 'UNCLASSIFIED'

    K = nets(k_path)
    F = {b: nets(p) for b, p in FRONT.items()}
    target = {b: sorted(name(t) for t in (F[b] & K) - RAILS) for b in FRONT}
    target['JL-P'] = sorted(name(t) for t in (F['JL'] & F['P']) - RAILS - K)
    groups = {}
    for l in gate['links']:
        if not l.get('placed'):
            continue
        key = 'JL-P' if l['joint'] == 'JL-P via K' else l['front_board']
        groups.setdefault(key, []).append(l)
    tie_nets = sorted({n for v in target.values() for n in v if cls(n) in lg.TIE_CLASSES})
    fields = {}
    if tie_nets:
        source = spec_source()
        fields = {n: f for n in tie_nets if (f := spec_fields(n, cls(n), *source))}
    out_links, boards, stop = [], {}, []
    for key in ('JL', 'JR', 'P', 'O1', 'O3', 'O5', 'JL-P'):
        T = set(target[key])
        ls = groups.get(key, [])
        if key == 'JL-P':      # each pass-through net uses one link on JL and one on P
            sides = {'JL': [l for l in ls if l['front_board'] == 'JL'], 'P': [l for l in ls if l['front_board'] == 'P']}
        else:
            sides = {key: ls}
        rep = {'target': len(T), 'kept': [], 'freed': [], 'added': [], 'spares': [], 'no_free_position': []}
        for side, sl in sides.items():
            pos = {l['id']: [dict(p) for p in l['positions']] for l in sl}
            held = set()
            for lid, ps in pos.items():
                for p in ps:
                    if p['kind'] != 'signal':
                        continue
                    if SPARE.search(p['net']):
                        rep['spares'].append({'link': lid, 'pos': p['pos'], 'label': 'spare: ' + p['net'].replace(' (planning)', '')})
                        ps[p['pos'] - 1] = {'pos': p['pos'], 'kind': 'spare', 'label': p['net'].replace(' (planning)', '')}
                    elif p['net'] in T:
                        rep['kept'].append(p['net']); held.add(p['net'])
                        p.update(fields.get(p['net'], {}))
                    else:
                        rep['freed'].append({'link': lid, 'pos': p['pos'], 'net': p['net']})
                        ps[p['pos'] - 1] = {'pos': p['pos'], 'kind': 'unused'}
            pos, added, missing = place_nets(pos, T - held, cls, fields, order)
            rep['kept'] = kept_after_moves(rep['kept'], added)
            rep['added'] += added
            for x in missing:
                rep['no_free_position'].append({**x, 'board': side})
                stop.append(f"{x['net']} ({x['class']}) has no free position on the {side} links")
            for l in sl:
                ps = pos[l['id']]
                errs = lg.allocation_errors([p if p['kind'] != 'spare' else {'pos': p['pos'], 'kind': 'unused'} for p in ps], adapter_order=order)
                out_links.append({'id': l['id'], 'joint': l['joint'], 'front_board': l['front_board'], 'size': l['size'],
                                  'signals': sum(1 for p in ps if p['kind'] == 'signal'), 'positions': ps,
                                  'allocation_errors_a8': errs})
        rep['kept'] = len(rep['kept'])
        boards[key] = rep
    res = {
        'schema_version': 1,
        'status': 'DERIVED net allocation for the flat links from the current board netlists (DS-248 d); link sites and sizes from link-gate.json unchanged; unvalidated drafts; K pass-through nets for JL-P are not yet in K\'s schematic source (FH12 source task)',
        'provenance': {'generator': 'scripts/stack/geometry/link_net_allocation.py', 'input_sha256': {**{p: sha(p) for p in [GATE, k_path, *FRONT.values(), PARTITION, GATE_OPTIONS]},
                                                       CLASSES + '#classes': lg.pinned_object(inp['class_rules']),
                                                       CLASSES + '#tie_classes': lg.pinned_object(inp['tie_classes'])},
                       'K_netlist': k_path, 'names': 'project_boards.net_token canon (board files store hashed tokens)'},
        'rules': {'carry': 'nets on both the front board and K, rails and AGND excluded; JL-P: nets on both JL and P and not on K',
                  'order': 'DS-62 with DS-77 to DS-79 (links_gate.allocation_errors rule a8); unused positions count as grounds',
                  'spares': 'SUB_SEL_A/B planning positions become labelled spares (DS-248 d)',
                  'stop': 'a net with no free position on its own board links (DS-248)'},
        'summary': {k: {'target': v['target'], 'kept': v['kept'], 'freed': len(v['freed']), 'added': len(v['added']), 'spares': len(v['spares']),
                        'no_free_position': len(v['no_free_position'])} for k, v in boards.items()},
        'stop': stop,
        'flags': {'unused_pin_nets_crossing': sorted({x['net'] for v in boards.values() for x in v['added'] if 'UNUSED' in x['net']}),
                  'note': 'an unused op-amp pin net present on both boards is carried as found; whether it should cross at all is a schematic question'},
        'nets_check': {'rule': 'every signal of a link is on its front board and on K (JL-P links: on JL and P, not on K, pending the K pass-through)',
                       'failing_links': sorted({l['id'] for l in out_links for p in l['positions'] if p['kind'] == 'signal'
                                                and not (p['net'] in target['JL-P'] if l['joint'] == 'JL-P via K' else p['net'] in target[l['front_board']])})},
        'links_with_allocation_errors': [l['id'] for l in out_links if l['allocation_errors_a8']],
        'boards': boards, 'links': out_links,
    }
    return res


def main():
    check = sys.argv[1:] == ['--check']
    res = build()
    stop = res['stop']
    text = json.dumps(res, indent=1) + '\n'
    if check:
        if (ROOT / OUT).read_text() != text:
            raise SystemExit(f'drift: {OUT}')
        print('link net allocation current')
        return
    (ROOT / OUT).write_text(text)
    print(json.dumps(res['summary'], indent=1))
    print('STOP' if stop else 'no stop', len(stop))
    for s in stop[:40]:
        print(' ', s)
    print('allocation errors:', res['links_with_allocation_errors'])


if __name__ == '__main__':
    main()
