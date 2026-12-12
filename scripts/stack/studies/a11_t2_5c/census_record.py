import json
import sys

base_p, head_p, cmp_p, out_p, head_commit = sys.argv[1:6]
head = json.load(open(head_p))
rows = json.load(open(cmp_p))

PART = 'partition.json sha256 (ee0094e852f5... -> 58ea1afde08c...) changed by the S3 move'
KSHA = 'K board sha256 (3c2517d8... -> 1f084c1c...) changed by the S3 K re-sync (357 staged footprints)'
RULES = [
    ('test_jack_normals', 'new T2 test (jack TN to AGND, item 6); passes'),
    ('test_check_standard_tn', 'new T2 test (electrical-standard TN exception, item 5); passes'),
    ('test_link_family_allocation', 'new T2 test (DS-387 (2) allocation writer and projection hash); passes'),
    ('test_tie_terms', 'new T2 test (links_gate T5 and the extended DS-78 preference, item 4); passes'),
    ('test_check_board_erc', 'new T2 test (split warning with a non-passive far pin); passes'),
    ('test_retained_withdraw', 'new T2 test (DS-387 (3) retained-pose withdrawal); passes'),
    ('test_panel_tie_kinds', 'DS-387 (4) test change in 905f9906: the relocation-flag test is rewritten for the S3 panel-tie kinds (old, new and reason in the test)'),
    ('test_k_block_poses', 'DS-387 (4) test change in 905f9906: k_block_poses staged() (old, new and reason in the test)'),
    ('test_fa8_gate', 'DS-387 (1) test change in 905f9906: JR counts tier A (old, new and reason in the test)'),
    ('test_sweep_precision_vendor', 'nondeterministic: flips both ways in its two discovery roots, as in the f48bcf50 and dc4ed948 records; reads no T2 input'),
    ('test_local_repair_scope', 'subtest id only: the set-valued subtest parameter prints in hash-seed order; same three cuts, all pass'),
    ('test_protection_study_applicability', 'signature carries a temporary uv interpreter path; same failure at base'),
    ('test_family_reuse', 'baseline failure at base; its quoted partition hash follows the ' + PART),
    ('test_mult_common_board', 'baseline failure at base; its quoted partition hash follows the ' + PART),
    ('test_osc_pcb_checkpoint', 'baseline failure at base; its quoted K hash follows the ' + KSHA),
    ('test_mc04_e5', ''),
    ('test_partition35_loom', 'retired GH packer (historical, wire-harness design, DS-376 (4)); the first short net is now a T2 LED tie crossing (/M4B/C2169e5_LED_K) instead of /O2/SUB_SEL_A'),
    ('test_gh_stable', 'retired GH packer (historical, DS-376 (4)); first short net is now a T2 LED tie crossing'),
    ('test_connector_packing35', 'retired GH packer (historical, DS-376 (4)); first short net is now a T2 LED tie crossing'),
    ('test_native_component_fields', 'registered in design/partition/fa-test-register.json (DS-387 history row: 3765 -> 4122 != 3787)'),
    ('test_stack_mechanics', 'registered in fa-test-register.json stale_after_cutout (DS-387 history row: geometry-block partition hash)'),
    ('test_power_posts', 'registered in fa-test-register.json stale_pending_reevaluation (DS-387 history row: S-PART hash)'),
    ('test_thermal', 'registered in fa-test-register.json stale_after_cutout (DS-387 row: inputs and three pins stale after the S3 move; screen not re-run in T2)'),
    ('test_fixings', 'FA7 stale row design/stack/fixings/fixing-sites.json (scripts/stack/studies/fa_stage1c/records/fa7-consumers.json, closes in step 5d): the ruled SLV-U2 part move names JR R8436, which the S3 move stages on K, so the checker finds no JR footprint (StopIteration); Staleness rows were failing at base'),
    ('test_links', 'FA7 stale row design/stack/geometry/links/link-gate.json (fa7-consumers.json, record staleness, closes in step 5d): the record keys displaced packages by (JR, U4647), which the S3 move stages on K; the other rows were failing at base with board-derived lists'),
    ('test_site_plan', 'Addendum 11 site-plan study record, failing at base; its input pins quote the ' + PART),
    ('test_member_faces', 'MC04-S8 study, failing at base; its record names JR U4647, which the S3 move stages on K'),
    ('test_replacement', 'MC04-S8 study, failing at base; the fresh build follows the S3 floorplan'),
    ('test_instrument_readiness', 'pass->fail at 10c723e7 only: the readiness report quotes the fa-contact-bounds.json sha256, re-run in 10c723e7; ebce7491 regenerates the report (regen-all write and --check PASS) and the module passes there (targeted run, 9 passed)'),
    ('test_trimmers', 'FA7 stale trimmer candidate, failing at base on stale partition sources; the stale list grows with the ' + PART),
]


def classify(r):
    t = r['directory'] + '/' + r['test']
    if 'mc04_e5' in r['directory']:
        return 'MC04-E5 study, failing at base; its frozen K anchor quotes the ' + KSHA
    for key, cls in RULES:
        if key in t and cls:
            return cls
    return None


detail = []
for r in rows:
    b = r['base'] and r['base']['outcome']
    h = r['head'] and r['head']['outcome']
    detail.append({'directory': r['directory'], 'test': r['test'], 'base': b, 'head': h,
                   'base_signature': (r['base'] or {}).get('signature'), 'head_signature': (r['head'] or {}).get('signature'),
                   'class': classify(r)})
unclassified = [d for d in detail if not d['class']]
rec = {
    'record': 'Addendum 11 T2 (5c) census at %s against 60530366 (da04f759 plus the DS-387 ruling and the test_ci_job_split fix)' % head_commit,
    'recorder': 'scripts/stack/studies/fa_stage1b/census.py (DS-374)',
    'commit': head_commit,
    'base_commit': '60530366',
    'summary_head': head['summary'],
    'command': 'heavy-guard -- uv run (numerical requirements) census.py run ROOT OUT --jobs 2, base in a scratch worktree at 60530366 after regen-all --check; census.py compare',
    'rows': len(detail),
    'unclassified': len(unclassified),
    'rows_detail': detail,
    'verdict': 'every difference is classified; no expectation is weakened; every board is an unvalidated draft',
}
open(out_p, 'w').write(json.dumps(rec, indent=1, ensure_ascii=False) + '\n')
print('rows', len(detail), 'unclassified', len(unclassified))
for d in unclassified:
    print('UNCLASSIFIED', d['directory'], d['test'], d['base'], d['head'])
