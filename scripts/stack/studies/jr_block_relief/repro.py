"""JR block relief study (DS-327): the Reproducibility row, run 1 against run 2 of stages 2 and 3. Host python.

Usage: repro.py OUT.json
Compares every file of run 1 with the file of the same relative path in run 2, over the four run folders under
.circuit-cache/ (jr-relief2-run, -scratch, -proof, -trial). Terms (DS-287): boards, move lists, records, pictures and
proposals byte-identical; the one normalisation is the run folder name ("run1"/"run2") inside path strings that a
record names, which is replaced before the compare and counted. Timing fields (process_sec, cause_record_process_sec,
wall seconds, heavy-guard and log lines) are not results and are removed before the compare; each removal is counted.
A hash list (files.sha256) may differ only in rows of JSON records that are themselves equal after those terms.
Native DRC (drc.json, drc-summary.json): parity items, courtyard items, per-type and unconnected counts and the error
items; a capped type (199) is a floor. Exit 1 when any compared file differs. Unvalidated draft tooling.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
C = ROOT / '.circuit-cache'
TREES = ('jr-relief2-run', 'jr-relief2-scratch', 'jr-relief2-proof', 'jr-relief2-trial')
TIMING = ('process_sec', 'cause_record_process_sec', 'process_sec_note', 'wall_sec', 'elapsed_sec', 'seconds', 'wall')
SKIP_NAMES = ('wall.txt',)


def strip(o, n):
    if isinstance(o, dict):
        out = {}
        for k, v in o.items():
            if k in TIMING or k.endswith('_sec'):
                n[0] += 1
                continue
            out[k] = strip(v, n)
        return out
    if isinstance(o, list):
        return [strip(v, n) for v in o]
    return o


def drc_view(o):
    d = o
    if 'violations' in o:   # full DRC report
        by = {}
        for v in o['violations']:
            by[v['type'] + '/' + v['severity']] = by.get(v['type'] + '/' + v['severity'], 0) + 1
        return {'per_type': dict(sorted(by.items())), 'parity': len(o.get('schematic_parity', [])),
                'unconnected': len(o.get('unconnected_items', [])),
                'errors': sorted(json.dumps([v['type'], v['description'], sorted(i['description'] for i in v['items'])]) for v in o['violations']
                                 if v['severity'] == 'error'),
                'courtyard': sorted(json.dumps([v['type'], sorted(i['description'] for i in v['items'])]) for v in o['violations']
                                    if v['type'].startswith('courtyard'))}
    return {k: d.get(k) for k in ('rule_errors', 'schematic_parity_issues', 'unconnected_items', 'per_type', 'errors', 'fh12_clearance_items')}


def json_equal_after_terms(x, y):
    try:
        jx, jy = json.loads(x), json.loads(y)
    except ValueError:
        return False
    return json.dumps(strip(jx, [0]), sort_keys=True).replace('run1', 'runN') == json.dumps(strip(jy, [0]), sort_keys=True).replace('run2', 'runN')


def hash_list_equal_after_terms(f, g):
    """A hash list whose rows differ only for JSON records that are themselves equal after the named terms."""
    ra = dict(reversed(l.split(None, 1)) for l in f.read_text().splitlines() if l.strip())
    rb = dict(reversed(l.split(None, 1)) for l in g.read_text().splitlines() if l.strip())
    if set(ra) != set(rb):
        return False
    return all(ra[k] == rb[k] or (k.endswith('.json') and (f.parent / k).exists() and (g.parent / k).exists()
                                  and json_equal_after_terms((f.parent / k).read_bytes(), (g.parent / k).read_bytes())) for k in ra)


def main(out_p):
    rows, diff, norm, tim, n = [], [], 0, 0, 0
    for t in TREES:
        a, b = C / t / 'run1', C / t / 'run2'
        if not a.exists():
            continue
        for f in sorted(p for p in a.rglob('*') if p.is_file()):
            rel = f.relative_to(a)
            if f.name in SKIP_NAMES or f.suffix == '.log':
                continue
            g = b / rel
            n += 1
            if not g.exists():
                diff.append({'file': f'{t}/{rel}', 'why': 'missing in run 2'})
                continue
            x, y = f.read_bytes(), g.read_bytes()
            if x == y:
                continue
            how = 'bytes'
            same = False
            if f.suffix == '.json':
                try:
                    jx, jy = json.loads(x), json.loads(y)
                except ValueError:
                    jx = jy = None
                if jx is not None:
                    if 'drc' in str(rel) and (f.name in ('drc.json', 'drc-summary.json')):
                        same = drc_view(jx) == drc_view(jy)
                        how = 'DRC terms (DS-287)'
                    else:
                        c = [0]
                        sx = json.dumps(strip(jx, c), sort_keys=True).replace('run1', 'runN')
                        sy = json.dumps(strip(jy, [0]), sort_keys=True).replace('run2', 'runN')
                        if sx == sy:
                            same = True
                            how = 'run folder name and timing fields'
                            tim += c[0]
                            norm += 1
            elif f.name == 'files.sha256':
                if hash_list_equal_after_terms(f, g):
                    same = True
                    how = 'hash rows of records that are equal after the timing fields'
                    norm += 1
            else:
                if x.replace(b'run1', b'runN') == y.replace(b'run2', b'runN'):
                    same = True
                    how = 'run folder name'
                    norm += 1
            rows.append({'file': f'{t}/{rel}', 'equal_after': how if same else None})
            if not same:
                diff.append({'file': f'{t}/{rel}', 'why': f'differs ({how})', 'sha256_run1': hashlib.sha256(x).hexdigest(),
                             'sha256_run2': hashlib.sha256(y).hexdigest()})
    res = {'schema_version': 1, 'rule': __doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(), 'files_compared': n,
           'byte_identical': n - len(rows), 'equal_after_named_terms': sum(1 for r in rows if r['equal_after']),
           'normalised_files': norm, 'timing_fields_removed': tim, 'differences': diff, 'pass': not diff and n > 0,
           'term_rows': rows}
    Path(out_p).write_text(json.dumps(res, indent=1) + '\n')
    print('compared', n, 'byte-identical', res['byte_identical'], 'after terms', res['equal_after_named_terms'], 'differ', len(diff))
    sys.exit(0 if res['pass'] else 1)


if __name__ == '__main__':
    main(sys.argv[1])
