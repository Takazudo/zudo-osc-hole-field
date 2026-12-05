"""DS-270: record every input of the second eviction pass with its SHA-256 (the DS-269 inputs). Host python.
Usage: inputs270.py OUT.json"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fe_common as F  # noqa: E402
import inputs as I9  # noqa: E402


def main(out):
    F.write(out, {'decision': 'DS-270', 'files': [{'path': p, 'sha256': F.sha(p)} for p in I9.FILES]})


if __name__ == '__main__':
    main(sys.argv[1])
