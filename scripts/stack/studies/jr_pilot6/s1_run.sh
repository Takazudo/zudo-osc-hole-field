#!/usr/bin/env bash
# JR pilot 6 stage 1 (brief Revision 1, DS-317): pilot 2's stage 1 (brief Revision 2, DS-307) with the neck-down areas kept; preparation copy from the base, edits, rule-file check and
# the stage 1 DRC (kicad-cli pcb drc --schematic-parity --refill-zones --format json --severity-all through
# scripts/kicad/run.sh) with the complete native ratsnest. The board copy itself is not refilled or saved by DRC.
# Usage: bash scripts/stack/studies/jr_pilot6/s1_run.sh BASE DEST   (e.g. .circuit-cache/jr-pilot6-base
# .circuit-cache/jr-pilot6-prep; repository root). The mounting pads are already on AGND; no step sets them.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
SRC=${1:?base}; DEST=${2:?destination}
D=scripts/stack/studies/jr_pilot6
[[ $DEST == .circuit-cache/jr-pilot6-* && $SRC == .circuit-cache/jr-pilot6-* && $DEST != "$SRC" ]] || { echo "refusing $SRC $DEST" >&2; exit 2; }
rm -rf "$DEST"; mkdir -p "$DEST"
cp -a "$SRC/." "$DEST/"
PCB=$DEST/osc-jack-right.kicad_pcb
mkdir -p "$DEST/stage1"
# JR pilot 6 (DS-317): the 44 neck-down areas are kept (pilot 2 removed them here with s1_drop_neckdown.py)
bash scripts/kicad/run.sh python3 $D/s1_prep_edit.py "$PCB" "$DEST/stage1/edit.json"
cmp "$SRC/osc-jack-right.kicad_dru" "$DEST/osc-jack-right.kicad_dru"
cmp "$SRC/osc-jack-right.kicad_pro" "$DEST/osc-jack-right.kicad_pro"
python3 - "$PCB" "$DEST/stage1" <<'PY'
import json,sys
from pathlib import Path
sys.path.insert(0,'.')
from scripts.pcbgen import route
board=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve()
data=route.drc(board,out/'drc.json')
s=route.drc_summary(data);s.pop('unrouted_nets')
s['errors']=[{'type':v['type'],'description':v['description'],'items':[i['description'] for i in v['items']]} for v in data['violations'] if v['severity']=='error']
s['parity']=data['schematic_parity']
by={}
for v in data['violations']:by[v['type']+'/'+v['severity']]=by.get(v['type']+'/'+v['severity'],0)+1
s['per_type']=dict(sorted(by.items()))
(out/'drc-summary.json').write_text(json.dumps(s,indent=1)+'\n')
print({k:v for k,v in s.items() if k not in ('errors','parity')})
PY
bash scripts/kicad/run.sh python3 scripts/pcbgen/ratsnest.py "$PCB" "$DEST/stage1/ratsnest.json"
cp -p "$PCB" "$DEST/stage1/board-stage1.kicad_pcb"
sha256sum "$PCB" "$DEST/osc-jack-right.kicad_dru" "$DEST/osc-jack-right.kicad_pro" > "$DEST/stage1/files.sha256"
cat "$DEST/stage1/files.sha256"
