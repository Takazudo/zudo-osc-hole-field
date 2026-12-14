"""FA stage 1a (DS-350): the generated block of the board rule files."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen import board_rules as br  # noqa: E402

SETS = {'a': {'comment': '# rule set a', 'rules': ['(rule "a1" (constraint clearance (min 0.2mm)))']},
        'b': {'comment': '# rule set b', 'rules': ['(rule "b1" (constraint clearance (min 0.3mm)))',
                                                   '(rule "b2" (constraint clearance (min 0.4mm)))']}}


def rules_file(tmp, assignments, sets=SETS):
    path = Path(tmp) / 'rules.json'
    path.write_text(json.dumps({'schema_version': 1, 'rule_sets': sets, 'assignments': assignments}))
    return path


class TrackedList(unittest.TestCase):
    def test_tracked_list_matches_every_rule_file(self):
        # FA stage 1c (DS-374). Old: no assignment, every rule file unchanged. New: fh12-lands on K, JL, JR, the P
        # layout board and O1, O3, O5; clt-socket-npth on EL. Reason: stage 1c applies the stage 1a rule list.
        # DS-388 step B. Old: fh12-lands alone on O1, O3, O5. New: fh12-lands then fh12-escape-neckdown there.
        # Reason: the FH12 pin 6 escape needs 0.15 mm Default-class necks inside the courtyard-grown area.
        # DS-392 (2). Old: clt-socket-npth alone on EL. New: then el-socket-neckdown (a1) and el-socket-clearance (a2).
        # Reason: EL's open envelope nets get the CLT socket neck-down and 0.15 mm Default-to-Default clearance.
        # DS-403. Old: clt-socket-npth, el-socket-neckdown and el-socket-clearance on EL. New: clt-socket-npth alone,
        # and the two EL rule sets leave the list. Reason: four-layer EL routes at 0.20 mm without the areas.
        sets, assignments = br.load_rules(br.RULES)
        self.assertEqual(assignments, {**{b: ['fh12-lands'] for b in (
            'osc-core', 'osc-jack-left', 'osc-jack-right', 'osc-control/osc-control-layout')},
            **{b: ['fh12-lands', 'fh12-escape-neckdown'] for b in ('osc-octave-1', 'osc-octave-3', 'osc-octave-5')},
            'osc-stage-optical': ['clt-socket-npth']})
        self.assertEqual(sorted(sets), ['clt-socket-npth', 'fh12-escape-neckdown', 'fh12-lands'])
        plan = br.plan(ROOT / 'boards', sets, assignments)
        self.assertTrue(plan)
        for path, (current, new) in plan.items():
            self.assertEqual(new, current, path)
        self.assertEqual(br.main(['--check']), 0)

    def test_tracked_rule_texts_equal_the_study_texts(self):
        sets, _ = br.load_rules(br.RULES)
        self.assertEqual(len(sets['fh12-lands']['rules']), 2)
        self.assertIn("memberOfFootprint('J7?????')", sets['fh12-lands']['rules'][0])
        self.assertIn("memberOfFootprint('J60?01')", sets['clt-socket-npth']['rules'][0])


class BoardPlaceholder(unittest.TestCase):
    def test_board_placeholder_names_the_folder(self):
        sets = {'p': {'comment': '# per board', 'rules': ["(rule \"p\" (condition \"A.enclosedByArea('pcbgen:{board}:x')\") (constraint track_width (min 0.15mm)))"]}}
        with tempfile.TemporaryDirectory() as tmp:
            boards = Path(tmp) / 'boards'
            for b in ('osc-x', 'osc-y'):
                (boards / b).mkdir(parents=True)
            plan = br.plan(boards, sets, {'osc-x': ['p'], 'osc-y': ['p']})
            texts = {path.parent.name: new for path, (_, new) in plan.items()}
            self.assertIn("pcbgen:osc-x:x", texts['osc-x'])
            self.assertIn("pcbgen:osc-y:x", texts['osc-y'])
            self.assertNotIn('{board}', texts['osc-x'] + texts['osc-y'])


class Generator(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.boards = Path(self.tmp.name) / 'boards'
        for b in ('osc-x', 'osc-y'):
            (self.boards / b).mkdir(parents=True)
        self.head = '(version 1)\n(rule "own" (constraint clearance (min 0.1mm)))\n'
        (self.boards / 'osc-x' / 'osc-x.kicad_dru').write_text(self.head)

    def tearDown(self):
        self.tmp.cleanup()

    def run_rules(self, assignments, *extra):
        return br.main(['--rules', str(rules_file(self.tmp.name, assignments)), '--boards-dir', str(self.boards), *extra])

    def dru(self, b):
        p = self.boards / b / f'{b}.kicad_dru'
        return p.read_text() if p.exists() else None

    def test_empty_list_is_byte_identical(self):
        before = (self.boards / 'osc-x' / 'osc-x.kicad_dru').read_bytes()
        self.assertEqual(self.run_rules({}), 0)
        self.assertEqual((self.boards / 'osc-x' / 'osc-x.kicad_dru').read_bytes(), before)
        self.assertIsNone(self.dru('osc-y'))

    def test_block_is_appended_and_hand_text_kept(self):
        self.run_rules({'osc-x': ['a', 'b']})
        text = self.dru('osc-x')
        self.assertTrue(text.startswith(self.head))
        self.assertEqual(text[len(self.head):].splitlines(),
                         [br.BEGIN, '# rule set a', SETS['a']['rules'][0], '# rule set b', *SETS['b']['rules'], br.END])

    def test_rerun_is_idempotent_and_reassignment_replaces_the_block(self):
        self.run_rules({'osc-x': ['a', 'b']})
        once = self.dru('osc-x')
        self.run_rules({'osc-x': ['a', 'b']})
        self.assertEqual(self.dru('osc-x'), once)
        self.assertEqual(self.run_rules({'osc-x': ['a', 'b']}, '--check'), 0)
        self.run_rules({'osc-x': ['b']})
        self.assertNotIn('# rule set a', self.dru('osc-x'))
        self.assertEqual(self.dru('osc-x').count(br.BEGIN), 1)

    def test_removing_the_assignment_restores_the_original_bytes(self):
        self.run_rules({'osc-x': ['a']})
        self.assertEqual(self.run_rules({}, '--check'), 1)
        self.run_rules({})
        self.assertEqual(self.dru('osc-x'), self.head)

    def test_a_board_without_a_rule_file_gets_one(self):
        self.run_rules({'osc-y': ['a']})
        self.assertEqual(self.dru('osc-y'), '(version 1)\n' + '\n'.join([br.BEGIN, '# rule set a', SETS['a']['rules'][0], br.END]) + '\n')

    def test_a_file_stem_key_writes_that_board_file(self):
        (self.boards / 'osc-x' / 'osc-x-layout.kicad_dru').write_text(self.head)
        self.run_rules({'osc-x/osc-x-layout': ['a']})
        self.assertEqual(self.dru('osc-x'), self.head)
        self.assertEqual((self.boards / 'osc-x' / 'osc-x-layout.kicad_dru').read_text(),
                         self.head + '\n'.join([br.BEGIN, '# rule set a', SETS['a']['rules'][0], br.END]) + '\n')
        with self.assertRaises(ValueError):
            self.run_rules({'osc-x/a/b': ['a']})

    def test_check_reports_drift_without_writing(self):
        self.assertEqual(self.run_rules({'osc-x': ['a']}, '--check'), 1)
        self.assertEqual(self.dru('osc-x'), self.head)

    def test_refusals(self):
        with self.assertRaises(ValueError):
            self.run_rules({'osc-x': ['zzz']})
        with self.assertRaises(FileNotFoundError):
            self.run_rules({'osc-none': ['a']})
        (self.boards / 'osc-x' / 'osc-x.kicad_dru').write_text(self.head + br.BEGIN + '\n')
        with self.assertRaisesRegex(ValueError, 'malformed'):
            self.run_rules({})
        bad = dict(SETS, c={'comment': 'no hash', 'rules': ['(rule "c")']})
        with self.assertRaises(ValueError):
            br.load_rules(rules_file(self.tmp.name, {}, bad))

    def test_fa_assignment_reproduces_the_candidate_rule_items(self):
        """With the FA assignment the K file equals the eight-layer K candidate's file, less the two marker lines."""
        target = Path('/mnt/project-files/osc-fh12-variant/eight-layer/boards/v8-osc-core/osc-core.kicad_dru')
        if not target.exists():
            self.skipTest('durable candidate not mounted')
        shutil.copy(ROOT / 'boards/osc-core/osc-core.kicad_dru', self.boards / 'osc-x' / 'osc-x.kicad_dru')
        sets, _ = br.load_rules(br.RULES)
        rules = rules_file(self.tmp.name, {'osc-x': ['fh12-lands']}, sets)
        br.main(['--rules', str(rules), '--boards-dir', str(self.boards)])
        got = [l for l in self.dru('osc-x').splitlines() if l not in (br.BEGIN, br.END)]
        self.assertEqual(got, target.read_text().splitlines())


if __name__ == '__main__':
    unittest.main()
