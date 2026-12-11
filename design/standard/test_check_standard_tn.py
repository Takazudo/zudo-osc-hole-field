"""DS-357 (Addendum 11 T2): the TN exception list of the electrical standard."""
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'design/standard'))
import check_standard as cs  # noqa: E402


class TnExceptions(unittest.TestCase):
    def setUp(self):
        self.standard = json.loads((ROOT / 'design/standard/electrical-standard.json').read_text())

    def test_tracked_standard_lists_the_22_inputs(self):
        self.assertEqual(cs.tn_exception_errors(self.standard), [])
        self.assertEqual(len(self.standard['signals']['jack_switch_contacts_exceptions']['panel_uids']), 22)

    def test_a_changed_list_or_default_is_caught(self):
        bad = copy.deepcopy(self.standard)
        bad['signals']['jack_switch_contacts_exceptions']['panel_uids'].pop()
        self.assertTrue(cs.tn_exception_errors(bad))
        bad = copy.deepcopy(self.standard)
        bad['signals']['jack_switch_contacts'] = 'TN to AGND'
        self.assertTrue(cs.tn_exception_errors(bad))


if __name__ == '__main__':
    unittest.main()
