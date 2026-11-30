"""DS-282 (c): the DS-249 link check (mc04_k_replace/link_check_ds249.py, unchanged) on K run 2h with the three front
candidates and the DS-269 re-site record, reading the link positions from a copy of link-gate.json that carries the
candidate allocation (spares as unused positions). Host python, repository root.
Usage: link_check_alloc.py GATE_COPY.json JL_FILE JR_FILE P_FILE RESITE OUT.json"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'front_evict'))
import fe_common as F  # noqa: E402

l9 = F.l9


def main(gate, jl, jr, p, resite, out):
    l9.lc.GATE = str(Path(gate).resolve())
    l9.lc.K_FILE = F.K_BOARD
    l9.lc.RESITE = resite
    l9.lc.FRONT.update({'JL': jl, 'JR': jr, 'P': p})
    l9.CANDIDATE = 'K run 2h with the DS-282 JL, JR and P candidates and the DS-282 candidate net allocation'
    l9.main(out)


if __name__ == '__main__':
    main(*sys.argv[1:7])
