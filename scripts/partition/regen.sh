#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
args=()
if [[ ${1:-} == --check && $# == 1 ]]; then args=(--check)
elif (( $# != 0 )); then printf 'Usage: bash scripts/partition/regen.sh [--check]\n' >&2; exit 2; fi
mkdir -p .circuit-cache/partition
bash scripts/kicad/run.sh kicad-cli sch export netlist --format kicadsexpr -o .circuit-cache/partition/master.net schematic/zudo-osc-hole-field.kicad_sch
# DS-363: partition35 compares its fitted IC count with design/reports/netlist-stats.json, which only
# regen-master-reports.sh wrote, after regen-all; refresh it from this netlist first so one pass is reproducible.
python3 scripts/schgen/audit_master.py .circuit-cache/partition/master.net "${args[@]}"
python3 scripts/checks/io_partition60.py --netlist .circuit-cache/partition/master.net --require-cut "${args[@]}"
python3 -m scripts.geometry.check_compact_led "${args[@]}"
for script in stage_optical35 connector_packing35; do
  python3 "scripts/checks/$script.py" "${args[@]}"
done
# MC04-S7: K poses of the moved function blocks (design/partition/k-block-relocation.json), in the floorplan model.
python3 scripts/partition/reflow_pins.py "${args[@]}"
python3 scripts/partition/k_block_poses.py "${args[@]}"
# Addendum 11 T2 (DS-387 (3)): the retained poses of the parts the relocation moves off a front board are withdrawn.
python3 scripts/pcbgen/retained_withdraw.py "${args[@]}"
# Addendum 11 T4 (DS-391 (2)): the recorded re-seat steps (design/partition/retained-reseat/) follow the withdrawal
# inside retained_withdraw.py. DS-393 (1): the floorplan holds the posed parts at their locked rows.
python3 scripts/checks/floorplan_posed_lock.py --check
for script in partition35_floorplan partition35_loom partition35_mechanical partition35 partition35_drawing; do
  python3 "scripts/checks/$script.py" "${args[@]}"
done
# Addendum 11 T2 (DS-387 (2)): the FH12 allocation of the S3 state, from io-partition.json and partition.json.
python3 scripts/stack/geometry/link_net_allocation.py --fh12-s3 "${args[@]}"
bash scripts/kicad/run.sh python3 scripts/checks/partition35_orientation.py "${args[@]}"
