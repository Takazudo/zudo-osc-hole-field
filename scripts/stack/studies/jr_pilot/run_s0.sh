#!/usr/bin/env bash
# JR pilot stage 0, items 1 to 10 (brief Revision 2, DS-298). Repository root; KiCad 10.0.6 through scripts/kicad/run.sh.
# Writes only under .circuit-cache/jr-pilot-s0/ and scripts/stack/studies/jr_pilot/stage0.json. The router is never run.
# Usage: bash scripts/stack/studies/jr_pilot/run_s0.sh START_COMMIT
set -euo pipefail
cd "$(dirname "$0")/../../../.."
START=${1:?start commit}
PY=/home/user/venv312/bin/python
D=scripts/stack/studies/jr_pilot
S0=.circuit-cache/jr-pilot-s0
O=$S0/out
PCB=$S0/osc-jack-right.kicad_pcb
mkdir -p "$O"
python3 $D/s0_hashcheck.py "$O/hashcheck-before.json"
cp -a .circuit-cache/fh12s3r-osc-jack-right/. "$S0/"
bash scripts/kicad/run.sh python3 $D/s0_extract.py "$PCB" "$O/extract.json"
bash scripts/kicad/run.sh python3 scripts/pcbgen/ratsnest.py "$PCB" "$O/ratsnest-base.json"
bash scripts/kicad/run.sh python3 scripts/stack/studies/mc04_k_replace/extract_k.py "$PCB" "$O/extract-k.json"
$PY scripts/stack/studies/front_replace/metrics.py "$PCB" "$O/extract-k.json" "$O/metrics.json"
bash scripts/kicad/run.sh python3 -c "
import sys,json;sys.path.insert(0,'.');from scripts.pcbgen.neckdown_areas import dru_text,SOURCE
src=json.loads(SOURCE.read_text());open('$O/neckdown-default-dru.txt','w').write(dru_text('pcbgen:osc-jack-right:neckdown',src['rule']))"
$PY $D/s0_analyze.py "$O/extract.json" "$O/ratsnest-base.json" "$O/metrics.json" "$O/neckdown-default-dru.txt" "$O/stage0-items1-8.json"
for V in 0 b a; do
  bash $D/s0_probe.sh $V
  python3 $D/s0_dsn.py "$O/$V/input.dsn" "$O/$V/extract.json" "$O/$V/dsn.json"
done
python3 $D/s0_hashcheck.py "$O/hashcheck.json"
$PY $D/s0_assemble.py "$O" "$START" "$O/hashcheck.json" $D/stage0.json
