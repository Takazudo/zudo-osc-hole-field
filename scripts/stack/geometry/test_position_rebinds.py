"""DS-367 to DS-370: the position rebinds of link-gate-options.json and their listed open findings (no KiCad, no
network). The table is keyed by link, screen and pad; the gate reports every failing screen of a link and passes it
only when each screen is a listed row at exactly its depth (DS-371: 10 rows on 4 links, checked over every link). A deeper or other screen, an unlisted link or a stale row
fails.

Addendum 11 T3 (DS-389, DS-390; scripts/stack/geometry/link_rebind_t3.py): JL-K-JL-L03, JL-K-JL-L08 and
P-K-P-L06.01.01 are rebound to their site-plan sites with 0 screens, so their seven rows are closed; the table keeps
the three JL-K-JL-L07 rows (L07 stays at its position until the T4 feasibility check). Old expectation: 10 rows on 4
links; new: 3 rows on 1 link; reason: the T3 rebind.

Second run (DS-390, after the T4 scratch JL feasibility check passed): JL-K-JL-L07 is rebound to the 20.48 mm site.
Old expectation: 3 rows (tail J407 2.475, tail J408 1.505, field J407 0.275); new: exactly 2 rows (tail J408 and tail
J409, 0.045 mm each, pad measurement pending); reason: the L07 rebind.

DS-392 (3): both rows stay listed at exactly 0.045 mm. Old status 'pad measurement pending (T4, oracle, real
pad copper)'; new status the recorded-compromise text; reason: the oracle measured 0.255 mm to pad copper against the
0.3 mm screen margin (scripts/stack/studies/l07_pad_gap/record.json)."""
import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import links_gate as lg  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
GOPTS = json.loads((ROOT / 'design/stack/geometry/links/link-gate-options.json').read_text())
GATE = json.loads((ROOT / 'design/stack/geometry/links/link-gate.json').read_text())
# T3 (DS-390): was {'JL-K-JL-L03', 'JL-K-JL-L07', 'JL-K-JL-L08', 'P-K-P-L06.01.01'}; three links rebound with 0 screens
OPEN = {'JL-K-JL-L07'}
REBOUND_T3 = ('JL-K-JL-L03', 'JL-K-JL-L08', 'P-K-P-L06.01.01')
# second run (DS-390): L07 at the 20.48 mm site; the three rows at its old position are closed
L07 = [('first 4.0 mm of the front tail on panel hardware J408', 0.045),
       ('first 4.0 mm of the front tail on panel hardware J409', 0.045)]
L07_CLOSED = [('first 4.0 mm of the front tail on panel hardware J407', 2.475),
              ('first 4.0 mm of the front tail on panel hardware J408', 1.505), ('front field on panel hardware J407', 0.275)]
# the four L08 rows closed by the T3 rebind (DS-390): listed before, unlisted now
L08_CLOSED = [('first 4.0 mm of the front tail on panel hardware J706', 2.675), ('front field on panel hardware J706', 0.055),
              ('first 4.0 mm of the front tail on panel hardware J707', 2.675), ('front field on panel hardware J707', 0.055)]


class PositionRebinds(unittest.TestCase):
    def setUp(self):
        self.findings = lg.open_findings(GOPTS)

    def test_thirteen_rebinds_and_three_rows_on_one_link(self):
        # T3: rows 10 -> 3, links 4 -> 1 (DS-390 rebind of L03, L08 and P-K-P-L06.01.01); second run: 3 -> 2 (L07)
        self.assertEqual(len(lg.position_rebinds(GOPTS)), 13)
        self.assertEqual(set(self.findings), OPEN)
        self.assertEqual(sum(len(v) for v in self.findings.values()), 2)
        for rows in self.findings.values():
            for f in rows:
                # second run (DS-390 (4)): old 'OPEN FINDING' in every status; new: the L07 rows carry the ruled status.
                # DS-392 (3): old 'pad measurement pending (T4, oracle, real pad copper)'; new: the recorded-compromise
                # text; reason: the T4 oracle pad-copper measurement (0.255 mm, short by 0.045 mm).
                self.assertEqual(f['status'], 'recorded compromise: 0.255 mm measured to pad copper against the 0.3 mm screen margin, short by 0.045 mm (DS-392)')
                self.assertTrue(f['screen'].endswith(' ' + f['pad']))

    def test_listed_link_passes_only_with_every_screen_at_its_depth(self):
        self.assertEqual(lg.open_finding_errors('JL-K-JL-L07', L07, self.findings), [])

    def test_closed_rows_no_longer_pass(self):
        self.assertTrue(lg.open_finding_errors('JL-K-JL-L08', L08_CLOSED, self.findings))
        self.assertTrue(lg.open_finding_errors('JL-K-JL-L07', L07_CLOSED, self.findings))
        for lid in REBOUND_T3:
            self.assertEqual(lg.open_finding_errors(lid, [], self.findings), [], lid)

    def test_deeper_overlap_fails(self):
        deeper = [L07[0], (L07[1][0], L07[1][1] + 0.01)]
        self.assertTrue(lg.open_finding_errors('JL-K-JL-L07', deeper, self.findings))

    def test_other_screen_fails(self):
        self.assertTrue(lg.open_finding_errors('JL-K-JL-L07', L07 + [('front field on panel hardware J408', 0.1)],
                                               self.findings))

    def test_unlisted_link_fails(self):
        self.assertTrue(lg.open_finding_errors('JL-K-JL-L04', [('front field on panel hardware J1', 0.01)], self.findings))

    def test_missing_screen_is_a_stale_row(self):
        self.assertTrue(lg.open_finding_errors('JL-K-JL-L07', L07[:1], self.findings))
        self.assertTrue(lg.open_finding_errors('JL-K-JL-L07', [], self.findings))

    def test_unlisted_link_with_no_screen_passes(self):
        self.assertEqual(lg.open_finding_errors('JL-K-JL-L04', [], self.findings), [])

    def test_gate_reports_every_failing_screen(self):
        by = {x['id']: x for x in GATE['links']}
        for b in lg.position_rebinds(GOPTS):
            r = by[b['link']]
            self.assertEqual((r['slot_centre'], r['direction']), (b['slot_centre'], b['direction']))
            screens = [tuple(s) for s in r['position_rebind']['gate_screens']]
            self.assertEqual(sorted((f['screen'], f['depth_mm']) for f in self.findings.get(b['link'], [])),
                             sorted(screens), b['link'])
            self.assertEqual(lg.open_finding_errors(b['link'], screens, self.findings), [])
            self.assertEqual(bool(r['position_rebind'].get('open_finding')), b['link'] in OPEN)
        self.assertEqual(len(by['JL-K-JL-L07']['position_rebind']['gate_screens']), 2)

    def test_rebind_validation(self):
        bad = copy.deepcopy(GOPTS)
        del bad['position_rebinds']['value'][0]['cause']
        with self.assertRaises(ValueError):
            lg.position_rebinds(bad)


if __name__ == '__main__':
    unittest.main()


class AllScreensClosingRule(unittest.TestCase):
    """DS-371: the all-screens check runs over every placed link; its rows are the complete list, pinned here.
    T3 (DS-390): the seven rows of JL-K-JL-L03 (J607, J608), JL-K-JL-L08 (J706, J707) and P-K-P-L06.01.01 (RV204)
    are closed by the rebind; old 10 rows, new 3. Second run (DS-390): L07 at the 20.48 mm site; old 3 rows, new 2."""
    PINNED = [
        ('JL-K-JL-L07', 'first 4.0 mm of the front tail on panel hardware J408', 0.045),
        ('JL-K-JL-L07', 'first 4.0 mm of the front tail on panel hardware J409', 0.045),
    ]

    def test_check_covers_every_placed_link(self):
        placed = [x for x in GATE['links'] if x.get('placed') and not x.get('gone')]
        self.assertEqual(GATE['all_screens_check']['links_checked'], len(placed))

    def test_rows_are_the_pinned_list_and_the_table(self):
        rows = sorted((r['link'], r['screen'], r['depth_mm']) for r in GATE['all_screens_check']['rows'])
        self.assertEqual(rows, sorted(self.PINNED))
        table = sorted((f['link'], f['screen'], f['depth_mm']) for v in lg.open_findings(GOPTS).values() for f in v)
        self.assertEqual(table, sorted(self.PINNED))
