"""The gate option of DS-67 on the FH12 field (ST-02 attempt a7).

    python3 scripts/stack/geometry/links_gate.py [--stdout]

Hirose FH12 links on stock same-side 0.5 mm cables: 40 circuits on JL and JR, on the P joint the largest of 40, 26,
14 and 8 that places, one link per adapter; the ground rule of DS-62 by signal class; the tail rule of DS-61 as a hard
screen; lengthened tails. Reads the option study's model and parameters (links.py, link-options.json) and
link-gate-options.json; writes link-gate.json and link-gate.md beside them. The option study's retained files are
not touched. Courtyard level only: nothing here is a copper clearance, a tolerance result or a fit, and nothing is
selected.
"""
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import stackgeom as sg
import links
from links import r4, val, DIRS, DIR_NAMES, FRONTS

GATE_OPTIONS = links.LINK_DIR / 'link-gate-options.json'
LINK_GATE = links.LINK_DIR / 'link-gate.json'
LINK_GATE_README = links.LINK_DIR / 'link-gate.md'
REGEN = 'python3 scripts/stack/geometry/links_gate.py'
COMPLIANCE_FILE = 'design/stack/mechanics/k-compliance-map.json'
PROGRAM = ['scripts/stack/geometry/links_gate.py', 'scripts/stack/geometry/links_gate_c6.py',
           'scripts/stack/geometry/links_gate_readme.py',
           'scripts/stack/geometry/links_gate_part2.py', 'scripts/stack/geometry/links_gate_readme_part2.py'] + links.PROGRAM
ADAPTERS = ('O1', 'O3', 'O5')
JOINTS = ('O-K', 'JL-K', 'JR-K', 'P-K', 'JL-P via K')
QUIET = ('LOGIC', 'WIPER')
LOUD = ('ANALOGUE', 'PRECISION')


# ---------------------------------------------------------------- inputs

CANDIDATE_FILE = 'design/stack/geometry/stack-candidate.json'
LINK_OPTIONS_FILE = 'design/stack/geometry/links/link-options.json'
GATE_OPTIONS_FILE = 'design/stack/geometry/links/link-gate-options.json'
LINK_ELECTRICAL_FILE = 'design/stack/link-electrical/inputs.json'


def input_board_files(root=sg.ROOT):
    files = sg.board_files(root)
    return {k: files[k] for k in ('K',) + FRONTS + ADAPTERS}


def load_input_files(root=sg.ROOT):
    """Every file load_inputs() reads, so that a caller can refuse a missing one before reading anything."""
    return list(dict.fromkeys([*sg.JSON_FILES.values(), *input_board_files(root).values(), CANDIDATE_FILE,
                               LINK_OPTIONS_FILE, GATE_OPTIONS_FILE, LINK_ELECTRICAL_FILE, FIXING_FILE, COMPLIANCE_FILE]))


def load_inputs(root=sg.ROOT):
    raw = sg.load_raw(root)
    boards = sg.load_boards(raw, root, files=input_board_files(root))
    ci = sg.canonical_inputs(raw, boards)
    root = Path(root)
    cand = json.loads((root / CANDIDATE_FILE).read_text())['candidate']
    opts = json.loads((root / LINK_OPTIONS_FILE).read_text())
    gopts = json.loads((root / GATE_OPTIONS_FILE).read_text())
    le = json.loads((root / LINK_ELECTRICAL_FILE).read_text())
    part = json.loads((root / sg.JSON_FILES['partition']).read_text())
    fl = json.loads((root / FIXING_FILE).read_text())
    cmap = json.loads((root / COMPLIANCE_FILE).read_text())
    return {'raw': raw, 'ci': ci, 'cand': cand, 'opts': opts, 'gopts': gopts, 'class_rules': le['classes'], 'tie_classes': le.get('tie_classes'),
            'partition': part, 'root': root, 'fixing_list': fl, 'compliance': cmap}


LED_IDENTITY_KEY = 'design/spec (io_partition60.source_data)#led_identity'


def input_hashes(inp):
    root = inp['root']
    paths = ['design/stack/geometry/stack-candidate.json', 'design/stack/geometry/links/link-options.json',
             'design/stack/geometry/links/link-gate-options.json', 'design/stack/geometry/check-report.json',
             'design/stack/geometry/parameters.json', sg.JSON_FILES['partition'], sg.JSON_FILES['lock']]
    paths += list(input_board_files(root).values()) + PROGRAM
    out = {p: sg.sha256_file(root / p) for p in sorted(paths)}
    # the class rules object only, so that the link-electrical results (which read this study) are not an input
    out['design/stack/link-electrical/inputs.json#classes'] = pinned_object(inp['class_rules'])
    if inp.get('tie_classes') is not None:
        out['design/stack/link-electrical/inputs.json#tie_classes'] = pinned_object(inp['tie_classes'])
    # the fixing list and the compliance map by the objects read, not the files (DS-89 scope a8 items 1 and 3)
    out[FIXING_FILE + '#fixings'] = pinned_object(inp['fixing_list']['fixings'])
    out[FIXING_FILE + '#access_holes'] = pinned_object(inp['fixing_list']['access_holes'])
    out[COMPLIANCE_FILE + '#inputs_sha256'] = inp['compliance']['inputs_sha256']
    out[COMPLIANCE_FILE + '#nodes'] = pinned_object(inp['compliance']['nodes'])
    if inp.get('led_identity') is not None:
        # DS-346 T2: the LED identity read from the specification, by the object read (gate_sites sets it)
        out[LED_IDENTITY_KEY] = pinned_object(inp['led_identity'])
    out.update(a7_input(root))
    return out


A7_INPUT = 'design/stack/geometry/links/link-gate-a7-comparisons.json'


def a7_input(root):
    """generate() embeds the record totals of the a7 comparison file, so it is a provenance input too; the path
    is built from the caller's root, so a non-default root hashes its own copy."""
    path = Path(root) / A7_INPUT
    return {A7_INPUT: sg.sha256_file(path)} if path.exists() else {}


FIXING_FILE = 'design/stack/fixings/fixing-sites.json'


def fixing_sites_a7(inp):
    """The fixings of attempt a7 (comparison run (a) only): the option study's 18 posts and 12 kept supports of
    stack-candidate.json, with its post lands and the radii of link-options.json."""
    cand, opts = inp['cand'], inp['opts']
    posts = {p['id']: p for p in cand['posts']}
    rk, rf = opts['fixing_keepout_radius_mm']['K'], opts['fixing_keepout_radius_mm']['front']
    out = []
    for f in cand['fixings']:
        if not f['declared']:
            continue
        out.append({'id': f['id'], 'kind': f['kind'], 'K': f['xy'], 'r_K': rk,
                    'front': posts[f['id']]['proposed_front_land'] if f['id'] in posts else f['xy'],
                    'front_board': f['front_board'], 'r_front': rf, 'boards': ['K', f['front_board']]})
    return out


def fixing_sites(inp, source='list'):
    """The fixings as keep-outs. 'list': the active entries of `fixings` in design/stack/fixings/fixing-sites.json
    (ST-08 a2; DS-75, DS-76: 18 posts and four sleeves), each with its centre on K (`xy`) and on its front board
    (`front_xy`) and its keep-out radius per board; the reserve and the alternatives are no keep-outs (DS-87).
    'a7': the option study's list of attempt a7."""
    if source == 'a7':
        return fixing_sites_a7(inp)
    out = []
    for f in inp['fixing_list']['fixings']:
        if not f['active']:
            continue
        r = f['keepout_radius_mm']
        out.append({'id': f['id'], 'kind': f['kind'], 'K': f['xy'], 'r_K': r['K'], 'front': f['front_xy'],
                    'front_board': f['front_board'], 'r_front': r[f['front_board']], 'boards': list(f['boards'])})
    return out


def access_holes(inp):
    """The access holes of the fixing list (the 7.0 mm hole in EL at SLV-L2, DS-76). No link geometry lies on EL in
    this model; the hole is recorded with the keep-out of its sleeve on P that contains it."""
    out = []
    for h in inp['fixing_list']['access_holes']:
        sleeve = next(f for f in inp['fixing_list']['fixings'] if f['id'] == h['for'])
        on_p = sleeve['keepout_radius_mm'].get('P')
        d = math.hypot(h['xy'][0] - sleeve['front_xy'][0], h['xy'][1] - sleeve['front_xy'][1])
        out.append({'id': h['id'], 'board': h['board'], 'xy': h['xy'], 'diameter_mm': h['diameter_mm'],
                    'for': h['for'], 'keepout_radius_mm': h['keepout_radius_mm'],
                    'inside_P_keepout_of_its_sleeve': on_p is not None and d + h['diameter_mm'] / 2 <= on_p + 1e-9})
    return out


def pinned_object(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


# ---------------------------------------------------------------- classes and the ground rule of DS-62

def partition_kinds(part):
    kinds = {}
    for h in part['harnesses']:
        for s in h['signals']:
            kinds.setdefault(s['net'], set()).add(s['kind'])
    return kinds


def class_rule_list(inp):
    """The DS-346 tie class rules (inputs.json tie_classes), then the class rules of inputs.json classes."""
    tie = inp.get('tie_classes') or {}
    return list(tie.get('rules', [])) + list(inp['class_rules']['rules'])


def classify(net, kinds, rules):
    """The class rules of design/stack/link-electrical/inputs.json, first match wins (same reading as that study)."""
    ks = kinds.get(net, set())
    for r in rules:
        if 'kind' in r and r['kind'] != '*' and r['kind'] not in ks:
            continue
        if 'net_regex' in r and not re.search(r['net_regex'], net):
            continue
        return r['class']
    raise ValueError('unclassified net ' + net)


def adapter_sites(cand):
    """One link per adapter (DS-64): the two K/O pairs of each adapter, their seven signals."""
    out = {}
    for p in sorted(cand['pairs'], key=lambda q: q['id']):
        if not p['family'].startswith('K/O'):
            continue
        key = p['sites']['front']['board']
        out.setdefault(key, []).append(p)
    return out


def gate_sites(inp, rule='a8'):
    """Every site of the gate: the 191 link sites of the study and the six adapter pairs, each signal with its class.
    The adapter lines are STATIC under 'a8' (DS-79, from the schematic specification) and ANALOGUE under 'a7'."""
    kinds = partition_kinds(inp['partition'])
    rules = class_rule_list(inp)
    sites = links.link_sites(inp['cand'])
    for s in sites:
        s['classes'] = [classify(n, kinds, rules) for n in s['signals']]
    led_nets = sorted({n for s in sites for n, c in zip(s['signals'], s['classes']) if c in LED_CLASSES})
    if led_nets:
        # DS-346 T2: the panel LED of each LED or CLIP line, from the specification (read only when such a line exists)
        ident = led_identity(led_nets, root=inp.get('root', sg.ROOT))
        inp['led_identity'] = {n: ident.get(n) for n in led_nets}
        for s in sites:
            if any(c in LED_CLASSES for c in s['classes']):
                s['leds'] = [ident.get(n) if c in LED_CLASSES else None for n, c in zip(s['signals'], s['classes'])]
    ad_class = inp['gopts']['adapters']['class_of_signals'][rule]
    for key, pairs in adapter_sites(inp['cand']).items():
        for p in pairs:
            f, b = p['sites']['front'], p['sites']['back']
            sig = [n for n in p['pin_map'] if n not in links.NON_SIGNAL]
            sites.append({'id': p['id'], 'family': p['family'], 'joint': 'O-K', 'front_board': key,
                          'xy': [f['center'][0], f['center'][1]], 'K_xy': b['center'], 'positions': p['positions'],
                          'signals': sig, 'classes': [ad_class] * len(sig),
                          'front_replaces': f['replaces'], 'K_replaces': b['replaces']})
    return sites


def circuits_needed(classes, rule='a8', leds=None):
    """Circuits a link needs, or None when LOGIC and WIPER would share it. 'a7': DS-62. 'a8': DS-62 with DS-77 (a run
    of two or more LOGIC lines takes a ground on each side and no outer position) and DS-79 (static adapter lines
    side by side, one ground). `leds`, parallel to classes, names the panel LED of each LED or CLIP line (None
    elsewhere); allocation() pairs the lines by the same names, so the count and the allocation agree."""
    if 'LOGIC' in classes and 'WIPER' in classes:
        return None
    if rule == 'a8' and any(c in TIE_CLASSES for c in classes):
        # DS-346: the length of the tie-aware allocation sequence
        leds = leds or [None] * len(classes)
        return len(sequence([('n%d' % i, c, 'x', led_field(c, leds[i])) for i, c in enumerate(classes)], rule))
    if rule == 'a8' and classes and all(c == 'STATIC' for c in classes):
        return len(classes) + 1
    a = sum(1 for c in classes if c in LOUD)
    q = len(classes) - a
    units = a + (1 if q else 0)
    extra = 1 if rule == 'a8' and classes.count('LOGIC') >= 2 and units <= 2 else 0
    return a + q + max(units - 1, 1) + extra


# DS-78: preference for the outer signal positions; a run of two or more LOGIC lines is never outer by choice (DS-77)
OUTER_RANK = {'WIPER': 0, 'LOGIC': 1, 'ANALOGUE': 2, 'PRECISION': 3,
              # DS-346: tie classes never take an outer signal unit by choice (rank after a LOGIC run)
              'TIE_INPUT': 5, 'TIE_OUTPUT': 5, 'LED': 5, 'CLIP': 5}
LOGIC_RUN_RANK = 4


def unit_rank(classes):
    if classes[0] == 'LOGIC' and len(classes) >= 2:
        return LOGIC_RUN_RANK
    return OUTER_RANK.get(classes[0], 2)


def adapter_order_key(net, order):
    return order.index(net.split('/')[-1])


def tie_sequence(tie):
    """DS-346: tie signals in the order TIE_OUTPUT, LED/CLIP pairs (by their 'led'), TIE_INPUT, as a list of signals
    and None (ground); two grounds between a TIE_INPUT and any other line (T1), one elsewhere. No outer ground."""
    extra = lambda s: s[3] if len(s) > 3 else {}  # noqa: E731
    units = [[s] for s in tie if s[1] == 'TIE_OUTPUT']
    pairs = {}
    for s in tie:
        if s[1] in LED_CLASSES:
            pairs.setdefault(extra(s).get('led') or ('?', s[0]), []).append(s)
    units += list(pairs.values())
    units += [[s] for s in tie if s[1] == 'TIE_INPUT']
    seq = []
    for u in units:
        if seq:
            seq += [None] * (1 if (seq[-1][1] == 'TIE_INPUT') == (u[0][1] == 'TIE_INPUT') else 2)
        seq += u
    return seq


def led_field(cls, led):
    """The extra field of an LED or CLIP signal tuple: its panel LED, when known."""
    return {'led': led} if cls in LED_CLASSES and led else {}


def site_leds(site):
    """The panel LED of each signal of a site (None for other classes or when unknown)."""
    return site.get('leds') or [None] * len(site['classes'])


def led_identity(names, spec_nets=None, root=sg.ROOT):
    """{net: panel LED ref} for each net with exactly one LED member in the specification (role ending ':LED');
    the specification is read only when called, through io_partition60.source_data(), which reads the tree it lives
    in: another root is refused rather than read from the wrong tree."""
    if spec_nets is None:
        sys.path.insert(0, str(sg.ROOT / 'scripts/checks'))
        import io_partition60 as ip
        if Path(root).resolve() != ip.ROOT.resolve():
            raise ValueError('led_identity: the specification is read from %s, not from %s' % (ip.ROOT, root))
        spec_nets = ip.source_data()[1]
    out = {}
    for n in names:
        leds = sorted({m['ref'] for m in spec_nets.get(n, ()) if m['role'].endswith(':LED')})
        if len(leds) == 1:
            out[n] = leds[0]
    return out


def allocation(signals, n, rule='a8', adapter_order=None):
    """Positions 1..n: each a signal (net, class, site[, fields]), a ground or unused. 'a7': DS-62 as in attempt a7.
    'a8': DS-62 with DS-77 to DS-79 (rule text in link-gate-options.json allocation)."""
    seq = sequence(signals, rule, adapter_order)
    if len(seq) > n:
        raise ValueError('allocation needs %d positions, link has %d' % (len(seq), n))
    out = []
    for i in range(n):
        if i < len(seq):
            x = seq[i]
            out.append({'pos': i + 1, 'kind': 'ground'} if x is None else
                       {'pos': i + 1, 'kind': 'signal', 'net': x[0], 'class': x[1], 'site': x[2],
                        **(x[3] if len(x) > 3 else {})})
        else:
            out.append({'pos': i + 1, 'kind': 'unused'})
    return out


def sequence(signals, rule='a8', adapter_order=None):
    """The ordered signals and grounds (None) of allocation(), without the unused tail."""
    static = rule == 'a8' and signals and all(s[1] == 'STATIC' for s in signals)
    allowed = LOUD + QUIET + (TIE_CLASSES if rule == 'a8' else ())
    bad = [s for s in signals if s[1] not in allowed] if not static else []
    if bad:
        # review finding 9 of part 1: a class outside DS-62 (or STATIC beside other classes) is refused, not dropped
        raise ValueError('allocation: class %s of %s is not allowed on this link' % (bad[0][1], bad[0][0]))
    loud = [s for s in signals if s[1] in LOUD]
    quiet = [s for s in signals if s[1] in QUIET]
    tie = tie_sequence([s for s in signals if s[1] in TIE_CLASSES]) if not static else []
    if static:
        by = sorted(signals, key=lambda s: adapter_order_key(s[0], adapter_order))
        seq = []
        for name in adapter_order:
            if name == 'AGND':
                seq.append(None)
            else:
                seq += [s for s in by if s[0].split('/')[-1] == name]
    else:
        units = [[s] for s in loud] + ([quiet] if quiet else [])
        if rule == 'a8' and len(units) >= 2:
            order = sorted(range(len(units)), key=lambda i: (unit_rank([x[1] for x in units[i]]), i))
            first, last = order[0], order[1]
            units = [units[first]] + [units[i] for i in range(len(units)) if i not in (first, last)] + [units[last]]
        seq = []
        for i, u in enumerate(units):
            if i:
                seq.append(None)
                if tie and i == 1 and tie[-1][1] == 'TIE_INPUT':
                    seq.append(None)
            seq += u
            if tie and i == 0:
                # DS-346: the tie part sits inside the link, after the first unit, so DS-78 still picks the outer units
                seq += [None] * (2 if tie[0][1] == 'TIE_INPUT' else 1) + tie
        if tie and not units:
            seq = [None] + tie + [None]
        elif tie and len(units) == 1:
            seq.append(None)
        if rule == 'a8' and units:
            if unit_rank([x[1] for x in units[0]]) == LOGIC_RUN_RANK:
                seq.insert(0, None)
            if unit_rank([x[1] for x in units[-1]]) == LOGIC_RUN_RANK:
                seq.append(None)
        if not any(x is None for x in seq):
            seq.append(None)
    return seq


def signal_units(positions):
    """Maximal runs of signal positions between grounds or unused positions: [(first pos, last pos, classes)]."""
    out, cur = [], []
    for p in positions + [{'kind': 'end'}]:
        if p['kind'] == 'signal':
            cur.append(p)
        elif cur:
            out.append((cur[0]['pos'], cur[-1]['pos'], [x['class'] for x in cur]))
            cur = []
    return out


# DS-346 (Addendum 4, 5c): panel-tie classes and the DS-343 / tie-review position terms T1 to T4. They apply only to
# a link that carries a tie class; until the relocation file marks panel-tie blocks no net has one.
TIE_CLASSES = ('TIE_INPUT', 'TIE_OUTPUT', 'LED', 'CLIP')
LED_CLASSES = ('LED', 'CLIP')
LED_KEEP_CLEAR = ('TIE_INPUT', 'PRECISION', 'ANALOGUE')
T5_CLEAR = 3


def same_led(a, b):
    """The two nets of one panel LED (T2): both LED or CLIP lines that name the same LED in their 'led' field."""
    return a['class'] in LED_CLASSES and b['class'] in LED_CLASSES and bool(a.get('led')) and a.get('led') == b.get('led')


def tie_term_errors(positions):
    """T1 to T4 of DS-346 and T5 of DS-352 / DS-357 on one link. 'Within two positions' reads |i - j| <= 2 and 'at least two positions from'
    reads |i - j| >= 2 (ASSUMED readings). An LED line names its LED in 'led'; a gate output carries 'gate': true,
    taken from the specification role by the allocation step."""
    errs = []
    n = len(positions)
    at = {p['pos']: p for p in positions}

    def cls(i):
        p = at.get(i)
        return p['class'] if p is not None and p['kind'] == 'signal' else None

    def clear(i):
        p = at.get(i)
        return p is None or p['kind'] in ('ground', 'unused', 'spare')

    for p in positions:
        if p['kind'] != 'signal' or p['class'] not in TIE_CLASSES:
            continue
        i, c = p['pos'], p['class']
        if i in (1, n):
            errs.append('T%d: %s (%s) takes outer position %d' % ({'TIE_INPUT': 1, 'TIE_OUTPUT': 4}.get(c, 2), p['net'], c, i))
        if c == 'TIE_INPUT':
            for j in (i - 2, i - 1, i + 1, i + 2):
                if 1 <= j <= n and not clear(j) and cls(j) != 'TIE_INPUT':
                    errs.append('T1: %s (TIE_INPUT) has %s (%s) within two positions' % (p['net'], at[j]['net'], cls(j)))
        elif c in LED_CLASSES:
            mates = [q for q in positions if q is not p and q['kind'] == 'signal' and same_led(p, q)]
            if not p.get('led'):
                errs.append('T2: %s (%s) names no LED' % (p['net'], c))
            elif len(mates) != 1 or abs(mates[0]['pos'] - i) != 1:
                errs.append('T2: %s (%s) is not adjacent to the other net of LED %s' % (p['net'], c, p['led']))
            else:
                outer = i - 1 if mates[0]['pos'] > i else i + 1
                if 1 <= outer <= n and not clear(outer):
                    errs.append('T2: %s (%s) has %s (%s) on its outer side' % (p['net'], c, at[outer]['net'], cls(outer)))
            for j in (i - 1, i + 1):
                if cls(j) in LED_KEEP_CLEAR:
                    errs.append('T3: %s (%s) is beside %s (%s)' % (p['net'], c, at[j]['net'], cls(j)))
        elif c == 'TIE_OUTPUT' and p.get('gate'):
            for j in (i - 1, i + 1):
                if cls(j) == 'TIE_INPUT':
                    errs.append('T4: gate output %s is beside %s (TIE_INPUT)' % (p['net'], at[j]['net']))
        if c == 'CLIP':
            # T5 (DS-352, DS-357): T5_CLEAR clear positions between a CLIP net and any signal that is neither LED nor CLIP
            for q in positions:
                if q['kind'] != 'signal' or q['class'] in LED_CLASSES:
                    continue
                lo, hi = sorted((i, q['pos']))
                gap = sum(1 for j in range(lo + 1, hi) if clear(j))
                if gap < T5_CLEAR:
                    errs.append('T5: %s (CLIP) has %d ground or unused positions to %s (%s)' % (p['net'], gap, q['net'], q['class']))
    return errs


# DS-357 (Addendum 10): the extended DS-78 preference on a link with tie classes. Rank 0 is preferred outermost.
TIE_OUTER_RANK = {'LED': 0, 'CLIP': 0, 'WIPER': 1, 'LOGIC': 2, 'ANALOGUE': 3, 'PRECISION': 4,
                  'TIE_OUTPUT': 5, 'TIE_INPUT': 5, 'STATIC': 5}
TIE_LOGIC_RUN_RANK = 5


def tie_outer_rank(classes, outer):
    """Rank of one signal unit at its outer side ('first' or 'last'); a LOGIC run is never outer by choice (DS-77)."""
    if classes[0] == 'LOGIC' and len(classes) >= 2:
        return TIE_LOGIC_RUN_RANK
    return TIE_OUTER_RANK.get(classes[0] if outer == 'first' else classes[-1], 5)


def preference_misses(positions):
    """The extended DS-78 preference on a link that carries a tie class (DS-357): the two outermost signal units take
    the two best ranks of the link's units (LED or CLIP, then WIPER, a single LOGIC line, ANALOGUE, PRECISION last).
    A miss is listed, not an error; a link without a tie class has none (DS-78 stays a rule error there)."""
    if not any(p['kind'] == 'signal' and p['class'] in TIE_CLASSES for p in positions):
        return []
    units = signal_units(sorted(positions, key=lambda p: p['pos']))
    if len(units) < 2:
        return []
    ranks = sorted(min(tie_outer_rank(cl, 'first'), tie_outer_rank(cl, 'last')) for _, _, cl in units)
    ends = sorted((tie_outer_rank(units[0][2], 'first'), tie_outer_rank(units[-1][2], 'last')))
    if ends == ranks[:2]:
        return []
    return ['extended DS-78 preference (DS-357): outer signals %s at %d and %s at %d, preferred ranks %s, got %s'
            % (units[0][2][0], units[0][0], units[-1][2][-1], units[-1][1], ranks[:2], ends)]


def allocation_errors(positions, rule='a8', adapter_order=None):
    """Rule violations of one link's recorded order. 'a7': DS-62, unused positions are not grounds. 'a8': DS-62 with
    DS-77 to DS-79; an unused position is tied to AGND on both boards and counts as a ground (DS-77)."""
    errs = []
    n = len(positions)
    sig = [p for p in positions if p['kind'] == 'signal']
    classes = {p['class'] for p in sig}
    gnd = ('ground', 'unused') if rule == 'a8' else ('ground',)
    if 'LOGIC' in classes and 'WIPER' in classes:
        errs.append('LOGIC and WIPER share the link')
    if not any(p['kind'] in gnd for p in positions):
        errs.append('no ground on the link')
    static = rule == 'a8' and bool(sig) and classes == {'STATIC'}
    if 'STATIC' in classes and not static:
        errs.append('a static adapter line shares a link with another class')
    prev = None
    for p in positions:
        if p['kind'] in gnd:
            prev = None
        elif p['kind'] == 'signal':
            if prev is not None and not (prev['class'] == p['class'] and p['class'] in QUIET + (('STATIC',) if static else ())) \
                    and not same_led(prev, p):
                errs.append('%s (%s) beside %s (%s) without a ground' % (prev['net'], prev['class'], p['net'], p['class']))
            prev = p
    if rule != 'a8':
        return errs
    if classes & set(TIE_CLASSES):
        errs.extend(tie_term_errors(positions))
    if static:
        want = [x for x in adapter_order]
        got = []
        for p in positions:
            if p['kind'] == 'signal':
                got.append(p['net'].split('/')[-1])
            elif p['kind'] == 'ground':
                got.append('AGND')
            else:
                got.append(None)
        if n != len(want) or got != want:
            errs.append('adapter order %s is not the ruled order %s (DS-79)' % (got, want))
        return errs
    units = signal_units(positions)
    for a, b, cl in units:
        if cl[0] == 'LOGIC' and len(cl) >= 2 and (a == 1 or b == n):
            errs.append('a run of %d LOGIC lines takes position %d, an outer position (DS-77)' % (len(cl), 1 if a == 1 else n))
    if len(units) >= 2 and not classes & set(TIE_CLASSES):
        # DS-357: on a link with tie classes the extended DS-78 preference applies instead, as a listed miss
        # (preference_misses), not an error
        ranks = sorted(unit_rank(cl) for _, _, cl in units)
        ends = sorted((unit_rank(units[0][2]), unit_rank(units[-1][2])))
        if ends != ranks[:2]:
            errs.append('outer signal positions carry %s and %s, the preference of DS-78 asks for ranks %s'
                        % (units[0][2][0], units[-1][2][-1], ranks[:2]))
    return errs


def gate_cluster(sites, n, join_radius, prefix, rule='a8'):
    """The study's greedy clustering (links.cluster) with DS-62 feasibility in place of an additive capacity. A site
    that alone needs more than n circuits forms its own cluster marked `oversize` (it gets no place at n)."""
    rem = sorted(sites, key=lambda s: s['id'])
    out = []
    k = 0
    while rem:
        cx, cy = links._centroid(rem)
        seed = min(rem, key=lambda s: (-round(math.hypot(s['xy'][0] - cx, s['xy'][1] - cy), 6), s['id']))
        members = [seed]
        rem.remove(seed)
        need0 = circuits_needed(seed['classes'], rule, site_leds(seed))
        if need0 is None or need0 > n:
            k += 1
            out.append({'id': '%s%02d' % (prefix, k), 'centre': [r4(seed['xy'][0]), r4(seed['xy'][1])],
                        'members': [seed['id']], 'site_distances_mm': [0.0], 'oversize': need0})
            continue
        cls, lds = list(seed['classes']), list(site_leds(seed))
        while True:
            mx, my = links._centroid(members)
            cands = []
            for s in rem:
                d = round(math.hypot(s['xy'][0] - mx, s['xy'][1] - my), 6)
                if d > join_radius:
                    continue
                need = circuits_needed(cls + s['classes'], rule, lds + site_leds(s))
                if need is not None and need <= n:
                    cands.append((d, s['id'], s))
            if not cands:
                break
            _, _, s = min(cands, key=lambda c: (c[0], c[1]))
            members.append(s)
            rem.remove(s)
            cls += s['classes']
            lds += site_leds(s)
        k += 1
        mx, my = links._centroid(members)
        out.append({'id': '%s%02d' % (prefix, k), 'centre': [r4(mx), r4(my)], 'members': sorted(s['id'] for s in members),
                    'site_distances_mm': sorted(r4(math.hypot(s['xy'][0] - mx, s['xy'][1] - my)) for s in members)})
    return out


CLUSTER_BASELINE = links.LINK_DIR / 'link-cluster-baseline.json'
LINK_ERA = links.LINK_DIR / 'link-era-replacements.json'  # MC04-S8 Revision 5


def cluster_baseline():
    """{(joint, front board): [baseline clusters in ID order]} from the retained link-cluster baseline (MC04-S7)."""
    if not CLUSTER_BASELINE.exists():
        return None
    out = {}
    for c in json.loads(CLUSTER_BASELINE.read_text())['clusters']:
        out.setdefault((c['joint'], c['front_board']), []).append(c)
    return {k: sorted(v, key=lambda c: c['id']) for k, v in out.items()}


def _finish_cluster(cid, members):
    mx, my = links._centroid(members)
    return {'id': cid, 'centre': [r4(mx), r4(my)], 'members': sorted(s['id'] for s in members),
            'site_distances_mm': sorted(r4(math.hypot(s['xy'][0] - mx, s['xy'][1] - my)) for s in members)}


def stable_clusters(sites, base, n, join_radius, prefix, rule='a8'):
    """MC04-S7 Revision 10: every baseline cluster keeps its ID and its member pairs that still exist (a cluster with
    none left is retired and its ID never reused). A pair that no baseline cluster holds, taken in ID order, joins the
    nearest kept cluster whose running centroid lies within the join radius and whose circuits still fit; the others
    are clustered by gate_cluster and numbered after the highest baseline ID. Kept clusters come first, in ID order."""
    by = {s['id']: s for s in sites}
    held = {m for c in base for m in c['members']}
    kept = [(c['id'], [by[m] for m in c['members'] if m in by]) for c in base]
    kept = [(cid, ms) for cid, ms in kept if ms]
    for s in sorted((s for s in sites if s['id'] not in held), key=lambda s: s['id']):
        best = None
        for i, (cid, ms) in enumerate(kept):
            cx, cy = links._centroid(ms)
            d = round(math.hypot(s['xy'][0] - cx, s['xy'][1] - cy), 6)
            if d > join_radius:
                continue
            need = circuits_needed([k for m in ms for k in m['classes']] + list(s['classes']), rule,
                                   [k for m in ms for k in site_leds(m)] + site_leds(s))
            if need is None or need > n:
                continue
            if best is None or (d, cid) < best[0]:
                best = ((d, cid), i)
        if best is not None:
            kept[best[1]][1].append(s)
            held.add(s['id'])
    out = []
    for cid, ms in kept:
        c = _finish_cluster(cid, ms)
        need = circuits_needed([k for m in ms for k in m['classes']], rule, [k for m in ms for k in site_leds(m)])
        if need is None or need > n:
            if len(ms) > 1:
                raise ValueError('baseline link %s no longer fits %d circuits' % (cid, n))
            c['oversize'] = need
        out.append(c)
    rest = [s for s in sites if s['id'] not in held]
    top = max((int(c['id'][len(prefix):]) for c in base), default=0)
    for k, c in enumerate(gate_cluster(rest, n, join_radius, prefix + '~', rule), 1):
        c = dict(c, id='%s%02d' % (prefix, top + k))
        out.append(c)
    return out


# ---------------------------------------------------------------- sizes and geometry

def fh12_size(n, gopts, cable=None):
    row = cable or next(z for z in gopts['sizes'] if z['circuits'] == n)
    conn = next(z for z in gopts['sizes'] if z['circuits'] == n)['connector'] if any(
        z['circuits'] == n for z in gopts['sizes']) else 'FH12-%dS-0.5SH(55)' % n
    return {'id': 'FH12-N%d' % n, 'pitch_mm': 0.5, 'circuits': n, 'connector': conn,
            'field_length_mm': {'value': r4(0.5 * n + 5.6)}, 'field_depth_mm': {'value': val(gopts['field']['depth'])},
            'tail_width_mm': {'value': r4(0.5 * (n + 1))}, 'cable': row['cable'], 'cable_length_mm': row['cable_length_mm']}


def orect(sx, sy, d, t0, t1, half):
    """links.oriented_rect with the same arithmetic and rounding, without the call overhead (scope a8 item 7)."""
    if d[0]:
        a, b = sx + d[0] * t0, sx + d[0] * t1
        if b < a:
            a, b = b, a
        return [round(a + 0.0, 4), round(sy - half + 0.0, 4), round(b + 0.0, 4), round(sy + half + 0.0, 4)]
    a, b = sy + d[1] * t0, sy + d[1] * t1
    if b < a:
        a, b = b, a
    return [round(sx - half + 0.0, 4), round(a + 0.0, 4), round(sx + half + 0.0, 4), round(b + 0.0, 4)]


class GeoMaker:
    """The rectangles of one size, built part by part so that the search screens the slot before it builds the rest.
    `memo`: a dict to keep the front parts in (the model's memo of the current link)."""

    def __init__(self, size, opts, hard, memo=None):
        self.L, self.D, self.W = val(size['field_length_mm']), val(size['field_depth_mm']), val(size['tail_width_mm'])
        sl = opts['slot']
        self.hs = val(sl['length_mm']) / 2
        self.sw = (self.W + val(sl['width_extra_mm'])) / 2
        self.a0 = val(opts['cable']['straight_stiffened_outside_mm']) + val(opts['cable']['bend_radius_mm'])
        self.hard = hard
        self.memo = memo

    def slot(self, sx, sy, d):
        return {'slot': orect(sx, sy, d, -self.hs, self.hs, self.sw)}

    def front(self, sx, sy, d, ef):
        m = self.memo
        if m is not None:
            mk = ('gf', self.L, self.D, self.W, self.hard, sx, sy, d, ef)
            g = m.get(mk)
            if g is not None:
                return g
        af = self.a0 + ef
        g = {'front_connector': orect(sx, sy, d, -(af + self.D), -af, self.L / 2),
             'front_tail': orect(sx, sy, d, -af, -self.hs, self.W / 2),
             'front_tail_first': orect(sx, sy, d, -af, -(af - self.hard), self.W / 2) if self.hard > 0 else None,
             'tail_rule_hard_mm': r4(self.hard)}
        if m is not None:
            m[mk] = g
        return g

    def k(self, sx, sy, d, ek):
        ak = self.a0 + ek
        return {'K_tail': orect(sx, sy, d, self.hs, ak, self.W / 2),
                'K_connector': orect(sx, sy, d, ak, ak + self.D, self.L / 2)}

    def full(self, sx, sy, d, ef=0.0, ek=0.0):
        g = self.slot(sx, sy, d)
        g.update(self.front(sx, sy, d, ef))
        g.update(self.k(sx, sy, d, ek))
        g.update({'a_mm': r4(self.a0 + ef), 'b_mm': r4(self.a0 + ek), 'front_extension_mm': r4(ef),
                  'K_extension_mm': r4(ek)})
        return {k: g[k] for k in ('slot', 'front_connector', 'front_tail', 'front_tail_first', 'K_tail', 'K_connector',
                                  'a_mm', 'b_mm', 'front_extension_mm', 'K_extension_mm', 'tail_rule_hard_mm')}


def gate_geometry(sx, sy, d, size, opts, ef=0.0, ek=0.0, hard=4.0):
    """The Z path with tails lengthened by ef (front) and ek (K) beyond the minimum run of the study."""
    return GeoMaker(size, opts, hard).full(sx, sy, d, ef, ek)


# ---------------------------------------------------------------- obstacle model of the gate

class GateModel(links.Model):
    """The option study's model with the gate's changes: fixings from fixing_sites(), the adapter boards, and with
    adapter links the six rigid K/O pairs, their K-side headers and their envelopes on K's front face removed."""

    def __init__(self, inp, sites, adapters=True, fixings='list', compliance=True):
        super().__init__(inp, [s for s in sites if s['joint'] != 'O-K'])
        ci, opts = inp['ci'], inp['opts']
        self.compliance = ComplianceMap(inp['compliance'], inp['gopts']['compliance']) if compliance else None
        self.lib = {f['ref']: f['lib'] for f in ci['boards']['K']}
        self.memos, self.memo, self._polys = {}, {}, {}
        drop_labels = ('fixing keep-out',) + (('kept rigid pair',) if adapters else ())
        for key in list(self.forb):
            idx = sg.RectIndex()
            for rect, payload in self.forb[key].items:
                if not payload[2].startswith(drop_labels):
                    idx.add(rect, payload)
            self.forb[key] = idx
        self.fixings = fixing_sites(inp, fixings)
        for f in self.fixings:
            for face in 'FB':
                self._circle('K', face, f['K'], f['r_K'], 'fixing keep-out %s' % f['id'])
                if f['front_board'] in FRONTS:
                    self._circle(f['front_board'], face, f['front'], f['r_front'], 'fixing keep-out %s' % f['id'])
        model = ci['parameters']['obstacle_model']
        ad = [s for s in sites if s['joint'] == 'O-K']
        if adapters:
            k_drop = {s['K_replaces'] for s in ad}
            for face in 'FB':
                idx = sg.RectIndex()
                for rect, payload in self.disp[('K', face)].items:
                    if payload[0] not in k_drop:
                        idx.add(rect, payload)
                self.disp[('K', face)] = idx
            self.dropped['K'] = sorted(set(self.dropped['K']) | k_drop)
        lock = inp['raw']['lock']['placements']
        for key in ADAPTERS:
            refs = {f['ref'] for f in ci['boards'][key]}
            self.panel[key] = {r['ref'] for r in lock if r.get('domain') == 'O' and r['ref'] in refs}
            drop = {s['front_replaces'] for s in ad if s['front_board'] == key} if adapters else set()
            self.dropped[key] = sorted(drop)
            self.link_parts[key] = sg.link_part_refs(Path(inp['root']) / sg.board_files(inp['root'])[key])  # DS-377 (2)
            obs = sg.Obstacles(ci['boards'][key], model, drop=frozenset(drop) | self.link_parts[key])
            for face in 'FB':
                d, fb = sg.RectIndex(), sg.RectIndex()
                for rect, (ref, kind) in obs.index[face].items:
                    if kind == 'hole' or ref in self.panel[key]:
                        fb.add(rect, ('rect', rect, '%s %s' % ('panel hardware' if kind != 'hole' else 'hole', ref)))
                    else:
                        d.add(rect, (ref, kind))
                self.disp[(key, face)] = d
                self.forb[(key, face)] = fb
        # between the boards: each adapter outline and its selector, owned by the adapter (its own link passes)
        owner = {s['ref']: s['block'] for s in inp['cand']['selectors_kept']}
        self.between_owned = []
        for r, label in self.between:
            m = re.match(r'adapter (O\d) outline', label) or re.match(r'kept selector (\S+) envelope', label)
            key = m.group(1) if m and m.group(1) in ADAPTERS else owner.get(m.group(1)) if m else None
            self.between_owned.append((r, label, key if adapters else None))

    # ---- exact fast paths (scope a8 item 7): the same results as stackgeom.rect_inside_poly and links.Model, with a
    # memo per link that the search, the refinement, the improvement pass and the analysis share

    def memo_for(self, lid):
        """Use the memo of link `lid` (None: a fresh one that is dropped after use)."""
        self.memo = self.memos.setdefault(lid, {}) if lid is not None else {}
        return self.memo

    def drop_memo(self, lid):
        self.memos.pop(lid, None)

    def _prep(self, key):
        poly = self.outline[key]
        edges, rect_ok = [], True
        n = len(poly)
        for i in range(n):
            (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
            if x1 == x2 and y1 != y2:
                edges.append((x1, min(y1, y2), max(y1, y2)))
            elif y1 != y2:
                rect_ok = False
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        self._polys[key] = (edges if rect_ok else None, (min(xs), min(ys), max(xs), max(ys)), poly)
        return self._polys[key]

    def _pip(self, x, y, prep):
        edges, bb, poly = prep
        if edges is None:
            return sg.point_in_poly(x, y, poly)
        if x < bb[0] or x > bb[2] or y < bb[1] or y > bb[3]:
            return False
        c = False
        for ex, lo, hi in edges:
            # a vertical edge: the crossing test of stackgeom.point_in_poly reduces to lo <= y < hi and x < ex
            if lo <= y < hi and x < ex:
                c = not c
        return c

    def inside(self, key, rect, margin=0.0):
        mk = ('in', key, rect[0], rect[1], rect[2], rect[3], margin)
        m = self.memo
        if mk in m:
            return m[mk]
        prep = self._polys.get(key) or self._prep(key)
        r = sg.grow(rect, margin)
        eps = 1e-6
        ok = True
        for x, y in ((r[0] + eps, r[1] + eps), (r[2] - eps, r[1] + eps), (r[2] - eps, r[3] - eps), (r[0] + eps, r[3] - eps)):
            if not self._pip(x, y, prep):
                ok = False
                break
        if ok:
            ok = not any(r[0] + eps < x < r[2] - eps and r[1] + eps < y < r[3] - eps for x, y in prep[2])
        m[mk] = ok
        return ok

    def forbidden(self, key, face, rect, tail=False):
        mk = ('fb', key, face, rect[0], rect[1], rect[2], rect[3], tail)
        m = self.memo
        if mk not in m:
            m[mk] = links.Model.forbidden(self, key, face, rect, tail)
        return m[mk]

    def between_hit_for(self, rect, own):
        mk = ('bw', rect[0], rect[1], rect[2], rect[3], own)
        m = self.memo
        if mk not in m:
            m[mk] = self._between_hit_for(rect, own)
        return m[mk]

    def _between_hit_for(self, rect, own):
        for r, label, key in self.between_owned:
            if key is not None and key == own:
                continue
            if sg.inter(rect, r):
                return (label, r4(sg.overlap_depth(rect, r)))
        return None


# ---------------------------------------------------------------- screens, split by the side they depend on

def check_slot(model, placed, front, geo, web, own):
    slot = geo['slot']
    if not model.inside('K', slot, web):
        return ('slot within %.1f mm of the K edge or outside K' % web, None)
    if not model.inside(front, slot, 0.0):
        return ('slot not under its own front board %s' % front, None)
    for face in 'FB':
        h = model.forbidden('K', face, sg.grow(slot, web))
        if h:
            return ('slot web on %s' % h[0], h[1])
    h = model.between_hit_for(slot, own)
    if h:
        return ('slot under %s' % h[0], h[1])
    h = placed.hit('K', 'S', slot, web) or placed.hit('K', 'B', slot)
    if h:
        return ('slot on %s' % h[0], h[1])
    h = placed.hit(front, 'B', slot)
    if h:
        return ('slot on %s (front board %s)' % (h[0], front), h[1])
    return None


def panel_hit(model, key, rect):
    """The deepest panel-hardware pad on the rear face that `rect` enters, or None."""
    worst = None
    for _, (kind, g, label) in model.forb[(key, 'B')].near(rect):
        if kind == 'rect' and label.startswith('panel hardware') and sg.inter(rect, g):
            d = sg.overlap_depth(rect, g)
            if worst is None or d > worst[1]:
                worst = (label, r4(d))
    return worst


def check_front(model, placed, front, geo, own, shrink=0.0):
    """`shrink` (way 4 of DS-84, one link only): the field meets the pads of panel hardware grown by the field growth
    less `shrink`; every other screen is unchanged."""
    fc, ft, first = geo['front_connector'], geo['front_tail'], geo['front_tail_first']
    if not model.inside(front, fc, model.margin):
        return ('front field outside the %s outline less %.2f mm' % (front, model.margin), None)
    if not model.inside(front, ft, 0.0):
        return ('front tail not under its own front board %s' % front, None)
    if shrink:
        h = model.forbidden(front, 'B', fc, tail=True) or panel_hit(model, front, sg.grow(fc, -shrink))
    else:
        h = model.forbidden(front, 'B', fc)
    if h:
        return ('front field on %s' % h[0], h[1])
    h = model.forbidden(front, 'B', first) if first else None
    if h:
        return ('first %.1f mm of the front tail on %s' % (geo['tail_rule_hard_mm'], h[0]), h[1])
    h = model.forbidden(front, 'B', ft, tail=True)
    if h:
        return ('front tail on %s' % h[0], h[1])
    for rect, what in ((fc, 'front field'), (ft, 'front tail')):
        h = model.between_hit_for(rect, own)
        if h:
            return ('%s under %s' % (what, h[0]), h[1])
        h = placed.hit(front, 'B', rect)
        if h:
            return ('%s on %s' % (what, h[0]), h[1])
        h = placed.hit(front, 'S', rect)
        if h:
            return ('%s on %s (front board %s)' % (what, h[0], front), h[1])
    return None


def check_k(model, placed, geo):
    kc, kt = geo['K_connector'], geo['K_tail']
    if not model.inside('K', kc, model.margin):
        return ('K field outside the K outline less %.2f mm' % model.margin, None)
    if model.compliance is not None:
        v = model.compliance.value(kc)
        if v is None:
            return ('K field has no node of the compliance map (DS-87 not shown)', None)
        if v > model.compliance.limit + 1e-12:
            return ('K field above %g mm/N on the compliance map (DS-87)' % model.compliance.limit, None)
    h = model.forbidden('K', 'B', kc)
    if h:
        return ('K field on %s' % h[0], h[1])
    h = model.forbidden('K', 'B', kt, tail=True)
    if h:
        return ('K tail on %s' % h[0], h[1])
    for rect, what in ((kc, 'K field'), (kt, 'K tail')):
        h = placed.hit('K', 'B', rect) or placed.hit('K', 'S', rect)
        if h:
            return ('%s on %s' % (what, h[0]), h[1])
    return None


def evaluate(model, placed, front, geo, web, own, shrink=0.0):
    """(reason, depth) or None for one complete candidate; the search and the checker share these screens."""
    return check_slot(model, placed, front, geo, web, own) or check_front(model, placed, front, geo, own, shrink) or \
        check_k(model, placed, geo)


def displaced(model, front, geo, latch=None):
    """Footprints a link displaces. `latch` (mm, DS-88): a K-rear footprint within that distance of the K connector
    field, not under the field and not of an exempt package, is displaced like one under the field."""
    field = model.displaced('K', 'B', geo['K_connector'])
    out = {'front B': sorted(model.displaced(front, 'B', geo['front_connector'])),
           'K F (slot)': sorted(model.displaced('K', 'F', geo['slot'])),
           'K B (slot)': sorted(model.displaced('K', 'B', geo['slot'])),
           'K B (field)': sorted(field)}
    if latch is not None:
        near = model.displaced('K', 'B', sg.grow(geo['K_connector'], latch)) - field
        out['K B (latch)'] = sorted(r for r in near if not latch_exempt(model.lib.get(r, '')))
    return out


CHIP = re.compile(r'^[RCL](\d{4,5})$')
CHIP_SIZES = ('01005', '0201', '0402', '0603')


def k_union(disp):
    return set().union(*(disp[k] for k in K_KEYS if k in disp))


K_KEYS = ('K F (slot)', 'K B (slot)', 'K B (field)', 'K B (latch)')


def latch_exempt(lib):
    """DS-88: a chip part of 0603 size or smaller, a SOD-123 or a SOT-23 (ASSUMED lower than the 2.0 mm connector
    body). The package is the footprint name of the board file (`lib`, e.g. R0603, SOT-23)."""
    m = CHIP.match(lib)
    return bool(m and m.group(1) in CHIP_SIZES) or lib in ('SOD-123', 'SOT-23')


class ComplianceMap:
    """The retained compliance map of K (ST-03 a6). The value of a K connector is the largest mm_per_N over the
    nodes inside its K field grown by the map pitch on every side (DS-87 reading set for a8)."""

    def __init__(self, cmap, copts):
        self.pitch = cmap['inputs']['map_pitch_mm']
        self.limit = val(copts['limit_mm_per_N'])
        self.list_above = val(copts['list_above_mm_per_N'])
        cols = cmap['columns']
        ix, iy, iv = cols.index('x_mm'), cols.index('y_mm'), cols.index('mm_per_N')
        self.cell = 8.0
        self.buckets = {}
        for n in cmap['nodes']:
            x, y, v = n[ix], n[iy], n[iv]
            self.buckets.setdefault((int(x // self.cell), int(y // self.cell)), []).append((x, y, v))
        self._memo = {}

    def value(self, rect):
        key = tuple(rect)
        if key in self._memo:
            return self._memo[key]
        g = sg.grow(rect, self.pitch)
        best = None
        for i in range(int(g[0] // self.cell), int(g[2] // self.cell) + 1):
            for j in range(int(g[1] // self.cell), int(g[3] // self.cell) + 1):
                for x, y, v in self.buckets.get((i, j), ()):
                    if g[0] - 1e-9 <= x <= g[2] + 1e-9 and g[1] - 1e-9 <= y <= g[3] + 1e-9 and (best is None or v > best):
                        best = v
        # review finding 6 of part 1: no node inside the grown field is no value (the screen fails closed)
        self._memo[key] = best
        return self._memo[key]


def cvalue(cmap, rect):
    v = cmap.value(rect)
    return None if v is None else r4(v)


def trim_list(model, front, geo):
    """Panel-hardware pads under the front tail beyond its first 4.0 mm: leads to trim (DS-61)."""
    ft = geo['front_tail']
    return sorted({lab.split(' ')[-1] for _, (kind, g, lab) in model.forb[(front, 'B')].near(ft)
                   if kind == 'rect' and lab.startswith('panel hardware') and sg.inter(ft, g)})


add_placed = links.add_placed


# ---------------------------------------------------------------- search

def grid_offsets(step, radius):
    """Slot offsets on a square grid within `radius`, nearest first, as links.search_offsets orders them."""
    n = int(round(radius / step))
    pts = [(i * step, j * step) for i in range(-n, n + 1) for j in range(-n, n + 1)
           if math.hypot(i * step, j * step) <= radius + 1e-9]
    return sorted(pts, key=lambda o: (round(math.hypot(*o), 6), o))


class Ctx:
    def __init__(self, inp, model, flags):
        self.inp, self.model, self.flags = inp, model, flags
        self.opts, self.gopts, self.cand = inp['opts'], inp['gopts'], inp['cand']
        self.web = val(self.opts['slot']['web_mm'])
        self.w = val(self.opts['search']['distance_weight_per_mm'])
        self.step0 = val(self.opts['search']['step_mm'])
        self.radius = val(self.opts['search']['radius_mm'])
        self._grids = {}
        self.freed = []
        self.panel_shrink = 0.0
        self.rule = flags['allocation']
        self.cmap = model.compliance or ComplianceMap(inp['compliance'], self.gopts['compliance'])
        self.adapter_order = list(self.gopts['adapters']['order'])
        self.latch = val(self.opts['latch_access_margin_mm']) if flags['latch_rule'] else None
        # the field courtyard grows 0.25 mm per side over body and land; a run may grow it less against panel pads
        self.gaps = self.cand['stack']['mated_heights_mm']
        self.k_th = round(self.cand['stack']['K_face_z_mm'] - self.cand['stack']['K_rear_z_mm'], 4)
        self.hard = val(self.gopts['tail_rule']['hard_mm'])
        self.step = val(self.gopts['tail_lengthening']['step_mm'])
        self.a0 = val(self.opts['cable']['straight_stiffened_outside_mm']) + val(self.opts['cable']['bend_radius_mm'])

    def evaluate(self, placed, front, geo, own, shrink=None):
        return evaluate(self.model, placed, front, geo, self.web, own, self.panel_shrink if shrink is None else shrink)

    def grid(self, step, radius=None):
        """Offsets of one search within `radius` (the run's radius when None)."""
        key = (step, radius or self.radius)
        if key not in self._grids:
            self._grids[key] = grid_offsets(step, key[1])
        return self._grids[key]

    def need(self, front, a, b):
        return links.cable_needed(a, b, self.gaps[front + '/K'], self.k_th, self.opts)

    def spare(self, front, size):
        return r4(size['cable_length_mm'] - self.need(front, self.a0, self.a0))

    def extensions(self, limit):
        if not self.flags['lengthen'] or limit < 0:
            return [0.0] if limit >= -1e-9 else []
        n = int(math.floor(limit / self.step + 1e-9))
        return [r4(i * self.step) for i in range(n + 1)]


def candidate(ctx, placed, front, size, own, sx, sy, d, dist, spare, lengthen=True, gm=None):
    """One slot centre and direction: (reason, None) when illegal, else (None, (cost, geo, disp)) with the shortest
    legal front extension and then the shortest legal K extension."""
    model = ctx.model
    gm = gm or GeoMaker(size, ctx.opts, ctx.hard)
    why = check_slot(model, placed, front, gm.slot(sx, sy, d), ctx.web, own)
    if why:
        return why, None
    ef, first_why = None, None
    for e in (ctx.extensions(spare) if lengthen else [0.0]):
        why = check_front(model, placed, front, gm.front(sx, sy, d, e), own, ctx.panel_shrink)
        if not why:
            ef = e
            break
        first_why = first_why or why
    if ef is None:
        return first_why or ('cable too short for the minimum tails', None), None
    ek, first_why = None, None
    for e in (ctx.extensions(r4(spare - ef)) if lengthen else [0.0]):
        why = check_k(model, placed, gm.k(sx, sy, d, e))
        if not why:
            ek = e
            break
        first_why = first_why or why
    if ek is None:
        return first_why or ('cable too short for the minimum tails', None), None
    geo = gm.full(sx, sy, d, ef, ek)
    disp = displaced(model, front, geo, ctx.latch)
    k_refs = k_union(disp)
    return None, (len(disp['front B']) + len(k_refs) + ctx.w * (dist + ef + ek), geo, disp)


def slot_holds(gopts):
    """The reviewed slot holds of link-gate-options.json (MC04-S7 Revision 2): each names one link by id, front board
    and search centre, and the one slot and direction its every search may take. The general selection rule is
    unchanged for every other link."""
    holds = (gopts.get('slot_holds') or {}).get('value', [])
    for h in holds:
        missing = {'link', 'front_board', 'centre', 'slot_centre', 'direction', 'reason', 'ruling'} - set(h)
        if missing:
            raise ValueError('slot hold %s lacks %s' % (h.get('link'), sorted(missing)))
        if h['direction'] not in set(DIR_NAMES.values()):
            raise ValueError('slot hold %s: unknown direction %s' % (h['link'], h['direction']))
    return holds


def held_slot(ctx, front, centre):
    for h in slot_holds(getattr(ctx, 'gopts', None) or {}):
        if h['front_board'] == front and abs(h['centre'][0] - centre[0]) < 1e-6 and abs(h['centre'][1] - centre[1]) < 1e-6:
            return h
    return None


def held_grid(ctx, centre, hold):
    """The coarsest retained search grid (2.0 mm, then the refinement grids) that holds a held slot's offset from the
    link's search centre (MC04-S10 Revision 1: the S10 holds come from studies on the 0.5 and 0.25 mm grids)."""
    off = [hold['slot_centre'][i] - centre[i] for i in (0, 1)]
    for g in [ctx.step0] + list(val(ctx.gopts['refinement']['grids_mm'])):
        if all(abs(o / g - round(o / g)) <= 1e-3 for o in off):
            return g
    raise ValueError('slot hold %s lies on none of the retained search grids' % hold['link'])


def hold_errors(gopts, links_out):
    """A hold whose link is missing, unplaced, at another centre or at another slot is stale or unmatched."""
    by = {x['id']: x for x in links_out}
    errs = []
    for h in slot_holds(gopts):
        r = by.get(h['link'])
        if r is None:
            errs.append('slot hold %s: no such link' % h['link'])
        elif not r.get('placed') or r.get('gone'):
            errs.append('slot hold %s: link not placed' % h['link'])
        elif r['front_board'] != h['front_board'] or [round(v, 4) for v in r['centre']] != [round(v, 4) for v in h['centre']]:
            errs.append('slot hold %s: the link search centre changed (%s %s); the hold is stale'
                        % (h['link'], r['front_board'], r['centre']))
        elif r['slot_centre'] != h['slot_centre'] or r['direction'] != h['direction']:
            errs.append('slot hold %s: placed at %s %s, not the held slot' % (h['link'], r['slot_centre'], r['direction']))
    return errs


REBIND_KEYS = {'link', 'front_board', 'centre', 'slot_centre', 'direction', 'front_extension_mm', 'K_extension_mm',
               'cause', 'ruling'}


def position_rebinds(gopts):
    """The ruled position rebinds of link-gate-options.json (DS-367, DS-368): each names one placed link by id, front
    board and search centre, and the slot centre, direction and tail extensions of its target boards. A rebound link
    is not searched: its geometry is built at those values after the search and part 2, which are unchanged."""
    rebinds = (gopts.get('position_rebinds') or {}).get('value', [])
    seen = set()
    for b in rebinds:
        missing = REBIND_KEYS - set(b)
        if missing:
            raise ValueError('position rebind %s lacks %s' % (b.get('link'), sorted(missing)))
        if b['direction'] not in set(DIR_NAMES.values()):
            raise ValueError('position rebind %s: unknown direction %s' % (b['link'], b['direction']))
        if b['link'] in seen:
            raise ValueError('position rebind %s: listed twice' % b['link'])
        if min(b['front_extension_mm'], b['K_extension_mm']) < 0:
            raise ValueError('position rebind %s: negative tail extension' % b['link'])
        seen.add(b['link'])
    return rebinds


def apply_rebinds(ctx, out):
    """Build each rebound link at its ruled position (no search) and record the searched geometry it replaces. A
    rebind whose link is missing, unplaced or at another search centre is stale; a rebind whose cable is too short
    for its tails is refused. The gate screens are recorded, not used to move the link."""
    by = {x['id']: x for x in out}
    names = {v: k for k, v in DIR_NAMES.items()}
    for b in position_rebinds(ctx.gopts):
        rec = by.get(b['link'])
        if rec is None or not rec.get('placed') or rec.get('gone'):
            raise ValueError('position rebind %s: link missing or not placed' % b['link'])
        if rec['front_board'] != b['front_board'] or [r4(v) for v in rec['centre']] != [r4(v) for v in b['centre']]:
            raise ValueError('position rebind %s: the link search centre changed (%s %s); the rebind is stale'
                             % (b['link'], rec['front_board'], rec['centre']))
        size = rec_size(ctx, rec)
        (sx, sy), d = b['slot_centre'], names[b['direction']]
        ef, ek = r4(b['front_extension_mm']), r4(b['K_extension_mm'])
        geo = GeoMaker(size, ctx.opts, ctx.hard).full(sx, sy, d, ef, ek)
        front = rec['front_board']
        need = ctx.need(front, geo['a_mm'], geo['b_mm'])
        if need > size['cable_length_mm'] + 1e-9:
            raise ValueError('position rebind %s: cable %g mm is short of the %g mm its tails need'
                             % (b['link'], size['cable_length_mm'], need))
        ctx.model.memo_for(rec['id'])
        disp = displaced(ctx.model, front, geo, ctx.latch)
        dist = math.hypot(sx - rec['centre'][0], sy - rec['centre'][1])
        cost = len(disp['front B']) + len(k_union(disp)) + ctx.w * (dist + ef + ek)
        ctx.model.drop_memo(rec['id'])
        searched = {k: rec[k] for k in ('slot_centre', 'direction', 'geometry', 'displaced')}
        rec.update({'slot_centre': [sx, sy], 'direction': b['direction'], 'slot_distance_from_centre_mm': r4(dist),
                    'geometry': geo, 'displaced': disp, 'lengthened_tail': ef > 0 or ek > 0,
                    'trim_leads': trim_list(ctx.model, front, geo),
                    'under_tails': links.under_tails(ctx.model, front, geo),
                    'cable_needed_mm': need, 'loop_mm': r4(size['cable_length_mm'] - need), 'cost': r4(cost),
                    'compliance_mm_per_N': cvalue(ctx.cmap, geo['K_connector']),
                    'position_rebind': {'ruling': b['ruling'], 'cause': b['cause'], 'searched': searched,
                                        'gate_screens': []}})
    # the screens read the final placed set, with every rebind applied
    for b in position_rebinds(ctx.gopts):
        rec = by[b['link']]
        ctx.model.memo_for(rec['id'])
        screens = all_screens(ctx, placed_index(out, skip=(rec['id'],)), rec['front_board'], rec['geometry'], rec_own(rec))
        ctx.model.drop_memo(rec['id'])
        rec['position_rebind']['gate_screens'] = [list(s) for s in screens]
        errs = open_finding_errors(rec['id'], screens, open_findings(ctx.gopts))
        if errs:
            raise ValueError('; '.join(errs))
        if screens:
            rec['position_rebind']['open_finding'] = True
            for s, d in screens:
                print('OPEN FINDING (DS-369, DS-370): %s: %s, depth %g mm' % (rec['id'], s, d), file=sys.stderr)
    ctx.model.memo_for(None)


def all_screens_check(ctx, out, ways=None):
    """DS-371 closing rule: all_screens over every placed link, not only the rebound ones. The rows it finds are the
    complete list of open findings; each must be a listed row at exactly its depth, and a listed row it does not find
    is stale. Returns the record block; raises on any difference."""
    findings = open_findings(ctx.gopts)
    rows, errs, checked = [], [], 0
    for r in out:
        if not r.get('placed') or r.get('gone'):
            continue
        checked += 1
        ctx.model.memo_for(r['id'])
        shrink = 0.0
        if (ways or {}).get(r['id']) == 4:
            shrink = r4(val(ctx.gopts['field']['growth_mm']) - val(ctx.gopts['ways_out']['way_4_field_growth_mm']))
        screens = all_screens(ctx, placed_index(out, skip=(r['id'],)), r['front_board'], r['geometry'], rec_own(r), shrink)
        ctx.model.drop_memo(r['id'])
        errs += open_finding_errors(r['id'], screens, findings)
        rows += [{'link': r['id'], 'screen': s, 'depth_mm': d} for s, d in screens]
    ctx.model.memo_for(None)
    errs += ['open finding %s: listed, but its link is not placed' % k for k in findings
             if k not in {r['id'] for r in out if r.get('placed') and not r.get('gone')}]
    if errs:
        raise ValueError('; '.join(errs))
    return {'rule': 'DS-371: every failing screen of every placed link (links_gate.all_screens); the rows are the complete '
                    'list of open findings and equal link-gate-options.json position_rebinds.open_findings',
            'links_checked': checked, 'rows': rows}


def _seg_dist(r, a, b):
    """Distance from rect `r` to the axis-parallel segment a-b."""
    (xa, ya), (xb, yb) = a, b
    dx = max(min(xa, xb) - r[2], 0.0, r[0] - max(xa, xb))
    dy = max(min(ya, yb) - r[3], 0.0, r[1] - max(ya, yb))
    return math.hypot(dx, dy)


def k_body_composition(params, k_real):
    """DS-366 step 6: boards.K equals the k_body_outline body less its cut-out rect. Returns the errors."""
    body = (params.get('k_body_outline') or {})
    if not body:
        return []
    x0, y0, x1, y1 = body['cutout_rect']
    errs = []
    if abs(links.poly_area(body['outline']) - (x1 - x0) * (y1 - y0) - links.poly_area(k_real)) > 1e-6:
        errs.append('boards.K area is not the K body area less the cut-out')
    if not sg.rect_inside_poly(body['cutout_rect'], body['outline'], 0.0):
        errs.append('the K cut-out is not inside the K body')
    corners = {(x0, y0), (x1, y0), (x1, y1), (x0, y1)}
    if not {tuple(v) for v in k_real} <= {tuple(v) for v in body['outline']} | corners:
        errs.append('a boards.K vertex is neither a K body vertex nor a cut-out corner')
    return errs


def k_outline_legality(ctx, out, k_real, cut, supports, notch_links=()):
    """DS-366 step 6 rule: the search runs on the pre-cut-out K body; every placed link is legal on the real boards.K
    outline: slot inside with the slot web, K field inside with the board-edge margin, K tail on board material and no
    K rect over a support collar. The DS-345 notch exception (as limited by DS-367) covers a listed slot whose only
    edge inside the web is the open cut-out edge, with slot, K field and K tail on board material. Raises on an error."""
    mg, web = ctx.model.margin, ctx.web
    segs = [(k_real[i], k_real[(i + 1) % len(k_real)]) for i in range(len(k_real))]
    open_edge = sorted([[cut[2], cut[1]], [cut[2], cut[3]]])
    errs, notched, checked = [], [], 0
    for r in out:
        if not r.get('placed') or r.get('gone'):
            continue
        checked += 1
        g, lid = r['geometry'], r['id']
        slot_ok = sg.rect_inside_poly(g['slot'], k_real, web)
        if not slot_ok and lid in notch_links:
            short = [sorted([list(a), list(b)]) for a, b in segs if _seg_dist(g['slot'], a, b) < web - 1e-9]
            on = all(sg.rect_inside_poly(g[k], k_real, 0.0) and not sg.inter(g[k], cut)
                     for k in ('slot', 'K_connector', 'K_tail'))
            slot_ok = short == [open_edge] and on and g['slot'][0] >= cut[2]
            if slot_ok:
                notched.append({'link': lid, 'gap_to_cut_out_edge_mm': r4(g['slot'][0] - cut[2])})
        if not slot_ok:
            errs.append('%s: slot within %.1f mm of the real K edge or outside K' % (lid, web))
        if not sg.rect_inside_poly(g['K_connector'], k_real, mg):
            errs.append('%s: K field outside the real K outline less %.2f mm' % (lid, mg))
        if not sg.rect_inside_poly(g['K_tail'], k_real, 0.0):
            errs.append('%s: K tail off the real K outline' % lid)
        for (x, y), d in supports:
            for k in ('slot', 'K_connector', 'K_tail'):
                q = g[k]
                if math.hypot(max(q[0] - x, 0, x - q[2]), max(q[1] - y, 0, y - q[3])) <= d / 2:
                    errs.append('%s: %s meets the support collar at (%g, %g), d %g' % (lid, k, x, y, d))
    if errs:
        raise ValueError('K outline legality (DS-366 step 6): ' + '; '.join(errs))
    return {'rule': 'DS-366 step 6: search on parameters.json k_body_outline; legality on the real boards.K outline '
                    '(slot web %.1f mm, K field margin %.2f mm, K tail on board material, support collars); the DS-345 '
                    'notch exception as limited by DS-367' % (web, mg),
            'links_checked': checked, 'notch_exceptions': notched,
            'composition': 'boards.K = k_body_outline less cutout_rect'}


def open_findings(gopts):
    """DS-369, DS-370: the listed open findings of the position rebinds, by link (one row per screen and pad)."""
    out = {}
    for f in (gopts.get('position_rebinds') or {}).get('open_findings', []):
        out.setdefault(f['link'], []).append(f)
    return out


def panel_hits(model, key, rect):
    """Every panel-hardware part whose rear-face pads `rect` meets, with its deepest pad penetration."""
    hits = {}
    for _, (kind, g, label) in model.forb[(key, 'B')].near(rect):
        if kind == 'rect' and label.startswith('panel hardware') and sg.inter(rect, g):
            d = r4(sg.overlap_depth(rect, g))
            hits[label] = max(hits.get(label, d), d)
    return sorted(hits.items())


def all_screens(ctx, placed, front, geo, own, shrink=0.0):
    """DS-370: every failing screen of one link, not only the first the search meets: the search screens
    (evaluate), each panel-hardware part under the front field and under the first 4.0 mm of the front tail, and the
    forbidden items under the front tail and the K field and tail. Sorted (screen, depth) pairs."""
    model = ctx.model
    out = set()
    first = ctx.evaluate(placed, front, geo, own, shrink)
    if first:
        out.add((first[0], first[1]))
    # `shrink`: way 4 of DS-84 grows the field less against panel pads, for that link alone (as the search screens it)
    for rect, what in ((sg.grow(geo['front_connector'], -shrink) if shrink else geo['front_connector'], 'front field'),
                       (geo.get('front_tail_first'), 'first %.1f mm of the front tail' % geo['tail_rule_hard_mm'])):
        if rect:
            for label, d in panel_hits(model, front, rect):
                out.add(('%s on %s' % (what, label), d))
    for key, rect, tail, what in ((front, geo['front_tail'], True, 'front tail'), ('K', geo['K_connector'], False, 'K field'),
                                  ('K', geo['K_tail'], True, 'K tail')):
        h = model.forbidden(key, 'B', rect, tail=tail)
        if h and not h[0].startswith('panel hardware'):
            out.add(('%s on %s' % (what, h[0]), h[1]))
    return sorted(out, key=lambda s: (s[0], -1 if s[1] is None else s[1]))


def open_finding_errors(lid, screens, findings):
    """DS-369, DS-370: a rebound link passes only when each of its failing screens is a listed row (link, screen and
    pad) at exactly its listed depth; a deeper or other screen, or an unlisted link, fails; a listed row that no
    screen meets is stale. Open findings are never accepted exceptions."""
    rows = findings.get(lid, [])
    errs = []
    seen = set()
    for s, d in screens:
        f = next((i for i, x in enumerate(rows) if x['screen'] == s), None)
        if f is None:
            errs.append('position rebind %s: %s, depth %s mm, is not a listed open finding' % (lid, s, d))
        elif d is None or abs(rows[f]['depth_mm'] - d) > 1e-9:
            errs.append('open finding %s: %s at %s mm, not the listed %s mm' % (lid, s, d, rows[f]['depth_mm']))
        else:
            seen.add(f)
    for i, x in enumerate(rows):
        if i not in seen and not any(x['screen'] == s for s, _ in screens):
            errs.append('open finding %s: %s is listed, but no screen meets it; the row is stale' % (lid, x['screen']))
    return errs


def searched_links(links_):
    """The link records as part 2 saw them: each rebound link at its searched slot, geometry and displaced lists
    (part 2 stays the record of the searched positions, DS-367 to DS-369)."""
    out = []
    for r in links_:
        s = (r.get('position_rebind') or {}).get('searched')
        out.append(dict(r, **s) if s else r)
    return out


def rebound_record(gopts, r):
    """The ruled rebind a link record carries at its ruled slot, direction and extensions, else None."""
    if 'position_rebind' not in r:
        return None
    b = next((x for x in position_rebinds(gopts) if x['link'] == r['id']), None)
    g = r['geometry']
    if b is None or r['slot_centre'] != b['slot_centre'] or r['direction'] != b['direction'] or \
            abs(g['front_extension_mm'] - b['front_extension_mm']) > 1e-9 or abs(g['K_extension_mm'] - b['K_extension_mm']) > 1e-9:
        return None
    return b


def rebind_errors(gopts, links_out):
    """A rebind whose link does not carry it at the ruled slot is stale or unmatched."""
    by = {x['id']: x for x in links_out}
    errs = []
    for b in position_rebinds(gopts):
        r = by.get(b['link'])
        if r is None or 'position_rebind' not in r:
            errs.append('position rebind %s: not applied' % b['link'])
        elif r['slot_centre'] != b['slot_centre'] or r['direction'] != b['direction']:
            errs.append('position rebind %s: placed at %s %s, not the ruled slot' % (b['link'], r['slot_centre'], r['direction']))
    return errs


def search(ctx, placed, front, centre, size, own, lengthen=True, offsets=None, limit=None, collect=None, accept=None):
    """The cheapest legal candidate (cost, key, geo, disp, d, slot, dist) or None, and the rejection tally.
    `limit`: a candidate costing more is not legal (the improvement pass). `collect`: return up to that many legal
    candidates, cheapest first, instead (no early stop). A held link (slot_holds) evaluates its held slot only."""
    hold = held_slot(ctx, front, centre)
    if hold:
        offsets = [(r4(hold['slot_centre'][0] - centre[0]), r4(hold['slot_centre'][1] - centre[1]))]
    offsets = offsets or ctx.grid(ctx.step0)
    spare = ctx.spare(front, size)
    gm = GeoMaker(size, ctx.opts, ctx.hard)
    cx, cy = centre
    best, tally, found = None, {}, []
    for off in offsets:
        dist = math.hypot(*off)
        if collect is None and best is not None and ctx.w * dist > best[0] + 1e-9:
            break
        if limit is not None and ctx.w * dist > limit + 1e-9:
            break
        sx, sy = r4(cx + off[0]), r4(cy + off[1])
        for di, d in enumerate(DIRS):
            if hold and DIR_NAMES[d] != hold['direction']:
                continue
            why, c = candidate(ctx, placed, front, size, own, sx, sy, d, dist, spare, lengthen, gm)
            if why:
                if best is None:
                    t = tally.setdefault(why[0], [0, None])
                    t[0] += 1
                    if why[1] is not None and (t[1] is None or why[1] < t[1]):
                        t[1] = why[1]
                continue
            cost, geo, disp = c
            if limit is not None and cost > limit + 1e-9:
                continue
            if accept is not None:
                why = accept(geo)
                if why:
                    if best is None:
                        t = tally.setdefault(why, [0, None])
                        t[0] += 1
                    continue
            key = (round(cost, 6), round(dist, 6), di, geo['front_extension_mm'], geo['K_extension_mm'], sx, sy)
            cand = (cost, key, geo, disp, d, (sx, sy), dist)
            if collect is not None:
                found.append(cand)
            if best is None or key < best[1]:
                best = cand
    if collect is not None:
        return sorted(found, key=lambda c: c[1])[:collect], tally
    return best, tally


def smallest_miss(tally):
    v = [x[1] for k, x in tally.items() if x[1] is not None]
    return min(v) if v else None


# ---------------------------------------------------------------- placement of the gate option

def link_record(ctx, lid, joint, front, members, site_by, size):
    sig = [(n, c, m, led_field(c, led)) for m in members
           for n, c, led in zip(site_by[m]['signals'], site_by[m]['classes'], site_leds(site_by[m]))]
    classes = [x[1] for x in sig]
    n = size['circuits']
    need = circuits_needed(classes, ctx.rule, [x[3].get('led') for x in sig])
    pos = allocation(sig, n, ctx.rule, ctx.adapter_order) if need is not None and need <= n else []
    return {'id': lid, 'joint': joint, 'front_board': front, 'members': list(members),
            'signals': len(sig), 'grounds': sum(1 for p in pos if p['kind'] == 'ground'),
            'unused': sum(1 for p in pos if p['kind'] == 'unused'), 'circuits_needed': need,
            'size': size['id'], 'circuits': n, 'connector': size['connector'], 'cable': size['cable'],
            'cable_length_mm': size['cable_length_mm'], 'positions': pos}


def place(ctx, placed, rec, size, centre, own, offsets=None, grid=None, best=None, accept=None):
    """`accept`: the caller's site filter (as for search()); the lengthened-tail check uses it too, so a link
    never takes a site that the filter rejects."""
    tally = {}
    ctx.model.memo_for(rec['id'])
    if best is None:
        best, tally = search(ctx, placed, rec['front_board'], centre, size, own, offsets=offsets, accept=accept)
    if best is None:
        return False, tally
    _, _, geo, disp, d, (sx, sy), dist = best
    hold = held_slot(ctx, rec['front_board'], centre)
    if hold:
        grid = held_grid(ctx, centre, hold)  # MC04-S10 Revision 1: a held link records the grid its held slot lies on
    lengthened = geo['front_extension_mm'] > 0 or geo['K_extension_mm'] > 0
    only = False
    if lengthened:
        b0, _ = search(ctx, placed, rec['front_board'], centre, size, own, lengthen=False, offsets=offsets,
                       accept=accept)
        only = b0 is None
    for k in ('no_place', 'sites', 'nearest_misses', 'most_frequent_blockers', 'why_no_place'):
        rec.pop(k, None)
    front = rec['front_board']
    add_placed(placed, front, geo, rec['id'])
    need = ctx.need(front, geo['a_mm'], geo['b_mm'])
    ctx.model.drop_memo(rec['id'])
    rec.update({'placed': True, 'centre': centre, 'slot_centre': [sx, sy], 'direction': DIR_NAMES[d],
                'slot_distance_from_centre_mm': r4(dist), 'geometry': geo, 'displaced': disp,
                'lengthened_tail': lengthened, 'placed_only_with_lengthened_tail': only,
                'trim_leads': trim_list(ctx.model, front, geo),
                'under_tails': links.under_tails(ctx.model, front, geo),
                'cable_needed_mm': need, 'loop_mm': r4(size['cable_length_mm'] - need),
                'grid_mm': grid or ctx.step0, 'cost': r4(best[0]),
                'compliance_mm_per_N': cvalue(ctx.cmap, geo['K_connector'])})
    return True, tally


def adapter_sizes(ctx):
    """Sizes tried per adapter link, in order: 'a8' (DS-79) 8 circuits on C81339 at 40 mm, then C29534 at 50 mm;
    'a7' one 14-circuit link."""
    if ctx.rule == 'a8':
        return [fh12_size(8, ctx.gopts, ctx.gopts['adapter_short_cable']), fh12_size(8, ctx.gopts)]
    return [fh12_size(ctx.gopts['adapters']['circuits_a7'], ctx.gopts)]


def place_gate(inp, sites, flags):
    """Place the gate option; `flags` select the inputs of a run (the record or a comparison of the chain)."""
    model = GateModel(inp, sites, fixings=flags['fixings'], compliance=flags['compliance'])
    ctx = Ctx(inp, model, flags)
    gopts, opts = inp['gopts'], inp['opts']
    site_by = {s['id']: s for s in sites}
    jr = val(opts['clustering']['join_radius_mm'])
    placed = links.Placed()
    out = []
    joint_sizes = {j: list(gopts['joints'][j]) for j in ('JL-K', 'JR-K', 'P-K', 'JL-P via K')}
    baseline = cluster_baseline()
    for key in gopts['adapters']['boards']:
        mem = sorted(s['id'] for s in sites if s['joint'] == 'O-K' and s['front_board'] == key)
        centre = [r4(c) for c in links._centroid([site_by[m] for m in mem])]
        tried = []
        for size in adapter_sizes(ctx):
            rec = link_record(ctx, 'O-K-%s' % key, 'O-K', key, mem, site_by, size)
            tried.append('%s %s %g mm' % (size['id'], size['cable'], size['cable_length_mm']))
            ok, _ = place(ctx, placed, rec, size, centre, key)
            if ok:
                break
        rec['cables_tried'] = tried
        if not ok:
            rec.update({'placed': False, 'centre': centre, 'no_place': 'no place on %s: the rigid pairs stay the named '
                        'exception of DS-64' % ' or '.join(tried)})
        out.append(rec)
    for joint in ('JL-K', 'JR-K', 'P-K', 'JL-P via K'):
        ladder = joint_sizes[joint]
        js = [s for s in sites if s['joint'] == joint]
        for front in sorted({s['front_board'] for s in js}):
            fs = [s for s in js if s['front_board'] == front]
            prefix = '%s-%s-L' % (joint.replace(' ', '').replace('via', '-'), front)
            if baseline is not None:
                clusters = stable_clusters(fs, baseline.get((joint, front), []), ladder[0], jr, prefix, ctx.rule)
            else:
                clusters = gate_cluster(fs, ladder[0], jr, prefix, ctx.rule)
            for c in clusters:
                _place_ladder(ctx, placed, out, joint, front, c, ladder, 0, site_by, jr)
    refine(ctx, placed, out)
    placed = improve(ctx, out)
    placed = final_pass(ctx, out)
    for r in out:
        if not r['placed']:
            ctx.model.memo_for(r['id'])
            r['nearest_misses'], r['most_frequent_blockers'] = misses_and_blockers(ctx, placed, r)
            r['why_no_place'] = why_no_place(ctx, placed, r)
            ctx.model.drop_memo(r['id'])
    ctx.model.memos.clear()
    ctx.model.memo_for(None)
    _latch(ctx, out)
    return model, ctx, out


def rec_size(ctx, r):
    return fh12_size(r['circuits'], ctx.gopts, {'cable': r['cable'], 'cable_length_mm': r['cable_length_mm']})


def sizes_to_try(ctx, r):
    """Sizes a link without a place is searched again at: every adapter size in its order (review finding 4 of part 1:
    the 40 mm cable of DS-79 first), else the recorded size."""
    return adapter_sizes(ctx) if r['joint'] == 'O-K' else [rec_size(ctx, r)]


def set_size(r, size):
    r.update({'size': size['id'], 'circuits': size['circuits'], 'connector': size['connector'], 'cable': size['cable'],
              'cable_length_mm': size['cable_length_mm']})


def rec_own(r):
    return r['front_board'] if r['joint'] == 'O-K' else None


def placed_index(out, skip=()):
    placed = links.Placed()
    for r in out:
        if r['placed'] and r['id'] not in skip:
            add_placed(placed, r['front_board'], r['geometry'], r['id'])
    return placed


def refine(ctx, placed, out):
    """Every link without a place on the 2.0 mm grid is searched again on 0.5 mm, and on 0.25 mm where its smallest
    miss on 0.5 mm is below 0.5 mm; placed links fixed, rules, sizes, radius and cost unchanged."""
    rg = ctx.gopts['refinement']
    g1, g2 = val(rg['grids_mm'])
    thr = val(rg['quarter_grid_below_mm'])
    for r in out:
        if r['placed'] or r.get('oversize'):
            continue
        front, own, centre = r['front_board'], rec_own(r), r['centre']
        ctx.model.memo_for(r['id'])
        best = None
        for size in sizes_to_try(ctx, r):
            tried, miss = [], None
            for g in (g1, g2):
                if g == g2 and (miss is None or miss >= thr):
                    break
                offs = ctx.grid(g)
                best, tally = search(ctx, placed, front, centre, size, own, offsets=offs)
                tried.append(g)
                if best:
                    set_size(r, size)
                    place(ctx, placed, r, size, centre, own, offsets=offs, grid=g, best=best)
                    r['refinement'] = {'found': True, 'by': 'finer grid', 'grid_mm': g, 'grids_tried_mm': tried}
                    break
                miss = smallest_miss(tally)
            if best:
                break
        if not best:
            r['refinement'] = {'found': False, 'grids_tried_mm': tried, 'smallest_miss_mm': miss}


def _bbox(rects):
    rs = [x for x in rects if x]
    return [min(x[0] for x in rs), min(x[1] for x in rs), max(x[2] for x in rs), max(x[3] for x in rs)]


def geo_bbox(geo):
    return _bbox([geo[k] for k in ('slot', 'front_connector', 'front_tail', 'K_tail', 'K_connector')])


def improve(ctx, out):
    """The bounded improvement pass (rule in link-gate-options.json refinement.improvement). A legal candidate that no
    placed link blocks (freed by an earlier move) is taken at once (finding 12). A blocking link is moved only when
    its new cost stays within the allowance above its cost before the pass, and every move is recorded (finding 14)."""
    ip = ctx.gopts['refinement']['improvement']
    g1 = val(ctx.gopts['refinement']['grids_mm'])[0]
    cap = val(ip['candidates_per_link'])
    allowance = val(ip['allowance'])
    base = {r['id']: r['cost'] for r in out if r['placed']}
    reach = 2 * ctx.web + 1.0
    for rnd in range(1, val(ip['rounds']) + 1):
        changed = False
        for u, size in [(r, z) for r in out if not r['placed'] and not r.get('oversize') for z in sizes_to_try(ctx, r)]:
            if u['placed']:
                continue
            front, own, centre = u['front_board'], rec_own(u), u['centre']
            ctx.model.memo_for(u['id'])
            offs = ctx.grid(g1)
            cands, _ = search(ctx, links.Placed(), front, centre, size, own, offsets=offs, collect=cap)
            pl = [r for r in out if r['placed']]
            boxes = {b['id']: geo_bbox(b['geometry']) for b in pl}
            tried = set()
            for c in cands:
                geo = c[2]
                cb = sg.grow(geo_bbox(geo), reach)
                blockers = []
                for b in pl:
                    if not sg.inter(cb, boxes[b['id']]):
                        continue
                    one = links.Placed()
                    add_placed(one, b['front_board'], b['geometry'], b['id'])
                    if ctx.evaluate(one, front, geo, own):
                        blockers.append(b)
                        if len(blockers) > 1:
                            break
                if not blockers:
                    allp = placed_index(out)
                    if ctx.evaluate(allp, front, geo, own):
                        raise AssertionError('unblocked candidate of %s is illegal' % u['id'])
                    set_size(u, size)
                    place(ctx, allp, u, size, centre, own, offsets=offs, grid=g1, best=c)
                    base[u['id']] = u['cost']
                    u['refinement'] = {'found': True, 'by': 'improvement pass (place freed by an earlier move)',
                                       'round': rnd, 'grid_mm': g1, 'moved': None}
                    changed = True
                    break
                if len(blockers) != 1 or blockers[0]['id'] in tried:
                    continue
                b = blockers[0]
                tried.add(b['id'])
                others = placed_index(out, skip={b['id']})
                add_placed(others, front, geo, u['id'])
                bsize = rec_size(ctx, b)
                boffs = ctx.grid(g1)
                limit = r4(base[b['id']] + allowance)
                ctx.model.memo_for(None)
                nb, _ = search(ctx, others, b['front_board'], b['centre'], bsize, rec_own(b), offsets=boffs, limit=limit)
                ctx.model.memo_for(u['id'])
                if not nb:
                    continue
                old = {'slot_centre': b['slot_centre'], 'direction': b['direction'], 'cost': b['cost'], 'grid_mm': b['grid_mm']}
                ctx.freed.append(geo_bbox(b['geometry']))
                moves = b.get('moves_by_improvement', [])
                place(ctx, others, b, bsize, b['centre'], rec_own(b), offsets=boffs, grid=g1, best=nb)
                b['moves_by_improvement'] = moves + [dict(old, round=rnd, to_free_a_place_for=u['id'], new_cost=b['cost'],
                                                          cost_before_the_pass=base[b['id']], limit=limit)]
                allp = placed_index(out, skip={u['id']})
                if ctx.evaluate(allp, front, geo, own):
                    raise AssertionError('improvement pass left %s illegal' % u['id'])
                set_size(u, size)
                place(ctx, allp, u, size, centre, own, offsets=offs, grid=g1, best=c)
                base[u['id']] = u['cost']
                u['refinement'] = {'found': True, 'by': 'improvement pass', 'round': rnd, 'grid_mm': g1, 'moved': b['id']}
                changed = True
                break
        if not changed:
            break
    return placed_index(out)


def reach_of(ctx, front, size, step):
    """Largest distance from a slot centre to any rectangle of its candidate, over directions and tail extensions."""
    gm = GeoMaker(size, ctx.opts, ctx.hard)
    e = max(ctx.spare(front, size), 0.0)
    best = 0.0
    for d in DIRS:
        b = geo_bbox(gm.full(0.0, 0.0, d, e, e))
        best = max(best, max(abs(v) for v in b))
    return best + 2 * ctx.web + step


def final_pass(ctx, out):
    """Review finding 1 of part 1: the improvement pass moves links and so frees space it does not search in full. Each
    link still without a place is searched again on every grid it was searched on, at every size it was tried at,
    against the final placed set, over the slot centres whose candidates can reach a freed rectangle (no other
    candidate can have become legal). A place found is taken and recorded."""
    placed = placed_index(out)
    if not ctx.freed:
        return placed
    freed = list(ctx.freed)
    for r in out:
        if r['placed'] or r.get('oversize'):
            continue
        front, own, centre = r['front_board'], rec_own(r), r['centre']
        grids = [ctx.step0] + list((r.get('refinement') or {}).get('grids_tried_mm', []))
        for size in sizes_to_try(ctx, r):
            hit = None
            for g in grids:
                reach = reach_of(ctx, front, size, g)
                offs = [o for o in ctx.grid(g)
                        if any(sg.inter([centre[0] + o[0] - reach, centre[1] + o[1] - reach, centre[0] + o[0] + reach,
                                         centre[1] + o[1] + reach], fb) for fb in freed)]
                if not offs:
                    continue
                ctx.model.memo_for(r['id'])
                best, _ = search(ctx, placed, front, centre, size, own, offsets=offs)
                if best:
                    hit = (g, offs, best)
                    break
            if hit:
                set_size(r, size)
                place(ctx, placed, r, size, centre, own, offsets=ctx.grid(hit[0]), grid=hit[0], best=hit[2])
                r['refinement'] = {'found': True, 'by': 'final search against the final placed set', 'grid_mm': hit[0]}
                break
    return placed_index(out)


def corridor(model, front, rect, axis, reach=30.0):
    """Free span between panel-hardware pads through `rect` along `axis` (0: x, 1: y), within the band that the
    rect covers across it. Returns free, needed and the gap from each side of the rect to its bounding pad; a side
    with no pad within `reach` mm is open (its gap None), and free is then None (finding 18)."""
    lo_i, hi_i = (0, 2) if axis == 0 else (1, 3)
    blo, bhi = (1, 3) if axis == 0 else (0, 2)
    c = (rect[lo_i] + rect[hi_i]) / 2
    probe = list(rect)
    probe[lo_i], probe[hi_i] = c - reach, c + reach
    left, right = None, None
    for _, (kind, g, label) in model.forb[(front, 'B')].near(probe):
        if kind != 'rect' or not label.startswith('panel hardware'):
            continue
        if g[bhi] <= rect[blo] or g[blo] >= rect[bhi] or g[hi_i] < c - reach or g[lo_i] > c + reach:
            continue
        if (g[lo_i] + g[hi_i]) / 2 < c:
            left = g[hi_i] if left is None else max(left, g[hi_i])
        else:
            right = g[lo_i] if right is None else min(right, g[lo_i])
    return {'free': None if left is None or right is None else r4(right - left), 'needed': r4(rect[hi_i] - rect[lo_i]),
            'gap_low_mm': None if left is None else r4(rect[lo_i] - left),
            'gap_high_mm': None if right is None else r4(right - rect[hi_i])}


STAGES = ('the field', 'the first {hard} mm of the tail', 'the rest of the front tail', 'the slot on K', 'the K side')


def staged(ctx, placed, front, gm, sx, sy, d, e, spare, own):
    """(stage, reason, depth) of one candidate with front extension e: the first stage it fails, 5 when legal, None
    when its field leaves the front board's margins. Every rejection is kept, with or without a depth (finding 11)."""
    model = ctx.model
    fr = gm.front(sx, sy, d, e)
    fc, ft, first = fr['front_connector'], fr['front_tail'], fr['front_tail_first']
    if not model.inside(front, fc, model.margin):
        return None
    h = model.forbidden(front, 'B', fc) or model.between_hit_for(fc, own) or placed.hit(front, 'B', fc) or \
        placed.hit(front, 'S', fc)
    if h:
        return 0, h[0], h[1]
    h = model.forbidden(front, 'B', first) if first else None
    if h:
        return 1, h[0], h[1]
    h = check_front(model, placed, front, fr, own)
    if h:
        return 2, h[0], h[1]
    h = check_slot(model, placed, front, gm.slot(sx, sy, d), ctx.web, own)
    if h:
        return 3, h[0], h[1]
    first_k = None
    for k in ctx.extensions(r4(spare - e)):
        h = check_k(model, placed, gm.k(sx, sy, d, k))
        if h is None:
            return 5, 'legal', 0.0
        first_k = first_k or h
    return 4, (first_k or ('cable too short for the K tail', None))[0], (first_k or (None, None))[1]


def why_no_place(ctx, placed, r):
    """On the finest grid searched for the link, against the final placed set: the deepest stage any candidate
    reaches, the smallest penetration at that stage (None when no rejection there has a depth) with its screen, the
    count of candidates there, and the free corridors at that candidate."""
    if r.get('oversize'):
        return {'lacks': 'circuits: %s' % r['no_place']}
    model = ctx.model
    front, size, own, centre = r['front_board'], rec_size(ctx, r), rec_own(r), r['centre']
    g = (r.get('refinement') or {}).get('grids_tried_mm', [ctx.step0])[-1]
    spare = ctx.spare(front, size)
    gm = GeoMaker(size, ctx.opts, ctx.hard)
    best, count = {}, {}
    for off in ctx.grid(g):
        sx, sy = r4(centre[0] + off[0]), r4(centre[1] + off[1])
        for d in DIRS:
            for e in ctx.extensions(spare):
                res = staged(ctx, placed, front, gm, sx, sy, d, e, spare, own)
                if res is None:
                    continue
                stage, label, pen = res
                count[stage] = count.get(stage, 0) + 1
                cur = best.get(stage)
                key = (pen is None, pen if pen is not None else 0.0)
                if cur is None or key < cur[0]:
                    best[stage] = (key, pen, label, (sx, sy), d, e)
    if not best:
        return {'lacks': 'no candidate inside the board margins', 'grid_mm': g}
    stage = max(best)
    if stage == 5:
        raise LegalPlace('%s has a legal candidate in why_no_place' % r['id'])
    _, pen, label, slot, d, e = best[stage]
    geo = gm.full(slot[0], slot[1], d, e, 0.0)
    fc = geo['front_connector']
    out = {'lacks': STAGES[stage].format(hard='%g' % ctx.hard), 'stage': stage, 'grid_mm': g,
           'smallest_penetration_mm': pen, 'blocker': label, 'candidates_at_stage': count[stage],
           'at': {'slot_centre': list(slot), 'direction': DIR_NAMES[d], 'front_extension_mm': e},
           'field_corridor_mm': {'x': corridor(model, front, fc, 0), 'y': corridor(model, front, fc, 1)}}
    if stage >= 1 and geo['front_tail_first']:
        ax = 0 if DIR_NAMES[d] in ('+x', '-x') else 1
        out['tail_corridor_mm'] = {'across': corridor(model, front, geo['front_tail_first'], 1 - ax),
                                   'first_length_needed': ctx.hard}
    return out


def _place_ladder(ctx, placed, out, joint, front, c, ladder, k, site_by, jr):
    size = fh12_size(ladder[k], ctx.gopts)
    rec = link_record(ctx, c['id'], joint, front, c['members'], site_by, size)
    if 'oversize' not in c:
        ok, _ = place(ctx, placed, rec, size, c['centre'], None)
        if ok:
            rec['sizes_tried'] = ladder[:k + 1]
            out.append(rec)
            return
        if k + 1 < len(ladder):
            for sub in gate_cluster([site_by[m] for m in c['members']], ladder[k + 1], jr, c['id'] + '.', ctx.rule):
                _place_ladder(ctx, placed, out, joint, front, sub, ladder, k + 1, site_by, jr)
            return
        why = 'no place as a stock link at %d circuits' % ladder[k]
    else:
        fit = [j for j in range(k) if c['oversize'] is not None and c['oversize'] <= ladder[j]]
        if fit:
            # review finding 8 of part 1: a site too large for this size (the ladder runs from the largest size down)
            # is tried alone at the smallest earlier size that holds it
            j = fit[-1]
            size = fh12_size(ladder[j], ctx.gopts)
            rec = link_record(ctx, c['id'], joint, front, c['members'], site_by, size)
            ok, _ = place(ctx, placed, rec, size, c['centre'], None)
            rec['sizes_tried'] = ladder[:k + 1] + [ladder[j]]
            if ok:
                out.append(rec)
                return
            rec.update({'placed': False, 'centre': c['centre'], 'no_place': 'no place alone at %d circuits, the '
                        'smallest size that holds its site' % ladder[j],
                        'sites': [{'site': m, 'xy': site_by[m]['xy'], 'signals': site_by[m]['signals'],
                                   'classes': site_by[m]['classes']} for m in c['members']]})
            out.append(rec)
            return
        why = 'its site needs %s circuits, more than the %d of the size' % (c['oversize'], ladder[k])
    rec.update({'placed': False, 'centre': c['centre'], 'sizes_tried': ladder[:k + 1], 'no_place': why,
                'sites': [{'site': m, 'xy': site_by[m]['xy'], 'signals': site_by[m]['signals'],
                           'classes': site_by[m]['classes']} for m in c['members']]})
    if 'oversize' in c:
        rec['oversize'] = True
    out.append(rec)


class LegalPlace(Exception):
    """A link recorded without a place has a legal place against the final placed set."""


def misses_and_blockers(ctx, placed, r, k=3):
    """For a link without a place, against the final placed set: the k candidates nearest its centre on the 2.0 mm
    grid with the screen that rejects each, and the three most frequent screens of its search. Outline, K-edge and
    own-front-board rejections are left out of both (findings 9 and 16)."""
    if r.get('oversize'):
        return [], []
    front, size, own, centre = r['front_board'], rec_size(ctx, r), rec_own(r), r['centre']
    best, tally = search(ctx, placed, front, centre, size, own)
    if best is not None:
        raise LegalPlace('%s has a legal place against the final placed set at %s' % (r['id'], list(best[5])))
    skip = ('outline', 'K edge', 'own front board')
    out = []
    for off in ctx.grid(ctx.step0):
        sx, sy = r4(centre[0] + off[0]), r4(centre[1] + off[1])
        for d in DIRS:
            geo = gate_geometry(sx, sy, d, size, ctx.opts, hard=ctx.hard)
            why = ctx.evaluate(placed, front, geo, own)
            if why and not any(x in why[0] for x in skip):
                out.append({'slot_centre': [sx, sy], 'direction': DIR_NAMES[d], 'screen': why[0],
                            'penetration_mm': why[1], 'distance_mm': r4(math.hypot(*off))})
                if len(out) == k:
                    break
        if len(out) == k:
            break
    inside = {kk: v for kk, v in tally.items() if not any(x in kk for x in skip)}
    blk = [{'blocker': kk, 'candidates': v[0], 'smallest_penetration_mm': v[1]}
           for kk, v in sorted(inside.items(), key=lambda kv: (-kv[1][0], kv[0]))[:3]]
    return out, blk


def _latch(ctx, out):
    """Per placed link, the rear neighbours of its K latch: K-rear footprints within the latch margin of its K field and
    not under it. Verdict: open (none), open after the displacement (every one displaced by a link, the latch rule of
    DS-88 included), or NOT SHOWN with the reason (a neighbour of an exempt package, or any neighbour without the rule)."""
    margin = val(ctx.opts['latch_access_margin_mm'])
    all_disp = {x for r in out if r['placed'] for x in k_union(r['displaced'])}
    for r in out:
        if not r['placed']:
            continue
        kc = r['geometry']['K_connector']
        near = sorted(ctx.model.displaced('K', 'B', sg.grow(kc, margin)) - set(r['displaced']['K B (field)']))
        left = [x for x in near if x not in all_disp]
        if not near:
            verdict = 'open'
        elif not left:
            verdict = 'open after the displacement'
        elif all(latch_exempt(ctx.model.lib.get(x, '')) for x in left) and ctx.latch is not None:
            verdict = 'NOT SHOWN (exempt packages %s, ASSUMED lower than the 2.0 mm connector body; no height retained)' \
                % ', '.join(sorted({ctx.model.lib.get(x, '') for x in left}))
        else:
            verdict = 'NOT SHOWN (neighbour heights not retained)'
        r['latch_reach'] = {'neighbours_within_margin': near,
                            'packages': {x: ctx.model.lib.get(x, '') for x in near},
                            'displaced_by_latch_rule': r['displaced'].get('K B (latch)', []),
                            'remaining': left, 'verdict': verdict}


def fixing_keepout_k(model):
    """K footprints (either face) that the keep-out circle of an active fixing enters (review finding 3 of part 1: the
    fixings of the run, not the post screen of the option study)."""
    out = set()
    for f in model.fixings:
        cx, cy = f['K']
        for face in 'FB':
            for rect, payload in model.disp[('K', face)].near(sg.circle_rect(cx, cy, 2 * f['r_K'])):
                if sg.circle_rect_depth(cx, cy, f['r_K'], rect) > 1e-9:
                    out.add(payload[0])
    return out


def split(refs):
    out = {'ICs': 0, 'resistors': 0, 'capacitors': 0, 'other': 0}
    for r in refs:
        p = re.match(r'[A-Z]+', r).group(0)
        out['ICs' if p == 'U' else 'resistors' if p == 'R' else 'capacitors' if p == 'C' else 'other'] += 1
    return out


def above(v, limit):
    """A compliance value above `limit`; no value (no map node in the field) fails closed and counts as above (scope
    of a8 part 3, finding 3)."""
    return v is None or v > limit + 1e-12


def summarise(ctx, out):
    """Totals of the links that exist (a link whose signals all ride on other links, or that dissolves, is gone)."""
    out = [r for r in out if not r.get('gone')]
    pl = [r for r in out if r['placed']]
    by = {k: sorted({x for r in pl for x in r['displaced'].get(k, [])}) for k in K_KEYS}
    k_all = sorted(set().union(*by.values()))
    latch_only = sorted(set(by['K B (latch)']) - set().union(*(set(v) for k, v in by.items() if k != 'K B (latch)')))
    fronts = {b: sorted({x for r in pl if r['front_board'] == b for x in r['displaced']['front B']})
              for b in FRONTS + ADAPTERS}
    per = {}
    for r in out:
        e = per.setdefault(r['joint'], {}).setdefault(r['size'], {'links': 0, 'placed': 0, 'unplaced': 0, 'signals': 0,
                                                                 'grounds': 0, 'unused': 0})
        e['links'] += 1
        e['placed' if r['placed'] else 'unplaced'] += 1
        for k in ('signals', 'grounds', 'unused'):
            e[k] += r[k]
    need = [r['cable_needed_mm'] for r in pl]
    loops = [r['loop_mm'] for r in pl]
    verdicts = _count(r['latch_reach']['verdict'].split(' (')[0] for r in pl)
    near = sorted({x for r in pl for x in r['latch_reach']['neighbours_within_margin']})
    lib = ctx.model.lib
    cm = ctx.cmap
    return {
        'links': len(out), 'placed': len(pl), 'unplaced': len(out) - len(pl),
        'slots': len(pl), 'connectors': 2 * len(pl), 'latches': 2 * len(pl),
        'signals_on_links': sum(r['signals'] for r in out), 'signals_on_placed_links': sum(r['signals'] for r in pl),
        'signals_on_riders': sum(1 for r in pl for p in r['positions'] if p.get('rider_from')),
        'grounds': sum(r['grounds'] for r in pl), 'unused_positions': sum(r['unused'] for r in pl),
        'per_joint_and_size': per,
        'K_displaced': {'F.Cu by slots': len(by['K F (slot)']), 'B.Cu by slots': len(by['K B (slot)']),
                        'B.Cu by fields': len(by['K B (field)']), 'B.Cu by the latch rule': len(by['K B (latch)']),
                        'B.Cu by the latch rule alone': len(latch_only),
                        'total': len(k_all), 'outside_fixing_keepouts': len(set(k_all) - fixing_keepout_k(ctx.model)),
                        'split': split(k_all),
                        'faces': {'F.Cu': len(by['K F (slot)']),
                                  'B.Cu': len(set(by['K B (slot)']) | set(by['K B (field)']) | set(by['K B (latch)']))}},
        'front_displaced': {b: len(v) for b, v in fronts.items()},
        'front_displaced_split': split(sorted({x for v in fronts.values() for x in v})),
        'front_tails_over_panel_hardware': sum(1 for r in pl if r['trim_leads']),
        'trim_leads': sum(len(r['trim_leads']) for r in pl),
        'lengthened_tails': sum(1 for r in pl if r['lengthened_tail']),
        'placed_only_with_lengthened_tail': sum(1 for r in pl if r['placed_only_with_lengthened_tail']),
        'cable_needed_mm': [min(need), max(need)] if need else None,
        'loop_mm': [min(loops), max(loops)] if loops else None,
        'links_over_cable_length': sum(1 for r in pl if r['loop_mm'] < -1e-9),
        'latch_verdicts': verdicts,
        'latch_not_shown': sum(1 for r in pl if r['latch_reach']['verdict'].startswith('NOT SHOWN')),
        'latch_neighbour_packages': _count(lib.get(x, '') for x in near),
        'compliance': {'limit_mm_per_N': cm.limit, 'list_above_mm_per_N': cm.list_above,
                       'max_mm_per_N': max((r['compliance_mm_per_N'] for r in pl if r['compliance_mm_per_N'] is not None),
                                           default=None),
                       'links_above_list': sorted(r['id'] for r in pl if above(r['compliance_mm_per_N'], cm.list_above)),
                       'links_above_limit': sorted(r['id'] for r in pl if above(r['compliance_mm_per_N'], cm.limit))},
    }, {'K_displaced_refs': {k.replace('K F', 'F.Cu').replace('K B', 'B.Cu'): v for k, v in by.items()},
        'K_displaced_by_the_latch_rule_alone': latch_only,
        'front_displaced_refs': fronts}


# The record of part 1 is run (e); runs (a) to (d) are comparisons of the chain (scope a8 item 6), each adding one input
RECORD = {'fixings': 'list', 'allocation': 'a8', 'compliance': True, 'latch_rule': True, 'lengthen': True}
CHAIN = [
    ('(a) corrected code on the inputs of a7 part 2 (30 fixings of DS-45, allocation of a7)',
     {'fixings': 'a7', 'allocation': 'a7', 'compliance': False, 'latch_rule': False}),
    ('(b) + the fixing list of ST-08 a2 (18 posts, four sleeves)',
     {'fixings': 'list', 'allocation': 'a7', 'compliance': False, 'latch_rule': False}),
    ('(c) + the allocation of DS-77 to DS-79',
     {'fixings': 'list', 'allocation': 'a8', 'compliance': False, 'latch_rule': False}),
    ('(d) + the compliance screen of DS-87',
     {'fixings': 'list', 'allocation': 'a8', 'compliance': True, 'latch_rule': False}),
    ('(e) + the latch rule of DS-88 (the record)', RECORD),
]
CHAIN_FILE = links.LINK_DIR / 'link-gate-chain.json'
CHAIN_REGEN = 'python3 scripts/stack/geometry/links_gate.py --chain'
A7_FILE = links.LINK_DIR / 'link-gate-a7-comparisons.json'


# partition-input.json supports collar_diameter_mm; DS-345 notch as limited by DS-367 (JL-K-JL-L05 only)
K_SUPPORT_COLLAR_MM = 3.2
K_NOTCH_LINKS = ('JL-K-JL-L05',)


def gate_run(inp, flags):
    flags = dict(RECORD, **flags)
    sites = gate_sites(inp, flags['allocation'])
    model, ctx, out = place_gate(inp, sites, flags)
    s, refs = summarise(ctx, out)
    return sites, model, ctx, out, s, refs


def generate(root=sg.ROOT):
    """The record of part 2: the placement of part 1 (run (e)), then the ways out, the consolidation and the
    re-placement search (links_gate_part2); the tests regenerate all of it."""
    import links_gate_part2 as p2
    import link_era_replacements as ler
    inp = load_inputs(root)
    sites, model, ctx, out, s1, _ = gate_run(inp, {})
    rg = inp['gopts']['refinement']
    ref = [r for r in out if 'refinement' in r]
    refinement = refinement_block(rg, ref, out)
    part2 = p2.run(ctx, inp, out, {x['id']: x for x in sites})
    if position_rebinds(inp['gopts']):
        # DS-367, DS-368: after the unchanged search and part 2 (ways out, consolidation, replacement), which stay the
        # record of the searched positions; the rebound links' latch reach is read at their ruled positions
        apply_rebinds(ctx, out)
        _latch(ctx, out)
    screens_check = all_screens_check(ctx, out, {k: w['way'] for k, w in part2['ways_out'].get('per_link', {}).items()}) \
        if position_rebinds(inp['gopts']) else None
    legality = None
    if 'k_body_outline' in inp['ci']['parameters']:
        k_real = ctx.model.real_outline['K']
        comp = k_body_composition(inp['ci']['parameters'], k_real)
        if comp:
            raise ValueError('; '.join(comp))
        k_part = [b for b in inp['ci']['partition']['boards'] if b['board_key'] == 'K'][0]
        legality = k_outline_legality(ctx, out, k_real, inp['ci']['parameters']['k_body_outline']['cutout_rect'],
                                      [(xy, K_SUPPORT_COLLAR_MM) for xy in k_part['supports_mm']],
                                      K_NOTCH_LINKS)
    s, refs = summarise(ctx, out)
    hashes = input_hashes(inp)
    hashes.update(p2.part2_hashes(inp))
    era = ler.checked_record(LINK_ERA, part2['replacement'])
    hashes[str(LINK_ERA.relative_to(sg.ROOT))] = sg.sha256_file(LINK_ERA)
    doc = {'provenance': {'generator': 'scripts/stack/geometry/links_gate.py', 'regenerate': REGEN,
                           'input_sha256': hashes},
            'schema_version': 3,
            'status': 'RECORD OF ST-02 a8 part 2: the gate option of DS-67 on the ruled inputs (fixing list of ST-08 a2, '
                      'allocation of DS-77 to DS-79, compliance screen of DS-87, latch rule of DS-88), with the ways out of '
                      'DS-84 and DS-85, the consolidation pass and the re-placement search of DS-97; no sleeve moved; '
                      'courtyard level; unvalidated drafts; nothing selected or adopted; no routing claimed',
            'flags': dict(RECORD),
            'signals': {'total': len(sum((x['signals'] for x in sites), [])),
                        'by_joint': {j: sum(len(x['signals']) for x in sites if x['joint'] == j) for j in JOINTS},
                        'by_class': _by_class(sites),
                        'classes': [{'site': x['id'], 'net': n, 'class': c} for x in sites
                                    for n, c in zip(x['signals'], x['classes'])]},
            'fixings': {'source': FIXING_FILE + ' (fixings with active true; reserve and alternatives are no keep-outs, '
                                  'DS-87)', 'count': len(model.fixings),
                        'by_kind': _count(f['kind'] for f in model.fixings),
                        'keepouts': model.fixings, 'access_holes': access_holes(inp)},
            'parameters': parameters(inp, ctx),
            'search': {'step_mm': ctx.step0, 'radius_mm': ctx.radius, 'tail_step_mm': ctx.step,
                       'tail_rule_hard_mm': ctx.hard,
                       'spare_mm': {'%s, %s' % (f, z['cable']): ctx.spare(f, fh12_size(z['circuits'], inp['gopts']))
                                    for f in FRONTS + ADAPTERS for z in inp['gopts']['sizes']},
                       'refinement': refinement},
            'summary': s,
            'part_1': s1,
            'ways_out': part2['ways_out'],
            'consolidation': part2['consolidation'],
            'replacement': {'parameters': inp['gopts']['replacement'], 'totals': p2.replacement_totals(part2['replacement']),
                            'footprints': part2['replacement']},
            'displaced_k_ic_packages': p2.displaced_k_ic_packages(inp, part2['replacement']),
            'link_era_replacements': era,
            'ds97': p2.ds97_summary(inp, part2['replacement']),
            'part_2_of_a7': json.loads(A7_FILE.read_text())['record_totals'] if A7_FILE.exists() else None,
            'refs': refs,
            'links': out}
    if legality is not None:
        doc['k_outline_legality'] = legality
    if screens_check is not None:
        doc['all_screens_check'] = screens_check
    errs = hold_errors(inp['gopts'], out) + rebind_errors(inp['gopts'], out)
    if errs:
        raise ValueError('; '.join(errs))
    import links_gate_c6 as c6
    c6.apply(doc)
    doc['summary'], doc['refs'] = summarise(ctx, out)
    return doc


def refinement_block(rg, ref, out):
    """The refinement figures of part 1, taken before part 2 changes the links."""
    return {'grids_mm': val(rg['grids_mm']), 'quarter_grid_below_mm': val(rg['quarter_grid_below_mm']),
            'rule': rg['rule'], 'improvement': {
                'rounds': val(rg['improvement']['rounds']),
                'allowance': val(rg['improvement']['allowance']),
                'candidates_per_link': val(rg['improvement']['candidates_per_link']),
                'rule': rg['improvement']['rule']},
            'links_without_a_place_on_the_2_mm_grid': len(ref),
            'found_on_finer_grid': {str(g): sum(1 for r in ref if r['refinement'].get('by') == 'finer grid'
                                                and r['refinement']['grid_mm'] == g) for g in val(rg['grids_mm'])},
            'found_by_improvement_pass': sum(1 for r in ref if r['refinement'].get('by', '').startswith('improvement pass')),
            'links_moved_by_improvement_pass': sum(1 for r in out if r.get('moves_by_improvement')),
            'remaining': sum(1 for r in out if not r['placed'] and not r.get('oversize')),
            'oversize_not_searched_again': sum(1 for r in out if r.get('oversize')),
            'found_by_final_search': sum(1 for r in ref if r['refinement'].get('by', '').startswith('final search'))}


def parameters(inp, ctx):
    """Figures the README prints, read from the options files (findings 7 and 17)."""
    o, g = inp['opts'], inp['gopts']
    return {'latch_margin_mm': val(o['latch_access_margin_mm']), 'insertion_mm': val(o['cable']['insertion_depth_mm']),
            'bend_radius_mm': val(o['cable']['bend_radius_mm']), 'join_radius_mm': val(o['clustering']['join_radius_mm']),
            'distance_weight_per_mm': ctx.w, 'trim_to_mm': val(g['tail_rule']['trim_to_mm']),
            'field_growth_mm': val(g['field']['growth_mm']), 'field_depth_mm': val(g['field']['depth']),
            'adapter_sizes': [{'circuits': z['circuits'], 'cable': z['cable'], 'cable_length_mm': z['cable_length_mm'],
                               'connector': z['connector']} for z in adapter_sizes(ctx)],
            'adapter_order': ctx.adapter_order, 'joints': {k: v for k, v in g['joints'].items() if k != 'status'},
            'compliance': {'limit_mm_per_N': ctx.cmap.limit, 'list_above_mm_per_N': ctx.cmap.list_above,
                           'map_pitch_mm': ctx.cmap.pitch},
            'latch_exempt': g['latch_rule']['exempt']}


def chain_run(task):
    root, label, flags = task
    inp = load_inputs(root)
    _, _, _, out, s, _ = gate_run(inp, flags)
    return {'run': label, 'flags': dict(RECORD, **flags), 'links': s['links'], 'placed': s['placed'],
            'unplaced': s['unplaced'], 'unplaced_links': [r['id'] for r in out if not r['placed']],
            'signals_on_placed_links': s['signals_on_placed_links'], 'K_displaced': s['K_displaced']['total'],
            'trim_leads': s['trim_leads']}


def generate_chain(root=sg.ROOT, processes=4):
    import subprocess
    tasks = [(str(root), label, flags) for label, flags in CHAIN[:-1]]
    if processes > 1:
        import multiprocessing
        with multiprocessing.Pool(processes) as pool:
            rows = pool.map(chain_run, tasks, chunksize=1)
    else:
        rows = [chain_run(t) for t in tasks]
    commit = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=str(root), capture_output=True,
                            text=True).stdout.strip()
    dirty = subprocess.run(['git', 'status', '--porcelain', '--', 'scripts/stack/geometry'], cwd=str(root),
                           capture_output=True, text=True).stdout.strip()
    return {'note': 'Comparison runs (a) to (d) of the chain of ST-02 a8 part 1 (scope item 6); run (e) is the record in '
                    'link-gate.json. These rows are retained evidence and are regenerated only by `%s`; the tests do not '
                    'regenerate them.' % CHAIN_REGEN,
            'commit_of_run': commit + (' with uncommitted changes under scripts/stack/geometry' if dirty else ''),
            'runs': rows}


def _count(it):
    out = {}
    for x in it:
        out[x] = out.get(x, 0) + 1
    return dict(sorted(out.items()))


def _by_class(sites):
    return _count(c for s in sites for c in s['classes'])


def render(doc):
    return json.dumps(doc, indent=1) + '\n'


# ---------------------------------------------------------------- checker

_MODELS = {}


def cached_model(inp, sites, flags):
    """One obstacle model per inputs, sites and run inputs (the model is not changed by a check)."""
    key = (id(inp), id(sites), flags['fixings'], flags['compliance'])
    if key not in _MODELS:
        _MODELS[key] = (inp, sites, GateModel(inp, sites, fixings=flags['fixings'], compliance=flags['compliance']))
    return _MODELS[key][2]


def led_field_errors(tag, positions, led_of):
    """An LED or CLIP position whose recorded 'led' is not the specification's LED for its net."""
    return ['%s: %s records LED %s, the specification gives %s' % (tag, p['net'], p.get('led'), led_of.get(p['net']))
            for p in positions
            if p['kind'] == 'signal' and p['class'] in LED_CLASSES and p.get('led') != led_of.get(p['net'])]


def check(doc, inp, sites=None):
    """Errors of the gate file. Nothing recorded is trusted: the run's inputs come from the recorded flags; joint, front
    board and size are checked against the sites and the ladder; tail extensions against the step and the spare;
    geometry is rebuilt from slot centre, direction, size and extensions; the allocation, cable length, displaced
    lists (latch rule included), compliance value and latch verdicts are recomputed; each placed link is re-screened
    against every other placed link with the screens of the search; and for each link without a place the nearest
    misses and blockers are recomputed against the final placed set. It proves legality, not that a larger size or
    another order would not have placed."""
    flags = dict(RECORD, **doc.get('flags', {}))
    sites = sites or gate_sites(inp, flags['allocation'])
    site_by = {s['id']: s for s in sites}
    led_of = {n: led for s in sites for n, led in zip(s['signals'], site_leds(s)) if led}
    model = cached_model(inp, sites, flags)
    ctx = Ctx(inp, model, flags)
    gopts = inp['gopts']
    errs = []
    import links_gate_c6 as c6
    c6_valid = c6.valid_record(doc)
    if doc.get('c6') and not c6_valid:
        errs.append('DA-03 c6 record differs from the pinned ruled conductor order')
    seen_sites, seen_sig = [], {}
    pl = [r for r in doc['links'] if r['placed']]
    ladder = dict(gopts['joints'])
    ad_cables = {(z['cable'], z['cable_length_mm'], z['circuits']) for z in adapter_sizes(ctx)}
    ways = way_of(doc)
    way4 = {lid for lid, w in ways.items() if w == 4}
    if 'ways_out' in gopts and len(way4) > val(gopts['ways_out']['way_4_max_links']):
        errs.append('%d links take way 4, above the limit of %d' % (len(way4), val(gopts['ways_out']['way_4_max_links'])))
    for r in doc['links']:
        tag = r['id']
        n = r['circuits']
        mem = [site_by.get(m) for m in r['members']]
        if any(m is None for m in mem):
            errs.append('%s: unknown member site' % tag)
            continue
        if {m['joint'] for m in mem} != {r['joint']} or {m['front_board'] for m in mem} != {r['front_board']}:
            errs.append('%s: joint or front board %s / %s is not that of its sites' % (tag, r['joint'], r['front_board']))
        if r['joint'] == 'O-K':
            if (r['cable'], r['cable_length_mm'], n) not in ad_cables:
                errs.append('%s: %d circuits on %s %s mm is not an adapter size of the rule' % (tag, n, r['cable'], r['cable_length_mm']))
        else:
            if n not in ladder.get(r['joint'], []):
                errs.append('%s: %d circuits is not a size of joint %s' % (tag, n, r['joint']))
            if (r['cable'], r['cable_length_mm']) not in {(z['cable'], z['cable_length_mm']) for z in gopts['sizes'] if z['circuits'] == n}:
                errs.append('%s: cable %s %s mm is not the stock cable of %d circuits' % (tag, r['cable'], r['cable_length_mm'], n))
        size = rec_size(ctx, r)
        seen_sites += r['members']
        # the signals a link carries: those of its sites, less the riders it sent away, with the riders it hosts (part 2)
        gone_out = {(x['site'], x['net']) for x in r.get('riders_out', [])}
        want = sorted([(nn, c, m['id']) for m in mem for nn, c in zip(m['signals'], m['classes'])
                       if (m['id'], nn) not in gone_out] +
                      [(x['net'], x['class'], x['site']) for x in r.get('riders_in', [])
                       if (x['site'], x['net']) not in gone_out])
        if r.get('gone'):
            if want or r['positions'] or r['placed']:
                errs.append('%s: gone (%s) but still carries signals or a place' % (tag, r['gone']))
            continue
        classes = [x[1] for x in want]
        need = circuits_needed(classes, ctx.rule, [led_of.get(x[0]) for x in want]) if want else None
        recorded_need = r.get('c6_circuits_needed', r['circuits_needed']) if c6_valid else r['circuits_needed']
        if want and need != recorded_need:
            errs.append('%s: records %s circuits needed, the rule gives %s' %
                        (tag, recorded_need, need))
        if r.get('oversize'):
            if not r['placed'] and need is not None and need <= n:
                errs.append('%s: marked oversize but needs %s of %d circuits' % (tag, need, n))
            for x in want:
                seen_sig[(x[2], x[0])] = tag
            if r['placed']:
                errs.append('%s: an oversize link is placed' % tag)
            continue
        pos = r['positions']
        got = sorted((p['net'], p['class'], p['site']) for p in pos if p['kind'] == 'signal')
        if got != want:
            errs.append('%s: the order does not carry exactly the signals of its sites with their classes' % tag)
        errs += led_field_errors(tag, pos, led_of)
        for p in pos:
            if p['kind'] == 'signal':
                k = (p['site'], p['net'])
                if k in seen_sig:
                    errs.append('%s: signal %s of %s also on %s' % (tag, p['net'], p['site'], seen_sig[k]))
                seen_sig[k] = tag
        if len(pos) != n or [p['pos'] for p in pos] != list(range(1, n + 1)):
            errs.append('%s: %d positions recorded for %d circuits' % (tag, len(pos), n))
        allocation_findings = allocation_errors(pos, ctx.rule, ctx.adapter_order)
        if c6_valid and tag in c6.RULED_SPLIT_SHA256:
            allocation_findings = [e for e in allocation_findings if 'preference of DS-78' not in e]
        for e in allocation_findings:
            errs.append('%s: %s' % (tag, e))
        for k in ('signals', 'grounds', 'unused'):
            v = sum(1 for p in pos if p['kind'] == {'signals': 'signal', 'grounds': 'ground', 'unused': 'unused'}[k])
            if v != r[k]:
                errs.append('%s: records %d %s, the order has %d' % (tag, r[k], k, v))
        if need is not None and need > n:
            errs.append('%s: needs %d circuits with its riders, the link has %d' % (tag, need, n))
        if not r['placed']:
            continue
        d = {v: k for k, v in DIR_NAMES.items()}[r['direction']]
        g0 = r['geometry']
        spare = ctx.spare(r['front_board'], size)
        ef, ek = g0['front_extension_mm'], g0['K_extension_mm']
        rebound = rebound_record(gopts, r)
        for nm, e in (('front', ef), ('K', ek)):
            # DS-367 to DS-369: a rebound link's extensions are the target boards', not a search step
            if e < -1e-9 or (not rebound and abs(e / ctx.step - round(e / ctx.step)) > 1e-6):
                errs.append('%s: %s tail extension %s mm is not a non-negative multiple of %s mm' % (tag, nm, e, ctx.step))
        if ef + ek > spare + 1e-9:
            errs.append('%s: tail extensions %s + %s mm exceed the spare %s mm of the cable' % (tag, ef, ek, spare))
        geo = gate_geometry(r['slot_centre'][0], r['slot_centre'][1], d, size, inp['opts'], ef=ef, ek=ek, hard=ctx.hard)
        for k, v in geo.items():
            rv = g0.get(k)
            if v is None and rv is None:
                continue
            if rv is None or v is None or (isinstance(v, list) and any(abs(x - y) > 1e-6 for x, y in zip(v, rv))) or \
                    (not isinstance(v, list) and abs(v - rv) > 1e-6):
                errs.append('%s: recorded %s %s differs from the rebuilt %s' % (tag, k, rv, v))
        others = links.Placed()
        for o in pl:
            if o is not r:
                add_placed(others, o['front_board'], o['geometry'], o['id'])
        model.memo_for(None)
        # the growth of way 4 comes from the options and the way from ways_out.per_link, not from the link record
        # (scope of a8 part 3, finding 4)
        shrink = 0.0
        if r['id'] in way4:
            g4 = val(gopts['ways_out']['way_4_field_growth_mm'])
            shrink = r4(val(gopts['field']['growth_mm']) - g4)
            if r.get('field_growth_against_panel_pads_mm') != g4:
                errs.append('%s: records a field growth of %s mm against panel pads, way 4 gives %s mm'
                            % (tag, r.get('field_growth_against_panel_pads_mm'), g4))
        elif 'field_growth_against_panel_pads_mm' in r:
            errs.append('%s: a reduced field growth on a link that does not take way 4' % tag)
        why = ctx.evaluate(others, r['front_board'], geo, rec_own(r), shrink)
        if rebound:
            # DS-369, DS-370: every failing screen must be a listed open finding at exactly its depth
            screens = all_screens(ctx, others, r['front_board'], geo, rec_own(r))
            listed = open_finding_errors(r['id'], screens, open_findings(gopts))
            errs += ['%s: %s' % (tag, e) for e in listed]
            if [list(s) for s in screens] != r['position_rebind'].get('gate_screens'):
                errs.append('%s: recorded gate screens differ from the recomputed %s' % (tag, screens))
            if not listed and why:
                why = None
        if why:
            errs.append('%s: %s%s' % (tag, why[0], '' if why[1] is None else ' (%.4f mm)' % why[1]))
        elif displaced(model, r['front_board'], geo, ctx.latch) != r['displaced']:
            errs.append('%s: recorded displaced lists differ from the recomputed ones' % tag)
        cv = cvalue(ctx.cmap, geo['K_connector'])
        if cv is None:
            errs.append('%s: K field has no node of the compliance map (DS-87 not shown)' % tag)
        elif r['compliance_mm_per_N'] is None or abs(cv - r['compliance_mm_per_N']) > 1e-9:
            errs.append('%s: recorded compliance differs from the map' % tag)
        if trim_list(model, r['front_board'], geo) != r['trim_leads']:
            errs.append('%s: recorded trim list differs from the recomputed one' % tag)
        need = ctx.need(r['front_board'], geo['a_mm'], geo['b_mm'])
        if abs(need - r['cable_needed_mm']) > 1e-6 or abs(r4(r['cable_length_mm'] - need) - r['loop_mm']) > 1e-6:
            errs.append('%s: recorded cable length or loop differs from the recomputed %.4f mm' % (tag, need))
        if need > r['cable_length_mm'] + 1e-9:
            errs.append('%s: tails longer than the cable allows, needs %.2f mm against %.2f mm'
                        % (tag, need, r['cable_length_mm']))
    errs += rebind_errors(gopts, doc['links'])
    errs += check_placement_terms(ctx, doc, site_by)
    if sorted(seen_sites) != sorted(site_by):
        errs.append('sites not covered exactly once')
    if len(seen_sig) != sum(len(s['signals']) for s in sites):
        errs.append('%d signals on links, %d expected' % (len(seen_sig), sum(len(s['signals']) for s in sites)))
    if errs:
        return errs
    # verdicts and the analysis of the links without a place, recomputed against the final placed set
    out = json.loads(json.dumps(doc['links']))
    _latch(ctx, out)
    for a, b in zip(out, doc['links']):
        if a.get('latch_reach') != b.get('latch_reach'):
            errs.append('%s: recorded latch verdict differs from the recomputed one' % a['id'])
    final = placed_index(doc['links'])
    for r in doc['links']:
        if not r['placed'] and not r.get('gone'):
            model.memo_for(None)
            try:
                nm, blk = misses_and_blockers(ctx, final, r)
            except LegalPlace as e:
                # review finding 2 of part 1: reported, not raised
                errs.append('%s: recorded without a place, but %s' % (r['id'], e))
                continue
            if nm != r.get('nearest_misses') or blk != r.get('most_frequent_blockers'):
                errs.append('%s: recorded nearest misses or blockers differ from the recomputed ones' % r['id'])
    import links_gate_part2
    errs += links_gate_part2.check_part2(ctx, inp, doc, site_by)
    return errs


def way_of(doc):
    """The way out of each link without a place of part 1, from `ways_out.per_link` (one source for the checker)."""
    return {lid: w['way'] for lid, w in (doc.get('ways_out') or {}).get('per_link', {}).items()}


def check_placement_terms(ctx, doc, site_by):
    """Review finding 5 of part 1: the recorded centre is the centroid of the link's sites, the slot centre lies on
    the recorded grid within the search radius of that centre, and distance, cost, the lists under the tails and the
    lengthened-tail flags agree with the geometry."""
    errs = []
    wo = ctx.gopts.get('ways_out', {})
    ways = way_of(doc)
    for r in doc['links']:
        if r.get('gone'):
            continue
        c = [r4(v) for v in links._centroid([site_by[m] for m in r['members']])]
        if any(abs(a - b) > 1e-4 for a, b in zip(c, r['centre'])):
            errs.append('%s: recorded centre %s is not the centroid %s of its sites' % (r['id'], r['centre'], c))
        if not r['placed']:
            continue
        if rebound_record(ctx.gopts, r):
            # DS-367 to DS-369: a rebound link is not searched; no grid or radius, the exact distance
            dist = math.hypot(r['slot_centre'][0] - r['centre'][0], r['slot_centre'][1] - r['centre'][1])
            if abs(r4(dist) - r['slot_distance_from_centre_mm']) > 1e-3:
                errs.append('%s: recorded slot distance differs from the recomputed %.4f mm' % (r['id'], dist))
        else:
            radius = val(wo['way_2_radius_mm']) if ways.get(r['id']) == 2 else ctx.radius
            g = r['grid_mm']
            off = [r['slot_centre'][i] - r['centre'][i] for i in (0, 1)]
            if any(abs(o / g - round(o / g)) > 1e-3 for o in off):
                errs.append('%s: slot centre %s is not on the %s mm grid around its centre' % (r['id'], r['slot_centre'], g))
            dist = math.hypot(round(off[0] / g) * g, round(off[1] / g) * g)
            if dist > radius + 1e-6:
                errs.append('%s: slot centre %.4f mm from its centre, beyond the radius %s mm' % (r['id'], dist, radius))
            if abs(r4(dist) - r['slot_distance_from_centre_mm']) > 1e-3:
                errs.append('%s: recorded slot distance differs from the recomputed %.4f mm' % (r['id'], dist))
        geo = r['geometry']
        cost = len(r['displaced']['front B']) + len(k_union(r['displaced'])) + ctx.w * (
            dist + geo['front_extension_mm'] + geo['K_extension_mm'])
        if abs(r4(cost) - r['cost']) > 1e-3:
            errs.append('%s: recorded cost %s differs from the recomputed %.4f' % (r['id'], r['cost'], cost))
        if links.under_tails(ctx.model, r['front_board'], geo) != r['under_tails']:
            errs.append('%s: recorded lists under the tails differ from the recomputed ones' % r['id'])
        lengthened = geo['front_extension_mm'] > 0 or geo['K_extension_mm'] > 0
        if lengthened != r['lengthened_tail'] or (r['placed_only_with_lengthened_tail'] and not lengthened):
            errs.append('%s: lengthened-tail flags disagree with the tail extensions' % r['id'])
    return errs


# ---------------------------------------------------------------- main

def readme(doc):
    import links_gate_readme
    return links_gate_readme.render(doc)


# FA stage 1a (DS-350): every file a run reads, all tracked (traced from a --stdout run); a missing one stops the run.
REQUIRED_INPUTS = (
    'boards/osc-control/osc-control-layout.kicad_pcb',  # DS-350 (3): P is the layout board
    'boards/osc-core/osc-core.kicad_pcb',
    'boards/osc-jack-left/osc-jack-left.kicad_pcb',
    'boards/osc-jack-right/osc-jack-right.kicad_pcb',
    'boards/osc-octave-1/osc-octave-1.kicad_pcb',
    'boards/osc-octave-3/osc-octave-3.kicad_pcb',
    'boards/osc-octave-5/osc-octave-5.kicad_pcb',
    'circuit/routing/osc-pcb-current-checkpoint.json',
    'design/grid/placements.lock.json',
    'design/mechanical/core-rear-allowance.json',
    'design/mechanical/ic-envelope-native-report.json',
    'design/mechanical/selector-assembly.json',
    'design/partition/floorplan-candidate.json',
    'design/partition/partition.json',
    'design/power/rail-ledger.json',
    'design/stack/fixings/fixing-sites.json',
    'design/stack/geometry/check-report.json',
    'design/stack/geometry/land-pattern.json',
    'design/stack/geometry/links/link-cluster-baseline.json',
    'design/stack/geometry/links/link-era-replacements.json',
    'design/stack/geometry/links/link-gate-a7-comparisons.json',
    'design/stack/geometry/links/link-gate-options.json',
    'design/stack/geometry/links/link-options.json',
    'design/stack/geometry/parameters.json',
    'design/stack/geometry/stack-candidate.json',
    'design/stack/link-electrical/inputs.json',
    'design/stack/mechanics/k-compliance-map.json',
    'scripts/stack/studies/mc04_s10_l13/overlay.json',
    'scripts/stack/studies/mc04_s8_replacement/board-conflicts.json',
    'scripts/stack/studies/mc04_s8_replacement/member-faces.json',
    'scripts/stack/studies/mc04_s8_replacement/result-a2.json',
    'scripts/stack/studies/mc04_s8_replacement/result-a3.json',
    'scripts/stack/studies/mc04_s8_replacement/result-a4.json',
    'scripts/stack/studies/mc04_s8_replacement/result-a5.json',
    'scripts/stack/studies/mc04_s8_replacement/result-r7.json',
    'scripts/stack/studies/mc04_s8_replacement/result.json',
)


def missing_inputs(root=sg.ROOT):
    return [p for p in REQUIRED_INPUTS if not (Path(root) / p).is_file()]


def main(argv):
    missing = missing_inputs()
    if missing:
        print('links_gate: missing input ' + ', '.join(missing), file=sys.stderr)
        return 2
    if '--stdout' in argv:
        sys.stdout.write(render(generate()))
        return 0
    if '--chain' in argv:
        CHAIN_FILE.write_text(render(generate_chain()))
        print('wrote', CHAIN_FILE.relative_to(sg.ROOT))
        return 0
    doc = generate()
    LINK_GATE.write_text(render(doc))
    LINK_GATE_README.write_text(readme(doc))
    print('wrote', ', '.join(str(p.relative_to(sg.ROOT)) for p in (LINK_GATE, LINK_GATE_README)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
