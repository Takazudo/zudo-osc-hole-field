"""Preserve the pre-split checks and exercise the required gate's shell command."""
import itertools
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/checks'))
import python_test_shards  # noqa: E402

BASE = '0755535b46939c82d70703277b347bc4ebb7252a'
BUILD_STEP = '      - name: Build documentation site\n'
WIND_AUDIT_STEP = (
    '      - name: Audit zudo-wind utility candidates\n'
    '        run: pnpm --dir doc exec zfb wind audit --project-root . --fail-on error\n\n')
UNIT_STEP = '      - name: Run Python unit tests\n'
UNIT_COMMAND = '        run: bash scripts/checks/run-python-tests.sh\n'
CURRENT_COMMAND = '        run: bash scripts/checks/run-python-tests.sh current\n'
ZONES_ONLY_STEP = (
    '      - name: Check that the plane step writes only its zones and refuses a footprint change\n'
    '        timeout-minutes: 10\n'
    '        run: bash scripts/pcbgen/test_prepare_zones_only.sh\n\n')
MONITOR_STEP = '      - name: Run native monitor/permit candidate checks\n'
NATIVE_SETUP_STEP = '      - name: Install pinned browser test dependencies\n'
NATIVE_SETUP_ID = '        id: native-setup\n'
NATIVE_IF = "        if: ${{ !cancelled() && steps.native-setup.outcome == 'success' }}\n"
NATIVE_NOTE = ('      # DS-384: the native steps run after a unit-test failure (the job still fails), '
               'so one CI run reports them all.\n')
WORKER_NOTE = ('      # DS-384, DS-399: each native step runs after an earlier failure (the job still fails), '
               'so one CI run reports them all.\n')


def run_native_after_unit_failure(setup, checks):
    """DS-384/DS-386 reviewed addition: python-checks names its setup step and runs every later step after a unit failure."""
    assert setup.count(NATIVE_SETUP_STEP) == 1
    setup = setup.replace(NATIVE_SETUP_STEP, NATIVE_SETUP_STEP + NATIVE_SETUP_ID, 1)
    unit, rest = checks.split('\n\n', 1)
    steps = re.findall(r'      - name: [^\n]*\n', rest)
    for i, step in enumerate(steps):
        rest = rest.replace(step, ('' if i else NATIVE_NOTE) + step + NATIVE_IF, 1)
    return setup, unit + '\n\n' + rest


def move_unit_run_to_workers(checks):
    """DS-399 reviewed change: the current-tree unit step leaves python-checks for the shard worker jobs; the native
    steps keep their setup id and run conditions, and the note names both rulings."""
    unit, rest = checks.split('\n\n', 1)
    assert unit + '\n' == UNIT_STEP + CURRENT_COMMAND and rest.count(NATIVE_NOTE) == 1
    return rest.replace(NATIVE_NOTE, WORKER_NOTE, 1)


OPTICAL_COMMAND = '        run: bash scripts/kicad/run.sh python3 scripts/pcbgen/check_stage_optical.py --disposable\n'
OPTICAL_BLOCK = ('        run: |\n'
                 '          bash scripts/kicad/run.sh python3 scripts/pcbgen/check_stage_optical.py --disposable\n'
                 '          bash scripts/kicad/run.sh python3 scripts/pcbgen/check_stage_optical_plane_mutations.py\n')


def add_plane_mutations(checks):
    """Review of f8b20d85 (items 1-3): the stage-optical step also runs the In1 plane mutation checks."""
    assert checks.count(OPTICAL_COMMAND) == 1
    return checks.replace(OPTICAL_COMMAND, OPTICAL_BLOCK, 1)


def shard_command(name):
    return f'        run: bash scripts/checks/run-python-tests.sh current {name}\n'


def shard_job(name):
    return f'python-unit-{name}'
REPLAY_STEP = (
    '      - name: Replay superseded studies at their pinned commits\n'
    '        run: bash scripts/checks/run-python-tests.sh frozen\n\n')
# Records every python3 invocation instead of running tests, so the runner's
# routing can be compared on the real tree in seconds.
STAND_IN = '''#!/usr/bin/env bash
if [[ "${1:-}" == scripts/checks/python_test_shards.py ]]; then
  exec "$REAL_PYTHON" "$@"
fi
printf '%s\\n' "$*" >> "$STAND_IN_LOG"
if [[ "${2:-}" == replay ]]; then
  echo 'Ran 3 tests in frozen study worktrees'
else
  echo 'Ran 1 test in 0.000s'
fi
'''


def jobs(source):
    return {m.group(1): m.group(2) for m in re.finditer(
        r'^  ([a-z0-9-]+):\n(.*?)(?=^  [a-z0-9-]+:\n|\Z)',
        source.split('\njobs:\n', 1)[1], re.M | re.S)}


def header(name):
    return f'    name: {name}\n    runs-on: ubuntu-latest\n    timeout-minutes: 30\n\n'


def run_command(step):
    return shlex.split(step.split('        run: ', 1)[1])


class JobSplitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = subprocess.check_output(
            ['git', 'show', BASE + ':.github/workflows/check.yml'],
            cwd=ROOT, text=True)
        cls.after = (ROOT / '.github/workflows/check.yml').read_text()
        cls.old = jobs(cls.before)
        cls.new = jobs(cls.after)
        old = cls.old['python-tests']
        cls.setup = old[old.index('    steps:'):old.index(UNIT_STEP)]
        cls.checks = old[old.index(UNIT_STEP):old.index(
            '      - name: Check aggregate source regeneration')]
        cls.aggregate = old[old.index('      - name: Check aggregate source regeneration'):]

    def test_trigger_permissions_and_unrelated_jobs_unchanged(self):
        self.assertEqual(self.before.split('\njobs:\n')[0],
                         self.after.split('\njobs:\n')[0])
        # The documentation job is the pre-split job plus exactly one reviewed
        # addition: the zudo-wind candidate audit introduced with the
        # zudo-circuit-doc 0.3.0 / zfb 5.2.2 host migration (#154). Any other
        # change to that job still fails here.
        self.assertIn(BUILD_STEP, self.old['documentation'])
        expected = self.old['documentation'].replace(BUILD_STEP, WIND_AUDIT_STEP + BUILD_STEP, 1)
        self.assertEqual(expected, self.new['documentation'].split(
            '  # Preserve the required check name;')[0])
        self.assertEqual(self.old['board-drc'], self.new['board-drc'])
        self.assertEqual(set(self.new), {'documentation', 'python-tests', 'python-checks',
                                         'frozen-replay', 'aggregate-regeneration', 'board-drc',
                                         *map(shard_job, python_test_shards.SHARDS)})

    def test_all_workers_keep_exact_setup_and_all_checks(self):
        # The pre-split unit-test command appears exactly once and is the only
        # line of the checks that the split replaces.
        self.assertEqual(self.checks.count(UNIT_COMMAND), 1)
        self.assertEqual(self.checks.index(UNIT_COMMAND), len(UNIT_STEP))
        current_checks = self.checks.replace(UNIT_COMMAND, CURRENT_COMMAND, 1)
        # One reviewed addition after the split: the plane-step zones-only
        # regression (DS-326, DS-328). Any other change to the job still fails.
        self.assertEqual(current_checks.count(MONITOR_STEP), 1)
        current_checks = current_checks.replace(MONITOR_STEP, ZONES_ONLY_STEP + MONITOR_STEP, 1)
        # A second reviewed addition (DS-384, DS-386): the native steps after the unit tests run even when
        # the unit tests fail, the job still failing. Old: they were skipped. Reason: the skip hid regressions.
        native_setup, native_checks = run_native_after_unit_failure(self.setup, current_checks)
        # A third reviewed change (DS-399): the current-tree unit step moves into one worker job per named shard,
        # each with the unchanged pre-split setup and its own 30-minute budget. Reason: the all-roots run passed the
        # 30-minute limit of python-checks (run 49071185844) and every native step after it was skipped.
        native_checks = move_unit_run_to_workers(native_checks)
        # A fourth reviewed change (review of f8b20d85, items 1-3): the stage-optical step also runs
        # check_stage_optical_plane_mutations.py. Old: the check alone. Reason: no failing mutation covered in1_plane.
        native_checks = add_plane_mutations(native_checks)
        for key, name, setup, body in (
            ('python-checks', 'Python and native checks', native_setup, native_checks),
            ('frozen-replay', 'Superseded study replay', self.setup, REPLAY_STEP),
            ('aggregate-regeneration', 'Aggregate source regeneration', self.setup, self.aggregate),
            *((shard_job(n), f'"Python unit tests: {n}"', self.setup, UNIT_STEP + shard_command(n) + '\n')
              for n in python_test_shards.SHARDS),
        ):
            with self.subTest(job=key):
                self.assertEqual(self.new[key], header(name) + setup + body)

    def test_two_unit_commands_cover_the_pre_split_command(self):
        self.assertNotIn(UNIT_COMMAND, self.after)
        # DS-399: the plain current command is replaced by one command per shard, each exactly once.
        self.assertNotIn(CURRENT_COMMAND, self.after)
        for name in python_test_shards.SHARDS:
            self.assertEqual(self.after.count(shard_command(name)), 1)
        self.assertEqual(self.after.count(REPLAY_STEP), 1)
        commands = {mode: run_command(step) for mode, step in (
            ('all', UNIT_COMMAND), ('current', CURRENT_COMMAND), ('frozen', REPLAY_STEP))}
        commands.update({'shard ' + n: run_command(shard_command(n)) for n in python_test_shards.SHARDS})
        with tempfile.TemporaryDirectory() as directory:
            stand_in = Path(directory) / 'python3'
            stand_in.write_text(STAND_IN)
            stand_in.chmod(0o755)
            calls, outputs = {}, {}
            for mode, command in commands.items():
                log = Path(directory) / (mode + '.log')
                log.write_text('')
                env = {**os.environ, 'PATH': f'{directory}:{os.environ["PATH"]}',
                       'STAND_IN_LOG': str(log), 'REAL_PYTHON': sys.executable}
                env.pop('PYTHONPATH', None)
                result = subprocess.run(command, cwd=ROOT, env=env, text=True,
                                        capture_output=True, timeout=300)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                calls[mode] = log.read_text().splitlines()
                outputs[mode] = result.stdout.splitlines()
        replay = 'scripts/checks/frozen_studies.py replay'
        self.assertEqual(calls['frozen'], [replay])
        self.assertNotIn(replay, calls['current'])
        self.assertEqual(calls['all'].count(replay), 1)
        visited = [call for call in calls['all'] if call != replay]
        self.assertGreater(len(visited), 0)
        self.assertEqual(calls['current'], visited)
        self.assertEqual(sorted(calls['current'] + calls['frozen']), sorted(calls['all']))
        # DS-399: the shards run disjoint parts of current whose union, in order, is exactly current.
        shard_calls = [calls['shard ' + n] for n in python_test_shards.SHARDS]
        self.assertTrue(all(shard_calls))
        self.assertEqual(sorted(sum(shard_calls, [])), sorted(calls['current']))
        self.assertEqual(len(set(sum(shard_calls, []))), len(calls['current']))
        for part in shard_calls:
            self.assertEqual(part, [c for c in calls['current'] if c in part])
        discovered = len(visited)
        self.assertIn(f'Python unit tests: {discovered + 3} tests ran.', outputs['all'])
        self.assertIn(f'Current-tree Python unit tests: {discovered} tests ran.',
                      outputs['current'])
        self.assertIn('Superseded study replay: 3 tests ran.', outputs['frozen'])
        # Every line of the pre-split output except its total appears in exactly
        # one of the two split outputs.
        def body(lines):
            return [line for line in lines if not re.search(r': \d+ tests ran\.$', line)]
        self.assertEqual(sorted(body(outputs['current']) + body(outputs['frozen'])),
                         sorted(body(outputs['all'])))

    def test_required_gate_is_unconditional_and_checks_every_result(self):
        # DS-399. Old: the gate required three results. New: it also requires every shard worker. Reason: the
        # unit run moved into the shard workers; a failed, cancelled, skipped or absent worker must fail the gate.
        names = list(python_test_shards.SHARDS)
        variables = ['TEST_RESULT', 'FROZEN_RESULT', 'REGEN_RESULT'] + [
            f"UNIT_{n.upper().replace('-', '_')}_RESULT" for n in names]
        jobs_ = ['python-checks', 'frozen-replay', 'aggregate-regeneration'] + [shard_job(n) for n in names]
        env = ''.join(f'          {v}: ${{{{ needs.{j}.result }}}}\n' for v, j in zip(variables, jobs_))
        test = ' && '.join(f'test "${v}" = success' for v in variables)
        self.assertEqual(self.new['python-tests'], f'''    name: Python unit tests
    runs-on: ubuntu-latest
    timeout-minutes: 30
    needs: [{', '.join(jobs_)}]
    if: ${{{{ always() }}}}
    steps:
      - name: Require every verification job to succeed
        env:
{env}        run: |
          {test}

''')

    def test_gate_rejects_failure_cancelled_skipped_and_missing_results(self):
        command = self.new['python-tests'].split('        run: |\n', 1)[1]
        command = '\n'.join(line[10:] for line in command.splitlines())
        variables = re.findall(r'^          ([A-Z0-9_]+): ', self.new['python-tests'], re.M)
        self.assertEqual(len(variables), 3 + len(python_test_shards.SHARDS))
        bad = ('failure', 'cancelled', 'skipped', '')
        # All success; every single deviation; every pair of deviations.
        cases = [{}] + [{v: b} for v in variables for b in bad] + [
            {v: b, w: c} for v, w in itertools.combinations(variables, 2) for b in bad for c in bad]
        for case in cases:
            with self.subTest(**{k.lower(): v for k, v in case.items()}):
                values = {v: case.get(v, 'success') for v in variables}
                result = subprocess.run(['bash', '-e', '-c', command], env={**os.environ, **values})
                self.assertEqual(result.returncode == 0, not case)

    def test_every_root_is_in_exactly_one_shard_and_mutations_fail(self):
        output = subprocess.check_output(
            ['find', 'scripts', 'design', '-path', 'design/architecture-278/implementation/stage17-native-x0x-001',
             '-prune', '-o', '-type', 'f', '-name', 'test_*.py', '-print'], cwd=ROOT, text=True)
        roots = sorted({str(Path(p).parent) for p in output.split()})
        assigned = python_test_shards.assign(roots)
        self.assertEqual(sorted(sum(assigned.values(), [])), roots)
        self.assertTrue(all(assigned.values()))
        for name in python_test_shards.SHARDS:
            with self.subTest(removed_shard=name):
                fewer = {k: v for k, v in python_test_shards.SHARDS.items() if k != name}
                with self.assertRaisesRegex(ValueError, 'belongs to 0 shards'):
                    python_test_shards.assign(roots, fewer)
        with self.assertRaisesRegex(ValueError, 'belongs to 0 shards'):
            python_test_shards.assign(roots + ['tools/unassigned'])
        overlap = {**python_test_shards.SHARDS, 'extra': {'include': ('scripts/checks',), 'exclude': ()}}
        with self.assertRaisesRegex(ValueError, 'belongs to 2 shards'):
            python_test_shards.assign(roots, overlap)
        # A shard without its worker job, or a worker without its shard, fails the workflow comparison.
        workers = {k[len('python-unit-'):] for k in self.new if k.startswith('python-unit-')}
        self.assertEqual(workers, set(python_test_shards.SHARDS))


if __name__ == '__main__':
    unittest.main()
