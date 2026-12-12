#!/usr/bin/env bash
# DS-270 front-board eviction, one board, on copies: copy the board project, extract (oracle), the re-site record with
# the P loop shifts, rule areas and flipped front-face geometry (oracle), eviction (evict270.py, at most three passes),
# apply with face changes and voided copper removed (oracle), extract, native DRC with schematic parity before and
# after (oracle; raw reports in RAW_DIR, summaries compared), metrics, the DS-249 link check on K run 2h, the DS-248 (b)
# re-site candidates for the links of stuck parts (reported, not applied), rear and front renders.
# Usage: run_board_270.sh BOARD OUT_DIR [RAW_DIR]   (BOARD: JL, JR or P)
set -euo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
S=scripts/stack/studies/front_evict
B=$1
O=$2
R=${3:-$O.raw}
PY=/home/user/venv312/bin/python
export PYTHONDONTWRITEBYTECODE=1
case $B in
  JL) D=boards/osc-jack-left; N=osc-jack-left ;;
  JR) D=boards/osc-jack-right; N=osc-jack-right ;;
  P) D=boards/osc-control; N=osc-control-routed-draft ;;
esac
mkdir -p "$O/board" "$O/evict" "$R"
cp "$D/$N.kicad_pcb" "$D/$N.kicad_pro" "$D/$N.kicad_sch" "$O/board/"
[ -f "$D/$N.kicad_dru" ] && cp "$D/$N.kicad_dru" "$O/board/"
cp -r "$D/sheets" "$O/board/"
REL=$(realpath --relative-to="$O/board" .)
sed "s#\${KIPRJMOD}/../..#\${KIPRJMOD}/$REL#" "$D/fp-lib-table" > "$O/board/fp-lib-table"
sed "s#\${KIPRJMOD}/../..#\${KIPRJMOD}/$REL#" "$D/sym-lib-table" > "$O/board/sym-lib-table"
PCB="$O/board/$N.kicad_pcb"
bash scripts/kicad/run.sh python3 scripts/stack/studies/mc04_k_replace/extract_k.py "$PCB" "$O/before.json" | tail -1
bash scripts/kicad/run.sh kicad-cli pcb drc --format json --severity-all --schematic-parity -o "$R/drc-before.json" "$PCB" | tail -1
$PY $S/drc_summary.py "$R/drc-before.json" "$O/drc-before-summary.json"
$PY $S/evict.py resite "$O/link-resite-ds269.json" > "$O/resite.log"
bash scripts/kicad/run.sh python3 $S/extract_rule_areas.py "$PCB" "$O/rule-areas.json" | tail -1
bash scripts/kicad/run.sh python3 $S/extract_flipped.py "$PCB" "$O/flipped.json" | tail -1
$PY $S/evict270.py run "$B" "$O/before.json" "$O/rule-areas.json" "$O/link-resite-ds269.json" "$O/flipped.json" "$O/evict"
bash scripts/kicad/run.sh python3 $S/apply270.py "$PCB" "$O/evict/poses.json" "$PCB" "$O/voided.json" | tail -1
bash scripts/kicad/run.sh python3 scripts/stack/studies/mc04_k_replace/extract_k.py "$PCB" "$O/after.json" | tail -1
bash scripts/kicad/run.sh kicad-cli pcb drc --format json --severity-all --schematic-parity -o "$R/drc-after.json" "$PCB" | tail -1
$PY $S/drc_summary.py "$R/drc-after.json" "$O/drc-after-summary.json"
$PY $S/metrics270.py "$B" "$O/before.json" "$O/after.json" "$O/evict/poses.json" "$O/flipped.json" "$O/metrics.json"
$PY $S/link_check_front.py "$B" "$PCB" "$O/link-resite-ds269.json" "$O/link-check.json" > "$O/link-check.log" 2>&1
$PY $S/evict270.py resite-candidates "$B" "$PCB" "$O/link-resite-ds269.json" "$O/evict/eviction.json" "$O/resite-candidates.json"
for side in rear front; do
  if [ $side = rear ]; then L=B.Fab,B.CrtYd,B.Cu,Edge.Cuts; M=--mirror; else L=F.Fab,F.CrtYd,F.Cu,Edge.Cuts; M=; fi
  bash scripts/kicad/run.sh kicad-cli pcb export pdf --mode-single --scale 0 $M --erd --ev --sp -l $L -o "$O/$side.pdf" "$PCB" | tail -1
  $PY -c "import re,sys
f=sys.argv[1]; b=open(f,'rb').read(); n=re.subn(rb'/CreationDate \\((D:[^)]*)\\)', lambda m: b'/CreationDate (' + re.sub(rb'[0-9]', b'0', m.group(1)) + b')', b)
assert n[1] == 1, f; open(f,'wb').write(n[0])" "$O/$side.pdf"
  pdftoppm -r 100 -png -singlefile "$O/$side.pdf" "$O/$side"
done
echo "done $O"
