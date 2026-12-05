#!/usr/bin/env bash
# JR pilot 7 branch B (DS-331): a 0.45/0.20 mm signal via, conditional, on a scratch copy of the common start.
# Every new Default-class via is 0.45 mm with a 0.20 mm hole (JR7_SIGNAL_VIA); Rails and Ground vias, existing vias and
# every track rule are unchanged. The project's minimum via diameter (0.5 mm) and minimum through-hole diameter (0.3 mm)
# forbid that via, so only those two are lowered on the scratch copy (0.45 mm, 0.20 mm; record minima.json).
#   0  DRC of the scratch copy before any step (with the scratch minima), dump and islands
#   1  fan-out, signal pins only (s2_fanout.py with JR7_SIGNAL_ONLY=1): every signal pin that still ends an open edge
#      and touches no copper of its net is tried again with the smaller via, same reaches and legality
#   2  class 9 terms on every open edge (s2_netroute.py rest) on the refilled basis (JR7_CLUSTERS: the clusters of the
#      complete native ratsnest after an in-memory refill of the board after step 1), including the neck-down retry
#   3  pilot 6b's swap pass (s2b_swap.py) on the refilled basis: queue from stage 3 of the board after step 2 and its sort,
#      liftable class 7 and 9 connections from b_liftable.py; one pass plus a second if the first kept a swap; safety
#      stop at 14,400 s of process time
# After each step: application (grid_apply.py), the DRC gate (0 parity, 0 error items), and every kept item (classes 1
# to 6 and 8) present and unchanged; free copper not lifted present and unchanged. A STOP (exit 1): a DRC error or parity
# item, or kept copper changed. Then stage 3 of the final board (s3_run.sh) and its sort.
# Usage: b_run.sh DIR [LAST_STEP]   (DIR .circuit-cache/jr-pilot7-b or -r<n>; repository root). Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
DIR=${1:?dir}; LAST=${2:-3}
[[ $DIR == .circuit-cache/jr-pilot7-b || $DIR == .circuit-cache/jr-pilot7-r[0-9]* ]] || { echo "refusing $DIR" >&2; exit 2; }
D=scripts/stack/studies/jr_pilot7; PY=${PY:-/home/user/venv312/bin/python}; ST0=scripts/stack/studies/jr_pilot6/stage0.json
C=.circuit-cache/jr-pilot7-common; T=.circuit-cache/jr-pilot7-start
S=$DIR/stage2; PCB=$DIR/osc-jack-right.kicad_pcb
export JR4_STACK=8l JR7_SIGNAL_VIA=0.45/0.20
q() { grep -v 'Debug:' | tail -${1:-1}; }
rm -rf "./$DIR"; mkdir -p "$S" "$DIR/base"
for f in fp-lib-table sym-lib-table osc-jack-right.kicad_dru osc-jack-right.kicad_pro osc-jack-right.kicad_sch; do cp -p "$C/$f" "$DIR/"; done
cp -a "$C/sheets" "$DIR/"
cp -p "$C"/stage2/prop-*.json "$C"/stage2/rec-*.json "$C/stage2/padshapes.json" "$S/"
cp -p "$C/stage2/board-common.kicad_pcb" "$PCB"
python3 - "$DIR/osc-jack-right.kicad_pro" "$DIR/minima.json" <<'PY'
import json, re, sys
from pathlib import Path
p = Path(sys.argv[1]); t = p.read_text()
rows = []
for key, new in (('min_via_diameter', 0.45), ('min_through_hole_diameter', 0.2)):
    m = re.search(r'("' + key + r'": )([0-9.]+)', t)
    rows.append({'rule': key, 'project_value_mm': float(m[2]), 'scratch_value_mm': new})
    t = t[:m.start(2)] + repr(new) + t[m.end(2):]
p.write_text(t)
d = json.loads(t)['board']['design_settings']['rules']
assert d['min_via_diameter'] == 0.45 and d['min_through_hole_diameter'] == 0.2
Path(sys.argv[2]).write_text(json.dumps({'rule': 'only the minima that forbid a 0.45/0.20 mm via are lowered, on the scratch copy only',
                                         'changed': rows, 'unchanged_min_via_annular_width_mm': d['min_via_annular_width'],
                                         'annular_ring_of_the_new_via_mm': round((0.45 - 0.2) / 2, 4)}, indent=1) + '\n')
print(json.dumps(rows))
PY
cp -p "$DIR/osc-jack-right.kicad_pro" "$DIR/osc-jack-right.kicad_dru" "$DIR/base/"
gate() {
  bash $D/s2_drc.sh "$DIR" "$S/drc-$1" | tail -2
  python3 -c "import json,sys; s=json.load(open('$S/drc-$1/drc-summary.json')); sys.exit(1 if s['rule_errors'] or s['schematic_parity_issues'] else 0)" \
    || { echo "STOP: after step $1: DRC error or parity items" >&2; exit 1; }
}
FREE=("$S/prop-79-not-lifted.json" "$S/prop-s-swap.json")
keep() {   # $1 label, $2 dump, then extra free proposals
  local lab=$1 dmp=$2; shift 2
  $PY $D/s2_keep.py "$dmp" "$S/keep-$lab.json" "$S"/prop-[1-6]-*.json "$S"/prop-8-*.json || { echo "STOP: after step $lab: kept copper changed" >&2; exit 1; }
  $PY $D/s2_keep.py "$dmp" "$S/keep-free-$lab.json" "$@" || { echo "STOP: after step $lab: free copper not lifted changed" >&2; exit 1; }
}
echo "== step 0: start of branch B"
gate b0
bash scripts/kicad/run.sh python3 scripts/pcbgen/grid_dump.py "$PCB" "$S/dump-b0.json" 2>&1 | q
bash scripts/kicad/run.sh python3 $D/s2_islands.py "$PCB" "$S/islands-b0.json" 2>&1 | q
cp -p "$PCB" "$S/board-b0.kicad_pcb"
[[ $LAST -ge 1 ]] || exit 0
echo "== step 1: fan-out, signal pins only, 0.45/0.20 mm via"
JR7_SIGNAL_ONLY=1 $PY $D/s2_fanout.py "$S/dump-b0.json" $ST0 "$S/islands-b0.json" "$S/prop-b1-fanout.json" "$S/rec-b1-fanout.json" | tail -3
bash $D/s2_apply.sh "$DIR" "$S/prop-b1-fanout.json" "$S/dump-b1.json" "$DIR/base" 2>&1 | q
gate b1
keep b1 "$S/dump-b1.json" "${FREE[@]}"
cp -p "$PCB" "$S/board-b1.kicad_pcb"
[[ $LAST -ge 2 ]] || exit 0
echo "== step 2: class 9 terms on every open edge (refilled basis)"
bash scripts/kicad/run.sh python3 $D/s6b_clusters.py "$PCB" "$S/clusters-b1.json" 2>&1 | q
JR7_CLUSTERS="$S/clusters-b1.json" $PY $D/s2_netroute.py rest "$S/dump-b1.json" $ST0 "$S/prop-b2-rest.json" "$S/rec-b2-rest.json" 0 none | tail -2
bash $D/s2_apply.sh "$DIR" "$S/prop-b2-rest.json" "$S/dump-b2.json" "$DIR/base" 2>&1 | q
gate b2
keep b2 "$S/dump-b2.json" "${FREE[@]}" "$S/prop-b1-fanout.json"
cp -p "$PCB" "$S/board-b2.kicad_pcb"
[[ $LAST -ge 3 ]] || exit 0
echo "== stage 3 of the board after step 2 and its sort (the swap queue's sort)"
bash $D/s3_run.sh "$T" "$DIR" stage2/board-b2.kicad_pcb stage3-b2 "$T/8l-copy/osc-jack-right.kicad_pcb" | tail -2
JR7_EXTRA_RECS="9b:$S/rec-b2-rest.json" JR7_FANOUT_EXTRA="$S/rec-b1-fanout.json" \
  $PY $D/s3_sort.py "$DIR" $ST0 "$DIR/open-edges-b2.json" "$DIR/open-edges-b2.svgz" "$DIR/copper-use-b2.json" stage3-b2 | tail -1
echo "== step 3: swap pass (refilled basis)"
SW=$DIR/swap; mkdir -p "$SW"
cp -p "$S/padshapes.json" "$SW/"; cp -p "$S/dump-b2.json" "$SW/dump-9.json"
$PY $D/b_liftable.py "$S" "$S/rec-b2-rest.json" "$SW/dump-9.json" "$SW" || { echo "STOP: liftable copper not on the board" >&2; exit 1; }
cp -p "$S/board-b2.kicad_pcb" "$PCB"
bash scripts/kicad/run.sh python3 $D/s6b_clusters.py "$PCB" "$SW/clusters-9.json" 2>&1 | q
$PY $D/s2b_swap.py "$SW" $ST0 "$SW/clusters-9.json" "$DIR/open-edges-b2.json" "$S/prop-b3-swap.json" "$S/rec-b3-swap.json" none "$S/prop-b3-swap-at-50.json" | tail -2
bash $D/s2_apply.sh "$DIR" "$S/prop-b3-swap.json" "$S/dump-b3.json" "$DIR/base" 2>&1 | q
gate b3
python3 - "$S" <<'PY'
import json, sys
from pathlib import Path
s = Path(sys.argv[1])
gone = set(json.loads((s / 'prop-b3-swap.json').read_text())['removed_uuids'])
rows = [r for f in ('prop-79-not-lifted.json', 'prop-s-swap.json', 'prop-b1-fanout.json', 'prop-b2-rest.json')
        for r in json.loads((s / f).read_text())['copper'] if r['uuid'] not in gone]
(s / 'prop-free-not-lifted-b3.json').write_text(json.dumps({'status': 'free copper and branch B copper not lifted by the swap pass', 'copper': rows}) + '\n')
PY
keep b3 "$S/dump-b3.json" "$S/prop-free-not-lifted-b3.json"
bash scripts/kicad/run.sh python3 $D/s6b_clusters.py "$PCB" "$SW/clusters-s.json" 2>&1 | q
python3 -c "
import json; b=json.load(open('$SW/clusters-9.json')); a=json.load(open('$SW/clusters-s.json')); r=json.load(open('$S/rec-b3-swap.json'))
o={'open_edges_before': b['native_unconnected_edges'], 'open_edges_after': a['native_unconnected_edges'], 'swaps_kept': len(r['swaps']),
   'not_raised': a['native_unconnected_edges'] <= b['native_unconnected_edges']}
json.dump(o, open('$S/open-edges-swap-check.json','w'), indent=1); print(o)"
cp -p "$PCB" "$S/board-b3.kicad_pcb"
(cd "$S" && sha256sum board-b0.kicad_pcb board-b1.kicad_pcb board-b2.kicad_pcb board-b3.kicad_pcb prop-b*.json rec-b*.json > files.sha256)
echo "== stage 3 of the final board"
bash $D/s3_run.sh "$T" "$DIR" stage2/board-b3.kicad_pcb stage3 "$T/8l-copy/osc-jack-right.kicad_pcb" | tail -2
echo "branch B done"
