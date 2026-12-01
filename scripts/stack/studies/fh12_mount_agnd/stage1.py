"""FH12 mounting pads to AGND (DS-304), stage 1: the variant source with the mounting net as a parameter.

Reads the two variant runs of run_sub.sh (AGND and none) and the D stage 2 record (.circuit-cache/sub-toggle/run and the
.circuit-cache/subv-* tree), and checks:
- Source: with AGND, 248 mounting pins (MP1/MP2 of the 124 FH12 parts) on AGND in the exported netlists, 0 elsewhere,
  and no other pin differs from the D stage 2 netlists; with none, the tree (<prefix>* and sub-master) is byte-identical
  to the D stage 2 tree, and the run records equal the D stage 2 records.
- Nets: verify_variant passes on the AGND run with 62 links, 1,212 positions, 26 pass-throughs; the joint and the retired
  list equal the D stage 2 record. The verifier compares each interface pin to its declaration; this script counts the
  mounting pins it compared.
- ERC: 0 errors on 8 boards; no warning class absent from the D stage 2 ERC; removed warnings listed.
Host python, repository root. Read only. Usage: stage1.py AGND_OUT AGND_PREFIX NONE_OUT NONE_PREFIX OUT.json"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts.schgen.verify_netlist import exported_pin_nets  # noqa: E402

TREE = ROOT / '.circuit-cache'
BEFORE = TREE / 'sub-toggle/run'
BEFORE_PREFIX = 'subv-'
BOARDS = ('osc-core', 'osc-jack-left', 'osc-jack-right', 'osc-control', 'osc-stage-optical', 'osc-octave-1',
          'osc-octave-3', 'osc-octave-5')
MOUNT = re.compile(r'J7\d{5}')
DATE = re.compile(rb'\(date "[^"]*"\)')


def files(prefix):
    out = {}
    for b in BOARDS:
        d = TREE / f'{prefix}{b}'
        out.update({f'<board>{b}/{p.relative_to(d).as_posix()}': p.read_bytes() for p in sorted(d.rglob('*')) if p.is_file()})
    m = TREE / 'sub-master'
    out.update({f'sub-master/{p.relative_to(m).as_posix()}': p.read_bytes() for p in sorted(m.rglob('*')) if p.is_file()})
    return out


def netlists(run):
    return {b: exported_pin_nets((Path(run) / 'netlists' / f'{b}.net').read_text()) for b in BOARDS}


def none_identity(none_out, none_prefix):
    a, b = files(none_prefix), files(BEFORE_PREFIX)
    differ = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    recs = {}
    for name in ('variant-partition.json', 'link-gate-variant.json', 'floorplan-overlay.json', 'board-net-tokens.json',
                 'link-net-allocation-candidate-sub.json'):
        recs[name] = (Path(none_out) / name).read_bytes() == (BEFORE / name).read_bytes()
    def net_text(run, prefix, b):
        # the export names its schematic file, whose directory carries the tree prefix
        return DATE.sub(b'', (Path(run) / 'netlists' / f'{b}.net').read_bytes()).replace(
            f'/.circuit-cache/{prefix}{b}/'.encode(), b'/.circuit-cache/<prefix>' + b.encode() + b'/')
    nets = {b: net_text(none_out, none_prefix, b) == net_text(BEFORE, BEFORE_PREFIX, b) for b in BOARDS}
    def listed(run, prefix):
        rows = [ln.split('  ', 1) for ln in (Path(run) / 'tree.sha256').read_text().splitlines()]
        return {n.replace(prefix, '<prefix>', 1): h for h, n in rows}
    ln, lb = listed(none_out, none_prefix), listed(BEFORE, BEFORE_PREFIX)
    list_differ = sorted(k for k in set(ln) | set(lb) if ln.get(k) != lb.get(k))
    r_none = json.loads((Path(none_out) / 'result.json').read_text())
    r_before = json.loads((BEFORE / 'result.json').read_text())
    res_same = {k: r_none.get(k) == r_before.get(k) for k in set(r_before) | set(r_none)}
    # named differences that do not come from this task: the tracked partition master.net was exported again by
    # regen-all.sh (raw hash; the date-stripped hash is compared), and DS-303 (2) added check1.field_picks after D stage 2
    fx_n, fx_b = dict(r_none['fixed_inputs_sha256']), dict(r_before['fixed_inputs_sha256'])
    explained = {}
    if fx_n.pop('master.net raw') != fx_b.pop('master.net raw') and fx_n == fx_b:
        explained['fixed_inputs_sha256'] = 'master.net raw only (regen-all.sh export); master.net less date equal'
        res_same['fixed_inputs_sha256'] = True
    c1 = dict(r_none['check1'])
    if c1.pop('field_picks', None) is not None and c1 == r_before['check1']:
        explained['check1'] = 'field_picks only (added by DS-303 (2) after D stage 2); every other check1 field equal'
        res_same['check1'] = True
    return {'tree_files': len(a), 'tree_files_before': len(b), 'differing_files': differ,
            'tree_sha256_entries': len(ln), 'tree_sha256_differing_less_prefix': list_differ,
            'records_equal': recs, 'netlists_equal_less_date_and_prefix': nets, 'result_keys_equal': res_same,
            'result_differences_explained': explained,
            'ok': not differ and not list_differ and all(recs.values()) and all(nets.values()) and all(res_same.values())}


def source(agnd_out):
    now, before = netlists(agnd_out), netlists(BEFORE)
    per, nets_on, other_diff = {}, Counter(), []
    for b in BOARDS:
        mp = {k: v for k, v in now[b].items() if MOUNT.fullmatch(k[0]) and k[1] in ('MP1', 'MP2')}
        per[b] = {'mounting_pins': len(mp), 'on_AGND': sum(v == 'AGND' for v in mp.values())}
        nets_on.update(str(v) for v in mp.values())
        mp_before = {k: v for k, v in before[b].items() if MOUNT.fullmatch(k[0]) and k[1] in ('MP1', 'MP2')}
        per[b]['before_unconnected'] = sum(v is None for v in mp_before.values())
        rest_now = {k: v for k, v in now[b].items() if k not in mp}
        rest_before = {k: v for k, v in before[b].items() if k not in mp_before}
        if set(mp) != set(mp_before) or rest_now != rest_before:
            other_diff.append(b)
    total = sum(p['mounting_pins'] for p in per.values())
    on = nets_on.get('AGND', 0)
    return {'per_board': per, 'mounting_pins': total, 'on_AGND': on, 'elsewhere': total - on, 'nets': dict(nets_on),
            'boards_with_another_pin_changed': other_diff,
            'ok': total == 248 and on == 248 and not other_diff}


def nets_row(agnd_out):
    r = json.loads((Path(agnd_out) / 'result.json').read_text())
    b = json.loads((BEFORE / 'result.json').read_text())
    c2 = r.get('check2') or {}
    same = {k: c2.get(k) == b['check2'].get(k) for k in b['check2']}
    rows = {'check2': c2, 'check2_equal_to_D_stage2': same, 'allocation_positions': r.get('allocation', {}).get('positions'),
            'allocation_disagreements': r.get('allocation', {}).get('disagreements'),
            'retired_equal': r.get('retired') == b['retired'], 'stop': r.get('stop'), 'failed_rows': r.get('failed_rows')}
    rows['ok'] = (str(c2.get('status', '')).startswith('PASS') and c2.get('links') == 62 and c2.get('pass_through_nets') == 26
                  and c2.get('joint_sites') == 6 and rows['allocation_positions'] == 1212 and not rows['allocation_disagreements']
                  and all(same.values()) and rows['retired_equal'] and not r.get('stop'))
    return rows


def erc_row(agnd_out):
    def marks(p):
        d = json.loads(Path(p).read_text())
        return [v for sh in d['sheets'] for v in sh['violations']]

    def key(v):
        return json.dumps({'type': v['type'], 'severity': v['severity'], 'description': v['description'],
                           'items': sorted(i['description'] for i in v['items'])}, sort_keys=True)
    rows = {}
    for b in BOARDS:
        now, before = marks(Path(agnd_out) / 'erc' / f'{b}.json'), marks(BEFORE / 'erc' / f'{b}.json')
        kn, kb = Counter(map(key, now)), Counter(map(key, before))
        rows[b] = {'errors': sum(v['severity'] == 'error' for v in now),
                   'warnings': sum(v['severity'] == 'warning' for v in now),
                   'warnings_D_stage2': sum(v['severity'] == 'warning' for v in before),
                   'new_warning_classes': sorted({v['type'] for v in now if v['severity'] == 'warning'}
                                                 - {v['type'] for v in before if v['severity'] == 'warning'}),
                   'added': [json.loads(k) for k in sorted((kn - kb).elements())],
                   'removed': [json.loads(k) for k in sorted((kb - kn).elements())]}
    return {'boards': rows, 'ok': all(r['errors'] == 0 and not r['new_warning_classes'] for r in rows.values())}


def check_py_none():
    """link_recheck/check.py with the mounting net read from the netlists (None: unconnected) reproduces the stored
    stage 3 record: run in the DS-302 scratch tree (.circuit-cache/ds302-repro, the DS-295 inputs) on its run1 extracts,
    with the working check.py copied in; outputs .circuit-cache/mount-agnd/none-check.json and none-mut.json."""
    import hashlib
    h = lambda p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest()  # noqa: E731
    rows = {'link-check-stage3.json': ('.circuit-cache/mount-agnd/none-check.json', 'scripts/stack/studies/link_recheck/link-check-stage3.json'),
            'mutations.json': ('.circuit-cache/mount-agnd/none-mut.json', 'scripts/stack/studies/link_recheck/mutations.json')}
    out = {k: {'reproduced': h(a), 'tracked': h(b)} for k, (a, b) in rows.items()}
    cp = 'scripts/stack/studies/link_recheck/check.py'
    out['check_py'] = {'working': h(cp), 'copied_into_scratch': h('.circuit-cache/ds302-repro/' + cp)}
    out['ok'] = all(v['reproduced'] == v['tracked'] for k, v in out.items() if k != 'check_py') and \
        out['check_py']['working'] == out['check_py']['copied_into_scratch']
    return out


def main(agnd_out, agnd_prefix, none_out, none_prefix, out):
    res = {'test': 'DS-304 stage 1 (FH12 mounting pads to AGND in the variant source)',
           'status': 'unvalidated draft; nothing adopted',
           'runs': {'AGND': [agnd_out, agnd_prefix], 'none': [none_out, none_prefix], 'D_stage2': [str(BEFORE.relative_to(ROOT)), BEFORE_PREFIX]},
           'source_AGND': source(agnd_out), 'source_none': none_identity(none_out, none_prefix),
           'nets': nets_row(agnd_out), 'erc': erc_row(agnd_out), 'check_py_none_mode': check_py_none()}
    res['rows'] = {'Source': res['source_AGND']['ok'] and res['source_none']['ok'],
                   'check.py none mode reproduces the stage 3 record': res['check_py_none_mode']['ok'], 'ERC': res['erc']['ok'], 'Nets': res['nets']['ok']}
    res['ok'] = all(res['rows'].values())
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({'rows': res['rows'], 'mounting': [res['source_AGND']['on_AGND'], res['source_AGND']['elsewhere']],
                      'none_differing': res['source_none']['differing_files'][:5]}))
    return 0 if res['ok'] else 1


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:6]))
