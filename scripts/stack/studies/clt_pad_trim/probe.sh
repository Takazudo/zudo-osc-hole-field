#!/usr/bin/env bash
# CLT socket pad shortening (DS-308), stage 1: probe the scoped hole_clearance rule on scratch boards.
# probe_build.py builds one board per case under .circuit-cache/cltpt-probe/<case>/; each condition below goes into a
# one-rule probe.kicad_dru of a copy <case>/c<i>/ beside the EL board rules (.kicad_pro copied from
# .circuit-cache/eljcut-osc-stage-optical: min_hole_clearance 0.25), and native DRC runs on it. c0 has no rule file.
# probe_eval.py then writes probe.json. No tracked file and no earlier cache tree is written.
set -uo pipefail
cd "$(dirname "$0")/../../../.."
P=.circuit-cache/cltpt-probe
[ -e "$P" ] && { echo "$P exists; remove it first"; exit 1; }
mkdir -p "$P"
bash scripts/kicad/run.sh python3 scripts/stack/studies/clt_pad_trim/probe_build.py "$P" || { echo "STOP: oracle failed (build)"; exit 1; }
mapfile -t CONDS <<'EOC'

A.Type == 'Pad' && B.Type == 'Pad' && A.Parent == B.Parent && A.memberOfFootprint('J60?01')
A.Type == 'Pad' && B.Type == 'Pad' && A.Reference == B.Reference && A.memberOfFootprint('J60?01')
EOC
for c in pos_020 neg_pad_019 neg_track_022 neg_other_022 neg_cross_022; do
  for i in "${!CONDS[@]}"; do
    d=$P/$c/c$i
    mkdir -p "$d"
    cp "$P/$c/probe.kicad_pcb" "$d/probe.kicad_pcb"
    cp .circuit-cache/eljcut-osc-stage-optical/osc-stage-optical.kicad_pro "$d/probe.kicad_pro"
    if [ -n "${CONDS[$i]}" ]; then
      printf '(version 1)\n(rule "clt socket pad to own npth" (condition "%s") (constraint hole_clearance (min 0.2mm)))\n' \
        "${CONDS[$i]}" > "$d/probe.kicad_dru"
    fi
    printf '%s\n' "${CONDS[$i]}" > "$d/condition.txt"
    bash scripts/kicad/run.sh kicad-cli pcb drc --format json --severity-all --units mm -o "$d/drc.json" \
      "$d/probe.kicad_pcb" > "$d/stdout.txt" 2>&1 || { echo "STOP: oracle failed on $d"; exit 1; }
  done
done
echo "probe runs done"
