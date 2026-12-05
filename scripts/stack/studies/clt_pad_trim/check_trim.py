"""CLT socket pad shortening (DS-308), stage 3 check: every acceptance row of the brief from the run_trim.sh outputs, the
tracked files and the library. Host python, repository root. Writes result.json; exit non-zero on any failed row.
Usage: check_trim.py RUN_DIR OUT.json"""
import collections
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
S = ROOT / 'scripts/stack/studies/clt_pad_trim'
CACHE = ROOT / '.circuit-cache'
EL = 'osc-stage-optical'
START = 'da6512ea'
LOCK = '297300b067fd646624b9e501791163fa2d60702862b61568753bf92e5b88dbe8'
FP = ROOT / 'footprints/kicad/zudo-osc-hole-field.pretty/Samtec_CLT-104-02-xx-D-BE_2x04_P2.00mm_BottomEntry.kicad_mod'
BUNDLE = ROOT / '.claude/skills/component-samtec-clt-104-02-l-d-be-k-tr'
SOCKET_REF = re.compile(r'J60\d01$')
PHRASE = 'project deviation from Samtec layout rev J fig 5'
STAGES = {'s4': ('cltpt4', 'cltptb4', 'eljs4'), 'cut': ('cltptcut', 'cltptbcut', 'eljcut'),
          'mnt': ('cltptm', 'cltptbm', 'mntp')}
REFILLED = {'s4': ('cltptr4', 'cltptbr4'), 'cut': ('cltptrcut', 'cltptbrcut'), 'mnt': ('cltptrm', 'cltptbrm')}
# KiCad's JSON DRC report lists at most 199 items of one type and 499 of clearance and unconnected items (DS-303);
# a count at its cap is a floor, so item-set comparisons of that type rest on the listed sample.
CAP = 199
TOL = 1e-6
EXPECTED_TRACKED = {
    'scripts/libgen/gen_samtec_el_joint.py': 'item 1: trim parameter, deviation in receipt and record, tool version 2',
    'footprints/kicad/zudo-osc-hole-field.pretty/Samtec_CLT-104-02-xx-D-BE_2x04_P2.00mm_BottomEntry.kicad_mod':
        'item 2: regenerated footprint (8 pads 0.89 x 1.33 at 2.295; descr names DS-308)',
    'circuit/cad-receipts/clt-104-02-l-d-be-k-tr-layout-derived.receipt.json':
        'item 2: regenerated receipt (reason and parameters name the deviation, tool_version 2, output hash)',
    'design/connectors/samtec-el-joint.json': 'item 2: regenerated joint record (socket pads, pad size, project_deviation)',
    '.claude/skills/component-samtec-clt-104-02-l-d-be-k-tr/interactions.json':
        'item 3: project deviation interaction int-clt-104-be-pad-trim-ds308',
    '.claude/skills/component-samtec-clt-104-02-l-d-be-k-tr/manifest.json':
        'item 3: the new interaction ID on the record (record/interaction parity)',
    'doc/src/content/docs/components/index.mdx': 'item 3: pnpm circuit:generate, interaction count 76 -> 77',
    'circuit/orchestration/campaigns/osc-stack-20261114/reviews/mc04-clt-pad-trim-result-review-20261201.md':
        'not from this task: the manager\'s result review (1146c4e2)',
}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def git(*a):
    return subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True).stdout


# ---------- s-expression spans ----------
def children(t, a, b):
    """Spans of the parenthesised children of the list t[a:b] (t[a] == '(')."""
    out, depth, i, q, start = [], 0, a, False, None
    while i < b:
        c = t[i]
        if q:
            if c == '\\':
                i += 1
            elif c == '"':
                q = False
        elif c == '"':
            q = True
        elif c == '(':
            depth += 1
            if depth == 2:
                start = i
        elif c == ')':
            if depth == 2:
                out.append((start, i + 1))
            depth -= 1
        i += 1
    return out


def head(s):
    m = re.match(r'\((\w+)(?:\s+"([^"]*)")?', s)
    return m[1], m[2]


def fp_ref(s):
    m = re.search(r'\(property "Reference" "([^"]+)"', s)
    return m[1] if m else None


def norm_pad(s):
    return re.sub(r'\(size [^)]*\)', '(size)', re.sub(r'\(at [^)]*\)', '(at)', s))


def board_diff(old, new):
    """Top-level items of two boards compared in order; inside a changed socket footprint, the changed children."""
    to, tn = Path(old).read_text(), Path(new).read_text()
    co, cn = children(to, 0, len(to)), children(tn, 0, len(tn))
    res = {'items_old': len(co), 'items_new': len(cn), 'changed': [], 'unexpected': []}
    if len(co) != len(cn):
        res['unexpected'].append('top-level item count differs')
        return res
    for (a, b), (c, d) in zip(co, cn):
        so, sn = to[a:b], tn[c:d]
        if so == sn:
            continue
        kind, _ = head(so)
        ref = fp_ref(so) if kind == 'footprint' else None
        row = {'kind': kind, 'ref': ref}
        if kind == 'zone':
            m = re.search(r'\(net_name "([^"]*)"', so) or re.search(r'\(net "([^"]*)"', so)
            row['net'] = m[1] if m else None
            nm = re.search(r'\(name "([^"]*)"', so)
            row['name'] = nm[1] if nm else None
            row['outline_equal'] = re.sub(r'\(filled_polygon.*', '', so, flags=re.S) == re.sub(r'\(filled_polygon.*', '', sn, flags=re.S)
            res['changed'].append(row)
            continue
        if kind != 'footprint' or not ref or not SOCKET_REF.match(ref):
            res['unexpected'].append(row | {'reason': 'changed item is not a socket footprint'})
            continue
        ko, kn = children(so, 0, len(so)), children(sn, 0, len(sn))
        sub = []
        if len(ko) != len(kn):
            res['unexpected'].append(row | {'reason': 'child count differs'})
            continue
        for (e, f), (g, h) in zip(ko, kn):
            x, y = so[e:f], sn[g:h]
            if x == y:
                continue
            k2, name = head(x)
            if k2 == 'pad' and name in [str(n) for n in range(1, 9)] and norm_pad(x) == norm_pad(y) and ' smd ' in x:
                sub.append(f'pad {name}: at/size')
            elif k2 == 'descr':
                sub.append('descr')
            else:
                res['unexpected'].append(row | {'reason': f'child {k2} {name} differs'})
        row['children'] = sub
        res['changed'].append(row)
    return res


# ---------- geometry ----------
def gap(box, h):
    dx = max(box[0] - h['at'][0], 0, h['at'][0] - box[2])
    dy = max(box[1] - h['at'][1], 0, h['at'][1] - box[3])
    return (dx * dx + dy * dy) ** 0.5 - h['drill'] / 2


def socket_pairs(rd):
    rows = []
    for ref, s in sorted(rd['sockets'].items()):
        for p in sorted(s['pads'], key=lambda p: int(p['number'])):
            own = min(s['npth'], key=lambda h: gap(p['box'], h))
            g = gap(p['box'], own)
            rows.append({'ref': ref, 'pad': p['number'], 'pad_uuid': p['uuid'], 'npth_uuid': own['uuid'],
                         'size': p['size'], 'layers': p['layers'], 'gap': round(g, 6), 'gap_hole_plus_0_05': round(g - 0.025, 6)})
    return rows


# ---------- DRC ----------
def drc_items(d):
    out = []
    for v in d.get('violations', []):
        out.append((v['type'], tuple(sorted(i['uuid'] for i in v['items'])), v['description']))
    return out


def own_pairs(rd):
    m = set()
    for s in rd['sockets'].values():
        pads = {p['uuid'] for p in s['pads']}
        holes = {h['uuid'] for h in s['npth']}
        m |= {tuple(sorted((p, h))) for p in pads for h in holes}
    return m


def socket_uuids(rd):
    pads, fps = set(), set()
    for s in rd['sockets'].values():
        fps.add(s['uuid'])
        pads |= {p['uuid'] for p in s['pads']}
    return pads, fps


def capped_types(*counters):
    return sorted({t for c in counters for t in c if c[t] >= (499 if t == 'clearance' else CAP)})


def unconnected(d):
    return {tuple(sorted(i['uuid'] for i in v['items'])): [i['description'] for i in v['items']]
            for v in d.get('unconnected_items', [])}


def drc_compare(run, new, base, rd_new, rd_base):
    """Default reports compared item by item. Key: (type, item UUIDs, description) for a type below the report cap,
    (type, item UUIDs) for a capped type (its listed sample changes from run to run); an item whose UUIDs match but
    whose description differs is listed as changed. Unconnected items are compared one by one on their item UUIDs.
    Every difference gets a cause; a difference with none fails the row. The --all-track-errors reports of the same
    boards give the cause for items that KiCad's default first-error-per-track report lists on one side only, and are
    compared on (type, item UUIDs). The other run (RUN-a) shows whether an unconnected endpoint also varies there."""
    dn, db = load(run / f'drc-{new}.json'), load(run / f'drc-{base}.json')
    an, ab = load(run / f'drc-all-{new}.json'), load(run / f'drc-all-{base}.json')
    own = own_pairs(rd_new) | own_pairs(rd_base)
    spads, sfps = (a | b for a, b in zip(socket_uuids(rd_new), socket_uuids(rd_base)))
    inn, inb, ian, iab = (drc_items(d) for d in (dn, db, an, ab))
    tn, tb, tan, tab = (collections.Counter(t for t, _, _ in x) for x in (inn, inb, ian, iab))
    kn, kb, kan, kab = ({(t, u) for t, u, _ in x} for x in (inn, inb, ian, iab))
    capped = capped_types(tn, tb)
    capped_all = capped_types(tan, tab)

    def removed_cause(t, u):
        if t == 'hole_clearance' and u in own:
            return 'socket pad to own NPTH: under the scoped 0.20 mm rule'
        if t == 'lib_footprint_mismatch' and set(u) <= sfps:
            return 'baseline socket carries the previous library footprint (the library changed)'
        if set(u) & spads:
            return 'involves a socket pad, shortened 0.07 mm on the NPTH side'
        if t in capped:
            return 'type at the report cap (listed sample)'
        if (t, u) in kan:
            return 'still present: listed in the new report with every track error'
        return None

    pairs_b = {}
    for t, u in kb | kab:
        pairs_b.setdefault(u, set()).add(t)

    def new_cause(t, u, cap=None):
        if t in (capped if cap is None else cap):
            return 'type at the report cap (listed sample)'
        if set(u) & spads and u in pairs_b and t not in pairs_b[u]:
            return (f"same socket pad and item reported before as {'/'.join(sorted(pairs_b[u]))}; the shortened pad "
                    'no longer reaches the item, so the pair now reports as ' + t)
        if (t, u) in kab:
            return ('present before: listed in the baseline report with every track error; the default report now '
                    'reaches it because that track\'s earlier first error, against a shortened socket pad, is gone')
        return None

    new_items = [[t, list(u), new_cause(t, u)] for t, u in sorted(kn - kb)]
    removed = [[t, list(u), removed_cause(t, u)] for t, u in sorted(kb - kn) if not (t == 'hole_clearance' and u in own)]
    all_new = [[t, list(u), new_cause(t, u, capped_all)] for t, u in sorted(kan - kab)]
    # same items, different description (uncapped types): the reported distance or detail changed
    dsc_n = {(t, u): d for t, u, d in inn if t not in capped}
    dsc_b = {(t, u): d for t, u, d in inb if t not in capped}
    changed = []
    for k in sorted(set(dsc_n) & set(dsc_b)):
        if dsc_n[k] != dsc_b[k]:
            cause = ('same items; the socket pad is shortened 0.07 mm on the NPTH side, so the reported distance '
                     'changes' if set(k[1]) & spads else None)
            changed.append([k[0], list(k[1]), dsc_b[k], dsc_n[k], cause])
    # unconnected items one by one
    other = Path(f'{run}-a')
    un, ub = unconnected(dn), unconnected(db)
    un_o, ub_o = (unconnected(load(other / f'drc-{x}.json')) if (other / f'drc-{x}.json').is_file() else None for x in (new, base))
    varies = (un_o is not None and set(un_o) != set(un)) or (ub_o is not None and set(ub_o) != set(ub))

    def un_cause(u):
        if not set(u) & spads:
            return None
        if varies:
            return ('KiCad reports a different endpoint for the same unconnected socket pad from run to run (this board '
                    'pair also differs between the two runs: ' + ('new' if un_o is not None and set(un_o) != set(un) else '')
                    + (' baseline' if ub_o is not None and set(ub_o) != set(ub) else '') + '); not caused by the trim')
        return 'involves a socket pad shortened 0.07 mm on the NPTH side; the reported endpoint changes'
    un_diff = ([['new only', list(u), un[u], un_cause(u)] for u in sorted(set(un) - set(ub))]
               + [['baseline only', list(u), ub[u], un_cause(u)] for u in sorted(set(ub) - set(un))])
    own_n = sum(1 for t, u in kn if t == 'hole_clearance' and u in own)
    own_b = sum(1 for t, u in kb if t == 'hole_clearance' and u in own)
    return {'parity_new': len(dn.get('schematic_parity', [])), 'parity_base': len(db.get('schematic_parity', [])),
            'unconnected_new': len(dn.get('unconnected_items', [])), 'unconnected_base': len(db.get('unconnected_items', [])),
            'types_new': dict(sorted(tn.items())), 'types_base': dict(sorted(tb.items())), 'capped_types': capped,
            'socket_own_hole_clearance_new': own_n, 'socket_own_hole_clearance_base': own_b,
            'socket_own_hole_clearance_new_all_track': sum(1 for t, u in kan if t == 'hole_clearance' and u in own),
            'other_hole_clearance_new': sum(1 for t, u in kn if t == 'hole_clearance' and u not in own),
            'other_hole_clearance_base': sum(1 for t, u in kb if t == 'hole_clearance' and u not in own),
            'new_items': new_items, 'removed_items_other_than_socket_own': removed,
            'all_track_types_new': dict(sorted(tan.items())), 'all_track_types_base': dict(sorted(tab.items())),
            'all_track_capped_types': capped_all, 'all_track_new_items': all_new,
            'changed_descriptions': changed, 'unconnected_differences': un_diff,
            'unexplained': [x for x in new_items + removed + all_new if x[2] is None]
            + [x for x in changed if x[4] is None] + [x for x in un_diff if x[3] is None]}


def main(run, out):
    run = Path(run)
    rows, res = {}, {'test': 'DS-308 CLT socket pad shortening, stages 2 and 3', 'status': 'unvalidated draft; nothing ordered',
                     'start_commit': START}
    res['manager_clarifications'] = [
        'Rule step (stage 0 fact 1): EL had no .kicad_dru and no variant rule step; rules_trim.py creates the EL rule file '
        'holding only the scoped 0.20 mm socket-pad-to-own-NPTH hole_clearance rule; .kicad_pro (min_hole_clearance 0.25) '
        'is unchanged. Approved by the manager as a clarification of the brief (no design change) after stage 0 (4c7271ff).',
        'Rebuild runner (stage 0 fact 2): run_s4.sh and run_cut.sh rewrite tracked results of earlier studies, so '
        'run_trim.sh calls place_joint.py and cut_reserve.py directly into new cache prefixes (cltpt4-, cltptcut-, '
        'cltptm-); tracked result-*.json of earlier studies are not rewritten. Approved the same way.']
    # Inputs
    fixed_same = (run / 'fixed-inputs.sha256').read_text() == (run / 'fixed-inputs-after.sha256').read_text()
    guard = (ROOT / f'{run}-guard-before.sha256').read_text() == (ROOT / f'{run}-guard-after.sha256').read_text()
    gen = (ROOT / 'scripts/libgen/gen_samtec_el_joint.py').read_text()
    srcs = load(BUNDLE / 'sources.json')['sources']
    src_ok = all(h in gen for h in (s['sha256'] for s in srcs if s['source_id'] in ('src-clt-104-be-print', 'src-clt-104-be-layout')))
    rows['Inputs'] = {'lock_sha256': sha(ROOT / 'design/grid/placements.lock.json'), 'fixed_inputs_equal_before_after': fixed_same,
                      'earlier_trees_unchanged': guard, 'generator_source_hashes_equal_bundle_sources': src_ok,
                      'sibling_repositories': 'not read or written by this task'}
    rows['Inputs']['pass'] = rows['Inputs']['lock_sha256'] == LOCK and fixed_same and guard and src_ok
    # Footprint
    t = FP.read_text()
    pads = re.findall(r'\(pad "(\d)" smd rect \(at ([\d.\-]+) ([\d.\-]+)\) \(size ([\d.]+) ([\d.]+)\)', t)
    holes = re.findall(r'\(pad "" np_thru_hole circle \(at ([\d.\-]+) ([\d.\-]+)\) \(size ([\d.]+) [\d.]+\) \(drill ([\d.]+)\)', t)
    unchanged = [ln.split('  ', 1) for ln in (S / 'library-unchanged.sha256').read_text().splitlines()]
    un_ok = all(sha(ROOT / f) == h for h, f in unchanged)
    fp_ok = (len(pads) == 8 and all((float(w), float(h)) == (0.89, 1.33) and abs(abs(float(y)) - 2.295) < TOL for _, _, y, w, h in pads)
             and all(abs(abs(float(y)) + float(h) / 2 - 2.96) < TOL for _, _, y, _, h in pads)
             and len(holes) == 8 and all(float(d) == 0.86 and float(dd) == 0.86 and abs(abs(float(y)) - 1.0) < TOL for _, y, d, dd in holes))
    stage0 = load(S / 'stage0.json')
    rows['Footprint'] = {'pads': [[n, float(x), float(y), float(w), float(h)] for n, x, y, w, h in pads],
                         'npth': [[float(x), float(y), float(d)] for x, y, d, _ in holes],
                         'npth_before': [stage0['footprint_before']['read']['npth_diameter'], stage0['footprint_before']['read']['npth_centre']],
                         'byte_equal_files': {f: sha(ROOT / f) == h for h, f in unchanged}, 'pass': fp_ok and un_ok}
    # Boards, pads, placement, DRC
    reads = {d: load(run / f'read-{d}.json') for st in STAGES.values() for d in st[:2]}
    reads |= {d: load(run / f'read-{d}.json') for st in REFILLED.values() for d in st}
    pairs, foot, place, boards, drc = {}, {}, {}, {}, {}
    for st, (new, base, earlier) in STAGES.items():
        pr = socket_pairs(reads[new])
        pairs[st] = {'pairs': len(pr), 'min_gap': min(p['gap'] for p in pr), 'max_gap': max(p['gap'] for p in pr),
                     'min_gap_hole_plus_0_05': min(p['gap_hole_plus_0_05'] for p in pr),
                     'sizes': sorted({tuple(p['size']) for p in pr}), 'layers': sorted({tuple(p['layers']) for p in pr}),
                     'base_min_gap': min(p['gap'] for p in socket_pairs(reads[base]))}
        pn, pb = reads[new]['poses'], reads[base]['poses']
        moved = sorted(r for r in set(pn) | set(pb) if pn.get(r, [None] * 4)[:4] != pb.get(r, [None] * 4)[:4])
        npth_moved = sorted(r for r in reads[new]['sockets'] if sorted(h['at'] for h in reads[new]['sockets'][r]['npth'])
                            != sorted(h['at'] for h in reads[base]['sockets'][r]['npth']))
        place[st] = {'footprints': len(pn), 'moved_rotated_or_flipped': moved, 'npth_moved': npth_moved}
        bd = board_diff(CACHE / f'{base}-{EL}/{EL}.kicad_pcb', CACHE / f'{new}-{EL}/{EL}.kicad_pcb')
        rn, rb = REFILLED[st]
        bdr = board_diff(CACHE / f'{rb}-{EL}/{EL}.kicad_pcb', CACHE / f'{rn}-{EL}/{EL}.kicad_pcb')
        zn, zb = reads[rn]['zones'], reads[rb]['zones']
        zone_delta = {k: [zb[k]['net'], zb[k]['area_mm2'], zn[k]['area_mm2']] for k in zn if k in zb and zn[k]['area_mm2'] != zb[k]['area_mm2']}
        tree_other = {}
        for f in (CACHE / f'{new}-{EL}').rglob('*'):
            if f.is_file() and f.suffix not in ('.kicad_pcb', '.kicad_dru'):
                g = CACHE / f'{base}-{EL}' / f.relative_to(CACHE / f'{new}-{EL}')
                tree_other[str(f.relative_to(CACHE))] = g.is_file() and sha(g) == sha(f)
        boards[st] = {'earlier_copy': f'{earlier}-{EL}', 'new_copy': f'{new}-{EL}',
                      'unrefilled': {'changed': collections.Counter(f"{r['kind']}:{','.join(r.get('children', []))}" for r in bd['changed']),
                                     'socket_footprints_changed': sorted(r['ref'] for r in bd['changed'] if r['kind'] == 'footprint'),
                                     'unexpected': bd['unexpected']},
                      'refilled': {'changed_kinds': collections.Counter(r['kind'] for r in bdr['changed']),
                                   'zones_changed': sorted({(r.get('name') or '', r.get('net') or '', r['outline_equal']) for r in bdr['changed'] if r['kind'] == 'zone'}),
                                   'zone_fill_area_changes_mm2': zone_delta, 'unexpected': bdr['unexpected']},
                      'other_files_equal_to_earlier': all(tree_other.values()), 'other_files': tree_other}
        drc[st] = {'unrefilled': drc_compare(run, new, base, reads[new], reads[base]),
                   'refilled': drc_compare(run, rn, rb, reads[rn], reads[rb])}
    rows['Pad to own NPTH'] = {'by_geometry': pairs,
                               'native_socket_own_hole_clearance': {st: {k: v[k]['socket_own_hole_clearance_new'] for k in v} for st, v in drc.items()},
                               'before_listed': {st: {k: v[k]['socket_own_hole_clearance_base'] for k in v} for st, v in drc.items()},
                               'capped': {st: {k: v[k]['capped_types'] for k in v} for st, v in drc.items()}}
    rows['Pad to own NPTH']['pass'] = all(p['pairs'] == 48 and p['min_gap'] >= 0.2 - TOL for p in pairs.values()) and \
        all(v[k]['socket_own_hole_clearance_new'] == 0 for v in drc.values() for k in v)
    # Rule scope
    probe = load(S / 'probe.json')
    dru_texts = {st: (CACHE / f'{STAGES[st][0]}-{EL}/{EL}.kicad_dru').read_text() for st in STAGES}
    p_dru = CACHE / 'cltpt4-osc-control/osc-control.kicad_dru'
    stage4 = dict(reversed(ln.split('  ', 1)) for ln in (ROOT / 'scripts/stack/studies/el_joint_parts/stage4-tree.sha256').read_text().splitlines())
    rule_elsewhere = [str(f.relative_to(CACHE)) for f in CACHE.glob('cltpt*/*.kicad_dru') if 'clt socket pad' in f.read_text()
                      and EL not in f.name]
    rows['Rule scope'] = {'probe_conditions_passing': probe['conditions_passing_all'], 'chosen': probe['chosen'],
                          'probe_negative_tests_report': all(probe['cases'][c]['c1']['pass'] for c in probe['cases']),
                          'rule_files_identical_on_EL_copies': len(set(dru_texts.values())) == 1,
                          'rule_file_rules': dru_texts['s4'].count('(rule '),
                          'other_hole_clearance_not_lower': {st: {k: [v[k]['other_hole_clearance_base'], v[k]['other_hole_clearance_new']] for k in v}
                                                             for st, v in drc.items()},
                          'P_rule_file_equal_to_stage4_line': sha(p_dru) == stage4.get('eljs4-osc-control/osc-control.kicad_dru'),
                          'rule_on_a_board_without_the_socket': rule_elsewhere}
    rows['Rule scope']['pass'] = (bool(probe['conditions_passing_all']) and rows['Rule scope']['probe_negative_tests_report']
                                  and rows['Rule scope']['rule_files_identical_on_EL_copies'] and rows['Rule scope']['rule_file_rules'] == 1
                                  and all(b <= n for v in rows['Rule scope']['other_hole_clearance_not_lower'].values() for b, n in v.values())
                                  and rows['Rule scope']['P_rule_file_equal_to_stage4_line'] and not rule_elsewhere)
    # Foot on the pad
    tf = load(ROOT / 'scripts/stack/studies/el_joint_parts/result-ds301-clt-npth.json')['tail_foot_DS302']
    tip, tol = tf['printed_mm']['tail_tip_from_centreline'][:2]
    flat = tf['raster_read_mm']['foot_flat_underside_starts_from_centreline']
    edge = 1.63
    rows['Foot on the pad'] = {'tip_from_centreline': [tip, tol, 'print CT section A-A 5.150 +/- 0.254 / 2'],
                               'foot_flat_start_from_centreline': [flat, 'ASSUMED (raster read)'],
                               'pad_npth_side_edge': edge, 'nominal': round(tip - max(edge, flat), 4),
                               'range_at_tip_tolerance': [round(tip - tol - max(edge, flat), 4), round(tip + tol - max(edge, flat), 4)],
                               'before': [tf['on_the_pad_from_its_npth_side_mm']['foot_tip_from_pad_npth_edge_nominal'],
                                          tf['on_the_pad_from_its_npth_side_mm']['foot_tip_range_from_pad_npth_edge']],
                               'flat_reaches_the_trimmed_edge': flat < edge, 'marked': 'ASSUMED where the raster read is used'}
    rows['Foot on the pad']['pass'] = abs(rows['Foot on the pad']['nominal'] - 0.945) < TOL
    # TW side
    joint = load(ROOT / 'design/connectors/samtec-el-joint.json')
    sock, tw = joint['parts'][0], joint['parts'][1]
    npth = sorted((round(abs(x), 4), round(abs(y), 4)) for x, y in sock['npth']['centres'])
    posts = sorted((round(abs(x), 4), round(abs(y), 4)) for x, y in tw['post_centres'].values())
    report = load(ROOT / 'design/stack/geometry/check-report.json')
    rows['TW side'] = {'tw_files_byte_equal': all(v for f, v in rows['Footprint']['byte_equal_files'].items() if 'TW' in f or 'tw-' in f),
                       'tw_record_unchanged': git('diff', START, '--', 'design/connectors/samtec-el-joint.json').count('post_centres') == 0,
                       'socket_npth_on_tw_posts': npth == posts,
                       'pass_through_sites': report['checks']['pass_through_sites']['status'],
                       'check_report_unchanged_since_start': not git('diff', '--name-only', START, '--', 'design/stack/geometry/check-report.json').strip(),
                       'check_py_overall': f"{report['verdict']} ({len(report['errors'])} fixing_reach errors, present at the start commit, unchanged)"}
    rows['TW side']['pass'] = (rows['TW side']['tw_files_byte_equal'] and rows['TW side']['socket_npth_on_tw_posts']
                               and rows['TW side']['pass_through_sites'] == 'PASS' and rows['TW side']['check_report_unchanged_since_start'])
    rows['Placement'] = place | {'pass': all(not v['moved_rotated_or_flipped'] and not v['npth_moved'] for v in place.values())}
    p_pcb = sha(CACHE / 'cltpt4-osc-control/osc-control.kicad_pcb')
    rows['Boards'] = boards | {
        'P_tabbed_copy': {'sha256': p_pcb, 'stage4_line': stage4.get('eljs4-osc-control/osc-control.kicad_pcb'),
                          'equal': p_pcb == stage4.get('eljs4-osc-control/osc-control.kicad_pcb')},
        'not_rebuilt': 'K, JL, JR, O1, O3, O5 and the D/mount copies: hash lists verified by stage0.py (all ok); not touched here',
        'coupon': 'no tracked CLT coupon source exists (stage0.json); nothing regenerated'}
    rows['Boards']['pass'] = (rows['Boards']['P_tabbed_copy']['equal']
                              and all(not b['unrefilled']['unexpected'] and not b['refilled']['unexpected']
                                      and len(b['unrefilled']['socket_footprints_changed']) == 6 and b['other_files_equal_to_earlier']
                                      for b in boards.values()))
    rows['DRC, EL'] = dict(drc)
    rows['DRC, EL']['pass'] = all(not v[k]['unexplained'] for v in drc.values() for k in ('unrefilled', 'refilled'))
    rows['Parity'] = {st: {k: drc[st][k]['parity_new'] for k in ('unrefilled', 'refilled')} for st in STAGES}
    rows['Parity']['pass'] = all(n == 0 for st in STAGES for n in rows['Parity'][st].values())
    # Evidence
    inter = load(BUNDLE / 'interactions.json')['interactions']
    dev = [i for i in inter if i['interaction_id'] == 'int-clt-104-be-pad-trim-ds308']
    receipt = (ROOT / 'circuit/cad-receipts/clt-104-02-l-d-be-k-tr-layout-derived.receipt.json').read_text()
    jtext = (ROOT / 'design/connectors/samtec-el-joint.json').read_text()
    vendor_same = not git('diff', '--name-only', START, '--', *(str(BUNDLE / f) for f in ('facts.json', 'sources.json', 'pin-map.json'))).strip()
    manifest_ids = load(BUNDLE / 'manifest.json')['records'][0]['interaction_ids']
    rows['Evidence'] = {'generator_comment': 'DS-308' in gen and 'project deviation from Samtec layout rev J fig 5' in gen,
                        'receipt': 'DS-308' in receipt and PHRASE in receipt, 'joint_record': 'DS-308' in jtext and PHRASE in jtext,
                        'bundle_interaction': bool(dev) and 'DS-308' in json.dumps(dev) and PHRASE in json.dumps(dev),
                        'manifest_lists_interaction': 'int-clt-104-be-pad-trim-ds308' in manifest_ids,
                        'vendor_facts_unchanged': vendor_same,
                        'generated_page': 'pnpm circuit:generate wrote doc/src/content/docs/components/index.mdx (count 77); the CLT '
                                          'record has no component page of its own in the generated catalogue'}
    rows['Evidence']['pass'] = all(v for k, v in rows['Evidence'].items() if k != 'generated_page')
    # Checks
    chk = subprocess.run([sys.executable, 'scripts/libgen/gen_samtec_el_joint.py', '--check'], cwd=ROOT, capture_output=True, text=True)
    rows['Checks'] = {'gen_samtec_el_joint_check': chk.returncode == 0,
                      'circuit_check': 'pnpm circuit:check exit 0 before (start) and after (stage 2 and final), logs in the run'}
    rows['Checks']['pass'] = chk.returncode == 0
    # Tracked changes
    changed = sorted(set(git('diff', '--name-only', START).split()) | set(git('ls-files', '--others', '--exclude-standard').split()))
    outside = [f for f in changed if f not in EXPECTED_TRACKED and not f.startswith('scripts/stack/studies/clt_pad_trim/')]
    rows['Tracked changes'] = {'files': {f: EXPECTED_TRACKED.get(f, 'clt_pad_trim study file') for f in changed},
                               'outside_expected_set': outside,
                               'regen_all': 'bash scripts/checks/regen-all.sh after the library change: no tracked change '
                                            'beyond items 1 to 3 (land-patterns.json carries the vendor land from layout J, '
                                            'a source record; no geometry record or input-hash line covers this footprint)'}
    rows['Tracked changes']['pass'] = not outside
    repro = (ROOT / f'{run}-repro.txt')
    differing = re.findall(r'Files \S+/(\S+) and \S+ differ', repro.read_text()) if repro.is_file() else ['missing']
    other_runs = Path(f'{run}-a')
    drc_same, un_runs = {}, {}
    for f in differing:
        if f.startswith('drc-') and f.endswith('.json'):
            a, b = load(run / f), load(other_runs / f)
            ta = collections.Counter(t for t, _, _ in drc_items(a))
            tb = collections.Counter(t for t, _, _ in drc_items(b))
            cap = capped_types(ta, tb)
            ua, ub2 = unconnected(a), unconnected(b)
            if set(ua) != set(ub2):
                un_runs[f] = {'this_run_only': [[list(u), ua[u]] for u in sorted(set(ua) - set(ub2))],
                              'other_run_only': [[list(u), ub2[u]] for u in sorted(set(ub2) - set(ua))]}
            drc_same[f] = (ta == tb and sorted(x for x in drc_items(a) if x[0] not in cap)
                           == sorted(x for x in drc_items(b) if x[0] not in cap)
                           and len(a.get('unconnected_items', [])) == len(b.get('unconnected_items', []))
                           and a.get('schematic_parity') == b.get('schematic_parity')
                           and all(a[k] == b[k] for k in a if k not in ('violations', 'date', 'unconnected_items')))
        else:
            drc_same[f] = False
    rows['Reproducibility'] = {'files_differing_between_runs': differing, 'drc_reports_equal_by_items': drc_same,
                               'unconnected_run_to_run': un_runs,
                               'terms': 'DS-287: every file byte-identical except native DRC reports. Two runs of one '
                                        'board compare per-type counts, the parity list, the unconnected count, and the '
                                        'items of every type below the report cap one by one on (type, item UUIDs, '
                                        'description); KiCad picks one item of equal violations, so a capped type lists a '
                                        'different sample from run to run. Unconnected items are compared by count here, '
                                        'because KiCad reports a different endpoint for the same unconnected pad from run '
                                        'to run (listed in unconnected_run_to_run)',
                               'stage2': 'regen.sh re-run and gen_samtec_el_joint.py --check leave the tree unchanged'}
    lines = repro.read_text().splitlines() if repro.is_file() else []
    rows['Reproducibility']['other_lines'] = [ln for ln in lines if not re.match(r'Files \S+ and \S+ differ$', ln)]
    rows['Reproducibility']['pass'] = repro.is_file() and all(drc_same.values()) and not rows['Reproducibility']['other_lines']
    res['rows'] = rows
    res['tree_sha256'] = sha(run / 'tree.sha256')
    res['durable_copy'] = {'path': '/mnt/project-files/osc-fh12-variant/clt-pad-trim/',
                           'hash_list': '/mnt/project-files/osc-fh12-variant/clt-pad-trim/clt-pad-trim.sha256',
                           'boards_hash_list_tracked': 'scripts/stack/studies/clt_pad_trim/cltpt-boards.sha256'}
    res['not_run'] = [
        'Solder joint strength and wetting on the shortened pad: no bench.',
        'Foot position against the pad by measurement: no parts; the foot figures rest on a raster read (ASSUMED).',
        'Fabricator review and any fabricator NPTH-to-SMD-pad figure: no outward action; the retained capture gives 0.2 mm for NPTH to track only.',
        'Hole position tolerance (+/-0.075 mm in the retained capture) against the 0.20 mm gap: not a term; at the hole upper size the gap is 0.175 mm (reported).',
        'TW top entry, mated height, the EL-to-P spacer, any coupon or first article: no parts, no coupon source.',
        'EL routing: not in this task.']
    failed = [k for k, v in rows.items() if not v.get('pass')]
    res['failed_rows'] = failed
    res['exit'] = 1 if failed else 0
    Path(out).write_text(json.dumps(res, indent=1, default=list) + '\n')
    print(json.dumps({k: v.get('pass') for k, v in rows.items()}))
    return res['exit']


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], sys.argv[2]))
