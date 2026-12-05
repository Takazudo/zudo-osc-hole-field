#!/usr/bin/env bash
# Candidate pipeline for one placement output directory: apply (oracle), re-extract (oracle), pose verification,
# native DRC (oracle), metrics, front/rear renders (oracle export + pdftoppm). Usage: finish.sh RUN_DIR BOARD_DIR
set -euo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
RUN=$1
OUT=$2
S=scripts/stack/studies/mc04_k_replace
C=.circuit-cache/mc04-k-replace
PY=/home/user/venv312/bin/python
export PYTHONDONTWRITEBYTECODE=1
mkdir -p "$OUT"
cp boards/osc-core/osc-core.kicad_pro "$OUT/k-candidate.kicad_pro"
cp boards/osc-core/osc-core.kicad_dru "$OUT/k-candidate.kicad_dru"
REL=$(realpath --relative-to="$OUT" footprints/kicad/zudo-osc-hole-field.pretty)
sed "s#\${KIPRJMOD}/../../footprints/kicad/zudo-osc-hole-field.pretty#\${KIPRJMOD}/$REL#" boards/osc-core/fp-lib-table > "$OUT/fp-lib-table"
bash scripts/kicad/run.sh python3 $S/apply_k.py boards/osc-core/osc-core.kicad_pcb "$RUN/poses.json" "$RUN/plan-draft.json" $S/${RESITE:-link-resite.json} "$OUT/k-candidate.kicad_pcb" | tail -2
bash scripts/kicad/run.sh python3 $S/extract_k.py "$OUT/k-candidate.kicad_pcb" "$OUT/k-after.json" | tail -1
$PY $S/verify_poses.py $C/k-before.json "$OUT/k-after.json" "$RUN/poses.json" "$OUT/pose-verify.json"
bash scripts/kicad/run.sh kicad-cli pcb drc --format json --severity-all -o "$OUT/drc.json" "$OUT/k-candidate.kicad_pcb" | tail -1
$PY $S/metrics.py $C/k-before.json "$OUT/k-after.json" "$RUN/plan-draft.json" "$RUN/meta.json" "$OUT/metrics.json" > /dev/null
bash scripts/kicad/run.sh kicad-cli pcb export pdf --mode-single --scale 0 --erd --ev --sp \
  -l F.Fab,F.CrtYd,F.Cu,Edge.Cuts,User.1,User.3,User.4 -o "$OUT/k-candidate-front.pdf" "$OUT/k-candidate.kicad_pcb" | tail -1
bash scripts/kicad/run.sh kicad-cli pcb export pdf --mode-single --scale 0 --mirror --erd --ev --sp \
  -l B.Fab,B.CrtYd,B.Cu,Edge.Cuts,User.2,User.3,User.4 -o "$OUT/k-candidate-rear.pdf" "$OUT/k-candidate.kicad_pcb" | tail -1
# kicad-cli stamps the export time in /CreationDate; every digit is set to 0 (same length, so the xref offsets hold) so
# that a re-run writes the same file (DS-254)
$PY -c "import re,sys
for f in sys.argv[1:]:
    b=open(f,'rb').read(); n=re.subn(rb'/CreationDate \\((D:[^)]*)\\)', lambda m: b'/CreationDate (' + re.sub(rb'[0-9]', b'0', m.group(1)) + b')', b)
    assert n[1] == 1, f; open(f,'wb').write(n[0])" "$OUT/k-candidate-front.pdf" "$OUT/k-candidate-rear.pdf"
pdftoppm -r 150 -png -singlefile "$OUT/k-candidate-front.pdf" "$OUT/k-candidate-front"
pdftoppm -r 150 -png -singlefile "$OUT/k-candidate-rear.pdf" "$OUT/k-candidate-rear"
echo done "$OUT"
