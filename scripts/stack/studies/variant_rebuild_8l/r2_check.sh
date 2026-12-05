#!/usr/bin/env bash
# DS-328 revision v8r2 of JR and JL: (1) the corrected transform on the six-layer references gives the v8r2 boards
# (JR, JL) and the v8 board (K) byte for byte; (2) the three plane zones carry the generator UUIDs; (3) the fixed plane
# step on scratch copies of the v8r2 boards: accepted, 0 footprint blocks changed, planes one area each after a refill;
# (4) native DRC with parity and refill of each v8r2 board against the v8 report (DS-287 terms). Records in
# .circuit-cache/v8-records/r2/; r2.json beside this script. KiCad through scripts/kicad/run.sh, serial.
# Usage: bash scripts/stack/studies/variant_rebuild_8l/r2_check.sh (repository root). Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
S=scripts/stack/studies/variant_rebuild_8l; R=.circuit-cache/v8-records/r2
F='/^swig\/python/d;/Debug: Adding duplicate image handler/d'
oracle() { bash scripts/kicad/run.sh python3 "$@" 2>&1 | sed -e "$F"; return "${PIPESTATUS[0]}"; }
rm -rf "./$R"; mkdir -p "$R"
for b in osc-jack-right osc-jack-left osc-core; do
  (cd .circuit-cache/v8-ref-$b && sha256sum --quiet -c ../v8-ref-$b.sha256) || { echo "STOP: reference $b changed"; exit 1; }
  T=.circuit-cache/v8t-$b; rm -rf "./$T"; cp -a .circuit-cache/v8-ref-$b "$T"; chmod -R u+w "$T"
  mv "$T/$b.kicad_pcb" "$T/v8in.kicad_pcb"; cp "$T/$b.kicad_pro" "$T/v8in.kicad_pro"
  oracle $S/v8_make.py "$T/v8in.kicad_pcb" "$T/$b.kicad_pcb" "$R/make-$b.json" | tail -1
  rm -f "$T/v8in.kicad_pcb" "$T/v8in.kicad_pro" "$T/v8in.kicad_prl"
  want=.circuit-cache/v8r2-$b; [ "$b" = osc-core ] && want=.circuit-cache/v8-$b
  diff -rq "$want" "$T" > "$R/transform-$b.txt" && echo "$b: transform reproduces $want byte for byte" || { echo "STOP: transform differs from $want"; cat "$R/transform-$b.txt"; exit 1; }
done
for b in osc-jack-right osc-jack-left; do
  P=.circuit-cache/r2psf-$b; rm -rf "./$P"; cp -a .circuit-cache/v8r2-$b "$P"
  if oracle scripts/pcbgen/prepare_source_planes.py $b --board .circuit-cache/v8r2-$b/$b.kicad_pcb --output "$P/$b.kicad_pcb" \
      --receipt "$R/receipt-$b.json" > "$R/prepare-$b.log"; then echo accepted > "$R/status-$b.txt"; else echo refused > "$R/status-$b.txt"; fi
  tail -1 "$R/prepare-$b.log"
  python3 $S/kprep_analysis.py .circuit-cache/v8r2-$b/$b.kicad_pcb "$P/$b.kicad_pcb" "$R/footprints-$b.json" > /dev/null
  oracle $S/islands.py "$P/$b.kicad_pcb" "$R/islands-$b.json" | tail -1
  bash scripts/kicad/run.sh kicad-cli pcb drc --schematic-parity --refill-zones --format json --severity-all -o "$R/drc-$b.json" .circuit-cache/v8r2-$b/$b.kicad_pcb > /dev/null
done
python3 - "$R" "$S/r2.json" <<'PY'
import collections, json, re, sys
sys.path.insert(0, '.')
from scripts.pcbgen.uuid_tools import UUID_RE, stable_uuid, top_level_spans
r, out = sys.argv[1:]
def terms(d):
    per = collections.Counter(f"{v['type']}/{v['severity']}" for v in d['violations'])
    return {'parity': len(d.get('schematic_parity', [])), 'unconnected': len(d.get('unconnected_items', [])), 'per_type': dict(sorted(per.items())),
            'courtyard_items': sorted(json.dumps([v['type'], sorted(i['description'] for i in v['items'])]) for v in d['violations'] if 'courtyard' in v['type'])}
res, ok = {}, True
for b in ('osc-jack-right', 'osc-jack-left'):
    text = open(f'.circuit-cache/v8r2-{b}/{b}.kicad_pcb').read()
    ids = {}
    for a, e in top_level_spans(text):
        blk = text[a:e]
        m = re.search(r'\(name "pcbgen:[^:]+:pour:((?:agnd|-12V|\+12V)_plane:In\d\.Cu)"\)', blk) if blk.startswith('(zone') else None
        if m: ids[m[1]] = UUID_RE.search(blk)[1] == stable_uuid(b, 'pour', m[1])
    fp = json.load(open(f'{r}/footprints-{b}.json')); isl = json.load(open(f'{r}/islands-{b}.json'))
    planes = {f"{p['net']} {p['layer']}": {'islands': p['islands'], 'area_mm2': p['area_mm2']} for p in isl['planes'] if p['layer'] in ('In1.Cu', 'In4.Cu', 'In5.Cu')}
    t_new, t_v8 = terms(json.load(open(f'{r}/drc-{b}.json'))), terms(json.load(open(f'.circuit-cache/v8-records/run1/drc-{b}.json')))
    row = {'identities_generator': ids, 'prepare': open(f'{r}/status-{b}.txt').read().strip(), 'footprints': fp['footprints'],
           'footprints_changed': fp['footprints_changed'], 'planes_after_refill': planes,
           'drc': {'parity': t_new['parity'], 'unconnected': t_new['unconnected'], 'courtyard_items': len(t_new['courtyard_items']),
                   'equal_to_v8_ds287': t_new == t_v8, 'per_type': t_new['per_type']}}
    row['pass'] = (all(ids.values()) and len(ids) == 3 and row['prepare'] == 'accepted' and fp['footprints_changed'] == 0
                   and sorted(planes) == ['+12V In5.Cu', '-12V In4.Cu', 'AGND In1.Cu'] and all(v['islands'] == 1 for v in planes.values())
                   and t_new['parity'] == 0 and row['drc']['equal_to_v8_ds287'])
    ok &= row['pass']; res[b] = row
res['transform_reproduces'] = {'osc-jack-right': 'v8r2', 'osc-jack-left': 'v8r2', 'osc-core': 'v8 (unchanged)'}
open(out, 'w').write(json.dumps(res, indent=1) + '\n'); print(json.dumps({b: res[b]['pass'] for b in ('osc-jack-right', 'osc-jack-left')}))
sys.exit(0 if ok else 1)
PY
