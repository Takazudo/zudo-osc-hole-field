#!/usr/bin/env bash
# JR relief analysis (DS-314): the whole run. Inputs check, oracle reads of the seeded copies (scripts/kicad/run.sh),
# the host measures, inputs check again, scope check, records, pictures and README. Writes nothing but WORK_DIR,
# OUT_DIR and DURABLE_DIR; never writes a copy and never writes a board.
# Usage (repository root): bash scripts/stack/studies/jr_relief_analysis/run.sh WORK_DIR OUT_DIR DURABLE_DIR [JOBS]
# WORK_DIR must be under .circuit-cache/jr-relief-scratch/. Exit non-zero on a STOP or a failed row.
# Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
W=${1:?work}; OUT=${2:?out}; DUR=${3:?durable}; J=${4:-3}
[[ $W == .circuit-cache/jr-relief-scratch/* ]] || { echo "refusing $W" >&2; exit 2; }
D=scripts/stack/studies/jr_relief_analysis; C=.circuit-cache; PY=${PY:-/home/user/venv312/bin/python}
export PYTHONDONTWRITEBYTECODE=1
START=${START_COMMIT:-ac4c326ba0098ddfb2ab3a4caa86053d696846ec}
mkdir -p "$W" "$OUT" "$DUR"
q() { grep -v 'Debug:' | tail -1; }
python3 $D/seed.py verify "$W/inputs-before.json"
for b in 6l 8l; do
  B=$C/jr-relief-p4-$b/$b/stage2/board-after-5.kicad_pcb
  bash scripts/kicad/run.sh python3 $D/relief_oracle.py "$B" "$W/fp-$b.json" 2>&1 | q
  bash scripts/kicad/run.sh python3 scripts/pcbgen/grid_dump.py "$B" "$W/dump5-$b.json" 2>&1 | q
done
declare -A NAME=([jr]=osc-jack-right [jl]=osc-jack-left [k]=osc-core)
for k in jr jl k; do
  n=${NAME[$k]}
  bash scripts/kicad/run.sh python3 scripts/stack/studies/via_site_census/census_oracle.py "$C/jr-relief-$k/mnta-$n/$n.kicad_pcb" "$W/oracle-$k.json" 2>&1 | q
done
pids=()
for b in 6l 8l; do
  P=$C/jr-relief-p4-$b/$b/stage2
  JR4_STACK=$b $PY $D/fanout_trace.py scripts/stack/studies/jr_pilot4 "$W/dump5-$b.json" $C/jr-relief-p4-top/stage0.json "$P/islands-5.json" "$P" \
    "$W/fp-$b.json" design/boards/osc-jack-right.json design/grid/placements.lock.json "$W/trace-$b.json" > "$W/trace-$b.log" 2>&1 &
  pids+=($!)
done
for k in jr jl k; do
  n=${NAME[$k]}
  $PY $D/sizes_census.py scripts/stack/studies/via_site_census $k "$W/oracle-$k.json" "$C/jr-relief-$k/mnta-$n/$n.kicad_pro" \
    "$C/jr-relief-$k/mnta-$n/$n.kicad_dru" "$C/jr-relief-census/$k.json" "$W/sizes-$k.json" "$J"
done
for p in "${pids[@]}"; do wait "$p" || { cat "$W"/trace-*.log >&2; exit 1; }; done
cat "$W"/trace-*.log
$PY $D/blocks.py $C/jr-relief-jr/mnta-osc-jack-right $C/jr-relief-jl/mnta-osc-jack-left $C/jr-relief-k/mnta-osc-core "$W/fp-6l.json" "$W/dump5-6l.json" "$W/blocks.json"
git -C /home/user/circuit-dev-resources show \
  17ed3589e2955ae5944c8549afa7de36f4c3b9b8:distributor-captures/jlcpcb-web/zudo-osc-hole-field-pcb-capabilities-20261201/jlcpcb-pcb-capabilities-owner-browser-save-20261201.zip > "$W/capture.zip"
python3 -I $D/fab_rows.py "$W/capture.zip" "$W/fab-rows.json"
python3 $D/seed.py verify "$W/inputs-after.json"
python3 - "$W/git-scope.json" "$START" "$W" <<'PY'
import json, subprocess, sys
from pathlib import Path
out, start, w = sys.argv[1:4]
st = subprocess.run(['git', 'status', '--porcelain', '--untracked-files=all'], capture_output=True, text=True, check=True).stdout.splitlines()
diff = subprocess.run(['git', 'diff', '--name-only', start, 'HEAD'], capture_output=True, text=True, check=True).stdout.splitlines()
paths = sorted({l[3:] for l in st} | set(diff))
outside = [p for p in paths if not p.startswith('scripts/stack/studies/jr_relief_analysis/')]
pcb = sorted(str(p) for p in Path(w).rglob('*.kicad_pcb'))
Path(out).write_text(json.dumps({'start_commit': start, 'paths_changed_since_start': paths, 'outside': outside, 'only_study': not outside,
                                 'pcb_files_written': pcb}, indent=1) + '\n')
print('scope', 'only the study folder' if not outside else f'OUTSIDE {outside}', 'pcb written', len(pcb))
PY
$PY $D/analysis.py "$W" $C/jr-relief-p4-top "$OUT" "$DUR"
$PY $D/readme.py "$OUT"
for f in trace-6l.json trace-8l.json sizes-jr.json sizes-jl.json sizes-k.json blocks.json fp-6l.json fp-8l.json fab-rows.json inputs-before.json inputs-after.json; do
  cp "$W/$f" "$DUR/$f"
done
(cd "$DUR" && find . -type f ! -path ./SHA256SUMS -printf '%P\n' | LC_ALL=C sort | xargs -d '\n' sha256sum > SHA256SUMS)
cp "$DUR/SHA256SUMS" "$OUT/durable-files.sha256"
echo "run complete"
