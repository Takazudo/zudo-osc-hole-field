"""DS-376 (5): the FA7 record gives each of the 15 outside consumers exactly one row, regenerated or stale with a cause,
lists the frozen records as frozen, and each link-family FA7 mark names exactly one row."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
RECORD = 'scripts/stack/studies/fa_stage1c/records/fa7-consumers.json'


def load(path):
    return json.loads((ROOT / path).read_text())


class Fa7Consumers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = load(RECORD)
        cls.consumers = load('scripts/stack/studies/fh12_adopt_map/fh12-adopt-map.json')['board_hash_consumers']

    def test_one_row_per_entry_in_order(self):
        rows = self.record['entries']
        # DS-377 (2). Old value: 15 rows, exactly the adopt-map list. New value: those 15, then rows 16 to 18 for the
        # K, JL and JR metadata-successor receipts. Reason: DS-377 joins the census-found receipts to the FA7 table.
        self.assertEqual([r['entry'] for r in rows[:15]], self.consumers['outside_regen_all_generated'])
        self.assertEqual([r['entry'].split(' ')[0] for r in rows[15:]],
                         ['circuit/reviews/metadata-successors/%s-parts439.json' % b
                          for b in ('osc-core', 'osc-jack-left', 'osc-jack-right')])
        self.assertEqual([r['row'] for r in rows], list(range(1, 19)))
        for r in rows:
            with self.subTest(row=r['row']):
                self.assertIn(r['class'], self.record['classes'])
                if r['class'] == 'stale':
                    self.assertTrue(r['cause'].strip())

    def test_frozen_records_are_listed_as_frozen(self):
        self.assertEqual([f['record'] for f in self.record['frozen_records']], self.consumers['frozen_records'])
        self.assertEqual({f['class'] for f in self.record['frozen_records']}, {'frozen'})

    def test_link_family_marks_name_one_row_each(self):
        roles = {}
        family = load('design/partition/link-family.json')

        def walk(node):
            if isinstance(node, dict):
                if 'path' in node and 'role' in node:
                    roles.setdefault(node['path'], set()).add(node['role'])
                for v in node.values():
                    walk(v)
            elif isinstance(node, list):
                for v in node:
                    walk(v)
        walk(family)
        marked = {p for p, rs in roles.items() if any(RECORD in r for r in rs)}
        self.assertEqual(marked, set(self.record['link_family_marks']) | set(self.record['link_family_not_entries']))
        for path, row in self.record['link_family_marks'].items():
            self.assertEqual({r for r in roles[path] if RECORD in r}, {f'outside consumer, FA7 row {row} of {RECORD} '
                                                                       '(stale, cause recorded there; DS-376 (5))'})
        rows = list(self.record['link_family_marks'].values())
        self.assertEqual(len(rows), len(set(rows)))
        self.assertFalse(any('marked not refreshed (FA7)' in r for rs in roles.values() for r in rs))


if __name__ == '__main__':
    unittest.main()
