#!/usr/bin/env bash
# JR pilot 4 (brief Revision 1, DS-313): make the 8L scratch copy in OUT_DIR from PREP_DIR's stage 1 board and check it
# before any routing, all through the oracle: s8_make.py (the transform and its unchanged-items comparison), the
# project and rule files unchanged, native DRC with schematic parity (s2_drc.sh, refill in memory), footprint poses
# against the stage 1 board (s3_poses.py), plane areas and islands after a refill (s2_islands.py) and a dump.
# A STOP (exit 1): the transform changed a footprint, pad, net, outline or rule file; a parity or error-severity item;
# a footprint moved; a plane (In1.Cu AGND, In4.Cu -12V, In5.Cu +12V) not one area; the saved copy's native open edges
# differ from the stage 1 board's (both saved unfilled, so the routing starts from the same connectivity).
# Usage: bash scripts/stack/studies/jr_pilot6/s8_run.sh PREP_DIR OUT_DIR   (repository root). Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
PREP=${1:?prep}; O=${2:?out}
for x in "$PREP" "$O"; do [[ $x == .circuit-cache/jr-pilot6-* ]] || { echo "refusing $x" >&2; exit 2; }; done
D=scripts/stack/studies/jr_pilot6; BASE=.circuit-cache/jr-pilot6-base
q() { grep -v 'Debug:' | tail -${1:-1}; }
rm -rf "$O"; mkdir -p "$O"
for f in fp-lib-table sym-lib-table osc-jack-right.kicad_dru osc-jack-right.kicad_pro osc-jack-right.kicad_sch; do cp -p "$PREP/$f" "$O/"; done
cp -a "$PREP/sheets" "$O/"
cp -p "$PREP/stage1/board-stage1.kicad_pcb" "$O/s8in.kicad_pcb"; cp -p "$PREP/osc-jack-right.kicad_pro" "$O/s8in.kicad_pro"
bash scripts/kicad/run.sh python3 $D/s8_make.py "$O/s8in.kicad_pcb" "$O/osc-jack-right.kicad_pcb" "$O/s8-make.json" 2>&1 | q \
  || { echo "STOP: the 8L transform changed an item it must keep" >&2; exit 1; }
python3 -c "import json,sys; sys.exit(0 if json.load(open('$O/s8-make.json'))['verdict']=='PASS' else 1)" || { echo "STOP: s8_make verdict" >&2; exit 1; }
rm -f "$O/s8in.kicad_pcb" "$O/s8in.kicad_pro" "$O/s8in.kicad_prl"
cmp "$BASE/osc-jack-right.kicad_pro" "$O/osc-jack-right.kicad_pro"
cmp "$BASE/osc-jack-right.kicad_dru" "$O/osc-jack-right.kicad_dru"
bash $D/s2_drc.sh "$O" "$O/drc" | tail -2
bash scripts/kicad/run.sh python3 $D/s3_poses.py "$PREP/stage1/board-stage1.kicad_pcb" "$O/osc-jack-right.kicad_pcb" "$O/poses.json" 2>&1 | q
bash scripts/kicad/run.sh python3 $D/s2_islands.py "$O/osc-jack-right.kicad_pcb" "$O/islands.json" 2>&1 | q
bash scripts/kicad/run.sh python3 scripts/pcbgen/grid_dump.py "$O/osc-jack-right.kicad_pcb" "$O/dump.json" 2>&1 | q
python3 - "$O" "$PREP" <<'PY'
import json, sys
from pathlib import Path
o = Path(sys.argv[1])
drc = json.loads((o / 'drc/drc-summary.json').read_text())
po = json.loads((o / 'poses.json').read_text())
isl = json.loads((o / 'islands.json').read_text())
dump = json.loads((o / 'dump.json').read_text())
planes = {(p['net'], p['layer']): p for p in isl['planes']}
want = [('AGND', 'In1.Cu'), ('-12V', 'In4.Cu'), ('+12V', 'In5.Cu')]
rows = {
    'layers': dump['layers'],
    'parity_items': len(drc['parity']) if isinstance(drc['parity'], list) else drc['parity'],
    'error_items': drc['rule_errors'],
    'footprints_moved_rotated_flipped': len(po['moved_rotated_or_flipped']), 'footprints_missing_added': len(po['missing']) + len(po['added']),
    'planes': {f'{n} {l}': {'islands': planes[(n, l)]['islands'] if (n, l) in planes else None,
                            'area_mm2': planes[(n, l)]['area_mm2'] if (n, l) in planes else None} for n, l in want},
    'other_copper_zones': [p for p in isl['planes'] if (p['net'], p['layer']) not in want],
    'native_open_edges_as_saved': dump['open_edges'],
    'stage1_native_open_edges_as_saved': json.loads((Path(sys.argv[2]) / 'stage1/ratsnest.json').read_text())['native_unconnected_edges'],
}
ok = (rows['parity_items'] == 0 and rows['error_items'] == 0 and rows['footprints_moved_rotated_flipped'] == 0
      and rows['footprints_missing_added'] == 0 and all(v['islands'] == 1 for v in rows['planes'].values())
      and rows['native_open_edges_as_saved'] == rows['stage1_native_open_edges_as_saved']
      and dump['layers'] == ['F.Cu', 'In1.Cu', 'In2.Cu', 'In3.Cu', 'In4.Cu', 'In5.Cu', 'In6.Cu', 'B.Cu'])
rows['verdict'] = 'PASS' if ok else 'STOP'
(o / 's8-check.json').write_text(json.dumps(rows, indent=1) + '\n')
print(json.dumps(rows))
sys.exit(0 if ok else 1)
PY
(cd "$O" && sha256sum osc-jack-right.kicad_pcb s8-make.json s8-check.json drc/drc-summary.json poses.json islands.json > files.sha256)
head -1 "$O/files.sha256"
