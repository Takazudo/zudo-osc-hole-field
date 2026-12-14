"""DS-248 (d): regenerate the flat-link net allocation from the current board netlists.

For each front board F the nets to carry are the nets present on both F and the tracked K board (rails and AGND excluded;
DS-346);
the JL-P pass-through links carry the nets present on both JL and P. Positions of nets that still cross on that board
stay; positions of nets that no longer cross on that board are freed; the SUB_SEL_A/B planning positions become
labelled spares; each newly crossing net takes a free position on one of its own board's links where the DS-62 order
(rule a8, links_gate.allocation_errors) still holds. A net with no such position is listed under no_free_position.
The link sites, sizes and geometry of link-gate.json are unchanged; this writes a separate allocation record.
Run from the repository root: python3 scripts/stack/geometry/link_net_allocation.py [--check]
The FH12 allocation of the S3 state (DS-387 (2), section below): ... link_net_allocation.py --fh12-s3 [--check]
Every input must exist, or the run exits non-zero before reading anything."""
import hashlib
import json
import math
import re
import sys
from collections import Counter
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
    if '--fh12-s3' in sys.argv[1:]:
        return main_s3('--check' in sys.argv[1:])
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



# ---------------------------------------------------------------- the FH12 allocation of the S3 state (DS-387 (2))
#
# Addendum 11 T2: this module is the only writer of the FH12 allocation file. The S3 move (design/partition/
# k-block-relocation.json, 357 parts JR to K) changes only the JR-K crossings; every other link is copied from the
# pinned -sub allocation, which is not overwritten. On the seven JR-K links:
#   - a held net that no longer crosses JR-K (all its parts now on K) is freed; its position becomes unused;
#   - a held net that still crosses keeps its link and contact, unless a hard term forces a move; each forced move is
#     listed with its term (the 14 existing LED nets of the S3 instances become class LED, way B, and T2 asks the two
#     nets of one LED to be adjacent: one net moves next to the other);
#   - each new crossing unit (one net, or the two nets of one LED) takes, in a rule-made order of classes, the first
#     run of non-signal positions on the nearest link (straight line from its JR panel part to the link centre of
#     link-gate.json) where the link has no hard term error: DS-62 with DS-77 to DS-79 and T1 to T5
#     (links_gate.allocation_errors); the extended DS-78 preference is listed, not an error (DS-357);
#   - gate check 4 (link_ratios pair terms with the tie-class terms of inputs.json) on every JR-K link: TIE_INPUT
#     victim cases 0 (TN to AGND) and 1 (1 kOhm) at CLIP edges 0.3 and 0.1 us, every pair at or under 1.0; cases 2
#     and 3 (10 and 25 kOhm) are reported. The reference is the recorded DS-62 baseline (ds62-table.json).
# The first class order of S3_ORDERS whose placement has no hard error and passes gate check 4 is taken; none passing
# is a STOP. Link ids, sizes and sites are unchanged and no link is added (L08 is not created).

ALLOC_SUB = 'design/stack/geometry/links/fh12-allocation-candidate-sub.json'
ALLOC_S3 = 'design/stack/geometry/links/fh12-allocation-candidate-s3.json'
IO_REPORT = 'design/reports/io-partition.json'
RELOCATION = 'design/partition/k-block-relocation.json'
LOCK = 'design/grid/placements.lock.json'
DS62_TABLE = 'design/stack/link-electrical/ds62-table.json'
S3_BOARD = 'JR'
S3_RAILS = {'AGND', '+12V', '-12V', '+5V'}
# rule-made class orders, tried in turn; the A7 order (DS-348) first
S3_ORDERS = (('TIE_INPUT', ('LED', 'CLIP'), 'TIE_OUTPUT'),
             ('TIE_INPUT', 'CLIP', 'LED', 'TIE_OUTPUT'),
             ('CLIP', 'TIE_INPUT', 'LED', 'TIE_OUTPUT'),
             ('TIE_INPUT', 'LED', 'CLIP', 'TIE_OUTPUT'))
GATE4_CASES = (('0', 1), ('1', 1), ('0', 0), ('1', 0))   # (TIE_INPUT victim case, CLIP edge index): 0.3 us is index 1
GATE4_REPORTED = (('2', 1), ('3', 1))
GATE4_LIMIT = 1.0


def s3_inputs():
    return [ALLOC_SUB, IO_REPORT, PARTITION, RELOCATION, LOCK, GATE, CLASSES, DS62_TABLE]


def crossing_nets(io, part, board_key):
    """Nets with a part on board_key and a part on K (rails and AGND excluded), from the partition assignment."""
    board = {c['ref']: c['board'] for c in part['assignment']['components']}
    on = {}
    for u in io['package_units']:
        for n in u['pins'].values():
            if n and n not in S3_RAILS and u['ref'] in board:
                on.setdefault(n, set()).add(board[u['ref']])
    return sorted(n for n, b in on.items() if board_key in b and 'K' in b)


def hard_errors(positions):
    return [e for e in lg.allocation_errors(positions) if 'the preference of DS-78' not in e]


def order_string(positions):
    return ''.join({'signal': 'S', 'ground': '_', 'unused': '.', 'spare': ','}[p['kind']] for p in positions)


def gate4(links, sub_links, base):
    """Worst pair per link and case; gate cases must be at or under GATE4_LIMIT."""
    sys.path.insert(0, str(ROOT / 'scripts/stack/link_electrical'))
    import copy
    import link_electrical as le
    import link_ratios as lr
    inp = le.load_inputs()
    out = {}
    for case, edge in GATE4_CASES + GATE4_REPORTED:
        x = copy.deepcopy(inp)
        x['victims']['TIE_INPUT']['nominal_index'] = int(case)
        x['aggressors']['CLIP']['nominal_index'] = edge
        tag = 'case %s, CLIP edge %g us' % (case, x['aggressors']['CLIP']['edge_s'][edge] * 1e6)
        row = {}
        for lid, ps in sorted(links.items()):
            rows, missing = lr.link_pairs(x, {**sub_links[lid], 'positions': ps}, base)
            w = max(rows, key=lambda r: r['ratio'], default=None)
            row[lid] = {'ratio': w and round(w['ratio'], 6), 'pairs': len(rows), 'pairs_without_reference': missing,
                        'pair': w and {k: w[k] for k in ('pair', 'aggressor', 'aggressor_pos', 'victim', 'victim_pos')}}
        out[tag] = {'gate': (case, edge) in GATE4_CASES, 'links': row,
                    'max_ratio': max((r['ratio'] for r in row.values() if r['ratio'] is not None), default=None)}
    return out


def place_s3(pos, new, cls, fields, dist, order):
    """Place the new units in the class order; returns (pos, added, missing)."""
    import copy
    pos = copy.deepcopy(pos)
    rank = {c: i for i, g in enumerate(order) for c in ((g,) if isinstance(g, str) else g)}
    units, seen = [], set()
    for n in new:
        if n in seen:
            continue
        led = fields.get(n, {}).get('led') if cls[n] in lg.LED_CLASSES else None
        u = sorted(m for m in new if led and fields.get(m, {}).get('led') == led) if led else [n]
        seen |= set(u)
        units.append(u)
    units.sort(key=lambda u: (rank.get(cls[u[0]], len(order)), u[0]))
    added, missing = [], []
    for u in units:
        done = False
        for lid in sorted(pos, key=lambda l: (max(dist(n, l) for n in u), l)):
            ps = pos[lid]
            for start in range(1, len(ps) - len(u) + 2):
                slots = range(start, start + len(u))
                if any(ps[s - 1]['kind'] in ('signal', 'spare') for s in slots):
                    continue
                trial = [dict(p) for p in ps]
                for s, n in zip(slots, u):
                    trial[s - 1] = {'pos': s, 'kind': 'signal', 'net': n, 'class': cls[n], 'site': 'S3 move (DS-387)',
                                    **fields.get(n, {})}
                if not hard_errors(trial):
                    pos[lid] = trial
                    added += [{'net': n, 'class': cls[n], 'link': lid, 'pos': s, 'distance_mm': round(dist(n, lid), 2),
                               **fields.get(n, {})} for s, n in zip(slots, u)]
                    done = True
                    break
            if done:
                break
        if not done:
            missing.append(u)
    return pos, added, missing


def build_s3(root=ROOT):
    missing = [p for p in s3_inputs() if not (root / p).is_file()]
    if missing:
        raise SystemExit('S3 allocation: missing input ' + ', '.join(missing))
    read = lambda p: json.loads((root / p).read_text())  # noqa: E731
    sub, io, part = read(ALLOC_SUB), read(IO_REPORT), read(PARTITION)
    gate_links = {l['id']: l for l in read(GATE)['links']}
    lock = {p['ref']: (p['x_mm'], p['y_mm']) for p in read(LOCK)['placements']}
    board = {c['ref']: c['board'] for c in part['assignment']['components']}
    inp = lg.load_inputs(root)
    rules = lg.class_rule_list(inp)
    kinds = {}
    for x in io['allowed_crossings']:
        kinds.setdefault(x['net'], set()).add(x['kind'])
    target = crossing_nets(io, part, S3_BOARD)
    cls = {n: lg.classify(n, kinds, rules) for n in target}
    source = spec_source()
    fields = {n: f for n in target if (f := spec_fields(n, cls[n], *source))}
    xing = {x['net']: x for x in io['allowed_crossings']}
    sub_links = {l['id']: l for l in sub['links'] if l['front_board'] == S3_BOARD}
    if sorted(sub_links) != ['JR-K-JR-L0%d' % i for i in range(1, 8)]:
        raise SystemExit('S3 allocation: the JR-K links of the -sub allocation are not L01 to L07')

    def panel(n):
        refs = sorted({m['ref'] for m in xing[n]['members'] if m.get('uid') and board.get(m['ref']) == S3_BOARD})
        return refs[0] if refs and refs[0] in lock else None

    def dist(n, lid):
        r = panel(n)
        return math.dist(lock[r], gate_links[lid]['centre']) if r else 1e9

    pos, freed, held = {}, [], {}
    T = set(target)
    for lid, l in sorted(sub_links.items()):
        ps = [dict(p) for p in l['positions']]
        for i, p in enumerate(ps):
            if p['kind'] != 'signal':
                continue
            if p['net'] in T:
                held[p['net']] = (lid, p['pos'])
                p['class'] = cls[p['net']]
                p.update(fields.get(p['net'], {}))
            else:
                freed.append({'net': p['net'], 'link': lid, 'pos': p['pos'],
                              'reason': 'no part left on JR after the S3 move; the net now ends on K'})
                ps[i] = {'pos': p['pos'], 'kind': 'unused'}
        pos[lid] = ps
    # hard-term moves of held nets: T2 for the LED nets reclassed by way B
    moves = []
    by_led = {}
    for n in held:
        if cls[n] in lg.LED_CLASSES and fields.get(n, {}).get('led'):
            by_led.setdefault(fields[n]['led'], []).append(n)
    for led, ns in sorted(by_led.items()):
        if len(ns) != 2:
            continue
        a, b = sorted(ns)
        (la, pa), (lb, pb) = held[a], held[b]
        if la == lb and abs(pa - pb) == 1:
            continue
        before = {k: set(hard_errors(v)) for k, v in pos.items()}
        done = None
        for mover, stay in ((b, a), (a, b)):
            ls, ps_ = held[stay]
            lm, pm = held[mover]
            for s in (ps_ + 1, ps_ - 1):
                if not 1 <= s <= len(pos[ls]) or pos[ls][s - 1]['kind'] in ('signal', 'spare'):
                    continue
                save = (pos[lm][pm - 1], pos[ls][s - 1])
                sig = {**pos[lm][pm - 1], 'pos': s}
                pos[lm][pm - 1] = {'pos': pm, 'kind': 'unused'}
                pos[ls][s - 1] = sig
                if all(set(hard_errors(pos[k])) <= before[k] for k in pos):
                    done = {'net': mover, 'class': cls[mover], 'led': led, 'from': {'link': lm, 'pos': pm},
                            'to': {'link': ls, 'pos': s}, 'term': 'T2',
                            'why': 'the two nets of LED %s are not adjacent (%s at %s.%d)' % (led, stay, ls, ps_)}
                    held[mover] = (ls, s)
                    break
                pos[lm][pm - 1], pos[ls][s - 1] = save
            if done:
                break
        if not done:
            raise SystemExit('STOP (DS-387): no T2 move for the held nets of LED %s' % led)
        moves.append(done)
    left = {k: hard_errors(v) for k, v in pos.items() if hard_errors(v)}
    if left:
        raise SystemExit('STOP (DS-387): held nets keep a hard term error %s' % left)
    new = sorted(T - set(held))
    base = read(DS62_TABLE)['baseline_with_adapter_rule']
    tried = []
    chosen = None
    for order in S3_ORDERS:
        name = ' > '.join(g if isinstance(g, str) else '/'.join(g) for g in order)
        trial, added, missing = place_s3(pos, new, cls, fields, dist, order)
        if missing:
            tried.append({'order': name, 'result': 'no place for %s' % ', '.join(n for u in missing for n in u)})
            continue
        g4 = gate4(trial, sub_links, base)
        worst = max(v['max_ratio'] for v in g4.values() if v['gate'])
        if worst > GATE4_LIMIT:
            tried.append({'order': name, 'result': 'gate check 4 %.6f above %.1f' % (worst, GATE4_LIMIT)})
            continue
        tried.append({'order': name, 'result': 'taken'})
        chosen = (name, trial, added, g4, worst)
        break
    if chosen is None:
        raise SystemExit('STOP (DS-387): no rule-made JR-K order passes: %s' % tried)
    name, final, added, g4, worst = chosen
    kept_unmoved = sorted(n for n in held if n not in {m['net'] for m in moves})
    sub_pos = {p['net']: (l['id'], p['pos']) for l in sub_links.values() for p in l['positions'] if p['kind'] == 'signal'}
    contact_changes = sorted(n for n in kept_unmoved if held[n] != sub_pos[n])
    if contact_changes:
        raise SystemExit('held nets changed contact without a listed term: %s' % contact_changes)
    links = []
    for l in sub['links']:
        if l['id'] in final:
            links.append({**l, 'positions': final[l['id']]})
        else:
            links.append(l)
    per_link = {}
    for lid, ps in sorted(final.items()):
        sig = [p for p in ps if p['kind'] == 'signal']
        per_link[lid] = {
            'order': order_string(ps),
            'classes': dict(sorted(Counter(p['class'] for p in sig).items())),
            'grounds': sum(p['kind'] == 'ground' for p in ps), 'unused': sum(p['kind'] == 'unused' for p in ps),
            'led_pairs': sorted({p['led'] for p in sig if p['class'] in lg.LED_CLASSES and p.get('led')}),
            'hard_errors': hard_errors(ps), 'preference_misses': lg.preference_misses(ps)}
    doc = {k: v for k, v in sub.items() if k not in ('links', 'decision', 'status', 'provenance', 'summary')}
    doc.update({
        'decision': 'DS-381, DS-387 (2): the S3 state of the FH12 allocation (Addendum 11 T2); other links as the -sub allocation (DS-358)',
        'status': 'candidate for the S3 state; the -sub allocation stays byte-equal; unvalidated draft; nothing adopted; #318 HOLD',
        'provenance': {'generator': 'scripts/stack/geometry/link_net_allocation.py --fh12-s3',
                       'input_sha256': {p: hashlib.sha256((root / p).read_bytes()).hexdigest() for p in s3_inputs()},
                       CLASSES + '#tie_classes': lg.pinned_object(inp['tie_classes']),
                       'base_allocation_provenance': sub['provenance']},
        'summary': {**sub['summary'], 'crossing_nets': {**sub['summary']['crossing_nets'], S3_BOARD: len(target)}},
        's3': {
            'rule': 'link_net_allocation.py S3 section: freed, held, forced moves by term, new units by rule; '
                    'hard terms DS-62, DS-77 to DS-79, T1 to T5; extended DS-78 preference listed; gate check 4',
            'jr_k_crossing_nets': len(target), 'held': len(held), 'held_unmoved_same_contact': len(kept_unmoved),
            'freed': freed, 'moved_by_term': moves, 'new': len(new),
            'new_by_class': dict(sorted(Counter(cls[n] for n in new).items())),
            'class_orders_tried': tried, 'class_order': name, 'added': added,
            'links': per_link,
            'hard_errors_total': sum(len(v['hard_errors']) for v in per_link.values()),
            'gate_check_4': {'reference': 'recorded DS-62 baseline (' + DS62_TABLE + ' baseline_with_adapter_rule); '
                                          'pair terms of ' + CLASSES, 'limit': GATE4_LIMIT,
                             'gate_max_ratio': worst, 'cases': g4},
            'link_ids': sorted(final), 'links_added': []},
        'links': links,
    })
    return doc


LINK_FAMILY = 'design/partition/link-family.json'


def family_with_hash(text):
    """link-family.json with projection.allocation_sha256 set to the S3 file's hash, when it names that file."""
    fam = json.loads((ROOT / LINK_FAMILY).read_text())
    if fam['projection'].get('allocation') == ALLOC_S3:
        fam['projection']['allocation_sha256'] = hashlib.sha256(text.encode()).hexdigest()
    return json.dumps(fam, indent=1, ensure_ascii=False) + '\n'


def main_s3(check):
    doc = build_s3()
    text = json.dumps(doc, indent=1, ensure_ascii=False) + '\n'
    fam = family_with_hash(text)
    if check:
        if not (ROOT / ALLOC_S3).exists() or (ROOT / ALLOC_S3).read_text() != text:
            raise SystemExit(f'drift: {ALLOC_S3}')
        if (ROOT / LINK_FAMILY).read_text() != fam:
            raise SystemExit(f'drift: {LINK_FAMILY} projection.allocation_sha256')
        print('S3 allocation current')
        return
    (ROOT / ALLOC_S3).write_text(text)
    # DS-387 (2): the writer records the SHA-256 of the file it wrote where the projection names it
    (ROOT / LINK_FAMILY).write_text(fam)
    s = doc['s3']
    print(json.dumps({k: s[k] for k in ('jr_k_crossing_nets', 'held', 'new', 'new_by_class', 'class_order',
                                        'hard_errors_total', 'class_orders_tried')}, indent=1))
    print('moved by term', len(s['moved_by_term']), 'freed', len(s['freed']), 'gate 4 max', s['gate_check_4']['gate_max_ratio'])


if __name__ == '__main__':
    main()
