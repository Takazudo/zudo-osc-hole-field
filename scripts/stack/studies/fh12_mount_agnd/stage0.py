"""FH12 mounting pads to AGND (DS-304), stage 0: the path fix check (item 1), symbol pins, counts, geometry and ERC today.

Reads the tracked symbol library and FH12 footprints, the oracle extracts of the D stage 3 run (K and P: the new
subs3 copies; JL, JR, EL, O1, O3, O5: the stage 3 copies), the SUB variant netlists and ERC reports, and the rule file
of each board. Host python, repository root. Read only.
Usage: stage0.py EXTRACT_DIR RULES_DIR OUT.json"""
import hashlib
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts.schgen.verify_netlist import exported_pin_nets  # noqa: E402

LIB = ROOT / 'symbols/zudo-osc-hole-field.kicad_sym'
PRETTY = ROOT / 'footprints/kicad/zudo-osc-hole-field.pretty'
NETLISTS = ROOT / '.circuit-cache/sub-toggle/run/netlists'
ERC = ROOT / '.circuit-cache/sub-toggle/run/erc'
SIZES = (8, 14, 26, 40)
STUDIES = ROOT / 'scripts/stack/studies'
VARIANT_STUDIES = ('fh12_variant', 'el_joint_parts', 'sub_toggle_variant', 'link_recheck', 'link_net_alloc', 'fh12_mount_agnd')
WORKTREE_PATH = re.compile('/home/user/' + 'wt-[a-z0-9]+|/wt' + '-a/|[.][.]/wt' + '-a')   # split: the search skips itself
S3_TREE = STUDIES / 'sub_toggle_variant/stage3-tree.sha256'
KEYS = {'K': 'osc-core', 'P': 'osc-control', 'JL': 'osc-jack-left', 'JR': 'osc-jack-right', 'EL': 'osc-stage-optical',
        'O1': 'osc-octave-1', 'O3': 'osc-octave-3', 'O5': 'osc-octave-5'}
EXPECTED = {'K': 62, 'P': 42, 'JL': 10, 'JR': 7, 'O1': 1, 'O3': 1, 'O5': 1, 'EL': 0}
RAILS = {'+12V', '-12V', '+5V'}
RULE_MIN = 0.20   # the brief's STOP: a mounting pad under 0.20 mm from a contact land of another net


def symbol_pins(n):
    text = LIB.read_text()
    start = text.index(f'(symbol "Hirose_FH12-{n}S-0.5SH"')
    depth, i = 0, start
    while True:
        depth += text[i] == '('
        depth -= text[i] == ')'
        i += 1
        if depth == 0:
            break
    block = text[start:i]
    pins = re.findall(r'\(pin (\w+) (\w+) \(at [^)]*\) \(length [^)]*\) \(name "([^"]*)"[^\n]*?\(number "([^"]*)"', block)
    mount = [{'number': num, 'name': name, 'electrical_type': et, 'graphic': g} for et, g, name, num in pins
             if not num.isdigit()]
    return {'pins': len(pins), 'contacts': sum(p[3].isdigit() for p in pins), 'mounting_pins': mount}


def footprint(n):
    f = PRETTY / f'Hirose_FH12-{n}S-0.5SH_Horizontal.kicad_mod'
    pads = {num: (float(x), float(y), float(w), float(h)) for num, x, y, w, h in
            re.findall(r'\(pad "([^"]+)" smd rect \(at ([\d.\-]+) ([\d.\-]+)\) \(size ([\d.]+) ([\d.]+)\)', f.read_text())}
    return f.name, pads


def rect_gap(a, b):
    ax0, ax1, ay0, ay1 = a[0] - a[2] / 2, a[0] + a[2] / 2, a[1] - a[3] / 2, a[1] + a[3] / 2
    bx0, bx1, by0, by1 = b[0] - b[2] / 2, b[0] + b[2] / 2, b[1] - b[3] / 2, b[1] + b[3] / 2
    dx, dy = max(0.0, max(ax0, bx0) - min(ax1, bx1)), max(0.0, max(ay0, by0) - min(ay1, by1))
    return math.hypot(dx, dy)


def geometry():
    out = {}
    for n in SIZES:
        name, pads = footprint(n)
        contacts = {k: v for k, v in pads.items() if k.isdigit()}
        rows = {}
        for m in ('MP1', 'MP2'):
            near = min(contacts, key=lambda k: (rect_gap(pads[m], contacts[k]), int(k)))
            rows[m] = {'pad_mm': [pads[m][2], pads[m][3]], 'nearest_contact': near,
                       'gap_mm': round(rect_gap(pads[m], contacts[near]), 4)}
        out[n] = {'footprint': name, 'contacts': len(contacts), 'mounting': rows}
    return out


def net_class(net):
    if net is None or net == '' or str(net).startswith('unconnected-('):
        return 'unconnected'
    if net == 'AGND':
        return 'AGND'
    if net in RAILS:
        return 'rail'
    return 'signal'


def rule_text(rules_dir, board):
    p = Path(rules_dir) / f'fh12s3r-{board}' / f'{board}.kicad_dru'
    return p.read_text() if p.is_file() else ''


def path_fix(extract_dir):
    """Item 1: run_sub_s3.sh from the durable copies reproduces stage3-tree.sha256; no variant study script names
    another worktree."""
    tree = ROOT / '.circuit-cache/subs3-boards.sha256'
    hits = []
    for d in VARIANT_STUDIES:
        for f in sorted((STUDIES / d).rglob('*')):
            if f.suffix in ('.py', '.sh') and f.is_file():
                hits += [f'{f.relative_to(ROOT)}:{i}' for i, ln in enumerate(f.read_text().splitlines(), 1)
                         if WORKTREE_PATH.search(ln)]
    rerun = Path(extract_dir) / 'result-stage3-rerun.json'
    tracked = json.loads((STUDIES / 'sub_toggle_variant/result-stage3.json').read_text())
    r = json.loads(rerun.read_text()) if rerun.is_file() else {}
    differ = sorted(k for k in set(r) | set(tracked) if r.get(k) != tracked.get(k))
    return {'tree_list': str(tree.relative_to(ROOT)), 'tracked_list': str(S3_TREE.relative_to(ROOT)),
            'tracked_list_sha256': hashlib.sha256(S3_TREE.read_bytes()).hexdigest(),
            'tree_reproduced': tree.read_bytes() == S3_TREE.read_bytes(),
            'rerun_acceptance_all_true': bool(r) and all(r['acceptance'].values()), 'rerun_stop': r.get('stop'),
            'rerun_result_keys_differing_from_tracked': differ,
            'rerun_note': 'the re-run result differs from the tracked record only where the capped DRC reports pick '
                          'other items (DS-287/DS-303: 199 per type, 499 for clearance and unconnected); the tracked '
                          'record is kept and the re-run copy is result-stage3-rerun.json beside the extracts',
            'variant_scripts_searched': list(VARIANT_STUDIES), 'worktree_paths_in_variant_scripts': hits,
            'ok': tree.read_bytes() == S3_TREE.read_bytes() and not hits and bool(r) and all(r['acceptance'].values())}


def main(extract_dir, rules_dir, out):
    geo = geometry()
    res = {'test': 'DS-304 stage 0 items 1 to 5 (FH12 mounting pads to AGND)', 'status': 'unvalidated draft; read only'}
    res['path_fix'] = path_fix(extract_dir)
    res['symbols'] = {n: symbol_pins(n) for n in SIZES}
    res['symbol_both_tabs_one_net_possible'] = all(
        len(s['mounting_pins']) == 2 and all(p['electrical_type'] == 'passive' for p in s['mounting_pins'])
        for s in res['symbols'].values())
    res['footprints'] = geo
    counts, near, stops = {}, defaultdict(Counter), []
    pads_total = 0
    for k, board in KEYS.items():
        ex = json.loads((Path(extract_dir) / f'extract-{k}.json').read_text())
        parts = ex['fh12']
        mp = sum(1 for x in parts.values() for m in ('MP1', 'MP2') if m in x['pads'])
        pads_total += mp
        nets = Counter(str(x['pads'][m][2]).startswith('unconnected-(') for x in parts.values() for m in ('MP1', 'MP2'))
        counts[k] = {'fh12': len(parts), 'mounting_pads': mp, 'expected_fh12': EXPECTED[k], 'matches': len(parts) == EXPECTED[k],
                     'mounting_pad_nets_today': {'unconnected-(...)': nets[True], 'other': nets[False]}}
        rules = rule_text(rules_dir, board)
        for ref, x in parts.items():
            n = len([q for q in x['pads'] if q.isdigit()])
            for m in ('MP1', 'MP2'):
                c = geo[n]['mounting'][m]
                cls = net_class(x['pads'][c['nearest_contact']][2])
                near[(k, n, m)][cls] += 1
                if c['gap_mm'] < RULE_MIN and cls != 'AGND':
                    stops.append(f'{k} {ref}.{m}: {c["gap_mm"]} mm to contact {c["nearest_contact"]} ({cls})')
        rule1 = re.search(r'\(rule "fh12 same-footprint lands" \(condition "([^"]*)"\) \(constraint clearance \(min ([\d.]+)mm\)\)\)', rules)
        counts[k]['rule_1_present'] = bool(rule1) if parts else None
        # the pair is covered when the condition takes any two pads of one J7????? reference (no pad-number term)
        counts[k]['rule_1_covers_mounting_pad_to_contact'] = (bool(rule1) and 'A.Reference == B.Reference' in rule1[1]
                                                               and 'Pad_Number' not in rule1[1] and 'PadNumber' not in rule1[1]
                                                               and float(rule1[2]) == RULE_MIN) if parts else None
        if parts and not counts[k]['rule_1_covers_mounting_pad_to_contact']:
            stops.append(f'{k}: rule 1 does not cover a mounting pad against a contact land of its connector')
    res['counts'] = counts
    res['totals'] = {'fh12': sum(c['fh12'] for c in counts.values()), 'mounting_pads': pads_total,
                     'expected': [124, 248]}
    res['nearest_contact_net_class'] = [{'board': k, 'size': n, 'pad': m, 'gap_mm': geo[n]['mounting'][m]['gap_mm'],
                                         'nearest_contact': geo[n]['mounting'][m]['nearest_contact'], 'classes': dict(c)}
                                        for (k, n, m), c in sorted(near.items())]
    res['rule_1'] = ('"fh12 same-footprint lands": A and B pads of one J7????? reference, clearance min 0.20 mm '
                     '(each board rule file); it covers a mounting pad against a contact land of its own connector')
    res['min_mount_to_contact_gap_mm'] = min(g['mounting'][m]['gap_mm'] for g in geo.values() for m in ('MP1', 'MP2'))
    # ERC today on the SUB variant: markers on the mounting pins, and AGND on each board
    erc = {}
    for k, board in KEYS.items():
        d = json.loads((ERC / f'{board}.json').read_text())
        marks = [v for sh in d['sheets'] for v in sh['violations']]
        on_mp = [v['type'] for v in marks if any(re.search(r'Pin MP[12]\b|MOUNT', i['description']) for i in v['items'])]
        nets = exported_pin_nets((NETLISTS / f'{board}.net').read_text())
        agnd = sum(1 for v in nets.values() if v == 'AGND')
        erc[k] = {'errors': sum(v['severity'] == 'error' for v in marks), 'warnings': dict(Counter(v['type'] for v in marks
                                                                                              if v['severity'] == 'warning')),
                  'markers_on_mounting_pins': on_mp, 'AGND_pins_in_netlist': agnd,
                  'AGND_pins_on_fh12_contacts': sum(1 for (r, p), v in nets.items() if v == 'AGND' and re.fullmatch(r'J7\d{5}', r)),
                  'agnd_global_label_on_one_pin': any(v['type'] == 'isolated_pin_label' and any("'AGND'" in i['description']
                                                                                                 for i in v['items']) for v in marks)}
    res['erc_today'] = erc
    res['o_boards_have_agnd'] = all(erc[k]['AGND_pins_in_netlist'] > 0 for k in ('O1', 'O3', 'O5'))
    res['stops'] = stops + ([] if res['symbol_both_tabs_one_net_possible'] else ['the symbol cannot put both tabs on AGND'])
    if not res['path_fix']['ok']:
        res['stops'].append('run_sub_s3.sh does not reproduce the D stage 3 tree, or a variant script names another worktree')
    res['ok'] = (not res['stops'] and all(c['matches'] for c in counts.values())
                 and res['totals']['fh12'] == 124 and pads_total == 248)
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({'totals': res['totals'], 'min_gap': res['min_mount_to_contact_gap_mm'], 'stops': res['stops'],
                      'ok': res['ok']}))
    return 0 if res['ok'] else 1


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:4]))
