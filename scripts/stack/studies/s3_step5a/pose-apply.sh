#!/usr/bin/env bash
set -u
cd /home/user/wt-c
cp .circuit-cache/s5a/osc-jack-right.new.kicad_pcb .circuit-cache/s5a/jr-pose.kicad_pcb
bash scripts/kicad/run.sh python3 scripts/pcbgen/sync.py osc-jack-right --output .circuit-cache/s5a/jr-pose.kicad_pcb --poses .circuit-cache/s5a/jr-pose.json > .circuit-cache/s5a/jr-pose.log 2>&1; echo "rc=$?"
bash scripts/kicad/run.sh python3 .circuit-cache/s5a/pose_read.py .circuit-cache/s5a/osc-jack-right.new.kicad_pcb .circuit-cache/s5a/jr-pose.kicad_pcb
