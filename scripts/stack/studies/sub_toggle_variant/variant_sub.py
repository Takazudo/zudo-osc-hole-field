"""SUB toggle source task, stage 2 (brief D Revision 4, DS-297): the SUB core in the FH12 variant with the EL joint
parts (brief C stage 3, variant_joint.py), behind the explicit --variant argument.

1. Allocation: P-K-P-L08 positions 26, 27, 29 and 30 become the SUB_SEL_A/B signals of O2 and O4 as their labels say;
   written to scripts/stack/studies/link_net_alloc/link-net-allocation-candidate-sub.json (the original stays).
2. SUB master: the transformed specification (sub_core.transform after finish() and refine()) rendered to
   .circuit-cache/sub-master/ and exported by the oracle to .circuit-cache/sub-master/sub-master.net.
   .circuit-cache/partition/master.net is only read.
3. Check 1: the SUB master against the tracked master differs by exactly sub_core.declared_changes (spec.json).
4. The variant: variant_joint.build() on the SUB allocation; SW201 and SW401 (the toggles) assigned to P and no longer
   retired; the 17 added K parts per oscillator assigned to K; an in-memory floorplan overlay for them
   (floorplan-candidate.json is only read); boards generated through project_boards.main(transform=...,
   floorplan_overlay=...) into .circuit-cache/<prefix><board>/.
5. Check 2: verify_variant of the variant netlists against the SUB master; the allocation check; ERC on 8 boards
   against the variant before this task (.circuit-cache/el-joint/run/erc); the Model row (model_check.py).

Usage (repository root): variant_sub.py --variant OUT_DIR [--prefix subv-] [--mount-net AGND|none]
Every board is an unvalidated draft; nothing is adopted.
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/fh12_variant'))
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/el_joint_parts'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
import variant as fv  # noqa: E402
import variant_joint as vj  # noqa: E402
import sub_core as sc  # noqa: E402
import check1_field_picks  # noqa: E402
import model_check as mc  # noqa: E402
from scripts.schgen import project_boards as pb  # noqa: E402
from scripts.schgen import verify_cross_board as vcb  # noqa: E402
from scripts.schgen import check_board_erc as cbe  # noqa: E402
from scripts.schgen.core import LibrarySymbol, render, designator, children  # noqa: E402
from scripts.schgen.verify_netlist import exported_pin_nets  # noqa: E402
from design.spec.instrument import specification  # noqa: E402
from design.spec.cells._builder import load_symbol  # noqa: E402

TREE = ROOT / '.circuit-cache'
ALLOC_SUB = 'scripts/stack/studies/link_net_alloc/link-net-allocation-candidate-sub.json'
L08 = 'P-K-P-L08'
SUB_POSITIONS = {26: '/O2/SUB_SEL_A', 27: '/O2/SUB_SEL_B', 29: '/O4/SUB_SEL_A', 30: '/O4/SUB_SEL_B'}
MASTER_DIR = TREE / 'sub-master'
PROJECT = 'zudo-osc-hole-field'
BEFORE_ERC = TREE / 'el-joint/run/erc'
BEFORE_NETLISTS = TREE / 'el-joint/run/netlists'
LOCK = 'design/grid/placements.lock.json'
FLOORPLAN = 'design/partition/floorplan-candidate.json'
SENSITIVE_LOCAL = ('TIMING_CAP', 'EXPO_SUM', 'SCALE_PIN', 'SCALE1', 'SCALE2', 'LINEAR_REF', 'HF_PIN', 'LOCAL_REF5',
                   'LOCAL_REFN5', 'REF25', 'REF4')
PINNED = ('design/spec/modules/oscillator.py', 'design/spec/instrument.py', 'design/spec/modules/io_partition.py')
# the records that pin the three files by full SHA-256 (stage 0 report, item 1)
PIN_RECORDS = {'design/reports/instrument-readiness.json': PINNED,
               'scripts/checks/mc02_passive_options/source-pins.json': PINNED[:1],
               'design/power/protection58-audit.json': PINNED}
FORBIDDEN_PREFIXES = ('fh12v-', 'fh12s3-', 'fh12s3r-', 'eljv-', 'eljs4')
FIXTURES = {'LM2902': 'Fixture:LM2902', 'LM2903': 'Fixture:LM2903', 'R': 'Fixture:R', 'Conn_01x02': 'Fixture:Conn_01x02',
            'PWR_FLAG': 'Fixture:PWR_FLAG', 'GND': 'Fixture:GND', 'VCC': 'Fixture:VCC'}


class Stop(Exception):
    pass


def read(rel):
    return json.loads((ROOT / rel).read_text())


def sha(rel):
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()


def sha_nodate(path):
    return hashlib.sha256(re.sub(rb'\(date "[^"]*"\)', b'', Path(path).read_bytes())).hexdigest()


# ---------------------------------------------------------------- allocation
def write_allocation():
    a = read(fv.ALLOC)
    link = next(x for x in a['links'] if x['id'] == L08)
    by = {p['pos']: p for p in link['positions']}
    for pos, net in SUB_POSITIONS.items():
        p = by[pos]
        inst, name = net.split('/')[1], net.split('/')[2]
        if p['kind'] != 'spare' or p['label'] != f'spare: {inst}:{name}':
            raise Stop(f'{L08}.{pos}: {p}, not the labelled spare for {net}')
        by[pos] = {'pos': pos, 'kind': 'signal', 'net': net, 'class': 'LOGIC', 'site': f'SUB toggle {inst} (brief D)',
                   'was': p['label']}
    link['positions'] = [by[k] for k in sorted(by)]
    a['decision'] = f'{a.get("decision", "")}; SUB variant (brief D stage 2, DS-297): L08 positions 26, 27, 29, 30 carry SUB_SEL'
    a['status'] = 'candidate for the SUB variant only; the original allocation candidate stays byte-equal; unvalidated draft'
    text = json.dumps(a, indent=1, ensure_ascii=False) + '\n'
    (ROOT / ALLOC_SUB).write_text(text)
    return a


def ds77(alloc):
    """DS-77 on L08 at the four positions: a run of logic lines has a ground on each side and includes neither
    position 1 nor the last position."""
    link = next(x for x in alloc['links'] if x['id'] == L08)
    by = {p['pos']: p for p in link['positions']}
    n = link['circuits']
    runs, bad = [], []
    for pos in sorted(SUB_POSITIONS):
        if by[pos]['kind'] != 'signal':
            bad.append(f'{pos} not a signal')
    seen = set()
    for pos in sorted(SUB_POSITIONS):
        if pos in seen:
            continue
        lo = hi = pos
        while lo - 1 in by and by[lo - 1]['kind'] == 'signal':
            lo -= 1
        while hi + 1 in by and by[hi + 1]['kind'] == 'signal':
            hi += 1
        seen |= set(range(lo, hi + 1))
        left, right = by.get(lo - 1, {}).get('kind'), by.get(hi + 1, {}).get('kind')
        runs.append({'run': [lo, hi], 'left': left, 'right': right})
        if left != 'ground' or right != 'ground' or lo == 1 or hi == n:
            bad.append(f'run {lo}-{hi}: left {left}, right {right}')
    return {'runs': runs, 'ok': not bad, 'problems': bad}


def allocation_diff(orig, sub):
    o = {(x['id'], p['pos']): p for x in orig['links'] for p in x['positions']}
    s = {(x['id'], p['pos']): p for x in sub['links'] for p in x['positions']}
    changed = sorted(k for k in set(o) | set(s) if o.get(k) != s.get(k))
    return {'positions_original': len(o), 'positions_sub': len(s), 'changed': [f'{a}.{b}' for a, b in changed],
            'links': len(sub['links']), 'L08_signals_were_spares': sorted(b for a, b in changed if a == L08
                                                                          and o[(a, b)]['kind'] == 'spare')}


# ---------------------------------------------------------------- SUB master
def sub_master(out):
    fs, ins = specification()
    fs2, ins2 = sc.transform(fs, ins)
    symbols = {lib_id: LibrarySymbol.from_fixture(lib_id, ROOT / 'scripts/schgen/fixtures' / f'{name}.kicad_sympart')
               for name, lib_id in FIXTURES.items()}
    for f in fs2:
        for p in f.parts:
            if p.symbol.startswith(f'{PROJECT}:') and p.symbol not in symbols:
                symbols[p.symbol] = load_symbol(p.symbol.split(':', 1)[1])
    if MASTER_DIR.exists():
        shutil.rmtree(MASTER_DIR)
    MASTER_DIR.mkdir(parents=True)
    for path, body in render(fs2, ins2, symbols, PROJECT).items():
        t = MASTER_DIR / path
        t.parent.mkdir(parents=True, exist_ok=True)
        t.write_text(body)
    (MASTER_DIR / f'{PROJECT}.kicad_pro').write_text(json.dumps({'meta': {'filename': f'{PROJECT}.kicad_pro', 'version': 1},
                                                                 'sheets': [], 'text_variables': {}}, indent=2) + '\n')
    (MASTER_DIR / 'sym-lib-table').write_text(
        '(sym_lib_table\n  (version 7)\n  (lib (name "zudo-osc-hole-field") (type "KiCad") (uri "${KIPRJMOD}/../../symbols/zudo-osc-hole-field.kicad_sym") (options "") (descr ""))\n'
        '  (lib (name "Fixture") (type "KiCad") (uri "${KIPRJMOD}/../../scripts/schgen/fixtures/fixture.kicad_sym") (options "") (descr ""))\n)\n')
    (MASTER_DIR / 'fp-lib-table').write_text(
        '(fp_lib_table\n  (version 7)\n  (lib (name "zudo-osc-hole-field") (type "KiCad") (uri "${KIPRJMOD}/../../footprints/kicad/zudo-osc-hole-field.pretty") (options "") (descr ""))\n)\n')
    net = MASTER_DIR / 'sub-master.net'
    subprocess.run(['bash', 'scripts/kicad/run.sh', 'kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadsexpr',
                    '-o', str(net.relative_to(ROOT)), str((MASTER_DIR / f'{PROJECT}.kicad_sch').relative_to(ROOT))],
                   cwd=ROOT, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    body, count = re.subn(r'(?m)^(\s*\(date ")[^"]*("\))$', r'\g<1>2000-01-01T00:00:00\2', net.read_text())
    if count != 1:
        raise Stop(f'SUB master: {count} export timestamps, one expected')
    net.write_text(body)
    return fs, ins, fs2, ins2, body


def check1(fs, ins, master, sub):
    """SUB master against the tracked master: the pin-level difference equals the declared list, every difference
    listed; component identity changes only on the toggles; O1, O3 and O5 cores equal."""
    want = sc.declared_changes(fs, ins)
    a, b = exported_pin_nets(master), exported_pin_nets(sub)
    got = {k: (a.get(k, '<absent>'), b.get(k, '<absent>')) for k in set(a) | set(b) if a.get(k, '<absent>') != b.get(k, '<absent>')}
    extra = sorted(f'{k}: {v}' for k, v in got.items() if want.get(k) != v)
    missing = sorted(f'{k}: {v}' for k, v in want.items() if got.get(k) != v)
    ca, cb = vcb.components(master), vcb.components(sub)
    ident = {}
    for r in sorted(set(ca) & set(cb)):
        x = [children(ca[r], f) for f in ('value', 'footprint')]
        y = [children(cb[r], f) for f in ('value', 'footprint')]
        if x != y:
            ident[r] = [str(children(ca[r], 'value')[0][1]), str(children(cb[r], 'value')[0][1])]
    added = sorted(set(cb) - set(ca))
    removed = sorted(set(ca) - set(cb))
    by_inst = defaultdict(int)
    for (r, _), _v in got.items():
        m = re.search(r'(\d+)$', r)
        by_inst[str(int(m[1]) // 100) if m else '?'] += 1
    core_other = sorted(f'{k}' for k in got if not re.fullmatch(r'[A-Z]+(12|14|2|4)\d\d', k[0]))
    ok = not extra and not missing and set(ident) == {'SW201', 'SW401'} and not removed and not core_other
    return {'declared_pins': len(want), 'differing_pins': len(got), 'outside_the_declared_list': extra[:20],
            'declared_not_found': missing[:20], 'identity_changes': ident, 'components_added': added,
            'components_removed': removed, 'differences_outside_O2_O4': core_other[:10],
            'differing_pins_by_instance_index': dict(sorted(by_inst.items())), 'ok': ok}


def sensitive(master, sub):
    """No new connection on the sensitive and reference nets of O2 and O4 (and the OSC_* references)."""
    a, b = exported_pin_nets(master), exported_pin_nets(sub)
    names = [f'/{i}/{n}' for i in ('O2', 'O4') for n in SENSITIVE_LOCAL] + sorted({n for n in set(a.values()) | set(b.values())
                                                                                      if n and n.startswith('OSC_')})
    rows, bad = {}, []
    for n in names:
        pa = {k for k, v in a.items() if v == n}
        pb_ = {k for k, v in b.items() if v == n}
        gained, lost = sorted(pb_ - pa), sorted(pa - pb_)
        if gained:
            bad.append(f'{n} gains {gained[:4]}')
        if lost and not all(r in ('SW201', 'SW401') for r, _ in lost):
            bad.append(f'{n} loses {lost[:4]}')
        rows[n] = {'pins_before': len(pa), 'pins_after': len(pb_), 'lost': [f'{r}.{p}' for r, p in lost]}
    return {'nets': rows, 'ok': not bad, 'problems': bad}


# ---------------------------------------------------------------- variant
def overlay_and_assignment(fs, ins, fs2):
    fp = {x['ref']: x for x in read(FLOORPLAN)['placements']}
    lock = {r['ref']: r for r in read(LOCK)['placements'] if r.get('ref') in ('SW201', 'SW401')} \
        if isinstance(read(LOCK)['placements'], list) else {}
    table = sc.designator_table(fs, ins)
    overlay, assign, notes = {}, [], {}
    cmp_ref = {'O2': 'U1208', 'O4': 'U1408'}
    for inst, refs in table.items():
        anchor = fp[cmp_ref[inst]]
        for key, ref in refs.items():
            overlay[ref] = {'ref': ref, 'board': 'K', 'fixed': False, 'x_mm': anchor['x_mm'], 'y_mm': anchor['y_mm'],
                            'rotation_deg': 0, 'side': anchor['side'], 'kicad_orientation_deg': 0,
                            'overlay': f'SUB variant, provisional at PULSE_CMP {cmp_ref[inst]}; stage 3 places by hand'}
            assign.append({'ref': ref, 'board': 'K', 'side': anchor['side'], 'fitted': True, 'source_region': 'core',
                           'status': 'SUB variant (brief D stage 2)'})
    for ref in ('SW201', 'SW401'):
        old = fp[ref]
        overlay[ref] = {**old, 'board': 'P', 'rotation_deg': 0, 'kicad_orientation_deg': 0, 'side': 'F.Cu',
                        'overlay': 'SUB toggle on P at the lock point, rotation 0 (the lock row rotation 180 is the selector)'}
        assign.append({'ref': ref, 'board': 'P', 'side': 'F.Cu', 'fitted': True, 'source_region': 'control',
                       'status': 'SUB variant (brief D stage 2): toggle keeps the selector reference'})
        notes[ref] = {'lock_point_mm': [old['x_mm'], old['y_mm']], 'lock_rotation_deg': old['rotation_deg'],
                      'variant_rotation_deg': 0, 'lock_row': lock.get(ref)}
    return overlay, assign, notes


def build():
    variant, disposition, gate_v, tables = vj.build()
    fs, ins = specification()
    fs2, _ = sc.transform(fs, ins)
    overlay, assign, notes = overlay_and_assignment(fs, ins, fs2)
    old = variant['retired']
    if sorted(old['components']) != ['SW201', 'SW401']:
        raise Stop(f'retired packages of the variant before this task: {old["components"]}')
    stated = {'boards': ['O2', 'O4'], 'harnesses': sorted(old['harnesses']),
              'board_net_pairs': {b: [f'OSC_OCT{k}' for k in range(6)] for b in ('O2', 'O4')},
              'nets_ceasing': ['/O2/OCT_SELECTED', '/O4/OCT_SELECTED'],
              'packages_replaced': {'SW201': 'SRBV160803 -> 2MS3T1B1M2QES on P', 'SW401': 'SRBV160803 -> 2MS3T1B1M2QES on P'}}
    variant['assignment']['components'] = variant['assignment']['components'] + assign
    variant['retired'] = {'boards': [], 'components': [], 'component_boards': {}, 'harnesses': [], 'nets': {},
                          'basis': 'against the SUB master nothing is retired: the O2 and O4 boards hold no package'}
    variant['retired_against_tracked_master'] = stated
    variant['variant'] = 'FH12 flat links with the EL joint parts and the SUB core of O2 and O4 (brief D, DS-297)'
    variant['sub'] = {'toggles': notes, 'designators': sc.designator_table(fs, ins)}
    return variant, disposition, gate_v, tables, overlay, stated


def generate(variant, out, prefix, overlay):
    for b in variant['boards']:
        d = TREE / f'{prefix}{b["id"]}'
        if d.exists():
            shutil.rmtree(d)
    sock, stk, _, _ = vj.parts()
    pb.main(variant, retired_refs=frozenset(), output_root=TREE, board_dir=lambda board_id: f'{prefix}{board_id}',
            connector_style=vj.style,
            interface_symbols=tuple(f'Hirose_FH12-{n}S-0.5SH' for n in (8, 14, 26, 40)) + (sock['symbol'], stk['symbol'], 'TestPoint'),
            write_shared=False, token_report=out / 'board-net-tokens.json', transform=sc.transform, floorplan_overlay=overlay)


def stated_check(variant, master, netlists, canon, stated):
    """The retired list against the tracked master and tracked partition: (net, board) pairs present there and absent
    from the variant boards equal the 12 OSC_OCT pairs plus the two ceasing nets on their boards."""
    part = read(fv.PARTITION)
    board_of = {c['ref']: c['board'] for c in part['assignment']['components']}
    mp = exported_pin_nets(master)
    tracked = {(n, board_of[r]) for (r, _), n in mp.items() if n and r in board_of}
    now = set()
    key_of = {b['id']: b['board_key'] for b in variant['boards']}
    for bid, data in netlists.items():
        for (r, _), t in exported_pin_nets(data).items():
            if t:
                now.add((canon.get(t, t), key_of[bid]))
    lost = tracked - now
    want = {(n, b) for b, ns in stated['board_net_pairs'].items() for n in ns}
    ceasing = {(n, b) for n, b in lost if n in stated['nets_ceasing']}
    rest = lost - ceasing
    return {'lost_pairs': sorted(f'{n} @ {b}' for n, b in lost), 'osc_oct_pairs': len(rest & want),
            'ok': rest == want and {n for n, _ in ceasing} == set(stated['nets_ceasing'])}


def erc(variant, out, prefix):
    iface = re.compile(r'^Symbol (J9\d{5}|J7\d{5}|J6\d{4}) Pin .*$')

    def norm(w):
        return json.dumps({'type': w['type'], 'description': w['description'],
                           'items': sorted('Symbol <interface pin>' if iface.match(i) else i for i in w['items'])}, sort_keys=True)
    rows = []
    for b in variant['boards']:
        r = cbe.inspect(b, directory=TREE / f'{prefix}{b["id"]}', cache_dir=out / 'erc')
        before = vj.native_warnings(BEFORE_ERC / f'{b["id"]}.json')
        nb, nn = Counter(map(norm, before)), Counter(map(norm, r['warnings']))
        tb = Counter(w['type'] for w in before)
        new = [json.loads(k) for k in sorted((nn - nb).elements())]
        rows.append({'board_id': b['id'], 'errors': len(r['errors']), 'error_items': r['errors'], 'warnings': r['warning_count'],
                     'warnings_before': len(before), 'warning_types': r['warning_types'],
                     'new_warning_types': sorted({w['type'] for w in new} - set(tb)),
                     'new_against_before': new, 'gone_against_before': [json.loads(k) for k in sorted((nb - nn).elements())]})
    return rows


def oct_selected_gone(rows, canon_before):
    toks = {t for t, n in canon_before.items() if n in ('/O2/OCT_SELECTED', '/O4/OCT_SELECTED')}
    k = next(r for r in rows if r['board_id'] == 'osc-core')
    gone = [w for w in k['gone_against_before'] if any(t in json.dumps(w) for t in toks)]
    still = [w for r in rows for w in r['new_against_before'] if any(t in json.dumps(w) for t in toks)]
    return {'gone': len(gone), 'items': gone, 'ok': len(gone) == 2 and not still}


def identity_check(netlists):
    """0 existing references changed against the variant before this task (board netlists of brief C stage 3)."""
    changed, missing = [], []
    for bid, data in netlists.items():
        before = vcb.components((BEFORE_NETLISTS / f'{bid}.net').read_text())
        now = vcb.components(data)
        for r, c in before.items():
            if r not in now:
                missing.append(f'{bid}:{r}')
            elif [children(c, f) for f in ('value', 'footprint')] != [children(now[r], f) for f in ('value', 'footprint')]:
                changed.append(f'{bid}:{r}')
    return {'changed': changed, 'missing': missing, 'ok': not changed and not missing}


def counts(netlists, table):
    out = {}
    for inst, refs in table.items():
        k = vcb.components(netlists['osc-core'])
        p = vcb.components(netlists['osc-control'])
        out[inst] = {'added_on_K': sum(r in k for r in refs.values()), 'added_on_P': int({'O2': 'SW201', 'O4': 'SW401'}[inst] in p),
                     'st06_K': 17, 'st06_P': 1}
    return out


def pins_row():
    recs = {}
    cur = {f: sha(f) for f in PINNED}
    for rec, files in PIN_RECORDS.items():
        text = (ROOT / rec).read_text()
        recs[rec] = {f: cur[f] in text for f in files}
    diff = subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', 'design/spec'], cwd=ROOT).returncode
    return {'sha256': cur, 'records_contain_current_hash': recs, 'design_spec_unchanged_against_HEAD': diff == 0,
            'ok': diff == 0 and all(all(v.values()) for v in recs.values())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--variant', required=True, help='records directory (ignored); the switch is this explicit argument')
    ap.add_argument('--prefix', default='subv-')
    ap.add_argument('--mount-net', default='AGND', help='FH12 mounting tabs: AGND (default) or none (DS-304)')
    a = ap.parse_args()
    out, prefix = Path(a.variant).resolve(), a.prefix
    fv.MOUNT_NET = fv.mount_net(a.mount_net)
    if prefix.startswith(FORBIDDEN_PREFIXES) or not re.fullmatch(r'[a-z0-9]+-', prefix):
        print(f'STOP: prefix {prefix!r} would overwrite an earlier tree'); return 1
    out.mkdir(parents=True, exist_ok=True)
    master_path = ROOT / fv.MASTER
    fixed = {k: sha(k) for k in (fv.GATE, fv.PARTITION, vj.STACK, fv.ALLOC, fv.RUN2E, fv.ERC_BASE, vj.RECORD, LOCK, FLOORPLAN,
                                 'design/stack/sub-toggle/spec.json', *PINNED)}
    fixed['master.net raw'] = hashlib.sha256(master_path.read_bytes()).hexdigest()
    fixed['master.net less date'] = sha_nodate(master_path)
    result = {'decision': 'brief D stage 2 (DS-297): the SUB core of O2 and O4 in the FH12 variant with the EL joint parts',
              'status': 'candidate; unvalidated draft; limits ASSUMED; nothing adopted; #318 HOLD', 'fixed_inputs_sha256': fixed}
    try:
        orig_alloc = read(fv.ALLOC)
        sub_alloc = write_allocation()
        result['links'] = {'allocation_diff': allocation_diff(orig_alloc, sub_alloc), 'ds77_L08': ds77(sub_alloc)}
        if not result['links']['ds77_L08']['ok']:
            raise Stop('DS-77 fails on L08 at the four SUB_SEL positions')
        fs, ins, fs2, ins2, sub = sub_master(out)
        master = master_path.read_text()
        result['designators'] = {'table': sc.designator_table(fs, ins),
                                 'declared_unused': {k: [f'{p}{n}' for n in r if not any(v == (p, n) for v in sc.DESIGNATORS.values())]
                                                     for k, (p, r) in {'C': ('C', sc.DECLARED_RANGES['C']),
                                                                       'U': ('U', sc.DECLARED_RANGES['U']),
                                                                       'RB': ('RB', sc.DECLARED_RANGES['RB'])}.items()}}
        result['sub_master'] = {'path': str((MASTER_DIR / 'sub-master.net').relative_to(ROOT)), 'sha256_less_date': sha_nodate(MASTER_DIR / 'sub-master.net')}
        result['check1'] = check1(fs, ins, master, sub)
        # DS-303 (2): master-level field picks of undeclared multi-unit packages, listed with their unit tables
        result['check1']['field_picks'] = check1_field_picks.field_picks(master_path, MASTER_DIR / 'sub-master.net')
        result['check1']['ok'] = result['check1']['ok'] and result['check1']['field_picks']['ok']
        if not result['check1']['ok']:
            raise Stop('the SUB master differs from the tracked master outside the declared list')
        result['sensitive_nets'] = sensitive(master, sub)
        if not result['sensitive_nets']['ok']:
            raise Stop('a new connection on a sensitive or reference net')
        fv.ALLOC = ALLOC_SUB  # the study module reads the allocation through this name; nothing of design/ is touched
        variant, disposition, gate_v, tables, overlay, stated = build()
        (out / 'variant-partition.json').write_text(json.dumps(variant, indent=1) + '\n')
        (out / 'floorplan-overlay.json').write_text(json.dumps(overlay, indent=1, sort_keys=True) + '\n')
        (out / 'link-gate-variant.json').write_text(json.dumps(gate_v, indent=1) + '\n')
        generate(variant, out, prefix, overlay)
        nd = out / 'netlists'
        if nd.exists():
            shutil.rmtree(nd)
        netlists = {b['id']: vcb.export_netlist(b['id'], out_dir=nd, board_dir=TREE / f'{prefix}{b["id"]}').read_text()
                    for b in variant['boards']}
        pairs = {s: [(r['socket_pin'], r['stacker_pin']) for r in t['rows']] for s, t in tables.items()}
        try:
            result['check2'] = vcb.verify_variant(variant, netlists, sub, expected_pass_throughs=fv.expected_pass_throughs(),
                                                  joint_identity=vj.joint_identity, joint_pairs=pairs)
        except ValueError as e:
            raise Stop(f'check 2, the variant against the SUB master, fails: {e}')
        canon = json.loads((out / 'board-net-tokens.json').read_text())
        result['allocation'] = fv.allocation_check(variant, netlists, canon)
        if result['allocation']['disagreements'] or result['allocation']['two_nets']:
            raise Stop('a net in the SUB allocation disagrees with the variant netlist')
        result['retired'] = {'stated': stated, 'check': stated_check(variant, master, netlists, canon, stated)}
        spec = sc.spec()
        pins, comps = mc.board_view(netlists, canon)
        model = {}
        for inst in ('O2', 'O4'):
            bad, found = mc.parity(pins, comps, inst, spec)
            mut = dict(pins)
            mut[(found['nand'], '5')] = pins[(found['ff'], '5')]  # NAND unit 2 input B from Q2 to Q1: must fail
            rep_mut = mc.replay(mut, comps, inst, spec)
            model[inst] = {'pin_map_parity': {'problems': bad, 'found': found, 'ok': not bad},
                           'replay': mc.replay(pins, comps, inst, spec),
                           'replay_mutation_nand2_B_to_Q1': {'fails': not rep_mut['ok'], 'first_failure': rep_mut['failures'][:1]}}
        result['model'] = model
        result['frozen_studies'] = subprocess.run(['python3', 'scripts/checks/frozen_studies.py', 'discover', 'scripts/stack/sub_toggle'],
                                                  cwd=ROOT, capture_output=True, text=True).returncode == 0
        rows = erc(variant, out, prefix)
        result['erc'] = rows
        canon_before = json.loads((TREE / 'el-joint/run/board-net-tokens.json').read_text())
        result['oct_selected_warnings'] = oct_selected_gone(rows, canon_before)
        result['identity'] = identity_check(netlists)
        result['counts'] = counts(netlists, result['designators']['table'])
        result['pins'] = pins_row()
        result['rails'] = ('NOT RUN: build_oscillator_current counts HC logic inside a fixed 5 V reserve and would read 0; '
                           'ST-06 planning figures 3.594 mA per SUB oscillator, 7.188 mA for two')
        errs = [f"{r['board_id']}: {r['errors']}" for r in rows if r['errors']]
        if errs:
            raise Stop('ERC errors on the SUB variant: ' + ', '.join(errs))
        fails = [k for k, ok in (('model', all(m['pin_map_parity']['ok'] and m['replay']['ok'] and m['replay_mutation_nand2_B_to_Q1']['fails']
                                            for m in model.values())),
                                 ('frozen_studies precondition', result['frozen_studies']),
                                 ('retired list', result['retired']['check']['ok']),
                                 ('OCT_SELECTED warnings', result['oct_selected_warnings']['ok']),
                                 ('new warning class', not any(r['new_warning_types'] for r in rows)),
                                 ('designators', result['identity']['ok']),
                                 ('pins', result['pins']['ok'])) if not ok]
        result['failed_rows'] = fails
        result['stop'] = None
    except (Stop, fv.Stop, vj.Stop, sc.Stop) as e:
        result['stop'] = str(e)
    fixed_after = {k: sha(k) for k in fixed if not k.startswith('master.net')}
    fixed_after['master.net raw'] = hashlib.sha256(master_path.read_bytes()).hexdigest()
    fixed_after['master.net less date'] = sha_nodate(master_path)
    result['fixed_inputs_unchanged'] = fixed_after == fixed
    (out / 'result.json').write_text(json.dumps(result, indent=1) + '\n')
    print('STOP: ' + result['stop'] if result['stop'] else f'no STOP; failed rows {result.get("failed_rows")}')
    return 1 if result['stop'] or result.get('failed_rows') or not result['fixed_inputs_unchanged'] else 0


if __name__ == '__main__':
    sys.exit(main())
