"""JR pilot 7: unsited pins of an open-edge sort (s3_sort.py output) by net class and fan-out cause.
Net class from the project's netclass_patterns (unmatched nets are Default). A pin counts once (bare pins of the edges
sorted 'no via site'). Usage: s3_unsited.py OPEN_EDGES.json PROJECT.kicad_pro   (prints JSON). Unvalidated draft tooling.
"""
import json
import sys
from collections import Counter

d = json.load(open(sys.argv[1]))
pat = {x['pattern']: x['netclass'] for x in json.load(open(sys.argv[2]))['net_settings'].get('netclass_patterns') or []}
seen = {}
for e in d['edges']:
    if e['sort'] != 'no via site':
        continue
    for p in e.get('bare_pins') or []:
        if p['fanout'] and p['fanout'].get('sited'):
            continue
        f = p['fanout'] or {}
        seen[p['pin']] = (pat.get(e['net'], 'Default'), f.get('reason') or f.get('skipped') or 'no fan-out record')
out = {'pins': len(seen), 'by_class': dict(Counter(c for c, _ in seen.values())),
       'by_class_and_cause': {f'{c} | {r}': n for (c, r), n in sorted(Counter(seen.values()).items())}}
print(json.dumps(out))
