"""DS-269: record every input of the eviction study with its SHA-256. Host python. Usage: inputs.py OUT.json"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fe_common as F  # noqa: E402

FILES = [F.LOCK, F.GATE, F.RESITE_IN, F.IO, F.K_BOARD, F.lc.STACK, *F.BOARDS.values(),
         'boards/osc-jack-left/osc-jack-left.kicad_sch', 'boards/osc-jack-right/osc-jack-right.kicad_sch',
         'boards/osc-control/osc-control-routed-draft.kicad_sch',
         'scripts/stack/studies/mc04_k_replace/link_check_ds249.py', 'scripts/stack/studies/mc04_k_replace/link_check_2c.py',
         'scripts/stack/studies/mc04_k_replace/extract_k.py']


def main(out):
    F.write(out, {'decision': 'DS-269', 'files': [{'path': p, 'sha256': F.sha(p)} for p in FILES]})


if __name__ == '__main__':
    main(sys.argv[1])
