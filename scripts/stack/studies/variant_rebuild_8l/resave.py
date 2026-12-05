"""DS-326 proof of the save-normalisation class: load a board and save it again, nothing else (oracle).
Usage: resave.py IN_BOARD OUT_BOARD. Unvalidated draft tooling."""
import sys

import pcbnew

pcbnew.SaveBoard(sys.argv[2], pcbnew.LoadBoard(sys.argv[1]))
