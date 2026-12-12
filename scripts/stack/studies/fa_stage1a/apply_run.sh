#!/usr/bin/env bash
# FA stage 1a: retained placement through sync.py on scratch copies of the tracked JR and K boards, then the
# mutation case (ten altered poses). Run from the repository root under the heavy slot, after
# extract_retained_placement.py has written .circuit-cache/fa1a/poses/.
set -u
OUT=.circuit-cache/fa1a/apply; mkdir -p "$OUT"
P=.circuit-cache/fa1a/poses
D=/mnt/project-files/osc-fh12-variant
declare -A TARGET=([osc-jack-right]=$D/eight-layer/boards/v8r2-osc-jack-right/osc-jack-right.kicad_pcb
                   [osc-core]=$D/eight-layer/boards/v8-osc-core/osc-core.kicad_pcb)
for b in osc-jack-right osc-core; do
  python3 - "$P/$b.json" "$OUT/$b.mutated.json" <<'PY'
import json, sys
doc = json.load(open(sys.argv[1]))
refs = sorted(doc['poses'])[::max(1, len(doc['poses']) // 10)][:10]
for i, r in enumerate(refs):
    p = doc['poses'][r]
    if i % 3 == 0: p['x_mm'] = round(p['x_mm'] + 0.5, 6)
    elif i % 3 == 1: p['kicad_orientation_deg'] = (p['kicad_orientation_deg'] + 90) % 360
    else: p['side'] = 'F.Cu' if p['side'] == 'B.Cu' else 'B.Cu'
doc['mutated'] = refs
json.dump(doc, open(sys.argv[2], 'w'))
print('mutated', refs)
PY
  for case in retained mutated; do
    pf=$P/$b.json; [ $case = mutated ] && pf=$OUT/$b.mutated.json
    cp boards/$b/$b.kicad_pcb "$OUT/$b.$case.kicad_pcb"
    bash scripts/kicad/run.sh python3 scripts/stack/studies/fa_stage1a/apply_check.py $b "$OUT/$b.$case.kicad_pcb" "$pf" > "$OUT/$b.$case.log" 2>&1; echo "$b $case sync_rc=$? $(tail -1 "$OUT/$b.$case.log")"
    echo "$b $case vs retained file: $(python3 scripts/stack/studies/fa_stage1a/compare_poses.py "$OUT/$b.$case.kicad_pcb" "$P/$b.json" "${TARGET[$b]}" boards/$b/$b.kicad_pcb)"
  done
done
