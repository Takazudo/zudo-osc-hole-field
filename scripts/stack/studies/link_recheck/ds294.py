"""DS-294: the link re-check re-run that changes only the input record. Reads the two master exports of
export_twice.sh, the re-run record and mutation record, and the 10791711 record (git show). Writes OUT.json; exit 1 on
a STOP: two exports that differ beyond the date line, a master.net whose date-stripped hash differs from the two
exports, or a result row that differs from 10791711.
Usage: ds294.py OUT.json"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check as C  # noqa: E402

ROOT = C.ROOT
BASE = '10791711'
STUDY = 'scripts/stack/studies/link_recheck'
EXP = '.circuit-cache/link-recheck/master-export'


def show(path):
    return json.loads(subprocess.run(['git', 'show', f'{BASE}:{path}'], cwd=ROOT, capture_output=True,
                                     check=True).stdout)


def main(out):
    stops = []
    a, b = (C.stripped_sha(f'{EXP}/master-{x}.net') for x in 'ab')
    diff = (ROOT / EXP / 'diff-a-b.txt').read_text().splitlines()
    changed = [ln for ln in diff if ln.startswith(('<', '>'))]
    only_date = len(changed) == 2 and all(C.DATE_LINE.match(ln[2:].encode()) for ln in changed)
    used = C.stripped_sha(C.MASTER)
    exports = {'command': 'kicad-cli sch export netlist --format kicadsexpr (scripts/partition/regen.sh), twice',
               'export_a': {'raw': C.sha(f'{EXP}/master-a.net'), 'date_stripped': a[0]},
               'export_b': {'raw': C.sha(f'{EXP}/master-b.net'), 'date_stripped': b[0]},
               'diff_lines': changed, 'differ_only_in_the_date_line': only_date and a[0] == b[0],
               'master_net_used': {'raw': C.sha(C.MASTER), 'date_stripped': used[0]},
               'master_net_used_equals_exports_date_stripped': used[0] == a[0]}
    if not exports['differ_only_in_the_date_line']:
        stops.append('two master exports differ beyond the date line')
    if not exports['master_net_used_equals_exports_date_stripped']:
        stops.append('master.net used differs from a fresh export beyond the date line')
    new = json.loads((ROOT / STUDY / 'link-check-stage3.json').read_text())
    old = show(f'{STUDY}/link-check-stage3.json')
    keys = sorted((set(new) | set(old)) - {'inputs'})
    rows = {k: new.get(k) == old.get(k) for k in keys}
    mut = json.loads((ROOT / STUDY / 'mutations.json').read_text()) == show(f'{STUDY}/mutations.json')
    inp_new, inp_old = new['inputs']['sha256'], old['inputs']['sha256']
    inputs = {f: ('equal' if inp_new.get(f) == inp_old.get(f) else 'differs') for f in sorted(set(inp_new) | set(inp_old))}
    if not all(rows.values()) or not mut:
        stops.append('a result row differs from ' + BASE + ': ' + ', '.join([k for k, v in rows.items() if not v] +
                                                                         ([] if mut else ['mutations'])))
    res = {'decision': 'DS-294 (1): link re-check re-run changing only the input record; unvalidated drafts; '
                       'nothing adopted; #318 HOLD',
           'stop': stops or None, 'base_record': BASE, 'master_exports': exports,
           'rows_equal_to_base': rows, 'mutations_equal_to_base': mut,
           'input_raw_hashes_against_base': inputs,
           'timestamped_exports': new['inputs']['timestamped_exports'],
           'lost_copy': new['inputs']['master_net_lost_copy'],
           'durable_copy': '/mnt/project-files/osc-fh12-variant/master.net (the master.net used by this re-run)'}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({'stop': res['stop'], 'only_date': exports['differ_only_in_the_date_line'],
                      'used_eq': exports['master_net_used_equals_exports_date_stripped'],
                      'rows_equal': all(rows.values()), 'mut_equal': mut,
                      'inputs_differ': [f for f, v in inputs.items() if v != 'equal']}))
    return 1 if stops else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
