#!/usr/bin/env bash
# FH12 land clearance (DS-287, brief Revision 2), stage 0 item 4: how KiCad 10.0.6 states "two pads of the same
# footprint". Each candidate condition goes into a one-rule .kicad_dru of a scratch copy of the O1 stage 3 copy
# under .circuit-cache/fh12-land/probe-rule/ (the stage 3 copies are not touched); native DRC as stage 3 ran it.
# This is a probe of the expression only, not the stage 2 rule (stage 2 waits for the design authority).
set -uo pipefail
cd "$(dirname "$0")/../../../.."
P=.circuit-cache/fh12-land/probe-rule
mkdir -p "$P"
i=0
while IFS= read -r cond; do
  d=$P/c$i
  [ -e "$d" ] && { echo "$d exists; remove it first"; exit 1; }
  cp -a .circuit-cache/fh12s3-osc-octave-1 "$d"
  if [ -n "$cond" ]; then
    printf '(version 1)\n(rule "fh12 probe" (condition "%s") (constraint clearance (min 0.2mm)))\n' "$cond" \
      > "$d/osc-octave-1.kicad_dru"
  fi
  printf '%s\n' "$cond" > "$d/condition.txt"
  bash scripts/kicad/run.sh kicad-cli pcb drc --schematic-parity --format json --severity-all -o "$d/drc.json" \
    "$d/osc-octave-1.kicad_pcb" > "$d/stdout.txt" 2>&1 || { echo "STOP: oracle failed on $d"; exit 1; }
  i=$((i+1))
done <<'EOF'

A.Type == 'Pad' && B.Type == 'Pad' && A.Reference == B.Reference && A.memberOfFootprint('J7?????')
A.Type == 'Pad' && B.Type == 'Pad' && A.Parent == B.Parent && A.memberOfFootprint('J7?????')
A.Type == 'Pad' && B.Type == 'Pad' && A.memberOfFootprint('J702001') && B.memberOfFootprint('J702001')
A.Type == 'Pad' && B.Type == 'Pad' && A.Reference == 'J702001' && B.Reference == 'J702001'
A.Type == 'Pad' && B.Type == 'Pad' && A.Reference == 'J702001' && B.Reference == 'J702002'
EOF
echo "probes: $i"
