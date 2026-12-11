"""DS-377 (2): the live generators on the synced boards.

generate.py no longer reads a removed GH header from the board (the J900001 crash): the fallback is the partition
land courtyard, which equals the recorded board courtyard on every ruled site, so the ruled output does not change.
The link gate ignores the links' own FH12 parts on the synced boards; boards from before the FA sync carry none.
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import stackgeom as sg  # noqa: E402

PRE_SYNC = 'bb199faa'


class GhFallback(unittest.TestCase):
    def test_partition_land_courtyards_equal_the_ruled_board_courtyards(self):
        con = {c['pcb_reference']: c for c in json.loads((ROOT / 'design/partition/partition.json').read_text())['connectors']}
        sites = [s for p in json.loads(sg.CANDIDATE.read_text())['candidate']['pairs'] for s in p['sites'].values()
                 if s['replaces'] and s['replaced_gh_courtyard']]
        self.assertEqual(len(sites), 392)
        self.assertEqual([s['replaces'] for s in sites if s['replaced_gh_courtyard'] != con[s['replaces']]['land_courtyard_mm']], [])

    def test_generate_reads_no_removed_header(self):
        import generate
        try:
            generate.generate()
        except KeyError as e:  # the J900001 defect; any later stop is a fit search on the re-placed boards
            self.fail('generate.py reads a removed header: %s' % e)
        except ValueError:
            pass


class LinkParts(unittest.TestCase):
    def test_synced_boards_carry_the_link_parts(self):
        gate = json.loads((ROOT / 'design/stack/geometry/links/link-gate.json').read_text())
        placed = {l['id'] for l in gate['links'] if l.get('placed')}
        k = sg.link_part_refs(ROOT / sg.BOARD_FILES['K'])
        self.assertEqual(len(k), 62)
        text = (ROOT / sg.BOARD_FILES['K']).read_text()
        ids = {block.split('(property "LinkId" "', 1)[1].split('"', 1)[0]
               for block in text.split('\n\t(footprint "')[1:] if '(property "LinkId"' in block.split('\n\t\t(pad ', 1)[0]}
        self.assertTrue(ids <= placed, sorted(ids - placed))

    def test_pre_sync_boards_carry_none(self):
        for key in ('K', 'JL', 'JR'):
            blob = subprocess.run(['git', 'show', '%s:%s' % (PRE_SYNC, sg.BOARD_FILES[key])], cwd=ROOT,
                                  capture_output=True, check=True).stdout
            path = ROOT / '.circuit-cache' / ('ds377-pre-sync-%s.kicad_pcb' % key)
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(blob)
            self.assertEqual(sg.link_part_refs(path), frozenset(), key)


if __name__ == '__main__':
    unittest.main()
