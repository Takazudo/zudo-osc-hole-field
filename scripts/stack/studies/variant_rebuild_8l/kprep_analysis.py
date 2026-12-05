"""Variant rebuild on eight layers (DS-325): what the prepare step changed in K's footprints before its own guard refused.
Usage: python3 kprep_analysis.py CONVERTED_K PREPARED_K OUT.json   (repository root). Footprint blocks are read with the
prepare step's own block reader (scripts/pcbgen/verify_local_links.blocks). Unvalidated draft tooling."""
import collections
import difflib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, '.')
from scripts.pcbgen.verify_local_links import blocks  # noqa: E402

a, b = blocks(Path(sys.argv[1]))['footprint'], blocks(Path(sys.argv[2]))['footprint']
kinds, prefixes, uuid_only, changed = collections.Counter(), collections.Counter(), 0, 0
for k in a:
    if a[k] == b.get(k):
        continue
    changed += 1
    ch = [l for l in difflib.unified_diff(a[k].split('\n'), b.get(k, '').split('\n'), lineterm='', n=0)
          if l[:1] in '+-' and not l.startswith(('+++', '---'))]
    ks = {re.sub(r'"[^"]*"', '"…"', l[1:].strip()) for l in ch}
    uuid_only += ks <= {'(uuid "…")'}
    kinds.update(ks)
    m = re.search(r'\(property "Reference" "([A-Z]+)', a[k])
    prefixes[m.group(1) if m else '?'] += 1
res = {'footprints': len(a), 'footprints_changed': changed, 'changed_only_in_child_uuid_lines': uuid_only,
       'changed_line_kinds': dict(kinds), 'by_reference_prefix': dict(prefixes.most_common()),
       'only_converted': len(set(a) - set(b)), 'only_prepared': len(set(b) - set(a))}
Path(sys.argv[3]).write_text(json.dumps(res, indent=1) + '\n')
print(json.dumps(res))
