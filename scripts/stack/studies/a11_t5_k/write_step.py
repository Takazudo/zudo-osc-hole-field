"""Addendum 11 T5 (DS-401 (4)): write the retained re-seat step 05 from the oracle records of the scratch boards.

Usage (repository root):
  python3 write_step.py [--meta=META.json] OUT_STEP.json SOURCE_JSON  BOARD_ID=MOVES.json:RECORD.json ...
META.json, when given, supplies the step's `step`, `decision` and `cause` texts (later steps, such as step 06).
For each board, the step pose of every moved part is the pose the oracle (a11_t4_feasibility/apply.py) applied to the
scratch board: x and y in the panel frame, face and KiCad angle, rounded to 1e-6 mm and 1e-4 degree. On K a moved part
without a retained pose is a staged S3 part and is listed under seats (retained_reseat.staged_refs). SOURCE_JSON is the
step's source object (study files by path and SHA-256). Scratch study writer; unvalidated draft.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen import retained_reseat as rs  # noqa: E402

args = sys.argv[1:]
meta = {}
if args and args[0].startswith('--meta='):
    meta = json.loads(Path(args.pop(0).split('=', 1)[1]).read_text())
out_path, source_path, *pairs = args
boards, seats = {}, {}
for pair in pairs:
    board_id, files = pair.split('=', 1)
    moves_path, rec_path = files.split(':')
    moves = json.loads(Path(moves_path).read_text())
    rec = json.loads(Path(rec_path).read_text())
    if rec['fails']:
        raise SystemExit(f'STOP: {board_id} oracle record has failures {rec["fails"]}')
    named = set(moves['moves']) | set(moves.get('absolute', {}))
    if set(rec['moved']) != named:
        raise SystemExit(f'STOP: {board_id} record and moves differ')
    retained = rs.unseat(json.loads((ROOT / 'design/partition/retained-placement' / f'{board_id}.json').read_text()))['poses']
    staged = rs.staged_refs(board_id)
    poses = {}
    for ref in sorted(named):
        g = rec['moved'][ref]
        rot = round(float(g['rot']), 4)
        poses[ref] = {'x_mm': round(g['xy'][0], 6), 'y_mm': round(g['xy'][1], 6), 'side': g['side'],
                      'kicad_orientation_deg': 0.0 if rot == 0 else rot}
        if ref not in retained:
            if ref not in staged:
                raise SystemExit(f'STOP: {board_id} {ref} has no retained pose and is not a staged S3 part')
            seats.setdefault(board_id, []).append(ref)
    boards[board_id] = poses
doc = {
    'schema_version': 1,
    'kind': rs.KIND,
    'step': 'T5 step 5: K re-seat with the DS-401 compromises, the S3 seats and the front-field re-seats',
    'decision': 'DS-381, DS-387 (4), DS-395 (1), DS-397, DS-401 (1)-(4)',
    'cause': ('T5 K re-seat (DS-401): the K parts off the slots, latch bands, K connector fields and the first 4.0 mm of '
              'the K tails, the ten trimmers on the rear face for calibration access, the staged S3 parts seated at C1 '
              '3.0 mm / C2 5.0 mm on the same face, the O2 and O4 SUB windows kept free for moved parts, and the nine '
              'named parts as measured C2 compromises within 10.0 mm (bypass capacitors with their IC, C1 hard); with '
              'the front-board parts on JL, JR and P that list_split names in a front connector field or the first 4.0 '
              'mm of a front tail; poses as applied by the oracle (apply.py) to the scratch boards'),
    'source': json.loads(Path(source_path).read_text()),
    'boards': dict(sorted(boards.items())),
    'seats': {k: sorted(v) for k, v in sorted(seats.items())},
}
doc.update({k: meta[k] for k in ('step', 'decision', 'cause') if k in meta})
Path(out_path).write_text(json.dumps(doc, indent=1) + '\n')
print({k: len(v) for k, v in boards.items()}, 'seats', {k: len(v) for k, v in seats.items()})
