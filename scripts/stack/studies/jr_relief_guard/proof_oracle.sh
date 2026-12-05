#!/usr/bin/env bash
# JR block relief study (DS-327), stage 3 oracle reads of one board folder (the base copy or a scratch board): the
# footprint record (relief_oracle.py), the census record (census_oracle.py, refilled in memory), the metrics extract
# (mc04_k_replace/extract_k.py), front_replace/metrics.py, the native DRC with schematic parity (s2_drc.sh, refilled in
# memory, the board not saved) and the via-site census (census.py, host). KiCad 10.0.6 through scripts/kicad/run.sh only.
# Nothing here writes the board folder. Run through heavy-guard (census and DRC are heavy).
# Usage: bash scripts/stack/studies/jr_relief_guard/proof_oracle.sh BOARD_DIR NAME KEY OUT_DIR [JOBS]
#   NAME osc-jack-right|osc-core, KEY jr|k   (repository root). Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
B=${1:?board dir}; N=${2:?name}; K=${3:?key}; O=${4:?out}; J=${5:-4}
for x in "$B" "$O"; do [[ $x == .circuit-cache/jr-relief-guard/* ]] || { echo "refusing $x" >&2; exit 2; }; done
D=scripts/stack/studies/jr_relief_guard; PY=${PY:-/home/user/venv312/bin/python}
declare -A SUF=([jr]=JR [k]=K)
export PYTHONDONTWRITEBYTECODE=1
q() { grep -v 'Debug:' | tail -1; }
mkdir -p "$O"
before=$(cd "$B" && find . -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum)
bash scripts/kicad/run.sh python3 $D/relief_oracle.py "$B/$N.kicad_pcb" "$O/fp.json" 2>&1 | q
bash scripts/kicad/run.sh python3 $D/census_oracle.py "$B/$N.kicad_pcb" "$O/oracle.json" 2>&1 | q
bash scripts/kicad/run.sh python3 scripts/stack/studies/mc04_k_replace/extract_k.py "$B/$N.kicad_pcb" "$O/extract.json" 2>&1 | q
$PY scripts/stack/studies/front_replace/metrics.py "$B/$N.kicad_pcb" "$O/extract.json" "$O/metrics.json" | tail -1
bash $D/s2_drc.sh "$B" "$O/drc" "$N" | tail -2
$PY $D/census.py "$K" "${SUF[$K]}" "$O/oracle.json" "$B/$N.kicad_pro" "$B/$N.kicad_dru" "design/boards/$N.json" \
  "$O/census.json" "$O/census.svgz" "$J"
after=$(cd "$B" && find . -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum)
[[ $before == "$after" ]] || { echo "STOP: the board folder changed during the oracle reads" >&2; exit 1; }
echo "proof oracle done $B"
