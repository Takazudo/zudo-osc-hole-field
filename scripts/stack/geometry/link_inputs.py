"""Tracked inputs of the link generators (FA stage 1a, DS-350).

LINKS_GATE_INPUTS is every non-code file that `links_gate.py --stdout` read at 1c2c0073 (traced by wrapping open()),
all tracked. `link_net_allocation.py` refuses to run when one of its inputs, these included, is missing.
`links_gate.py` hashes its own source into link-gate.json, so its own check is held for the 5a merge
(scripts/stack/studies/fa_stage1a/README.md).
"""
from __future__ import annotations
from pathlib import Path

LINKS_GATE_INPUTS = (
    'boards/osc-control/osc-control-routed-draft.kicad_pcb',
    'boards/osc-core/osc-core.kicad_pcb',
    'boards/osc-jack-left/osc-jack-left.kicad_pcb',
    'boards/osc-jack-right/osc-jack-right.kicad_pcb',
    'boards/osc-octave-1/osc-octave-1.kicad_pcb',
    'boards/osc-octave-3/osc-octave-3.kicad_pcb',
    'boards/osc-octave-5/osc-octave-5.kicad_pcb',
    'circuit/routing/osc-pcb-current-checkpoint.json',
    'design/grid/placements.lock.json',
    'design/mechanical/core-rear-allowance.json',
    'design/mechanical/ic-envelope-native-report.json',
    'design/mechanical/selector-assembly.json',
    'design/partition/floorplan-candidate.json',
    'design/partition/partition.json',
    'design/power/rail-ledger.json',
    'design/stack/fixings/fixing-sites.json',
    'design/stack/geometry/check-report.json',
    'design/stack/geometry/land-pattern.json',
    'design/stack/geometry/links/link-cluster-baseline.json',
    'design/stack/geometry/links/link-era-replacements.json',
    'design/stack/geometry/links/link-gate-a7-comparisons.json',
    'design/stack/geometry/links/link-gate-options.json',
    'design/stack/geometry/links/link-options.json',
    'design/stack/geometry/parameters.json',
    'design/stack/geometry/stack-candidate.json',
    'design/stack/link-electrical/inputs.json',
    'design/stack/mechanics/k-compliance-map.json',
    'scripts/stack/studies/mc04_s10_l13/overlay.json',
    'scripts/stack/studies/mc04_s8_replacement/board-conflicts.json',
    'scripts/stack/studies/mc04_s8_replacement/member-faces.json',
    'scripts/stack/studies/mc04_s8_replacement/result-a2.json',
    'scripts/stack/studies/mc04_s8_replacement/result-a3.json',
    'scripts/stack/studies/mc04_s8_replacement/result-a4.json',
    'scripts/stack/studies/mc04_s8_replacement/result-a5.json',
    'scripts/stack/studies/mc04_s8_replacement/result-r7.json',
    'scripts/stack/studies/mc04_s8_replacement/result.json',
)


def missing(paths, root) -> list:
    return [p for p in dict.fromkeys(paths) if not (Path(root) / p).is_file()]
