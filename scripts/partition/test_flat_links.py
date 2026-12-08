"""FA stage 1b step 4: the tracked FH12 link-family build equals the DS-285 study build on byte-equal inputs."""
import ast
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/fh12_variant'))
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/el_joint_parts'))
from scripts.partition import flat_links as fl  # noqa: E402

INPUTS = ROOT / 'design/stack/geometry/links/fh12-inputs.json'


def retired_holds_none(test, a, b):
    """FA stage 1b step 2 (DS-354, DS-363). Old: the build equalled the study build whole. New: equal but for
    retired.nets and retired.open_ends_on_K, which are empty here and listed in the study. Reason: under SUB the
    retired O2 and O4 hold no package (the toggle is on P), so they keep no net; the study build predates SUB."""
    ra, rb = a[0]['retired'], b[0]['retired']
    test.assertEqual(ra['components'], [])
    test.assertEqual((ra['nets'], ra['open_ends_on_K']), ({}, {}))
    test.assertTrue(rb['nets'])
    ra['nets'], ra['open_ends_on_K'] = rb['nets'], rb['open_ends_on_K']


class FlatLinks(unittest.TestCase):
    def test_reads_only_tracked_copies_with_recorded_hashes(self):
        rec = json.loads(INPUTS.read_text())['files']
        for rel in (fl.ALLOC, fl.ALLOC_SUB, fl.RUN2E):
            name = Path(rel).name
            self.assertEqual(hashlib.sha256((ROOT / rel).read_bytes()).hexdigest(), rec[name]['sha256'])
        tree = ast.parse(Path(fl.__file__).read_text())
        strings = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        self.assertFalse(any(('studies/' in s or '.circuit-cache' in s) and ' ' not in s for s in strings))

    def test_build_equals_study_build(self):
        import variant as study
        a = fl.build()
        b = study.build()
        a[2]['source'].pop('allocation'); b[2]['source'].pop('allocation')
        retired_holds_none(self, a, b)
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))

    def test_joint_build_equals_study_build(self):
        import variant_joint as study
        a = fl.build_with_joint()
        b = study.build()
        a[2]['source'].pop('allocation'); b[2]['source'].pop('allocation')
        retired_holds_none(self, a, b)
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        joint = [c for c in a[0]['connectors'] if c['kind'] == 'joint']
        self.assertEqual(sorted({(c['board'], c['mpn']) for c in joint}),
                         [('EL', 'CLT-104-02-L-D-BE-K-TR'), ('P', 'TW-04-02-L-D-170-SM-P-TR')])
        self.assertEqual(len(joint), 12)

    def test_helpers_equal_study(self):
        import variant as study
        self.assertEqual(fl.expected_pass_throughs(), study.expected_pass_throughs())
        self.assertEqual(len(fl.expected_pass_throughs()), 26)
        _, _, _, tables = fl.build_with_joint()
        pairs = fl.joint_pairs(tables)
        self.assertEqual(len(pairs), 6)
        self.assertTrue(all(sorted(a for a, _ in v) == list(range(1, 9)) for v in pairs.values()))
        self.assertEqual(fl.interface_symbols()[:4], fl.FH12_SYMBOLS)

    def test_counts(self):
        variant, disposition, gate_v = fl.build()
        self.assertEqual(len(variant['links']), 62)
        self.assertEqual(sum(c['kind'] == 'fh12' for c in variant['connectors']), 124)
        self.assertEqual(len(variant['joint']), 6)
        self.assertEqual(variant['harnesses'], [])
        self.assertEqual(len(disposition), 200)
        self.assertTrue(all(c['pin_map'].get('MP1') == 'AGND' for c in variant['connectors'] if c['kind'] == 'fh12'))

    def test_pin_order_mirror(self):
        o = fl.link_order(8, '+y')
        self.assertEqual(o['K_entry'], '-y')
        self.assertEqual([o['pin_order'][str(p)] for p in range(1, 9)], [str(9 - p) for p in range(1, 9)])

    def test_sub_allocation_l08_is_the_p_k_link(self):
        sub = {l['id']: l for l in json.loads((ROOT / fl.ALLOC_SUB).read_text())['links']}
        nets = {p['pos']: p.get('net') for p in sub['P-K-P-L08']['positions'] if p['pos'] in (26, 27, 29, 30)}
        self.assertEqual(nets, {26: '/O2/SUB_SEL_A', 27: '/O2/SUB_SEL_B', 29: '/O4/SUB_SEL_A', 30: '/O4/SUB_SEL_B'})
        self.assertEqual((sub['P-K-P-L08']['front_board'], sub['P-K-P-L08']['joint']), ('P', 'P-K'))
        self.assertFalse(any(l['id'].startswith('JR-K') and l['id'].endswith('L08') for l in sub.values()))

    def test_style_takes_joint_build_output_only(self):
        variant = fl.build()[0]
        joint = next(c for c in variant['connectors'] if c['kind'] == 'joint')
        with self.assertRaises(fl.Stop):
            fl.style(joint)
        with self.assertRaises(fl.Stop):
            fl.fh12_style(joint)
        full = fl.build_with_joint()[0]
        styles = [fl.style(c) for c in full['connectors']]
        self.assertEqual(sum(s['attributes']['Manufacturer'] == 'Samtec' for s in styles), 12)
        self.assertEqual(sum(s['attributes']['Manufacturer'] == 'Hirose' for s in styles), 124)
        self.assertTrue(all(s['footprint'] for s in styles))


if __name__ == '__main__':
    unittest.main()
