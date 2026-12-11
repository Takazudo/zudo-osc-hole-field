"""DS-387 (2): link-family.json names the S3 allocation and records its SHA-256; the -sub allocation is unchanged."""
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.partition import flat_links as fl  # noqa: E402

SHA = lambda rel: hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()  # noqa: E731


class LinkFamilyAllocation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proj = json.loads((ROOT / 'design/partition/link-family.json').read_text())['projection']
        cls.s3 = json.loads((ROOT / fl.ALLOC_S3).read_text())

    def test_projection_names_the_s3_file_with_its_hash(self):
        self.assertEqual(self.proj['allocation'], fl.ALLOC_S3)
        self.assertEqual(self.proj['allocation_sha256'], SHA(fl.ALLOC_S3))
        self.assertEqual(self.proj['previous_allocation'], fl.ALLOC_SUB)

    def test_s3_file_names_its_writer_and_the_unchanged_sub_file(self):
        prov = self.s3['provenance']
        self.assertEqual(prov['generator'], 'scripts/stack/geometry/link_net_allocation.py --fh12-s3')
        self.assertEqual(prov['input_sha256'][fl.ALLOC_SUB], SHA(fl.ALLOC_SUB))

    def test_only_jr_links_differ_and_link_ids_stay(self):
        sub = {l['id']: l for l in json.loads((ROOT / fl.ALLOC_SUB).read_text())['links']}
        s3 = {l['id']: l for l in self.s3['links']}
        self.assertEqual(sorted(s3), sorted(sub))
        changed = sorted(i for i in s3 if s3[i] != sub[i])
        self.assertTrue(changed)
        self.assertTrue(all(i.startswith('JR-K-JR-L0') for i in changed), changed)
        self.assertFalse(any(i.endswith('L08') and i.startswith('JR') for i in s3))

    def test_s3_gates_recorded(self):
        s = self.s3['s3']
        self.assertEqual(s['hard_errors_total'], 0)
        self.assertLessEqual(s['gate_check_4']['gate_max_ratio'], 1.0)
        self.assertEqual(s['new_by_class'], {'CLIP': 4, 'LED': 34, 'TIE_INPUT': 22, 'TIE_OUTPUT': 15})
        self.assertEqual(s['links_added'], [])
        self.assertTrue(all(m['term'] for m in s['moved_by_term']))

    def test_a_changed_file_breaks_the_tie(self):
        self.assertNotEqual(self.proj['allocation_sha256'], hashlib.sha256(
            (ROOT / fl.ALLOC_S3).read_bytes() + b' ').hexdigest())


if __name__ == '__main__':
    unittest.main()
