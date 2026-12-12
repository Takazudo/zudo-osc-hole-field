"""DS-270: the DS-249 link check (mc04_k_replace/link_check_ds249.py, unchanged) on K run 2h with all three front
board candidates (JL, JR, P) in place and the DS-269 re-site record. Host python, repository root.
Usage: link_check_all.py JL_FILE JR_FILE P_FILE RESITE OUT.json"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fe_common as F  # noqa: E402

l9 = F.l9


def main(jl, jr, p, resite, out):
    l9.lc.K_FILE = F.K_BOARD
    l9.lc.RESITE = resite
    l9.lc.FRONT.update({'JL': jl, 'JR': jr, 'P': p})
    l9.CANDIDATE = 'K run 2h with the DS-270 JL, JR and P candidates'
    l9.main(out)


if __name__ == '__main__':
    main(*sys.argv[1:6])
