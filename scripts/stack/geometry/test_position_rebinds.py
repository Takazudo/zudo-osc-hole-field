"""DS-367 to DS-370: the position rebinds of link-gate-options.json and their listed open findings (no KiCad, no
network). The table is keyed by link, screen and pad; the gate reports every failing screen of a link and passes it
only when each screen is a listed row at exactly its depth (DS-371: 10 rows on 4 links, checked over every link). A deeper or other screen, an unlisted link or a stale row
fails."""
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
FOUR = {'JL-K-JL-L03', 'JL-K-JL-L07', 'JL-K-JL-L08', 'P-K-P-L06.01.01'}
L08 = [('first 4.0 mm of the front tail on panel hardware J706', 2.675), ('front field on panel hardware J706', 0.055),
       ('first 4.0 mm of the front tail on panel hardware J707', 2.675), ('front field on panel hardware J707', 0.055)]


class PositionRebinds(unittest.TestCase):
    def setUp(self):
        self.findings = lg.open_findings(GOPTS)

    def test_thirteen_rebinds_and_ten_rows_on_four_links(self):
        self.assertEqual(len(lg.position_rebinds(GOPTS)), 13)
        self.assertEqual(set(self.findings), FOUR)
        self.assertEqual(sum(len(v) for v in self.findings.values()), 10)
        for rows in self.findings.values():
            for f in rows:
                self.assertIn('OPEN FINDING', f['status'])
                self.assertTrue(f['screen'].endswith(' ' + f['pad']))

    def test_listed_link_passes_only_with_every_screen_at_its_depth(self):
        self.assertEqual(lg.open_finding_errors('JL-K-JL-L08', L08, self.findings), [])

    def test_deeper_overlap_fails(self):
        deeper = [L08[0], (L08[1][0], L08[1][1] + 0.01)]
        self.assertTrue(lg.open_finding_errors('JL-K-JL-L08', deeper, self.findings))

    def test_other_screen_fails(self):
        self.assertTrue(lg.open_finding_errors('JL-K-JL-L08', L08 + [('front field on panel hardware J707', 0.1)],
                                               self.findings))

    def test_unlisted_link_fails(self):
        self.assertTrue(lg.open_finding_errors('JL-K-JL-L04', [('front field on panel hardware J1', 0.01)], self.findings))

    def test_missing_screen_is_a_stale_row(self):
        self.assertTrue(lg.open_finding_errors('JL-K-JL-L08', L08[:1], self.findings))
        self.assertTrue(lg.open_finding_errors('JL-K-JL-L08', [], self.findings))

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
            self.assertEqual(bool(r['position_rebind'].get('open_finding')), b['link'] in FOUR)
        self.assertEqual(len(by['JL-K-JL-L07']['position_rebind']['gate_screens']), 3)

    def test_rebind_validation(self):
        bad = copy.deepcopy(GOPTS)
        del bad['position_rebinds']['value'][0]['cause']
        with self.assertRaises(ValueError):
            lg.position_rebinds(bad)


if __name__ == '__main__':
    unittest.main()


class AllScreensClosingRule(unittest.TestCase):
    """DS-371: the all-screens check runs over every placed link; its rows are the complete list, pinned here."""
    PINNED = [
        ('JL-K-JL-L03', 'first 4.0 mm of the front tail on panel hardware J607', 0.585),
        ('JL-K-JL-L03', 'first 4.0 mm of the front tail on panel hardware J608', 0.585),
        ('JL-K-JL-L07', 'first 4.0 mm of the front tail on panel hardware J407', 2.475),
        ('JL-K-JL-L07', 'first 4.0 mm of the front tail on panel hardware J408', 1.505),
        ('JL-K-JL-L07', 'front field on panel hardware J407', 0.275),
        ('JL-K-JL-L08', 'first 4.0 mm of the front tail on panel hardware J706', 2.675),
        ('JL-K-JL-L08', 'first 4.0 mm of the front tail on panel hardware J707', 2.675),
        ('JL-K-JL-L08', 'front field on panel hardware J706', 0.055),
        ('JL-K-JL-L08', 'front field on panel hardware J707', 0.055),
        ('P-K-P-L06.01.01', 'first 4.0 mm of the front tail on panel hardware RV204', 1.15),
    ]

    def test_check_covers_every_placed_link(self):
        placed = [x for x in GATE['links'] if x.get('placed') and not x.get('gone')]
        self.assertEqual(GATE['all_screens_check']['links_checked'], len(placed))

    def test_rows_are_the_pinned_list_and_the_table(self):
        rows = sorted((r['link'], r['screen'], r['depth_mm']) for r in GATE['all_screens_check']['rows'])
        self.assertEqual(rows, sorted(self.PINNED))
        table = sorted((f['link'], f['screen'], f['depth_mm']) for v in lg.open_findings(GOPTS).values() for f in v)
        self.assertEqual(table, sorted(self.PINNED))
