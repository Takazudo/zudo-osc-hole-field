"""Record the sha256 of each superseded wire-harness output in design/partition/link-family.json (DS-359, DS-361).

  python3 scripts/partition/link_family_digests.py           write each row's sha256
  python3 scripts/partition/link_family_digests.py --check   exit 1 if a recorded digest differs from the file

A row with a pointer records the digest of the pointed JSON value (canonical form), since the rest of the file may
change under DS-361. A row with digest_excludes records the digest of the JSON file without those top-level keys
(connector-packing-candidate.json: partition_source_digest may refresh, DS-361). Other rows record the file bytes.
Changing a recorded digest is a deliberate run of this script, listed with its cause in the commit.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTER = 'design/partition/link-family.json'


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()


def pointed(doc, pointer):
    for key in pointer.strip('/').split('/'):
        doc = doc[int(key)] if isinstance(doc, list) else doc[key]
    return doc


def digest(row, root=ROOT):
    path = root / row['path']
    if row.get('pointer'):
        return hashlib.sha256(canonical(pointed(json.loads(path.read_text()), row['pointer']))).hexdigest()
    if row.get('digest_excludes'):
        doc = json.loads(path.read_text())
        return hashlib.sha256(canonical({k: v for k, v in doc.items() if k not in row['digest_excludes']})).hexdigest()
    return hashlib.sha256(path.read_bytes()).hexdigest()


def differing(register, root=ROOT):
    return [(r['path'], r.get('pointer')) for r in register['superseded_outputs'] if r.get('sha256') != digest(r, root)]


def main(argv):
    path = ROOT / REGISTER
    register = json.loads(path.read_text())
    if '--check' in argv:
        bad = differing(register)
        for p, ptr in bad:
            print('differs:', p + (ptr or ''))
        return 1 if bad else 0
    for row in register['superseded_outputs']:
        row['sha256'] = digest(row)
    path.write_text(json.dumps(register, indent=1, ensure_ascii=False) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
