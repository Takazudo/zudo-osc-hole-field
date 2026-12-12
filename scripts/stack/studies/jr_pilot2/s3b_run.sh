#!/usr/bin/env bash
# JR pilot 2 branch B (brief Revision 3, DS-309): the study's router class by class on a fresh copy of the common base.
# After each class: application (grid_apply.py through the oracle), native DRC gate (0 parity, 0 error items) and the
# check that every stage 2 and 2b item is present and unchanged (a STOP otherwise). Then the final refill DRC, the
# complete native ratsnest and the open connections with their ends. finish_routes.py is not run.
# Usage: bash scripts/stack/studies/jr_pilot2/s3b_run.sh PREP_DIR BASE_DIR DIR [CLASSES] [INDEX_FILE]
#   CLASSES defaults to "1 2 3"; INDEX_FILE (a first run's branch-b-run.json) replays to its recorded index.
# Repository root; unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
PREP=${1:?prep}; BASE=${2:?base}; DIR=${3:?dir}; CLASSES=${4:-1 2 3}; INDEX=${5:-}
for x in "$PREP" "$BASE" "$DIR"; do [[ $x == .circuit-cache/jr-pilot2-* ]] || { echo "refusing $x" >&2; exit 2; }; done
D=scripts/stack/studies/jr_pilot2; PY=${PY:-/home/user/venv312/bin/python}
rm -rf "$DIR"; mkdir -p "$DIR"
for f in fp-lib-table sym-lib-table osc-jack-right.kicad_dru osc-jack-right.kicad_pro osc-jack-right.kicad_sch; do cp -p "$PREP/$f" "$DIR/"; done
cp -a "$PREP/sheets" "$DIR/"
cp -p "$PREP/stage2b/board-common.kicad_pcb" "$DIR/osc-jack-right.kicad_pcb"
PCB=$DIR/osc-jack-right.kicad_pcb
q() { grep -v 'Debug:' | tail -${1:-1}; }
bash scripts/kicad/run.sh python3 scripts/pcbgen/grid_dump.py "$PCB" "$DIR/dump-b0.json" 2>&1 | q
prior=0; prev=$DIR/dump-b0.json
for c in $CLASSES; do
  idx=none
  if [[ -n $INDEX ]]; then idx=$(python3 -c "import json;r=json.load(open('$INDEX'));v=r['classes'].get('$c',{}).get('completed_connection_index');print(v if v is not None else 'none')"); fi
  echo "== branch B class $c"
  $PY $D/s3b_route.py "$c" "$prev" $D/stage0.json "$DIR/prop-b$c.json" "$DIR/rec-b$c.json" "$prior" "$idx"
  bash $D/s2_apply.sh "$DIR" "$DIR/prop-b$c.json" "$DIR/dump-b$c.json" "$BASE" 2>&1 | q
  cp -p "$PCB" "$DIR/board-after-b$c.kicad_pcb"
  bash $D/s2_drc.sh "$DIR" "$DIR/drc-b$c" | tail -2
  python3 -c "import json,sys; s=json.load(open('$DIR/drc-b$c/drc-summary.json')); sys.exit(1 if s['rule_errors'] or s['schematic_parity_issues'] else 0)" \
    || { echo "STOP: branch B class $c: DRC errors or parity items" >&2; exit 1; }
  $PY $D/s2_critical.py check "$DIR/dump-b$c.json" "$PREP/stage2b/critical-common.json" "$DIR/critical-b$c.json" \
    || { echo "STOP: branch B class $c: a stage 2 or 2b item changed or is missing" >&2; exit 1; }
  prior=$(python3 -c "import json;r=json.load(open('$DIR/rec-b$c.json'));print(r['prior_process_sec']+r['process_sec'])")
  prev=$DIR/dump-b$c.json
  stop=$(python3 -c "import json;r=json.load(open('$DIR/rec-b$c.json'));print('yes' if r['safety_stop_index'] is not None else 'no')")
  [[ $stop == yes ]] && { echo "safety stop in class $c"; break; }
done
python3 - "$DIR" <<'PY'
import json, sys
from pathlib import Path
d = Path(sys.argv[1])
cls = {}
for c in ('1', '2', '3'):
    p = d / f'rec-b{c}.json'
    if p.exists():
        r = json.loads(p.read_text())
        cls[c] = {k: r[k] for k in ('name', 'connections', 'completed', 'open_by_cause', 'process_sec', 'safety_stop_index', 'completed_connection_index', 'blocks', 'stage2_leftovers')}
(d / 'branch-b-run.json').write_text(json.dumps({'classes': cls, 'process_sec': round(sum(v['process_sec'] for v in cls.values()), 3)}, indent=1) + '\n')
PY
bash $D/s2_drc.sh "$DIR" "$DIR/final" | tail -2
bash scripts/kicad/run.sh python3 scripts/pcbgen/ratsnest.py "$PCB" "$DIR/final/ratsnest.json" 2>&1 | q
bash scripts/kicad/run.sh python3 $D/s0_edges.py "$PCB" "$DIR/final/edges.json" refill 2>&1 | q
bash scripts/kicad/run.sh python3 $D/s2_islands.py "$PCB" "$DIR/final/islands.json" 2>&1 | q
(cd "$DIR" && sha256sum osc-jack-right.kicad_pcb prop-b*.json rec-b*.json branch-b-run.json > files.sha256)
cat "$DIR/files.sha256" | head -3
