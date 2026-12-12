"""K link slot preparation, step B6 (DS-340 addendum 1): the cut-outs drawn on a scratch copy of the K candidate.

Run through scripts/kicad/run.sh (pcbnew 10.0.6). Usage: b6_apply.py CANDIDATE.kicad_pcb SCRATCH_DEFINITION.json OUT.kicad_pcb
The candidate's own Edge.Cuts (written by the study script mc04_k_replace/apply_k.py, not generator-owned) are removed,
then scripts/pcbgen/sync.py draw_edges draws the scratch definition's outline with the notch spliced in and the 61 slot
loops, with the generator's stable ids (board osc-core). Footprints, holes and every other item are left as they are.
Unvalidated draft tooling; the result is a scratch board only.
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
import pcbnew  # noqa: E402
from scripts.pcbgen.definition import load_definition  # noqa: E402
from scripts.pcbgen.sync import draw_edges  # noqa: E402
from scripts.pcbgen.uuid_tools import normalize_file  # noqa: E402


def main(cand, defn_p, out):
    out = Path(out)
    shutil.copyfile(cand, out)
    try:
        definition = load_definition(Path(defn_p))
        refused = None
    except ValueError as error:   # B5 findings are listed results; draw the same geometry anyway
        refused = str(error)
        import json
        from scripts.pcbgen import definition as D
        data = json.loads(Path(defn_p).read_text())
        definition = D.BoardDefinition(data['board_id'], tuple(tuple(p) for p in data['outline']), float(data['corner_radius_mm']),
                                       data['layers'], float(data['thickness_mm']), (), tuple(data['mounting_holes']),
                                       tuple(data['keepouts']), (), (), data['netlist'], data['schematic'], (), None, data['slots'])
    board = pcbnew.LoadBoard(str(out))
    old = [d for d in board.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
    for d in old:
        board.Remove(d)
    new_ids = {}
    n_outline, n_slot = draw_edges(board, 'osc-core', definition, new_ids)
    pcbnew.SaveBoard(str(out), board)
    normalize_file(out, 'osc-core', set(), new_ids, False, set())
    print('removed candidate Edge.Cuts items', len(old), 'outline segments', n_outline, 'slot segments', n_slot,
          'definition', 'loads' if refused is None else 'refused by the loader (drawn anyway): ' + refused[:160])


if __name__ == '__main__':
    main(*sys.argv[1:4])
