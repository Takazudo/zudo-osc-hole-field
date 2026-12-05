"""Write bulk-manifest.json: path, bytes and SHA-256 of the untracked bulk outputs under .circuit-cache/.
Usage: make_manifest.py OUT.json PATH..."""
import hashlib
import json
import sys
from pathlib import Path


def main(out, paths):
    rows = []
    for p in paths:
        for f in sorted(Path(p).rglob('*') if Path(p).is_dir() else [Path(p)]):
            if f.is_file():
                rows.append({'path': str(f), 'bytes': f.stat().st_size,
                             'sha256': hashlib.sha256(f.read_bytes()).hexdigest()})
    Path(out).write_text(json.dumps({'note': 'bulk outputs kept out of Git under .circuit-cache/ (gitignored); '
                                             'regenerate with the study scripts', 'files': rows}, indent=1) + '\n')
    print(len(rows), 'files')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2:])
