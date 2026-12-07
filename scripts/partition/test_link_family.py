"""FA stage 1b step 4b item 1 (DS-359): the link-family register and its reader search."""
import json
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTER = 'design/partition/link-family.json'
NOT_RUN = 'NOT RUN for flat links'
EXCLUDED = (':!scripts/stack/studies/', ':!circuit/orchestration/', ':!' + REGISTER, ':!scripts/partition/test_link_family.py')
HARNESSES = r"\[.harnesses.\]|get\(.harnesses."
CONNECTORS = r"\[.connectors.\]"
PARTITION = re.compile(r'partition\.json|load_partition|PARTITION')


def register():
    return json.loads((ROOT / REGISTER).read_text())


def grep(*args):
    out = subprocess.run(['git', 'grep', '-l', *args, '--', *EXCLUDED], cwd=ROOT, capture_output=True, text=True)
    if out.returncode not in (0, 1):
        raise RuntimeError(out.stderr)
    return set(out.stdout.split())


def partition_readers(pattern):
    return {f for f in grep('-E', pattern) if f.endswith('.py') and PARTITION.search((ROOT / f).read_text())}


def readers_found(row):
    pointer = row.get('pointer')
    if pointer is None:
        return grep('-F', Path(row['path']).name) - {row['path']}
    if pointer == '/power/GH_normal_return_bounds':
        return grep('-F', 'GH_normal_return_bounds') - {row['path']}
    if pointer == '/connectors':
        return partition_readers(CONNECTORS)
    raise AssertionError(f'no reader search for pointer {pointer}')


class LinkFamily(unittest.TestCase):
    def test_family_and_decisions(self):
        reg = register()
        self.assertEqual((reg['family'], reg['decision']), ('fh12_flat_link', 'DS-353'))
        self.assertEqual(reg['projection']['decision'], 'DS-359')
        self.assertEqual(reg['projection']['lock_exceptions']['decision'], 'DS-355')
        self.assertEqual(reg['superseded_line'], 'SUPERSEDED (wire-harness family, DS-353): not a check of the current design')

    def test_rows_are_complete_and_cite_tracked_records(self):
        tracked = set(subprocess.run(['git', 'ls-files'], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split())
        rows = register()['superseded_outputs']
        self.assertTrue(rows)
        for row in rows:
            for key in ('path', 'analysis', 'flat_link_record', 'decision', 'readers'):
                self.assertTrue(row.get(key), f'{row["path"]}: {key}')
            self.assertIn(row['path'], tracked)
            self.assertTrue(row['flat_link_record'] == NOT_RUN or row['flat_link_record'] in tracked, row['flat_link_record'])
            self.assertIn('DS-359', row['decision'])

    def test_every_reader_is_registered(self):
        reg = register()
        status = set(reg['status_records']['records'])
        for row in reg['superseded_outputs']:
            found = readers_found(row) - status
            listed = {r['path'] for r in row['readers']}
            self.assertEqual(found - listed, set(), f'{row["path"]}{row.get("pointer", "")}: unregistered readers')
            readers = {r['path'] for r in row['readers'] if not r['role'].startswith('generator')}
            self.assertFalse(readers - found, f'{row["path"]}: registered readers that no longer read it')

    def test_harness_readers_are_demand_or_registered(self):
        reg = register()
        known = set(reg['demand_readers']['readers']) | {r['path'] for r in reg['harness_readers']['readers']}
        self.assertEqual(partition_readers(HARNESSES) - known, set())

    def test_ds360_rulings_carry_evidence(self):
        reg = register()
        self.assertNotIn('unregistered_readers_stop', reg)
        rulings = reg['reader_rulings']
        self.assertEqual(rulings['decision'], 'DS-360')
        self.assertEqual(len(rulings['readers']), 9)
        listed = {r['path'] for row in reg['superseded_outputs'] for r in row['readers']}
        for r in rulings['readers']:
            self.assertTrue(r['evidence'] and r['ruling'], r['path'])
            self.assertIn(r['path'], listed)


if __name__ == '__main__':
    unittest.main()
