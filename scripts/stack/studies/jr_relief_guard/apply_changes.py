"""JR relaxed-guard relief study (DS-337): rebuild the copied scripts from scripts/stack/studies/jr_block_relief/ at SOURCE
and apply the edit table, then write scripts-diff.json. Host python; writes only into this folder.

Copy rule: 'jr-relief2-' -> 'jr-relief-guard/' (every work, seed, scratch, proof, trial and log folder moves under
.circuit-cache/jr-relief-guard/) and 'jr_block_relief' -> 'jr_relief_guard' (script folder). Nothing else is
substituted. Each edit is listed with file, source line, old and new text, reason and class; it must apply exactly once.
Classes: 'board data', 'correctness' (output byte-identical with the edit alone), 'ruled method change' (cites DS-337).
Exit 1 when an edit does not apply exactly once or when a change has another class ('other').
Parameters (environment, read by the edited scripts): JRG_GUARD_SLACK_MM (default 0), JRG_SEARCH_OTHER_INSTANCES
('1' = on, default off), JRG_SKIP_LEVEL1 ('1' = level 1 not run). At their defaults every edited script behaves as at SOURCE.
Usage: apply_changes.py   (any directory). Unvalidated draft tooling.
"""
import difflib
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SOURCE = '1d8e7f4bbbc31af5f9a85938e9b61b6ece1415a2'
SRC = 'scripts/stack/studies/jr_block_relief'
CLASSES = {'board data': 'a value from the board data',
           'correctness': 'output byte-identical with the edit alone',
           'ruled method change': 'DS-337 (brief mc04-jr-relief-guard-study-brief-20261205.md Revision 2)'}
COPY_RULE = [('jr-relief2-', 'jr-relief-guard/'), ('jr_block_relief', 'jr_relief_guard')]
SKIP = {'readme.py', 'result.py', 'durable.sh', 'repro.py'}
C_COR, C_RULE = 'correctness', 'ruled method change'
R_SLACK = ('DS-337 guard_slack_mm: an M1 bypass distance or M2 node-pad distance may exceed its base value by at most '
           'JRG_GUARD_SLACK_MM; at 0 the comparison is the original')
R_M2MET = 'DS-337 stage 2: guards() gains an M2 met-flag check (Guard.ok already had it); no M2 met flag may be lost at any slack'
R_OTHER = ('DS-337 search_other_instances: a part whose pad lies in a reserve of another instance is seat-searched once, in '
           'its own region instance, against the reserves of both instances, unless it was already moved; a part moves at '
           'most once per run; off = unsearched as before')
R_L1 = 'DS-337: level 1 is not run in this study (its rows are not reported); level 2 starts from the base as before'
R_IMPORT = 'import os for the parameters (no behaviour change)'

OTHER_BLOCK_OLD = """            for e in order:
                if B.parts[e]['instance'] != inst:
                    unseated[e] = {'reason': 'pad in the reserve but the part belongs to another instance', 'owner': evict[e][1]}
                    continue
                q, dx, dy, tried = find_seat(S, G, e, zones)
                if q is not None:
                    S.apply(e, q, dx, dy)
                    seated[e] = {'dx': dx, 'dy': dy, 'flip': False, 'move_mm': round(math.hypot(dx, dy), 4), 'owner': evict[e][1], 'seats_tried': tried['seats']}
                    continue
                q, dx, dy, tried2 = find_seat(S, G, e, zones, flip=True)
                if q is not None:
                    S.apply(e, q, dx, dy, flip=True)
                    flips[e] = {'dx': dx, 'dy': dy, 'flip': True, 'move_mm': round(math.hypot(dx, dy), 4), 'owner': evict[e][1], 'rejections_on_own_face': tried}
                    continue
"""
OTHER_BLOCK_NEW = """            for e in order:
                other = B.parts[e]['instance'] != inst
                if other and not SEARCH_OTHER:
                    unseated[e] = {'reason': 'pad in the reserve but the part belongs to another instance', 'owner': evict[e][1]}
                    continue
                ez = zones
                if SEARCH_OTHER:
                    # DS-337: a part is moved at most once per run; a part of another instance is searched in its own
                    # region instance against the reserves of both instances
                    if e in S.moves:
                        cur = unary_union([pd['g'] for pd in S.cur[e]['pads'] if pd['g'] is not None])
                        if any(z.intersects(cur) for o, z in zones if o != e):
                            unseated[e] = {'reason': 'pad in the reserve; part already moved once in this run (not moved again)',
                                           'owner': evict[e][1], 'other_instance': other}
                        continue
                    if other:
                        pe = B.parts[e]
                        ez = zones + other_zones(B, dump, rules, set_by, removable, owners_by_inst, pe['block_type'], pe['instance'])
                q, dx, dy, tried = find_seat(S, G, e, ez)
                if q is not None:
                    S.apply(e, q, dx, dy)
                    seated[e] = {'dx': dx, 'dy': dy, 'flip': False, 'move_mm': round(math.hypot(dx, dy), 4), 'owner': evict[e][1], 'seats_tried': tried['seats']}
                    if other:
                        seated[e]['other_instance'] = True
                    continue
                q, dx, dy, tried2 = find_seat(S, G, e, ez, flip=True)
                if q is not None:
                    S.apply(e, q, dx, dy, flip=True)
                    flips[e] = {'dx': dx, 'dy': dy, 'flip': True, 'move_mm': round(math.hypot(dx, dy), 4), 'owner': evict[e][1], 'rejections_on_own_face': tried}
                    if other:
                        flips[e]['other_instance'] = True
                    continue
"""
OTHER_UNSEATED_OLD = """                               'guard_bound': bool(G.partners.get(e)) or e in G.m3}
"""
OTHER_UNSEATED_NEW = """                               'guard_bound': bool(G.partners.get(e)) or e in G.m3}
                if other:
                    unseated[e]['other_instance'] = True
"""
OTHER_FN_OLD = """def level2(B, S, G, dump, rules, census, families):
"""
OTHER_FN_NEW = """_ZCACHE = {}


def other_zones(B, dump, rules, set_by, removable, owners_by_inst, fam, inst):
    \"\"\"DS-337: the reserves of another instance (the same ring search as its own pass; cached).\"\"\"
    k = (fam, inst)
    if k not in _ZCACHE:
        owners = owners_by_inst.get(k, [])
        zs = []
        for o in owners:
            rs = ring_search(B, dump, rules, o, set_by.get(o, set()), removable, set(owners))
            if rs['zone'] is not None:
                zs.append((o, rs['zone']))
        _ZCACHE[k] = zs
    return _ZCACHE[k]


def level2(B, S, G, dump, rules, census, families):
"""

EDITS = [
    ('rb_lib.py', 'import math\nimport re\n', 'import math\nimport os\nimport re\n', R_IMPORT, C_COR),
    ('rb_lib.py', 'EPS = 1e-6\n', "EPS = 1e-6\nGUARD_SLACK_MM = float(os.environ.get('JRG_GUARD_SLACK_MM', '0'))  # DS-337 guard_slack_mm\n", R_SLACK, C_RULE),
    ('rb_lib.py', "        if y and x['distance_mm'] is not None and y['distance_mm'] is not None and x['distance_mm'] > y['distance_mm'] + 1e-9:\n            fails.append({'guard': 'M1'",
     "        if y and x['distance_mm'] is not None and y['distance_mm'] is not None and x['distance_mm'] > y['distance_mm'] + GUARD_SLACK_MM + 1e-9:\n            fails.append({'guard': 'M1'",
     R_SLACK, C_RULE),
    ('rb_lib.py', "        if y and x['distance_mm'] > y['distance_mm'] + 1e-9:\n            fails.append({'guard': 'M2'",
     "        if y and x['distance_mm'] > y['distance_mm'] + GUARD_SLACK_MM + 1e-9:\n            fails.append({'guard': 'M2'", R_SLACK, C_RULE),
    ('rb_lib.py', "                          'now_mm': x['distance_mm']})\n    over_a",
     "                          'now_mm': x['distance_mm']})\n        if y and y['met'] and not x['met']:\n"
     "            fails.append({'guard': 'M2 met', 'amp': x['amp'], 'pin': x['pin'], 'pad': f\"{x['part']}.{x['pad']}\"})\n    over_a",
     R_M2MET, C_RULE),
    ('levels.py', 'import math\nimport subprocess\n', 'import math\nimport os\nimport subprocess\n', R_IMPORT, C_COR),
    ('levels.py', "NAMES = {'jr'", "SEARCH_OTHER = os.environ.get('JRG_SEARCH_OTHER_INSTANCES') == '1'  # DS-337 search_other_instances\n"
     "SKIP_LEVEL1 = os.environ.get('JRG_SKIP_LEVEL1') == '1'  # DS-337: level 1 not run\nNAMES = {'jr'", R_OTHER, C_RULE),
    ('levels.py', '<= dmax + 0.0015 for a, b in pairs', '<= dmax + L.GUARD_SLACK_MM + 0.0015 for a, b in pairs', R_SLACK, C_RULE),
    ('levels.py', "x['distance_mm'] > y['distance_mm'] + 1e-9:\n                return False, f\"M1",
     "x['distance_mm'] > y['distance_mm'] + L.GUARD_SLACK_MM + 1e-9:\n                return False, f\"M1", R_SLACK, C_RULE),
    ('levels.py', "            if x['distance_mm'] > y['distance_mm'] + 1e-9:\n                return False, f\"M2",
     "            if x['distance_mm'] > y['distance_mm'] + L.GUARD_SLACK_MM + 1e-9:\n                return False, f\"M2", R_SLACK, C_RULE),
    ('levels.py', OTHER_FN_OLD, OTHER_FN_NEW, R_OTHER, C_RULE),
    ('levels.py', OTHER_BLOCK_OLD, OTHER_BLOCK_NEW, R_OTHER, C_RULE),
    ('levels.py', OTHER_UNSEATED_OLD, OTHER_UNSEATED_NEW, R_OTHER, C_RULE),
    ('levels.py', "    if key == 'jr':\n        demand = json.loads", "    if key == 'jr' and not SKIP_LEVEL1:\n        demand = json.loads", R_L1, C_RULE),
    ('levels.py', "    else:\n        res['levels']['1'] = {'status': 'NOT APPLICABLE'",
     "    elif key == 'jr':\n        res['levels']['1'] = {'status': 'NOT RUN', 'reason': 'DS-337: level 1 is not run in this study'}\n"
     "    else:\n        res['levels']['1'] = {'status': 'NOT APPLICABLE'", R_L1, C_RULE),
]


def git_show(path):
    return subprocess.run(['git', 'show', f'{SOURCE}:{path}'], cwd=ROOT, capture_output=True, check=True).stdout.decode()


def main():
    files = [f for f in subprocess.run(['git', 'ls-tree', '--name-only', SOURCE, SRC + '/'], cwd=ROOT, capture_output=True,
                                       check=True).stdout.decode().split() if f.endswith(('.py', '.sh'))]
    files = sorted(f for f in files if Path(f).name not in SKIP)
    out, bad = {}, []
    for f in files:
        name = Path(f).name
        src = git_show(f)
        txt = src
        for a, b in COPY_RULE:
            txt = txt.replace(a, b)
        out[name] = {'source_sha256': hashlib.sha256(src.encode()).hexdigest(), 'copy_rule_substitutions': {a: src.count(a) for a, _ in COPY_RULE},
                     'text': txt, 'edits': []}
    for i, (name, old, new, reason, cls) in enumerate(EDITS):
        if cls not in CLASSES:
            bad.append(f'edit {i}: class {cls} is other')
        t = out[name]['text']
        n = t.count(old)
        if n != 1:
            bad.append(f'edit {i} ({name}): applies {n} times')
            continue
        line = t[:t.index(old)].count('\n') + 1
        out[name]['text'] = t.replace(old, new)
        out[name]['edits'].append({'edit': i, 'line': line, 'old': old, 'new': new, 'reason': reason, 'class': cls})
    if bad:
        print('\n'.join(bad), file=sys.stderr)
        return 1
    rows = []
    for name, v in sorted(out.items()):
        p = HERE / name
        p.write_text(v['text'])
        if name.endswith('.sh'):
            p.chmod(0o755)
        base = git_show(f'{SRC}/{name}')
        diff = list(difflib.unified_diff(base.splitlines(), v['text'].splitlines(), f'{SOURCE[:8]}:{name}', name, lineterm='', n=0))
        rows.append({'file': name, 'source_sha256': v['source_sha256'], 'copied_sha256': hashlib.sha256(v['text'].encode()).hexdigest(),
                     'copy_rule_substitutions': v['copy_rule_substitutions'], 'edits': v['edits'], 'diff_lines': len(diff)})
    counts = {}
    for r in rows:
        for e in r['edits']:
            counts[e['class']] = counts.get(e['class'], 0) + 1
    rec = {'status': 'UNVALIDATED DRAFT', 'source_commit': SOURCE, 'source_folder': SRC, 'copy_rule': COPY_RULE, 'skipped_files': sorted(SKIP),
           'classes': CLASSES, 'class_counts': counts, 'other': [], 'files': rows}
    (HERE / 'scripts-diff.json').write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps({'files': len(rows), 'edits': len(EDITS), 'class_counts': counts}))
    return 0


if __name__ == '__main__':
    sys.exit(main())
