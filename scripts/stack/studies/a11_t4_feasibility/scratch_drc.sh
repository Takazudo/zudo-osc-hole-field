#!/usr/bin/env bash
# A11 T4 feasibility: build the scratch JL board from the base and moves.json, then run the CI DRC gate on it.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
W=${A11T4_WORK:-.circuit-cache/a11-t4}
D=${A11T4_CAND:-.circuit-cache/a11t4-cand}
rm -rf ./$D && mkdir -p $D && cp -r boards/osc-jack-left/. $D/ && rm -rf ./$D/reports && mkdir $D/reports
bash scripts/kicad/run.sh python3 scripts/stack/studies/a11_t4_feasibility/apply.py boards/osc-jack-left/osc-jack-left.kicad_pcb $W/moves.json $D/osc-jack-left.kicad_pcb $W/apply-record.json
bash scripts/kicad/run.sh kicad-cli pcb drc --schematic-parity --refill-zones --format json --severity-all -o $D/reports/ci-drc.json $D/osc-jack-left.kicad_pcb > $D/reports/drc.log 2>&1
set +e
python3 scripts/pcbgen/summarize.py $D/reports/ci-drc.json > $D/reports/summary.txt 2>&1
echo "summarize_exit=$?" >> $D/reports/summary.txt
head -1 $D/reports/summary.txt
