# Control board P: the routed draft is superseded

Two tracked P boards share this folder:

| File | sha256 | Status |
| --- | --- | --- |
| `osc-control-layout.kicad_pcb` | `24face0c…` | The source board for flat-cable adoption (FA) stage 1c. Placement comes from `design/partition/retained-placement/osc-control.json`. |
| `osc-control-routed-draft.kicad_pcb` | `111c5af7…` | **Superseded** (DS-350, FA stage 1b). Its placement continues in the run282 P board (`40c306e1…`), which is the pose source of the FA target `mnta-osc-control` (`e1a075eb…`). |

The routed draft stays as it is. It is left out of regeneration, and no generator writes it.

Some readers still pin it by hash: `links_gate.py`, `link_net_allocation.py`, `stackgeom.py` and `check_control_copper.py`. Those records describe the wire-harness era.

Every board is an unvalidated draft; #318 stays HOLD.
