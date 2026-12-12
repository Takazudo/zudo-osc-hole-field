"""DS-269: the DS-249 link check (mc04_k_replace/link_check_ds249.py, unchanged) on K run 2h with one front board
replaced by its eviction candidate and the DS-269 re-site record. Host python, repository root.
Usage: link_check_front.py BOARD BOARD_FILE RESITE OUT.json"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fe_common as F  # noqa: E402

l9 = F.l9


def main(board, board_file, resite, out):
    l9.lc.K_FILE = F.K_BOARD
    l9.lc.RESITE = resite
    l9.lc.FRONT[board] = board_file
    l9.CANDIDATE = f'K run 2h with the DS-269 {board} eviction candidate'
    l9.main(out)


if __name__ == '__main__':
    main(*sys.argv[1:5])
