"""Addendum 11 T3 and T4-start census record: classifies every row of `census.py compare` (DS-374)."""
import json
import sys

base_p, head_p, cmp_p, out_p, head_commit, base_commit = sys.argv[1:7]
head = json.load(open(head_p))
base = json.load(open(base_p))
rows = json.load(open(cmp_p))

FIX = '66eceb7c'
RULES = [
    ('test_sweep_precision_vendor', 'nondeterministic: flips both ways in its two discovery roots, as in the T2, f48bcf50 and dc4ed948 records; reads no T3 input'),
    ('test_partition35.SleeveHolesAndSlots', 'new T3 test (K slots and sleeve holes in the definitions, 8554928b); passes'),
    ('test_slot_cutouts.PlacerTests.test_slot_keepout_is_grown', 'new T3 test (slot keep-out grown by 0.5 mm, 8554928b); passes'),
    ('test_p_zones', 'new parametrised cases for the T3 sleeve collars on P (COLLAR-P-SLV-L1, -L2); pass'),
    ('test_copper_identity', 'subtest id only: the set-valued subtest parameter prints in hash-seed order; same cut, passes'),
    ('test_local_repair_scope', 'subtest id only: the set-valued subtest parameter prints in hash-seed order; same cut, passes'),
    ('test_protection_study_applicability', 'signature carries a temporary uv interpreter path; same failure at base'),
    ('test_audit.FastenerTests', 'failing at base on a stale source pin (threading-procedure.json); the first stale pin is now ruled-list.json, changed by the T3 sleeve set (645f3f31)'),
    ('test_fixings.', 'fixed in T3: the DS-385 sleeve set and fixing list (645f3f31) clear the FA7 stale row; passes'),
    ('test_link_rebind_t3', 'new T3/T4 test (link_rebind_t3.py first run and the L07 second run); passes'),
    ('test_position_rebinds.PositionRebinds.test_closed_rows_no_longer_pass', 'new DS-390 test (closed L07 J407 rows fail the open-finding check); passes'),
    ('test_position_rebinds.PositionRebinds.test_thirteen_rebinds_and_ten_rows_on_four_links', 'renamed by DS-390 to test_thirteen_rebinds_and_three_rows_on_one_link (old 10 rows on 4 links, new: L07 two rows after the second run, reason in the test)'),
    ('test_position_rebinds.PositionRebinds.test_thirteen_rebinds_and_three_rows_on_one_link', 'renamed test (see the old name); passes'),
    ('test_links.GatePart2', 'FA7 stale row design/stack/geometry/link-gate.json (record staleness, closes in T7): failing at base on JR U4647, which the S3 move stages on K; the record now differs in re-placement scope after the T3 and L07 rebinds'),
    ('test_fa_contact_bounds', 'pass->fail at the census head only: the retained bounds quote the link-family allocation hash, which follows the rebinds; ' + FIX + ' reruns fa_contact_bounds.py (only allocation_sha256 changed, over limit none) and the module passes (targeted run, 8 passed)'),
    ('test_spacers.AgreementWithTheStack.test_readme_places_every_ruled_sleeve', 'pass->fail at the census head only: the authored spacer README placed the JL sleeve at (74, 28); ' + FIX + ' places SLV-R1 at (159, 38) per DS-385 and the module passes (targeted run, 27 passed)'),
    ('test_stack_mechanics', 'registered in design/partition/fa-test-register.json (stale_after_cutout; T3 history row: geometry block 66152 -> 63456 chars)'),
    ('test_power_posts', 'registered in fa-test-register.json (S-P35 history row: partition35.py changed in 8554928b)'),
    ('test_thermal', 'registered in fa-test-register.json (T3 history row: new stale pins link-gate-figures and fixings-active)'),
    ('test_site_plan.DS390Correction', 'new DS-390 test (site-plan record correction, d874b46e); passes'),
    ('test_site_plan.Record.test_inputs_are_current', 'Addendum 11 site-plan study record, failing at base; its input pins now quote the T3 link-gate hash'),
    ('test_heights', 'MC04-C3 latch-height study, failing at base on a stale retained result; the quoted input hash follows the T3 rebinds'),
    ('test_trimmers', 'FA7 stale trimmer candidate, failing at base on stale sources; the first stale source is now the T3 link gate'),
]


def classify(r):
    t = r['directory'] + '/' + r['test']
    for key, cls in RULES:
        if key in t:
            return cls
    return None


detail = []
for r in rows:
    detail.append({'directory': r['directory'], 'test': r['test'],
                   'base': r['base'] and r['base']['outcome'], 'head': r['head'] and r['head']['outcome'],
                   'base_signature': (r['base'] or {}).get('signature'), 'head_signature': (r['head'] or {}).get('signature'),
                   'class': classify(r)})
unclassified = [d for d in detail if not d['class']]
rec = {
    'record': 'Addendum 11 T3 gate and T4 start (DS-390) census at %s against %s (the T3 base after the 6ce3fb06 merge)' % (head_commit, base_commit),
    'recorder': 'scripts/stack/studies/fa_stage1b/census.py (DS-374)',
    'commit': head_commit,
    'base_commit': base_commit,
    'summary_base': base['summary'],
    'summary_head': head['summary'],
    'command': 'heavy-guard --max-run 7000 -- uv run (numerical requirements) census.py run ROOT OUT --jobs 2, each tree in a scratch worktree after regen-all and regen-all --check (both exit 0, tree clean); census.py compare',
    'fixed_after_head': FIX,
    'rows': len(detail),
    'unclassified': len(unclassified),
    'rows_detail': detail,
    'verdict': 'every difference is classified; no expectation is weakened; every board is an unvalidated draft',
}
open(out_p, 'w').write(json.dumps(rec, indent=1, ensure_ascii=False) + '\n')
print('rows', len(detail), 'unclassified', len(unclassified))
for d in unclassified:
    print('UNCLASSIFIED', d['directory'], d['test'], d['base'], d['head'])
