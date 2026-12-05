#!/usr/bin/env bash
# JR block relief study (DS-327) stage 3 item 5: the fan-out trial on one board folder (the base copy or a scratch board).
# Pilot 6's preparation on a copy (s1_prep_edit.py: clean check, the three keep-out trims and their replacement, the
# In1.Cu and In4.Cu no-signal areas; s8_ns5.py: the In5.Cu no-signal copy, saved unfilled), the project and rule files
# compared with the base copy, the start board's extract, metrics and its stage 0 record (trial_st0.py), the start
# board's DRC, then pilot 6's classes 1 to 6 on eight layers (s2_run.sh, unchanged class scripts, DRC gate after each
# class). No class 7 to 9 runs. KiCad 10.0.6 through scripts/kicad/run.sh only. Run through heavy-guard.
# Usage: bash scripts/stack/studies/jr_relief_guard/trial.sh BOARD_DIR TRIAL_DIR   (repository root)
# Unvalidated draft tooling; every board here is a scratch study board, not a candidate.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
B=${1:?board dir}; T=${2:?trial dir}
for x in "$B" "$T"; do [[ $x == .circuit-cache/jr-relief-guard/* ]] || { echo "refusing $x" >&2; exit 2; }; done
D=scripts/stack/studies/jr_relief_guard; PY=${PY:-/home/user/venv312/bin/python}; BASE=.circuit-cache/jr-relief-guard/jr
export PYTHONDONTWRITEBYTECODE=1
q() { grep -v 'Debug:' | tail -${1:-1}; }
rm -rf "$T"; mkdir -p "$T"
cp -a "$B/." "$T/prep/"
PCB=$T/prep/osc-jack-right.kicad_pcb
bash scripts/kicad/run.sh python3 $D/s1_prep_edit.py "$PCB" "$T/prep-edit.json" 2>&1 | q
bash scripts/kicad/run.sh python3 $D/s8_ns5.py "$PCB" "$T/prep-ns5.json" 2>&1 | q
rm -f "$T/prep/osc-jack-right.kicad_prl"; [[ -f $B/osc-jack-right.kicad_prl ]] && cp -p "$B/osc-jack-right.kicad_prl" "$T/prep/"
cmp "$BASE/osc-jack-right.kicad_pro" "$T/prep/osc-jack-right.kicad_pro"
cmp "$BASE/osc-jack-right.kicad_dru" "$T/prep/osc-jack-right.kicad_dru"
cp -p "$PCB" "$T/start.kicad_pcb"
bash scripts/kicad/run.sh python3 scripts/stack/studies/mc04_k_replace/extract_k.py "$T/start.kicad_pcb" "$T/extract.json" 2>&1 | q
$PY scripts/stack/studies/front_replace/metrics.py "$T/start.kicad_pcb" "$T/extract.json" "$T/metrics.json" | tail -1
$PY $D/trial_st0.py "$T/extract.json" "$T/metrics.json" "$T/stage0.json"
bash $D/s2_drc.sh "$T/prep" "$T/drc-start" | tail -2
start=$(date +%s)
JR_ST0=$T/stage0.json JR4_STACK=8l JR4_START_BOARD=$T/start.kicad_pcb bash $D/s2_run.sh "$T/prep" "$T/route" 6
echo "classes 1 to 6 wall seconds $(( $(date +%s) - start ))" | tee "$T/wall.txt"
