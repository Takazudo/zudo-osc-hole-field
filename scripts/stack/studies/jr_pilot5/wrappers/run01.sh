#!/usr/bin/env bash
# JR pilot 5 stages 0 and 1 and the 8L starting copy, under heavy-guard. Environment: HEAVY_GUARD_MAX_RUN=7200, PYTHONDONTWRITEBYTECODE=1.
cd /home/user/wt-a
export PYTHONDONTWRITEBYTECODE=1 HEAVY_GUARD_MAX_RUN=7200
D=scripts/stack/studies/jr_pilot5
t0=$(date +%s)
bash $HOME/.claude/scripts/heavy-guard.sh -- bash -c "
set -e
bash $D/s0_run.sh ${1:?start commit}
bash $D/s1_run.sh .circuit-cache/jr-pilot5-base .circuit-cache/jr-pilot5-prep
/home/user/venv312/bin/python $D/s1_record.py .circuit-cache/jr-pilot5-prep $D/prep.json
bash $D/s8_run.sh .circuit-cache/jr-pilot5-prep .circuit-cache/jr-pilot5-prep/s8
h=\$(sha256sum .circuit-cache/jr-pilot5-prep/s8/osc-jack-right.kicad_pcb | cut -d' ' -f1)
w=\$(grep '  8l-copy/osc-jack-right.kicad_pcb\$' scripts/stack/studies/jr_pilot4/durable-files.sha256 | cut -d' ' -f1)
echo \"8L copy \$h pilot 4 \$w\"; [[ \$h == \$w ]] || { echo 'STOP: 8L starting copy differs from pilot 4' >&2; exit 1; }
"
rc=$?
echo "END rc $rc wall $(( $(date +%s) - t0 ))s"
