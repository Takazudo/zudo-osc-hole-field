#!/usr/bin/env bash
# DS-284 revision of the DS-282 (c) candidate link net allocation (EL pass-through through P kept), behind the switch LNA_RUN=1 (off by default). Exports the schematic
# Same as run_282c.sh, plus the EL (osc-stage-optical) netlist and alloc_282.py mode el-pass-through (DS-284): the 18 EL nets
# on the P-K links stay as signals marked "P pass-through, waiting for source"; only the 4 SUB_SEL placeholders on L08 are spares.
# netlists of JL, JR, P, K (osc-core), O1, O3 and O5 through the pinned oracle, writes the candidate allocation
# (alloc_282.py), then runs the DS-249 link check on all 62 links with that allocation (link_check_alloc.py) on K run 2h
# and the DS-282 front candidates. link-gate.json is not rewritten.
# Usage: LNA_RUN=1 run_284c.sh [OUT_DIR] [FRONT_RUN_DIR]   (defaults .circuit-cache/link-net-alloc/run284, .circuit-cache/front-replace/run282)
set -euo pipefail
if [ "${LNA_RUN:-0}" != 1 ]; then echo "link_net_alloc: switch LNA_RUN is off; nothing run"; exit 0; fi
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
S=scripts/stack/studies/link_net_alloc
O=${1:-.circuit-cache/link-net-alloc/run284}
FR=${2:-.circuit-cache/front-replace/run282}
K=.circuit-cache/mc04-k-replace/run2h/fixed/board/k-candidate.kicad_pcb
RESITE=.circuit-cache/front-evict/run270/base/link-resite-ds269.json
JL=$FR/JL/board/osc-jack-left.kicad_pcb
JR=$FR/JR/board/osc-jack-right.kicad_pcb
P=$FR/P/board/osc-control-routed-draft.kicad_pcb
PY=/home/user/venv312/bin/python
export PYTHONDONTWRITEBYTECODE=1
for f in $K $RESITE $JL $JR $P design/stack/geometry/links/link-gate.json; do [ -f "$f" ] || { echo "missing input $f"; exit 1; }; done
mkdir -p "$O/netlists"
for x in JL:boards/osc-jack-left/osc-jack-left.kicad_sch JR:boards/osc-jack-right/osc-jack-right.kicad_sch \
         P:boards/osc-control/osc-control-routed-draft.kicad_sch K:boards/osc-core/osc-core.kicad_sch \
         O1:boards/osc-octave-1/osc-octave-1.kicad_sch O3:boards/osc-octave-3/osc-octave-3.kicad_sch O5:boards/osc-octave-5/osc-octave-5.kicad_sch EL:boards/osc-stage-optical/osc-stage-optical.kicad_sch; do
  bash scripts/kicad/run.sh kicad-cli sch export netlist --format kicadsexpr -o "$O/netlists/${x%%:*}.net" "${x#*:}" | tail -1
  # the exported netlist carries the export date and tool path; blank the date so two runs compare byte for byte
  sed -i -E 's/\(date "[^"]*"\)/(date "")/' "$O/netlists/${x%%:*}.net"
done
sha256sum design/stack/geometry/links/link-gate.json design/stack/geometry/stack-candidate.json scripts/stack/studies/mc04_k_replace/link-resite-run2e.json $RESITE $K > "$O/fixed-inputs.sha256"
$PY $S/alloc_282.py "$O/netlists" "$K" "$JL" "$JR" "$P" "$RESITE" "$O" el-pass-through > "$O/alloc.log"
$PY $S/link_check_alloc.py "$O/link-gate-with-allocation.json" "$JL" "$JR" "$P" "$RESITE" "$O/link-check-all.json" > "$O/link-check-all.log" 2>&1
sha256sum design/stack/geometry/links/link-gate.json design/stack/geometry/stack-candidate.json scripts/stack/studies/mc04_k_replace/link-resite-run2e.json $RESITE $K > "$O/fixed-inputs-after.sha256"
cmp "$O/fixed-inputs.sha256" "$O/fixed-inputs-after.sha256"
echo "done $O"
