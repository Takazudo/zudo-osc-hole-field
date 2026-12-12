"""FA stage 1b step 4b.4 (DS-359): no status record reports a pass, a count or a margin taken from a registered
wire-harness output; each registered result shows as superseded with its flat-link record or NOT RUN."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTER = json.loads((ROOT / 'design/partition/link-family.json').read_text())
LINE = REGISTER['superseded_line']
STATUS_RECORDS = ('design/reports/instrument-readiness.json', 'design/reports/instrument-readiness.md',
                  'doc/src/content/docs/verification/osc-schematic-status.mdx',
                  'doc/src/content/docs/architecture/osc-connectors.mdx',
                  'design/reports/board-projection.json', 'design/reports/board-erc.json')
# Result keys of the registered analyses: a status record that carries one reports a registered result.
REGISTERED_RESULT_KEYS = ('GH_normal_return_bounds', 'worst_single_contact_A', 'fitted_crimps', 'header_contacts',
                          'wired_signal_conductors', 'wired_return_conductors', 'rail_conductors_GH',
                          'K_service_apertures', 'harness_geometry', 'planning_contact_limit_mA', 'pins_used')
PASS_WORDS = re.compile(r'\b(PASS|pass(?:es|ed)?|margin|within)\b')


def text(rel):
    return (ROOT / rel).read_text()


def registered_names():
    return {Path(r['path']).name: r for r in REGISTER['superseded_outputs']}


class StatusSuperseded(unittest.TestCase):
    def test_family_is_flat_link(self):
        self.assertEqual(REGISTER['family'], 'fh12_flat_link')

    def test_no_registered_result_key_in_a_status_record(self):
        for rel in STATUS_RECORDS:
            body = text(rel)
            if rel.endswith('.json'):
                data = json.loads(body)
                # the superseded rows name what they supersede; input hashes are provenance
                body = json.dumps({k: v for k, v in data.items() if k not in ('superseded_outputs', 'source_sha256')})
            else:
                body = '\n'.join(line for line in body.splitlines() if LINE not in line)
            for key in REGISTERED_RESULT_KEYS:
                self.assertNotIn(key, body, f'{rel}: carries {key}, a result of a registered output')

    def test_every_mention_of_a_registered_output_is_superseded(self):
        names = registered_names()
        for rel in STATUS_RECORDS:
            if rel.endswith('.json'):
                self.check_json(rel, json.loads(text(rel)), names)
            else:
                for n, line in enumerate(text(rel).splitlines(), 1):
                    hits = [name for name in names if name in line]
                    if hits:
                        self.assertIn(LINE, line, f'{rel}:{n} names {hits} without the superseded line')
                        self.assertIsNone(PASS_WORDS.search(line.replace(LINE, '')), f'{rel}:{n} reports a pass or margin')

    def check_json(self, rel, node, names, path=''):
        if isinstance(node, dict):
            own = json.dumps({k: v for k, v in node.items() if not isinstance(v, (dict, list))})
            hits = [name for name in names if name in own]
            if hits:
                self.assertEqual(node.get('status'), LINE, f'{rel}{path}: {hits} without the superseded status')
                self.assertTrue(node.get('flat_link_record'), f'{rel}{path}: no flat-link record or NOT RUN')
            for k, v in node.items():
                if k != 'source_sha256':   # input hashes are provenance, not a reported result
                    self.check_json(rel, v, names, f'{path}/{k}')
        elif isinstance(node, list):
            for i, v in enumerate(node):
                self.check_json(rel, v, names, f'{path}/{i}')

    def test_check_rejects_an_unmarked_registered_result(self):
        names = registered_names()
        with self.assertRaises(AssertionError):
            self.check_json('x.json', {'report': 'design/reports/connectors.json', 'status': 'PASS'}, names)
        self.check_json('x.json', {'path': 'design/reports/connectors.json', 'status': LINE,
                                   'flat_link_record': 'NOT RUN for flat links'}, names)

    def test_readiness_lists_every_registered_output(self):
        r = json.loads(text('design/reports/instrument-readiness.json'))
        rows = {(x['path'], x.get('pointer')) for x in r['superseded_outputs']}
        self.assertEqual(rows, {(x['path'], x.get('pointer')) for x in REGISTER['superseded_outputs']})
        for x in r['superseded_outputs']:
            self.assertEqual(x['status'], LINE)
        self.assertTrue(r['release_gates_open'])

    def test_registered_outputs_match_their_recorded_digests(self):
        # Review of 975c483a: digests recorded in link-family.json (link_family_digests.py), not a git diff at a commit.
        import sys
        sys.path.insert(0, str(ROOT / 'scripts/partition'))
        import link_family_digests as lfd
        self.assertTrue(all(len(r.get('sha256', '')) == 64 for r in REGISTER['superseded_outputs']))
        self.assertEqual(lfd.differing(REGISTER), [])

    def test_a_changed_output_is_caught(self):
        import copy
        import sys
        sys.path.insert(0, str(ROOT / 'scripts/partition'))
        import link_family_digests as lfd
        register = copy.deepcopy(REGISTER)
        register['superseded_outputs'][0]['sha256'] = '0' * 64
        self.assertEqual(len(lfd.differing(register)), 1)


    def test_loom_digest_excludes_only_the_load_power_routes(self):
        # DS-393 (1). Old: digest_excludes ['partition_source_digest']. New: plus 'load_power_routes'. Reason: the 18
        # load power routes follow the post lands in T4; the harness sections stay byte-equal.
        import copy
        import sys
        import tempfile
        sys.path.insert(0, str(ROOT / 'scripts/partition'))
        import link_family_digests as lfd
        row = next(r for r in REGISTER['superseded_outputs'] if r['path'] == 'design/partition/loom-candidate.json')
        self.assertEqual(row['digest_excludes'], ['partition_source_digest', 'load_power_routes'])
        loom = json.loads((ROOT / row['path']).read_text())
        self.assertEqual(len(loom['load_power_routes']), 18)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / row['path']
            out.parent.mkdir(parents=True)
            moved = copy.deepcopy(loom)
            moved['load_power_routes'][0]['points_mm_positive_rear'][0][0] += 0.5
            out.write_text(json.dumps(moved))
            self.assertEqual(lfd.digest(row, Path(tmp)), row['sha256'])
            harness = copy.deepcopy(loom)
            harness['routes'][0] = dict(harness['routes'][0], changed=True)
            out.write_text(json.dumps(harness))
            self.assertNotEqual(lfd.digest(row, Path(tmp)), row['sha256'])


if __name__ == '__main__':
    unittest.main()
