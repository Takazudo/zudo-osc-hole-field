"""Tests of the ruled fixing list (ST-08 a2 part 1): a fresh run equals the retained files, the ruled list passes
the screens, and the checker fails on planted findings. No network and no KiCad."""
import copy
import itertools
import json
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fixings as fx  # noqa: E402
import fixings_check  # noqa: E402
import fixings_readme  # noqa: E402


def setUpModule():
    global DOC, INP, RETAINED
    DOC, INP = fx.generate()
    RETAINED = json.loads(fx.SITES_JSON.read_text())


def by_id(doc, fid):
    return next(f for f in doc['fixings'] if f['id'] == fid)


def with_moves(doc):
    # DS-406: the EL re-seat (DS-403 (b)) emptied SLV-L2's part moves; the planted move findings use the first fixing that
    # still lists one (POWER-JR-AGND3, C4410 on K).
    return next(f for f in doc['fixings'] if f.get('part_moves'))


def rules(errs):
    return sorted({e[0] for e in errs})


class Staleness(unittest.TestCase):
    def test_regenerated_json_equals_the_retained_file(self):
        self.assertEqual(fx.render(DOC), fx.SITES_JSON.read_text(), 'stale; regenerate with: ' + fx.REGEN)

    def test_regenerated_readme_equals_the_retained_file(self):
        self.assertEqual(fixings_readme.render(DOC), fx.README.read_text(), 'stale; regenerate with: ' + fx.REGEN)

    def test_pins_cover_rows_sections_and_objects_not_whole_campaign_files(self):
        pins = RETAINED['provenance']['pins']
        self.assertEqual(sorted(pins['decision_rows_sha256']), sorted(fx.PINNED_ROWS))
        self.assertNotIn('MISSING', pins['decision_rows_sha256'].values())
        self.assertNotIn('MISSING', pins['review_sections_sha256'].values())
        self.assertFalse([p for p in pins['files_sha256'] if p.startswith(fx.CAMPAIGN) or p.endswith('README.md')])
        self.assertIn(fx.CANDIDATE + ' candidate.planes', pins['objects_sha256'])


class RuledList(unittest.TestCase):
    def test_the_ruled_list_passes_the_checker(self):
        # Addendum 11 T3 (DS-385, DS-389): SLV-U1 is retired and SLV-R1 (159, 38) replaces it. Old expectation: one
        # site finding 'SLV-U1: board edge of K within 3.80 mm'; new: no site finding, and SLV-R1 keeps its true
        # verdict until the T4 move of U8103, five parts with no free position and no deciding ruling (NEEDS_DESIGN).
        # Addendum 11 T4 JL moves chain step 3 (DS-385, DS-395 (1)). Old value: the five parts above. New value: U215 on
        # K only. Reason: the step 3 re-seat moves U8103, C8117, R8105, R8106 (and D8223) off the SLV-R1 keep-out on JL,
        # so the checker shows 0 findings on JL; U215 joins the T5 K re-seat list under K1 and keeps its finding.
        # Addendum 11 T5 (DS-401 (4), DS-403). Old value: U215 on K and verdict NEEDS_DESIGN. New value: no move finding
        # and verdict DONE. Reason: step 05 re-seats C128, C205, C220, U116, U213 and U215 off the SLV-R1 keep-out on K,
        # and C3307, C230 and U208 off the SLV-L1 and SLV-L2 keep-outs on P.
        moves = []
        want = [('moves', 'SLV-R1: %s has no free position and no decision assigns it' % m) for m in moves]
        self.assertEqual(fixings_check.check(RETAINED, INP), want)
        self.assertEqual(RETAINED['verdict'], 'DONE')
        self.assertEqual(RETAINED['ruled_findings'], [])
        self.assertEqual(RETAINED['ruled_move_findings'],
                         [['SLV-R1', '%s has no free position and no decision assigns it' % m] for m in moves])
        self.assertEqual([r['id'] for r in RETAINED['retired']], ['SLV-U1'])

    def test_a_ruled_sleeve_hole_on_a_board_is_not_an_obstacle(self):
        # Addendum 11 T4: the T4 syncs place MH_<board>-SLV-* holes from the T3 definitions; without the exclusion every
        # ruled sleeve finds its own hole at 0.00 mm (7 site findings). The holes are on the boards and none is screened.
        holes = [f['ref'] for b in INP['boards'] for f in INP['boards'][b] if '-SLV-' in f['ref']]
        self.assertIn('MH_K-SLV-R1', holes)
        screened = [f['ref'] for b, rows in fx.footprint_classes(INP).items() for f, _ in rows]
        self.assertFalse([r for r in screened if '-SLV-' in r])
        self.assertEqual(RETAINED['reserve'], [])

    def test_seventy_mm_for_every_sleeve_against_every_other_fixing(self):
        active = [f for f in RETAINED['fixings'] if f['active']]
        for s, o in itertools.product([f for f in active if f['kind'] != 'post'], active):
            if s['id'] != o['id']:
                self.assertGreaterEqual(math.dist(s['xy'], o['xy']), 70.0 - fx.EPS, (s['id'], o['id']))

    def test_schema_of_fixings_and_counts(self):
        keys = {'id', 'kind', 'xy', 'front_xy', 'front_board', 'boards', 'gap_mm', 'keepout_radius_mm', 'length_class', 'active'}
        for f in RETAINED['fixings']:
            self.assertTrue(keys <= set(f), f['id'])
        sleeves = [f for f in RETAINED['fixings'] if f['active'] and f['kind'] != 'post']
        self.assertEqual({f['kind'] for f in sleeves}, {'sleeve added'})
        # T3 (DS-385): was SLV-L1, SLV-L2, SLV-U1, SLV-U2
        self.assertEqual(sorted(f['id'] for f in sleeves), ['SLV-L1', 'SLV-L2', 'SLV-R1', 'SLV-U2'])
        self.assertEqual(RETAINED['counts']['fixings'], 22)
        self.assertEqual(RETAINED['counts']['fastener_operations']['total'], 44)
        self.assertFalse({'reserve', 'alternative'} & {f['kind'] for f in RETAINED['fixings']})

    def test_access_hole_inside_the_applied_keepout(self):
        self.assertTrue(all(h['inside_applied_keepout'] for h in RETAINED['access_holes']))

    def test_reproduced_scans_that_match_the_authority(self):
        # DS-389: the DS-73/DS-74 scan reproduction is a historical replay. It reads the record as regenerated at
        # 73771f3f (FA step 6); the live scans have since changed with the board inputs (FA stage 1c, T2 S3 move),
        # listed in scripts/stack/studies/a11_t3_5b/records/fixings-changes.json.
        import subprocess
        hist = json.loads(subprocess.run(['git', '-C', str(fx.ROOT), 'show', '73771f3f:design/stack/fixings/fixing-sites.json'],
                                         check=True, capture_output=True, text=True).stdout)
        sc, au = hist['region_scans'], hist['authority']['scans']
        self.assertEqual(au, RETAINED['authority']['scans'])
        # MC04-S6 (JL/JR synced to the floorplan, rev 4 link rebind) frees two more JL nodes than DA-03's scratch
        # runs; the authority record is historical and is not relabelled.
        self.assertEqual(au['JL']['all_parts_free'], 125)
        # 127 before the stage 7 K block move freed 11 more JL nodes (MC04-S7); 138 -> 0 in FA step 6 (DS-372): the JL scan
        # region y 24..70 lies over the DS-256 K cut-out, so no node has K material behind it
        self.assertEqual(sc['JL']['all_parts_free'], 0)
        self.assertEqual(sc['JR']['clear'], au['JR']['clear'])
        self.assertEqual(sc['JR']['all_parts_free_nodes'], [[244.0, 24.0], [244.0, 25.0]])
        self.assertTrue(all(c['fails'] for c in sc['corners']))


class PlantedFindings(unittest.TestCase):
    def found(self, doc, rule):
        return [e for e in fixings_check.check(doc, INP) if e[0] == rule]

    def test_ruled_site_moved_onto_a_pad_fails(self):
        d = copy.deepcopy(RETAINED)
        s = by_id(d, 'SLV-R1')
        jack = next(f for f, c in fx.footprint_classes(INP)['JL'] if f['ref'] == 'J401')
        s['xy'] = s['front_xy'] = list(jack['pads'][0]['center'])
        self.assertTrue(any('panel hardware' in e[1] for e in self.found(d, 'site')))
        self.assertTrue(self.found(d, 'ruled'))

    def test_spacing(self):
        d = copy.deepcopy(RETAINED)
        s = by_id(d, 'SLV-L1')
        s['xy'] = s['front_xy'] = [s['xy'][0] + 10, 230.0]
        self.assertTrue(self.found(d, 'spacing'))

    def test_dropped_site_made_active(self):
        d = copy.deepcopy(RETAINED)
        by_id(d, 'JL-SUP-2')['active'] = True
        self.assertTrue(self.found(d, 'ruled'))

    def test_part_without_listed_move(self):
        d = copy.deepcopy(RETAINED)
        ref = with_moves(d)['part_moves'].pop(0)['ref']
        self.assertTrue(any(ref in e[1] for e in self.found(d, 'moves')))

    def test_sleeve_part_in_its_keepout_without_listed_move(self):
        # Review of c981bb3f item 4: the planted subject of test_part_without_listed_move is a post (C4410 is a
        # ceramic), so the sleeve branch of the move rule (kind != 'post' and in_keepout) is planted here: SLV-L2 is moved
        # onto the centre of a movable, non-ceramic footprint of one of its boards, which then lies in its keep-out
        # without a listed move. A checker that drops the sleeve branch reports nothing for it.
        d = copy.deepcopy(RETAINED)
        s = by_id(d, 'SLV-L2')
        self.assertEqual(s['kind'], 'sleeve added')
        prm, fcls = fx.parameters(INP), fx.footprint_classes(INP)
        subject = None
        for b in s['boards']:
            for f, cls in fcls[b]:
                if cls != 'movable':
                    continue
                box = fx.box(f)
                centre = [round((box[0] + box[2]) / 2, 3), round((box[1] + box[3]) / 2, 3)]
                hit = next((h for h in fx.keepout_hits(centre, b, fcls, prm) if h['ref'] == f['ref']), None)
                if hit and hit['in_keepout'] and not hit['ceramic_0805_or_larger_within_5mm']:
                    others = [h for h in fx.keepout_hits(centre, b, fcls, prm) if h['class'] == 'movable']
                    if all(not h['ceramic_0805_or_larger_within_5mm'] for h in others):
                        subject = (b, f['ref'], centre)
                        break
            if subject:
                break
        self.assertIsNotNone(subject)
        b, ref, centre = subject
        s['xy'] = s['front_xy'] = centre
        s['part_moves'] = []
        self.assertTrue(any(('%s on %s has no listed move' % (ref, b)) in e[1] for e in self.found(d, 'moves')))

    def test_free_position_inside_a_keepout(self):
        d = copy.deepcopy(RETAINED)
        m = with_moves(d)['part_moves'][0]
        m['nearest_free_origin'] = list(m['origin'])
        self.assertTrue(any('free position of ' + m['ref'] in e[1] for e in self.found(d, 'moves')))

    def test_part_without_free_position_and_no_decision(self):
        d = copy.deepcopy(RETAINED)
        m = with_moves(d)['part_moves'][0]
        m['nearest_free_origin'] = None
        self.assertTrue(any(m['ref'] + ' on' in e[1] and 'no decision assigns it' in e[1] for e in self.found(d, 'moves')))

    def test_ceramic_without_listed_move(self):
        d = copy.deepcopy(RETAINED)
        # board inputs since 73771f3f: POWER-P-+5V has no ceramic left near it; POWER-JR-AGND3 has C4410
        by_id(d, 'POWER-JR-AGND3')['part_moves'] = []
        self.assertTrue(any('C4410' in e[1] for e in self.found(d, 'moves')))

    def test_stale_pin(self):
        d = copy.deepcopy(RETAINED)
        d['provenance']['pins']['decision_rows_sha256']['DS-73'] = '0' * 64
        self.assertTrue(any('DS-73' in e[1] for e in self.found(d, 'stale')))


if __name__ == '__main__':
    unittest.main()
