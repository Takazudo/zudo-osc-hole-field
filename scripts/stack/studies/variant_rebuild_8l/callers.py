"""DS-328 step 2: every caller of the plane step (scripts/pcbgen/prepare_source_planes.py, prepare() and the script
entry), classed A (covered by the clean-tree regeneration, output byte-identical), B (rerun now, byte-identical) or
C (NOT RUN, with the reason). Host Python, no oracle: for each class C builder it replays the builder's own input-pin
checks, which run before the plane step, against this tree. Writes callers.json beside this script.
Usage: callers.py GUARD_JSON REPRO_JSON. Unvalidated draft tooling."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent


def digest(p):
    p = ROOT / p
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None


def tracked(p):
    return subprocess.run(['git', 'ls-files', '--error-unmatch', p], cwd=ROOT, capture_output=True).returncode == 0


def tracked_boards():
    out = subprocess.run(['git', 'ls-files', '*.kicad_pcb'], cwd=ROOT, capture_output=True, text=True).stdout.split()
    return {digest(p): p for p in out}


def control():
    rows = {}
    for cfg in ('design/partition/control-ground-feasibility/candidate.json', 'design/partition/control-ground-feasibility/candidate-v4.json'):
        c = json.loads((ROOT / cfg).read_text())
        bad = sorted(n for n, r in c['inputs'].items() if digest(r['path'].removeprefix('/work/')) != r['sha256'])
        rows[cfg] = {'inputs_matching': len(c['inputs']) - len(bad), 'inputs_changed_or_absent': bad}
    return rows


def core():
    d = 'design/partition/core-ground-feasibility/'
    m = json.loads((ROOT / d / 'osc-core.receipt.json').read_text())
    p = json.loads((ROOT / d / 'proposal.json').read_text())
    s = json.loads((ROOT / p['header_stitch_plan']).read_text())
    basis = [k for k in s['source_sha256'] if k.endswith('ground-feasibility-geometry.json')]
    return {'proposal_pin': m['proposal_sha256'] == digest(d + 'proposal.json'),
            'definition_pin': m['definition_sha256'] == digest(d + 'osc-core.json'),
            'main_via_plan_pin': m['main_via_plan_sha256'] == digest(p['main_via_plan']),
            'header_stitch_plan_pin': m['header_stitch_plan_sha256'] == digest(p['header_stitch_plan']),
            'stitch_unresolved': bool(s['unresolved']),
            'native_basis': {b: digest(b) == s['source_sha256'][b] for b in basis}}


def peripheral():
    d = ROOT / 'design/partition/peripheral-ground-feasibility'
    rows = {}
    for m in sorted(d.glob('*.receipt.json')):
        man = json.loads(m.read_text()); bid = man['board_id']
        rows[bid] = {'canonical_pcb_exists': (ROOT / 'boards' / bid / f'{bid}.kicad_pcb').exists(),
                     'definition_pin': man['definition_sha256'] == digest(m.relative_to(ROOT).as_posix().replace('.receipt.json', '.json')),
                     'dependencies_changed_or_absent': sorted(k for k, v in man['source_sha256'].items() if digest(k) != v)}
    return rows


def power(boards):
    rows = {}
    for b in ('osc-jack-left', 'osc-jack-right'):
        s = json.loads((ROOT / f'design/partition/power-candidate/{b}.json').read_text())
        f = json.loads((ROOT / f'design/partition/power-candidate/{b}-parallel-feeds.json').read_text())
        rows[b] = {'replay_checkpoint_sha256': s['checkpoint_board_sha256'], 'replay_checkpoint_tracked': s['checkpoint_board_sha256'] in boards,
                   'parallel_source_sha256': f['board_sha256'], 'parallel_source_tracked': f['board_sha256'] in boards,
                   'checkpoint_paths_named': [a for a in s['reconciliation_command'] if a.endswith('.kicad_pcb')],
                   'checkpoint_paths_present': [a for a in s['reconciliation_command'] if a.endswith('.kicad_pcb') and (ROOT / a).is_file()]}
    return rows


def main(guard_p, repro_p):
    guard = json.loads(Path(guard_p).read_text()); repro = json.loads(Path(repro_p).read_text())
    repro['boards_byte_identical'] = not any(p.endswith('.kicad_pcb') for p in repro['differing'])
    repro['planes_receipts_byte_identical'] = not any(p.endswith('-planes.json') for p in repro['differing'])
    boards = tracked_boards()
    order = ('Before DS-326 the step sorted owned footprints by reference after its save; since a7649204 it writes every '
             'source footprint block back in source order. An output can therefore differ from an older run of the same '
             'caller in footprint order only, never in a footprint block, which both versions require byte-equal to the source.')
    res = {'changed_code': ['scripts/pcbgen/prepare_source_planes.py prepare() (a7649204 and the DS-328 guard)',
                            'scripts/pcbgen/sexpr_canonical.py (new; used only by prepare())'],
           'footprint_order_note': order, 'callers': []}
    add = res['callers'].append
    add({'caller': 'scripts/stack/studies/eight_layer_definitions/stage2_boards.sh (script entry; JR, JL, K)', 'class': 'A',
         'tracked_output': ['boards/osc-jack-right/osc-jack-right.kicad_pcb', 'boards/osc-jack-left/osc-jack-left.kicad_pcb',
                            'boards/osc-core/osc-core.kicad_pcb', 'scripts/stack/studies/eight_layer_definitions/receipts/<board>-planes.json'],
         'evidence': {'reproduce.sh_commit': repro['commit'], 'boards_byte_identical': repro['boards_byte_identical'],
                      'planes_receipts_byte_identical': repro['planes_receipts_byte_identical'],
                      'differing': repro['differing'], 'untracked_new': repro['untracked_new'],
                      'drc_ds287_equal': {b: r['equal_ds287'] for b, r in repro['drc_ds287'].items()}},
         'footprint_order': 'byte-identical boards: source order equals the earlier reference order on all three'})
    for b, src in (('osc-jack-right', 'v8r2'), ('osc-jack-left', 'v8r2'), ('osc-core', 'v8')):
        g = guard[b]
        add({'caller': f'study scratch run (guard_check.sh, script entry) on .circuit-cache/{src}-{b}', 'class': 'B',
             'tracked_output': None, 'output': f'.circuit-cache/guard-{b}/{b}.kicad_pcb', 'output_sha256': g['output_sha256'],
             'evidence': f"byte-identical to the a7649204 step's output ({g['earlier_fixed_step_output_sha256']}): {g['byte_identical']}"})
    add({'caller': 'scripts/pcbgen/prepare_zones_only_check.py via test_prepare_zones_only.sh (oracle regression test)', 'class': 'B',
         'tracked_output': None, 'output': 'test verdict only (temporary directory)', 'evidence': guard['oracle_test']})
    add({'caller': 'scripts/stack/studies/variant_rebuild_8l/r2_check.sh, psf_check.sh, v8_run.sh (study scratch runs)', 'class': 'B',
         'tracked_output': ['r2.json (r2_check.sh)'],
         'evidence': 'r2_check.sh ran the a7649204 step on v8r2 JR and JL (r2.json); psf_check.sh (psf.json) and v8_run.sh '
                     '(K prepare row) are the DS-326 and DS-325 records on v8 K. guard_check.sh reran the hardened step on '
                     'the same inputs (v8r2 JR, v8r2 JL, v8 K): each output byte-identical to the earlier output, so those '
                     'records stand unchanged'})
    add({'caller': 'scripts/pcbgen/build_control_ground_feasibility.py', 'class': 'C', 'tracked_output': None,
         'reason': 'issue-38 disposable P candidate written to a fresh argument path and cache; nothing tracked. Its pinned '
                   'inputs no longer match this tree, so it refuses before the plane step.', 'preconditions': control(),
         'why_unaltered': order})
    add({'caller': 'scripts/pcbgen/build_core_ground_feasibility.py', 'class': 'C', 'tracked_output': None,
         'reason': 'issue-43 disposable K ground prototype at a fresh argument path; nothing tracked. Its pinned inputs no '
                   'longer match this tree (six-layer era), so it refuses before the plane step.', 'preconditions': core(),
         'why_unaltered': order})
    add({'caller': 'scripts/pcbgen/build_peripheral_ground.py', 'class': 'C', 'tracked_output': None,
         'reason': 'disposable O/EL candidates; it refuses whenever a canonical PCB exists or a pinned dependency changed, '
                   'before the plane step.', 'preconditions': peripheral(), 'why_unaltered': order})
    pw = power(boards)
    add({'caller': 'scripts/pcbgen/replay_power_candidate.py', 'class': 'C', 'tracked_output': None,
         'reason': 'issue-38 power replay into a disposable argument path; its checkpoint board (sha256 pinned in '
                   'design/partition/power-candidate/<board>.json) is neither tracked nor present, so it cannot be rerun.',
         'preconditions': pw, 'why_unaltered': order})
    add({'caller': 'scripts/pcbgen/apply_parallel_feeds.py', 'class': 'C', 'tracked_output': None,
         'reason': 'parallel-feed candidate into a fresh argument path and cache; its source board (sha256 pinned in '
                   '<board>-parallel-feeds.json) is neither tracked nor present, so it cannot be rerun.',
         'preconditions': {b: {k: v for k, v in r.items() if k.startswith('parallel')} for b, r in pw.items()}, 'why_unaltered': order})
    add({'caller': 'design/partition/model-history/** (three archived builder sources importing prepare)', 'class': 'C',
         'tracked_output': None, 'reason': 'archived source bytes kept for hash identity (historical_model_test_view.py reads '
                                            'them as bytes); never executed, so they produce no output.', 'why_unaltered': 'not executed'})
    res['tracked_output_in_class_c'] = [c['caller'] for c in res['callers'] if c['class'] == 'C' and c['tracked_output']]
    res['pass'] = (not res['tracked_output_in_class_c'] and repro['boards_byte_identical'] and repro['planes_receipts_byte_identical']
                   and not repro['untracked_new'] and all(r['equal_ds287'] for r in repro['drc_ds287'].values()) and guard['pass'])
    (HERE / 'callers.json').write_text(json.dumps(res, indent=1) + '\n')
    # DS-328 rows into result.json (v8_result.py cannot rerun: the run-2 JR/JL trees took the v8r2 name)
    r2 = json.loads((HERE / 'r2.json').read_text())
    result = json.loads((HERE / 'result.json').read_text())
    result['ds328'] = {
        'brief': 'mc04-v8r2-zone-identities-brief-20261205.md',
        'pins': {'v8r2-osc-jack-right/osc-jack-right.kicad_pcb': 'fb58d7d5d05d87c6286114aeb667807220865bb4b60c125a2d45002287c7dcb6',
                 'v8r2-osc-jack-left/osc-jack-left.kicad_pcb': '4035ce51dee7b0137509ad2d0c3f570afffc549dcfdbc552926b2748c3b108c4',
                 'v8-osc-core/osc-core.kicad_pcb': '2d6ddeaacd1d6c048613113638b78172d5ddea625810867702c25d2828ab87b2'},
        'rows': {'Diff': {b: json.loads((HERE / f'reidentify-{b}.json').read_text())['lines_changed'] for b in ('osc-jack-right', 'osc-jack-left')},
                 'Identities': all(all(r2[b]['identities_generator'].values()) for b in ('osc-jack-right', 'osc-jack-left')),
                 'Plane step': all(r2[b]['prepare'] == 'accepted' and r2[b]['footprints_changed'] == 0
                                   and all(v['islands'] == 1 for v in r2[b]['planes_after_refill'].values()) for b in ('osc-jack-right', 'osc-jack-left')),
                 'DRC': all(r2[b]['drc']['equal_to_v8_ds287'] and r2[b]['drc']['parity'] == 0 for b in ('osc-jack-right', 'osc-jack-left')),
                 'Transform': r2['transform_reproduces'],
                 'Callers': res['pass'],
                 'Guard (review note 1)': guard['pass']},
        'reproducibility': repro['row'],
        'unconnected_note': 'every board reports 499 unconnected items, a report cap; parity and per-type counts carry the DRC rows'}
    (HERE / 'result.json').write_text(json.dumps(result, indent=1) + '\n')
    print(json.dumps({'pass': res['pass'], 'classes': [(c['class'], c['caller'][:60]) for c in res['callers']]}, indent=1))
    sys.exit(0 if res['pass'] else 1)


if __name__ == '__main__':
    main(*sys.argv[1:3])
