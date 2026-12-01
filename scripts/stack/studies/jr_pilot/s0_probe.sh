#!/usr/bin/env bash
# JR pilot stage 0 probes 9 and 10 (brief Revision 2, DS-298), on the scratch copy .circuit-cache/jr-pilot-s0/ only.
#   variant a: keep-out trim + the two jr-pilot:no-signal rule areas (stage 1 steps 2 and 5)
#   variant b: as a, plus In1.Cu and In4.Cu set to layer type power (the stage 1 step 5 alternative)
# Each variant reseeds the scratch copy from the JR rule copy, applies the edits (s0_probe_edit.py, oracle), then runs
# route.py's own preparation as route.py runs it before routing: project_settings(), route_kicad.py prepare (zones,
# classes, refill, DSN export) and the prepared DRC (route.drc: kicad-cli pcb drc --schematic-parity --refill-zones
# --format json --severity-all), plus the complete native ratsnest. The router is never started.
#   variant 0: no edits (baseline for the comparison)
# Usage: bash scripts/stack/studies/jr_pilot/s0_probe.sh 0|a|b     (repository root)
set -euo pipefail
cd "$(dirname "$0")/../../../.."
V=${1:?variant a or b}
SRC=.circuit-cache/fh12s3r-osc-jack-right
S0=.circuit-cache/jr-pilot-s0
OUT=$S0/out/$V
PCB=$S0/osc-jack-right.kicad_pcb
mkdir -p "$OUT"
# reseed the board files only (outputs under out/ are kept)
for f in fp-lib-table osc-jack-right.kicad_dru osc-jack-right.kicad_pcb osc-jack-right.kicad_prl osc-jack-right.kicad_pro \
         osc-jack-right.kicad_sch sym-lib-table; do cp -p "$SRC/$f" "$S0/$f"; done
rm -rf "$S0/sheets"; cp -rp "$SRC/sheets" "$S0/sheets"
sha256sum "$PCB" > "$OUT/seed.sha256"
case $V in
  0) args=() ;;                                   # baseline: route.py preparation on the unedited copy
  a) args=(--trim --no-signal-areas) ;;
  b) args=(--trim --no-signal-areas --power-layers) ;;
  *) echo "unknown variant $V" >&2; exit 2 ;;
esac
bash scripts/kicad/run.sh python3 scripts/stack/studies/jr_pilot/s0_probe_edit.py "$PCB" "$OUT/edit.json" ${args[@]+"${args[@]}"}
python3 - "$PCB" "$OUT" <<'EOF'
import json,sys
from pathlib import Path
sys.path.insert(0,'.')
from scripts.pcbgen.definition import load_definition
from scripts.pcbgen.route import project_settings
board=Path(sys.argv[1]).resolve();out=Path(sys.argv[2])
d=load_definition(Path('design/boards/osc-jack-right.json'))
changed=project_settings(board,d.routing)
(out/'project-settings.json').write_text(json.dumps({'project_settings_changed':changed},indent=1)+'\n')
print('project_settings changed:',changed)
EOF
bash scripts/kicad/run.sh python3 scripts/pcbgen/route_kicad.py prepare osc-jack-right --board "$PCB" --dsn "$OUT/input.dsn"
python3 - "$PCB" "$OUT" <<'EOF'
import json,sys
from pathlib import Path
sys.path.insert(0,'.')
from scripts.pcbgen import route
board=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve()
data=route.drc(board,out/'prepared-drc.json')
s=route.drc_summary(data)
s['router_would_start']=not (s['rule_errors'] or s['schematic_parity_issues'])
(out/'prepared-summary.json').write_text(json.dumps(s,indent=1)+'\n')
print({k:v for k,v in s.items() if k!='unrouted_nets'})
EOF
bash scripts/kicad/run.sh python3 scripts/pcbgen/ratsnest.py "$PCB" "$OUT/ratsnest.json"
bash scripts/kicad/run.sh python3 scripts/stack/studies/jr_pilot/s0_extract.py "$PCB" "$OUT/extract.json"
sha256sum "$PCB" "$S0/osc-jack-right.kicad_pro" "$OUT/input.dsn" > "$OUT/after.sha256"
