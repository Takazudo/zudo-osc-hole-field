"""CLT socket pad shortening (DS-308), stage 0, no edits: the "before" figures from the current footprint, the build
chain of the EL variant copies and the tabbed P copy with their hash lists, the owner-bundle file for the deviation
record, whether a coupon source exists, and the EL rule state. Host python, repository root. Read only.
Usage: stage0.py OUT.json"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
FP = ROOT / 'footprints/kicad/zudo-osc-hole-field.pretty/Samtec_CLT-104-02-xx-D-BE_2x04_P2.00mm_BottomEntry.kicad_mod'
CACHE = ROOT / '.circuit-cache'
BUNDLE = ROOT / '.claude/skills/component-samtec-clt-104-02-l-d-be-k-tr'
BEFORE = {'pad_npth_side_edge': 1.56, 'pad_outer_edge': 2.96, 'pad_length_across': 1.40, 'pad_centre': 2.26,
          'pad_width_along': 0.89, 'outer_span': 5.92, 'npth_diameter': 0.86, 'npth_centre': 1.000,
          'pad_to_own_npth_nominal': 0.130, 'pad_to_own_npth_hole_plus_0_05': 0.105}
LISTS = {
    'eljs4 (EL and tabbed P with the joint parts; run_s4.sh -> place_joint.py)': ('scripts/stack/studies/el_joint_parts/stage4-tree.sha256', CACHE),
    'eljcut (EL reserves cut; run_cut.sh -> cut_reserve.py)': ('scripts/stack/studies/el_joint_parts/ds301-cut-tree.sha256', CACHE),
    'subs3 (D stage 3 K and P; run_sub_s3.sh)': ('scripts/stack/studies/sub_toggle_variant/stage3-tree.sha256', CACHE),
    'mount-agnd (mnta/mntb/mntr*/mntp; run_mount.sh)': ('scripts/stack/studies/fh12_mount_agnd/mount-agnd-boards.sha256', CACHE),
    'fh12s3 durable (stage 3 boards; K, JL, JR, EL, O1, O3, O5)': ('/mnt/project-files/osc-fh12-variant/stage3/boards.sha256',
                                                                   Path('/mnt/project-files/osc-fh12-variant/stage3/boards')),
}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def footprint():
    t = FP.read_text()
    pads = [(int(n), float(x), float(y), float(w), float(h)) for n, x, y, w, h in
            re.findall(r'\(pad "(\d+)" smd rect \(at ([\d.\-]+) ([\d.\-]+)\) \(size ([\d.]+) ([\d.]+)\)', t)]
    holes = [(float(x), float(y), float(d)) for x, y, d in
             re.findall(r'\(pad "" np_thru_hole circle \(at ([\d.\-]+) ([\d.\-]+)\) \(size ([\d.]+) [\d.]+\)', t)]
    inner = {round(abs(y) - h / 2, 4) for _, _, y, _, h in pads}
    outer = {round(abs(y) + h / 2, 4) for _, _, y, _, h in pads}
    gaps = []
    for n, x, y, w, h in pads:
        own = min(holes, key=lambda o: (o[0] - x) ** 2 + (o[1] - y) ** 2)
        gaps.append(round(abs(y) - h / 2 - abs(own[1]) - own[2] / 2, 4))
    got = {'pads': len(pads), 'npth': len(holes), 'pad_size': sorted({(w, h) for *_, w, h in pads}),
           'pad_centre': sorted({abs(y) for _, _, y, _, _ in pads}), 'pad_npth_side_edge': sorted(inner),
           'pad_outer_edge': sorted(outer), 'outer_span': sorted({2 * o for o in outer}),
           'npth_diameter': sorted({d for *_, d in holes}), 'npth_centre': sorted({abs(y) for _, y, _ in holes}),
           'pad_to_own_npth': sorted(set(gaps)),
           'pad_to_own_npth_hole_plus_0_05': sorted({round(g - 0.025, 4) for g in gaps})}
    match = (got['pads'] == 8 and got['npth'] == 8 and got['pad_size'] == [(0.89, 1.4)] and got['pad_centre'] == [2.26]
             and got['pad_npth_side_edge'] == [1.56] and got['pad_outer_edge'] == [2.96] and got['outer_span'] == [5.92]
             and got['npth_diameter'] == [0.86] and got['npth_centre'] == [1.0] and got['pad_to_own_npth'] == [0.13]
             and got['pad_to_own_npth_hole_plus_0_05'] == [0.105])
    return {'file': str(FP.relative_to(ROOT)), 'sha256': sha(FP), 'read': got, 'brief_before': BEFORE, 'matches_before': match}


def lists():
    out = {}
    for name, (lst, base) in LISTS.items():
        p = Path(lst) if lst.startswith('/') else ROOT / lst
        rows = [ln.split('  ', 1) for ln in p.read_text().splitlines() if ln.strip()]
        bad = [f for h, f in rows if not (base / f).is_file() or sha(base / f) != h]
        out[name] = {'list': lst, 'list_sha256': sha(p), 'entries': len(rows), 'differing_or_missing': bad,
                     'boards': sorted({f.split('/')[0] for _, f in rows if f.endswith('.kicad_pcb')}), 'ok': not bad}
    return out


def socket_boards():
    """Cache board copies that carry the socket footprint (by text)."""
    name = 'Samtec_CLT-104-02-xx-D-BE_2x04_P2.00mm_BottomEntry'
    rows = []
    for p in sorted(CACHE.glob('*/*.kicad_pcb')):
        n = p.read_text(errors='replace').count(f'(footprint "zudo-osc-hole-field:{name}"')
        if n:
            rows.append({'board': str(p.relative_to(ROOT)), 'sockets': n, 'sha256': sha(p),
                         'kicad_dru': p.with_suffix('.kicad_dru').is_file()})
    return rows


def el_rules():
    out = {}
    for d in ('eljs4-osc-stage-optical', 'eljcut-osc-stage-optical', 'mntp-osc-stage-optical'):
        pro = json.loads((CACHE / d / 'osc-stage-optical.kicad_pro').read_text())
        r = pro['board']['design_settings']['rules']
        out[d] = {'kicad_dru_present': (CACHE / d / 'osc-stage-optical.kicad_dru').is_file(),
                  'min_hole_clearance': r.get('min_hole_clearance'), 'min_hole_to_hole': r.get('min_hole_to_hole'),
                  'min_clearance': r.get('min_clearance')}
    return out


def bundle():
    inter = json.loads((BUNDLE / 'interactions.json').read_text())
    return {'dir': str(BUNDLE.relative_to(ROOT)), 'files': sorted(p.name for p in BUNDLE.iterdir()),
            'deviation_record_file': 'interactions.json',
            'reason': ('the contract requires interaction_id, record_ids, fact_ids, conditions and verdict and allows further '
                       'keys; a new interaction on rec-clt-104-02-l-d-be-k-tr citing fact-clt-104-be-land-be carries the '
                       'deviation without touching facts.json, sources.json or pin-map.json; routing.json holds only '
                       'routing cases. manifest.json must list the new interaction ID (record/interaction parity)'),
            'interactions_now': [i['interaction_id'] for i in inter['interactions']]}


def coupon():
    tracked = subprocess.run(['git', 'ls-files'], cwd=ROOT, capture_output=True, text=True).stdout.split()
    hits = [f for f in tracked if re.search(r'coupon', f, re.I) and re.search(r'clt|samtec|el.?joint|socket', f, re.I)]
    boards = [f for f in tracked if f.endswith(('.kicad_pcb', '.kicad_sch')) and 'coupon' in f.lower()]
    clt = [f for f in boards if 'Samtec_CLT-104' in (ROOT / f).read_text(errors='replace')]
    return {'tracked_clt_coupon_files': hits, 'tracked_coupon_board_sources': boards,
            'coupon_boards_with_clt_footprint': clt, 'exists': bool(hits or clt),
            'note': 'design/architecture-278/.../gh4-coupon-jlc-candidate is a JST GH coupon package, not the EL joint; '
                    'scripts/stack/mechanics/stack_mechanics.py renders a coupon plan section from data, not a board'}


def main(out):
    res = {'test': 'DS-308 stage 0 (CLT socket pad shortening), no edits', 'status': 'unvalidated draft; read only',
           'footprint_before': footprint(), 'hash_lists': lists(), 'socket_boards_in_cache': socket_boards(),
           'el_rules': el_rules(), 'bundle': bundle(), 'coupon': coupon(),
           'lock_sha256': sha(ROOT / 'design/grid/placements.lock.json'),
           'build_chain': [
               'run_joint.sh (variant_joint.py): EL joint variant schematics .circuit-cache/eljv-<id>/ and netlists .circuit-cache/el-joint/run/netlists',
               'run_s4.sh -> place_joint.py: sockets J60101..J60601 from the footprint library onto the stage 3 EL board '
               '(.circuit-cache/fh12s3-osc-stage-optical) -> .circuit-cache/eljs4-osc-stage-optical; TW stackers onto the stage 3 P '
               'board -> .circuit-cache/eljs4-osc-control (tabbed P); list stage4-tree.sha256 (writes tracked result-stage4.json)',
               'run_cut.sh -> cut_reserve.py: .circuit-cache/eljs4-osc-stage-optical -> .circuit-cache/eljcut-osc-stage-optical; '
               'list ds301-cut-tree.sha256 (writes tracked result-ds301-cut.json)',
               'run_sub.sh / run_sub_s3.sh: EL board not rebuilt (schematics only); P from eljs4-osc-control -> subs3-osc-control',
               'run_mount.sh: .circuit-cache/eljcut-osc-stage-optical copied to .circuit-cache/mntp-osc-stage-optical beside the '
               'AGND EL schematic (parity only); list mount-agnd-boards.sha256']}
    res['unlike_the_brief'] = [
        'No EL board copy has a .kicad_dru, and no variant rule step writes one for EL (fh12_variant/rules_s3.py writes '
        'the FH12 boards only; EL carries no FH12). The EL hole clearance is min_hole_clearance 0.25 in the .kicad_pro '
        'board rules. The scoped rule therefore needs a new rule step under scripts/stack/studies/clt_pad_trim/.',
        'run_s4.sh and run_cut.sh rewrite tracked results (result-stage4.json, result-ds301-cut.json); a rebuild through '
        'them would change tracked files outside the expected set, so the rebuild drives their tracked oracle scripts '
        '(place_joint.py, cut_reserve.py) from a runner under clt_pad_trim/ into new cache copies.']
    res['ok'] = res['footprint_before']['matches_before'] and all(v['ok'] for v in res['hash_lists'].values())
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({'matches_before': res['footprint_before']['matches_before'],
                      'lists_ok': {k[:12]: v['ok'] for k, v in res['hash_lists'].items()},
                      'socket_boards': [(r['board'], r['sockets']) for r in res['socket_boards_in_cache']],
                      'el_rules': res['el_rules'], 'coupon': res['coupon']['exists']}))
    return 0 if res['ok'] else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
