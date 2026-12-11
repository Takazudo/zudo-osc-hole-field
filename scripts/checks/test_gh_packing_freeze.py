"""DS-361 FlatLinkFreeze guard, kept current after DS-376 (4) froze test_connector_packing35.py as a historical study."""
import unittest

import scripts.checks.connector_packing35 as cp


class FlatLinkFreeze(unittest.TestCase):
    """DS-361: under fh12_flat_link the retained GH packing stays unchanged; only partition_source_digest refreshes."""

    def test_family_is_flat(self):
        self.assertTrue(cp.flat_link_family())

    def test_retained_differs_only_in_the_source_digest(self):
        import copy
        import json
        old = json.loads(cp.OUT.read_text())
        spec = copy.deepcopy(cp.source())
        spec['boards']['K']['outline_probe'] = 'changed'
        new = cp.retained(spec)
        self.assertNotEqual(new['partition_source_digest'], old['partition_source_digest'])
        self.assertEqual({k: v for k, v in new.items() if k != 'partition_source_digest'},
                         {k: v for k, v in old.items() if k != 'partition_source_digest'})

    # DS-362 (4): the packing file as it was at the pre-FA pin ff82869c.
    PRE_FA_SHA256 = '67708752064be35ba4443de5352cb90519bc5a39ab5d9559608481d02fbff27a'
    PRE_FA_SOURCE_DIGEST = '7e90c220b0cdc34dcad1c8d68dea94003512d50b6ba6858e85c7d341a53d8c1e'

    def test_file_is_the_pre_fa_file_but_for_the_source_digest(self):
        import hashlib
        import json
        from scripts.checks.partition35_json import dumps
        text = cp.OUT.read_text()
        report = json.loads(text)
        if report['partition_source_digest'] == self.PRE_FA_SOURCE_DIGEST:
            self.assertEqual(hashlib.sha256(text.encode()).hexdigest(), self.PRE_FA_SHA256)
        report['partition_source_digest'] = self.PRE_FA_SOURCE_DIGEST
        self.assertEqual(hashlib.sha256((dumps(report) + '\n').encode()).hexdigest(), self.PRE_FA_SHA256)

    def test_committed_file_is_the_retained_form(self):
        from scripts.checks.partition35_json import dumps
        self.assertEqual(cp.OUT.read_text(), dumps(cp.retained(cp.source())) + '\n')


if __name__ == '__main__':
    unittest.main()
