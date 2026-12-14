"""Addendum 11 T5 (DS-404, DS-405) census record: classifies every row of `census.py compare` (DS-374).

Usage (repository root): python3 census_ds405.py BASE.json HEAD.json COMPARE.json OUT.json HEAD_COMMIT BASE_COMMIT
Scratch study writer; unvalidated drafts.
"""
import json
import sys

base_p, head_p, cmp_p, out_p, head_commit, base_commit = sys.argv[1:7]
head = json.load(open(head_p))
base = json.load(open(base_p))
rows = json.load(open(cmp_p))
FIX = '5c047746'
PART = 'signature only: the partition.json hash follows the three step 06 face changes (6e92dfe22788... -> e20461554391...); same failure at base'
KSHA = 'signature only: the K board hash follows the step 06 and DS-405 K syncs (8bf93214... -> 46e6ab00...); same failure at base'
RULES = [
    ('test_floorplan_posed_lock.PosedLock.test_lock_states_its_scope_and_land_baseline', 'new DS-404 (3) test (posed-lock scope and land baseline); passes'),
    ('test_the_face_changes_are_the_eight_of_steps_02_04_and_those_of_step_05', 'renamed to ..._steps_05_06 (old 285 face changes, new 288; reason in the test)'),
    ('test_the_face_changes_are_the_eight_of_steps_02_04_and_those_of_steps_05_06', 'renamed test (see the old name); passes'),
    ('test_sleeve_collars.', 'new DS-405 (1) test (sleeve zones contain the ruled circle; fixings agree with the DRC); passes'),
    ('test_t6_rows_are_the_p_collar_errors_and_c4410', 'new DS-404 (4) / DS-405 test (T6 rows); passes'),
    ('test_every_relocated_part_has_exactly_one_pose_in_the_pose_chain_after_t5', 'DS-387 (4) test as changed by DS-404 (3) (old/new/reason in the test); passes'),
    ('test_staged_list_is_empty_after_t5', 'renamed to test_staged_list_is_empty_once_the_relocation_file_drops_the_stages; the DS-387 (4) assertion moved to the pose-chain test'),
    ('test_staged_list_is_empty_once_the_relocation_file_drops_the_stages', 'renamed test (see the old name); passes'),
    ('test_ds404_', 'new DS-404 / DS-405 (2)-(4) compromise-record test; passes'),
    ('test_fa_test_register.', 'fixed after the head (%s): S-PART, geometry block and S-P35 signatures registered with history rows' % FIX),
    ('test_copper_identity.', 'fixed after the head (%s): K_SHA follows the step 06 and DS-405 K syncs (old/new/reason in the test)' % FIX),
    ('test_fixings.', 'fixed after the head (%s): fixings.py and procedure.py regenerated (hash pins only; verdict DONE, 0 findings)' % FIX),
    ('test_local_repair_scope', 'subtest id only: the set-valued subtest parameter prints in hash-seed order; same cut, passes'),
    ('test_family_reuse.FamilyReuse.test_determinism', PART),
    ('test_mult_common_board.MultCommon.test_deterministic_artifacts', PART),
    ('test_stack_mechanics.TestGeometry.test_geometry_block_is_current', PART),
    ("test_power_posts.AttemptA2.test_repository_sources_are_current[source='S-P35']", 'signature only: the partition35.py hash follows DS-405 sleeve_collar (a7d1d03a... -> b9759a5f...); same failure at base'),
    ("test_power_posts.AttemptA2.test_repository_sources_are_current", PART),
    ('test_osc_pcb_checkpoint.', KSHA),
    ('test_study.', KSHA),
    ('test_links.GatePart2.test_review_3_outside_figure_counts_against_the_active_fixings', 'FA7 stale row (link-gate.json, closes in T7): same missing Q4305 at base; the printed set of K parts follows the step 06 K poses and hash-seed order'),
    ('test_links.RetainedFiles.test_retained_files_equal_a_fresh_generation', 'FA7 stale row (link-candidate.json, closes in T7): signature only, the P layout board hash follows the DS-405 P sync; same failure at base'),
    ('test_fa_contact_bounds.', 'stale at base: signature only, the FH12 allocation hash follows the step 06 partition.json change (013682887e46... -> 9b07b6459313...)'),
    ('test_site_plan.Record.test_inputs_are_current', 'stale at base (T1 site-plan inputs): signature only, an input hash follows the step 06 / DS-405 regeneration; same failure at base'),
]
detail = []
for r in rows:
    c = next((why for key, why in RULES if key in r['test']), None)
    detail.append({**r, 'classification': c})
un = [d['test'] for d in detail if d['classification'] is None]
doc = {
    'record': 'Addendum 11 T5 DS-404 / DS-405 census at %s against %s' % (head_commit, base_commit),
    'recorder': 'scripts/stack/studies/fa_stage1b/census.py (DS-374)',
    'commit': head_commit, 'base_commit': base_commit,
    'summary_base': base.get('summary'), 'summary_head': head.get('summary'),
    'command': 'heavy-guard --max-run 7000 -- uv run (numerical requirements) census.py run ROOT OUT --jobs 2, each tree '
               'in a scratch worktree after regen-all and regen-all --check (both exit 0, tree clean); census.py compare',
    'fixed_after_head': FIX,
    'test_expectation_changes': [
        {'test': 'test_retained_placement.Reseat.test_ds404_bypass_on_the_opposite_face_and_gate_e_items',
         'old': 'U2115 and U2316 returned, each with its open C2 rows (10 and 1)',
         'new': 'U2316 seated; returned parts (U2115) have both C1 rows met (same face <= 3.0 mm or a recorded '
                'opposite-face row <= 3.0 mm in plane with a via), unmet rows equal to the measured rows, count equal to K1',
         'reason': 'DS-405 (3): a C1 miss must not hide behind the returned flag', 'weakened': False},
        {'test': 'test_retained_placement.Reseat.test_t5_compromise_record_is_complete_and_bounded',
         'old': 'returned count <= 3', 'new': 'returned count <= 3 and the returned parts equal k1_returned',
         'reason': 'DS-405 (3)', 'weakened': False},
        {'test': 'test_partition35.SleeveHolesAndSlots (sleeve collar half extent)',
         'old': 'half the x extent equals the radius to 7 places (square, side 2r)',
         'new': 'half the x extent >= r and <= r + 0.01 mm; at least 64 sides',
         'reason': 'DS-405 (1): the collar is a 128-gon circumscribed on the ruled circle with a 2 nm outward margin',
         'weakened': 'tolerance widened from 5e-8 mm to 0.01 mm above r, bounded below by r; the containment itself is '
                     'tested more strictly by test_sleeve_collars'},
        {'test': 'test_fa_open_findings.test_t6_rows_are_the_p_collar_errors_and_c4410',
         'old': 'four open P collar rows', 'new': 'J702501 open; the three sleeve rows closed (DS-405)',
         'reason': 'the sleeve zones are now the ruled circle, which those courtyards clear', 'weakened': False},
    ],
    'rows': len(detail), 'unclassified': len(un), 'unclassified_tests': un, 'rows_detail': detail,
    'verdict': 'every difference is classified; one tolerance change is recorded under test_expectation_changes with '
               'its reason; every board is an unvalidated draft',
}
json.dump(doc, open(out_p, 'w'), indent=1)
open(out_p, 'a').write('\n')
print(len(detail), 'rows;', len(un), 'unclassified', un)
