"""DS-364 (2): one table of every reader of design/partition/partition.json and floorplan-candidate.json, with its
class (live, GH-side or study) and its expected change at FA steps 5 and 6; plus the pinned-tree group of the census.

  python3 scripts/stack/studies/fa_stage1b/reader_table.py CENSUS.json OUT.json
"""
import json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
STUDY = ('scripts/stack/studies/', 'circuit/routing/', 'design/architecture-278/implementation/', 'design/partition/model-history/',
         'scripts/architecture278/implementation/', 'design/architecture-278/')
GH = ('scripts/pcbgen/', 'scripts/checks/foil_collar', 'scripts/checks/gh_', 'scripts/checks/partition35_loom',
      'scripts/checks/connector_packing35', 'scripts/checks/partition35_drawing')
LIVE_NOTE = {
    'scripts/stack/geometry/': 'refreshed through generate.py, check.py, links.py and links_gate.py (DS-364 (a)); digest only at steps 2 and 3',
    'scripts/stack/fixings/': 'refreshed through fixings.py; digest only at steps 2 and 3',
    'scripts/stack/mechanics/': 'stackups pins refreshed through refresh_pins (S-PART, S-GEOM) and --refresh-geometry',
    'scripts/stack/thermal/': 'refreshed through extract_inputs.py and thermal_readme.py; SUB parts change its figures',
    'scripts/stack/trimmers/': 'refreshed through generate.py; digest only at steps 2 and 3',
    'scripts/stack/link_electrical/': 'fa_contact_bounds reads the allocation from link-family.json; link ratios read the link gate projection',
    'scripts/stack/power_posts/': 'joint-design registered stale until re-evaluated against the new K, P and EL geometry (DS-362 (3))',
}
GEOM = re.compile(r"outline|supports_mm|reserves|board_bulk_reserve|'supports'|\"supports\"|K_service|holes")


def classify(path):
    if path.startswith(STUDY):
        return 'study'
    name = Path(path).name.lower()
    if path.startswith(GH) or name.startswith(('gh_', 'test_gh_')) or '_gh_' in name:
        return 'GH-side'
    return 'live'


OVERRIDE = {
    'scripts/pcbgen/foil_collar_geometry.py': 'COLLAR-K-SUP-1 moves with K-SUP-1 to (15.5, 121) (DS-361, DS-364); other collars unchanged',
    'scripts/pcbgen/test_foil_collar_geometry.py': 'its single COLLAR-K-SUP-1 expectation follows the hole to (15.5, 121) in the step 6 commit',
    'scripts/checks/partition35_mechanical.py': 'GH-header terms report-only under flat-link; outline, support and hole terms keep gating (DS-363)',
}


def expected(path, text, cls):
    if path in OVERRIDE:
        return {'step5': 'digest of partition.json only', 'step6': OVERRIDE[path]}
    geom = bool(GEOM.search(text))
    if cls == 'study':
        return {'step5': 'none expected: study evidence keeps its pin; a stale pin is registered, not refreshed',
                'step6': 'as step 5'}
    if cls == 'GH-side':
        return {'step5': 'digest of partition.json only; GH sections are retained byte-equal (DS-363)',
                'step6': 'digest only; GH-header mechanical terms are report-only under flat-link (DS-363)'}
    return {'step5': ('values that read boards.P outline or the EL reserves may change (P tabs and notch, EL cut to 214.5); '
                      'refresh through its generator, each changed value listed' if geom else
                      'digest of partition.json only; refresh through its generator'),
            'step6': ('values that read boards.K outline, supports or holes may change (K cut-out, K-SUP-1 and COLLAR-K-SUP-1 '
                      'at (15.5, 121)); refresh through its generator, each changed value listed' if geom else
                      'digest of partition.json only; refresh through its generator')}


def main(census, out):
    files = subprocess.check_output(['git', 'grep', '-l', '-e', 'partition/partition.json', '-e', 'floorplan-candidate.json',
                                     '-e', "'partition.json'", '--', '*.py', '*.sh', '*.js', '*.mjs'], cwd=ROOT, text=True).split()
    rows = []
    for f in sorted(files):
        if f.startswith('circuit/orchestration/'):
            continue
        text = (ROOT / f).read_text(errors='replace')
        cls = classify(f)
        reads = sorted({k for k in ('partition.json', 'floorplan-candidate.json') if k in text})
        note = next((v for k, v in LIVE_NOTE.items() if f.startswith(k)), '')
        rows.append({'path': f, 'reads': reads, 'class': cls, 'test': Path(f).name.startswith('test_'), 'note': note,
                     **expected(f, text, cls)})
    c = json.loads(Path(census).read_text())
    pinned = []
    for d, res in c['results'].get('pinned_current_tree', {}).items():
        for t, r in (res.get('tests', res) if isinstance(res, dict) else {}).items():
            if isinstance(r, dict) and r.get('outcome') in ('error', 'fail'):
                pinned.append({'directory': d, 'test': t, 'outcome': r['outcome'], 'signature': r.get('signature', '')})
    summary = {k: sum(r['class'] == k for r in rows) for k in ('live', 'GH-side', 'study')}
    doc = {'record': 'DS-364 (2) reader table of partition.json and floorplan-candidate.json, before FA step 5',
           'status': 'unvalidated draft; nothing adopted; #318 HOLD', 'generator': 'scripts/stack/studies/fa_stage1b/reader_table.py',
           'classes': {'live': 'feeds a current output, board, definition or gate; refreshed through its generator',
                       'GH-side': 'reads the GH harness or retained GH PCB evidence; registered superseded, keeps its pin',
                       'study': 'historical study or pilot evidence; keeps its pin; registered stale when it fails'},
           'method': 'class by path (study folders; pcbgen GH evidence and GH-named checks; the rest live); expected change by '
                     'whether the reader names outline, supports, reserves, bulk reserve or holes; a heuristic table, each '
                     'row confirmed by the census repeat after steps 5 and 6',
           'summary': summary, 'readers': rows,
           'pinned_current_tree': {'what': 'modules pinned in scripts/checks/frozen-studies.json, run in the current tree by the census; '
                                           'their gate is the replay at the pinned commit, which FA does not change',
                                   'counts': {'error': sum(p['outcome'] == 'error' for p in pinned), 'fail': sum(p['outcome'] == 'fail' for p in pinned)},
                                   'expected_change_step5_step6': 'none beyond source digests: frozen replays read their pinned commit; '
                                                                  'a current-tree signature that embeds a digest of partition.json changes text only',
                                   'rows': pinned}}
    Path(out).write_text(json.dumps(doc, indent=1, ensure_ascii=False) + '\n')
    print(summary, doc['pinned_current_tree']['counts'])


if __name__ == '__main__':
    main(*sys.argv[1:3])
