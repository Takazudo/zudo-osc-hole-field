#!/usr/bin/env bash
# DS-326: a plain load and save of each six-layer reference (KiCad 10.0.6 through scripts/kicad/run.sh), classed by
# compare_text.py against the reference; writes resave-proof.json beside this script. Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
S=scripts/stack/studies/variant_rebuild_8l; O=.circuit-cache/v8-resave
rm -rf "./$O"; mkdir -p "$O"
for b in osc-jack-right osc-jack-left osc-core; do
  mkdir -p "$O/$b"; cp .circuit-cache/v8-ref-$b/$b.kicad_pcb .circuit-cache/v8-ref-$b/$b.kicad_pro "$O/$b/"; chmod u+w "$O/$b"/*
  bash scripts/kicad/run.sh python3 $S/resave.py "$O/$b/$b.kicad_pcb" "$O/$b/resaved.kicad_pcb" 2>&1 | grep -v -e '^swig' -e 'Debug:' || true
  python3 $S/compare_text.py .circuit-cache/v8-ref-$b/$b.kicad_pcb "$O/$b/resaved.kicad_pcb" "$O/$b/text.json" > /dev/null || true
done
python3 - "$O" "$S/resave-proof.json" <<'PY'
import json, sys
o, out = sys.argv[1:]
res = {b: json.load(open(f'{o}/{b}/text.json'))['changed_lines'] for b in ('osc-jack-right', 'osc-jack-left', 'osc-core')}
open(out, 'w').write(json.dumps({'method': 'pcbnew.LoadBoard then pcbnew.SaveBoard of each six-layer reference, no other call; text diff classed by compare_text.py', 'changed_lines': res}, indent=1) + '\n')
print(json.dumps(res))
PY
