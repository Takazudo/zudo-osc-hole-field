#!/usr/bin/env bash
# DS-326 plane step fix: the fixed prepare_source_planes.py on scratch copies of the converted JR, JL and K boards
# (.circuit-cache/v8-<board>/, never written). Per board: the plane step into .circuit-cache/psf-<board>/, footprint
# blocks against the converted copy (kprep_analysis.py), planes after a refill (islands.py), native DRC with schematic
# parity and refill. Records in .circuit-cache/v8-records/psf/; psf.json beside this script. KiCad through
# scripts/kicad/run.sh, serial. Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
S=scripts/stack/studies/variant_rebuild_8l; R=.circuit-cache/v8-records/psf
F='/^swig\/python/d;/Debug: Adding duplicate image handler/d'
oracle() { bash scripts/kicad/run.sh python3 "$@" 2>&1 | sed -e "$F"; return "${PIPESTATUS[0]}"; }
rm -rf "./$R"; mkdir -p "$R"
(cd .circuit-cache && sha256sum --quiet -c ../$S/eight-layer-boards.sha256) || { echo "STOP: a converted copy changed"; exit 1; }
for b in osc-jack-right osc-jack-left osc-core; do
  T=.circuit-cache/psf-$b; rm -rf "./$T"; cp -a .circuit-cache/v8-$b "$T"
  if oracle scripts/pcbgen/prepare_source_planes.py $b --board .circuit-cache/v8-$b/$b.kicad_pcb --output "$T/$b.kicad_pcb" \
      --receipt "$R/receipt-$b.json" > "$R/prepare-$b.log"; then echo accepted > "$R/status-$b.txt"; else echo refused > "$R/status-$b.txt"; fi
  tail -1 "$R/prepare-$b.log"
  python3 $S/kprep_analysis.py .circuit-cache/v8-$b/$b.kicad_pcb "$T/$b.kicad_pcb" "$R/footprints-$b.json" > /dev/null
  oracle $S/islands.py "$T/$b.kicad_pcb" "$R/islands-$b.json" | tail -1
  bash scripts/kicad/run.sh kicad-cli pcb drc --schematic-parity --refill-zones --format json --severity-all -o "$R/drc-$b.json" "$T/$b.kicad_pcb" > /dev/null
done
(cd .circuit-cache && sha256sum --quiet -c ../$S/eight-layer-boards.sha256) || { echo "STOP: a converted copy changed"; exit 1; }
(cd /mnt/project-files/osc-fh12-variant/eight-layer/boards && sha256sum --quiet -c ../eight-layer-boards.sha256) || { echo "STOP: the durable copies changed"; exit 1; }
python3 - "$R" "$S/psf.json" <<'PY'
import json, sys
r, out = sys.argv[1:]
res, ok = {}, True
for b in ('osc-jack-right', 'osc-jack-left', 'osc-core'):
    st = open(f'{r}/status-{b}.txt').read().strip(); fp = json.load(open(f'{r}/footprints-{b}.json'))
    isl = json.load(open(f'{r}/islands-{b}.json')); drc = json.load(open(f'{r}/drc-{b}.json'))
    planes = {f"{p['net']} {p['layer']}": {'islands': p['islands'], 'area_mm2': p['area_mm2']} for p in isl['planes'] if p['layer'] in ('In1.Cu', 'In4.Cu', 'In5.Cu')}
    row = {'prepare': st, 'footprints': fp['footprints'], 'footprints_changed': fp['footprints_changed'], 'planes_after_refill': planes,
           'parity': len(drc.get('schematic_parity', [])), 'errors': sum(1 for v in drc['violations'] if v['severity'] == 'error'),
           'unconnected': len(drc.get('unconnected_items', []))}
    row['pass'] = (st == 'accepted' and fp['footprints_changed'] == 0 and sorted(planes) == ['+12V In5.Cu', '-12V In4.Cu', 'AGND In1.Cu']
                   and all(v['islands'] == 1 for v in planes.values()) and row['parity'] == 0)
    ok &= row['pass']; res[b] = row
res['durable_copies_unchanged'] = True
open(out, 'w').write(json.dumps(res, indent=1) + '\n'); print(json.dumps(res))
sys.exit(0 if ok else 1)
PY
