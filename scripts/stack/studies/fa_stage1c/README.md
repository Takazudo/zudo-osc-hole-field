# FA stage 1c: all eight boards sync and equal their targets; K and P stop at FA4 on definition keep-outs (DS-375)

Every board is an unvalidated draft, and #318 stays HOLD. No tracked `.kicad_pcb` file changed: the eight boards
were synced into `.circuit-cache/fa1c/run3` by `scripts/pcbgen/apply_fa_stage1c.sh .circuit-cache/fa1c/run3`, and
the tracked write waits for the K and P rulings below. The lock is `297300b0…8dbe8`, byte-equal throughout.

## In the tree
- **Rule list.** `design/rules/board-dru-rules.json` assigns `fh12-lands` to K, JL, JR, the P layout board
  (key `osc-control/osc-control-layout`, DS-350 (3)) and O1, O3 and O5, and `clt-socket-npth` to EL.
  All 8 rule files equal their targets apart from the two marker lines.
- **Pose files.** `design/partition/retained-placement/` holds K, JL, JR and P (route 2, every pose) and, by
  DS-375 STOP 2, the link parts only of O1, O3, O5 (one FH12 each) and EL (J60101..J60601), written by
  `scripts/pcbgen/extract_link_part_poses.py` from the pinned targets. The O poses equal the gate's c6 front
  positions; the EL poses equal the stack-candidate EL-P-E sites (y 222, x 318.5 to 403.5 in the KiCad frame).
- **SW201/SW401 (DS-375 STOP 1).** The floorplan step reads the `rot_deg` rows of
  `design/grid/lock-exceptions.json`; the P netlist carries `KiCadOrientationDeg` 0. `test_ds375_rotation` pins it.
- **Sync.** `UNIT_FIELDS` gains `SubVariant` (5 K parity rows) and `osc-control` joins
  `NATIVE_UNIT_FIELD_BOARDS` (12 P parity rows); `test_sync_unit_fields` pins both.
- **Gate tools.** `extract.py` (oracle), `compare.py` (FA1, FA1p), `mutate.py` and `gates.sh` (FA1m, FA4 DRC,
  FA6; `RUN=run3`), `drc_compare.py` (FA4), `keepout_check.py` (zone check), `fa3_links.py` (FA3, the step 7
  re-check on the synced boards), `fa5_lock.py` (FA5).

## Gate results on run3

| Gate | K | JL | JR | P | EL | O1 | O3 | O5 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| FA1 structure | pass | pass | pass | pass | pass | pass | pass | pass |
| FA1p pads | pass | pass | pass | pass | pass | pass | pass | pass |
| FA1m mutation | 10/10 | 10/10 | 10/10 | 10/10 | NOT RUN (6 poses) | NOT RUN (1 pose) | NOT RUN (1 pose) | NOT RUN (1 pose) |
| FA2 K | pass | | | | | | | |
| FA3 links | 62/62 links, 248/248 mounting pins on AGND, 10/10 mutations fail (all boards together) |
| FA4 DRC | **STOP** zones | pass | pass | **STOP** zones, copper | fail, explained | fail, explained | pass | pass |
| FA4 parity | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| FA5 lock | pass (0 locked) | pass | pass | pass, SW201/SW401 listed | pass | pass | pass | pass |
| FA6 second run | identical | identical | identical | identical | identical | identical | identical | identical |

- **FA1.** K's 20 definition keep-outs are the listed definition-only difference of DS-375. P's copper differs:
  the target is routed (3,978 tracks, 526 vias), and stage 1c imports no routed copper.
- **FA4 counts.** The DRC JSON caps each type at 199 and unconnected items at 499, so an equal capped count is no
  proof. Exact unconnected counts from the oracle's connectivity equal the targets on K (10,679), JL (1,799)
  and JR (1,712). P has 1,115 against the routed target's 451.
- **EL and O1.** The same footprint-copper conflict pairs (152 and 6) are reported under another type
  (hole_clearance or clearance against shorting_items) because the footprint UUIDs differ from the target's.
  The copper is the pre-rip-up copper of DS-305 on both sides.

## STOP: K FA4, 16 link connectors inside definition keep-outs
`records/k-keepout-check.json`. 16 K-side FH12 link connectors lie in `future-rail-and-octave-protection` and
`UNSELECTED-BULK-1/2/3`. They give 157 `items_not_allowed` on the run against 0 on the target. 9 of them belong
to the DS-345 listed-cut links, but that exception names the slot cuts, not the connectors. The target has no
slots on Edge.Cuts, and neither has the tracked K definition. The MH_K-SUP-8 hole overlaps the zone by
2.26 mm²: an open finding with no DRC item.

## STOP: P FA4, definition keep-outs and the routed target
`records/p-keepout-check.json`. The driver syncs the P layout board from `design/boards/osc-control.json`,
which still has the original `load-power` (F.Cu, B.Cu) and full-flag `POWER-AGND-210/227` keep-outs. The
tracked layout board and the target carry the revision of `design/partition/control-layout/osc-control.json`:
six tracks- and fill-only `POWER-*` terminal reservations and the `agnd_feasibility` pours. That definition
predates FA step 5 (no tabs) and DS-365 (no SW201/SW401), so neither definition reproduces the target, and the
sync drops those 7 zones. Locked pots RV801 to
RV1201, the link connector J704601 and TP990025 to TP990035 lie inside: 37 `items_not_allowed` against 1. The
target's copper-derived types (clearance, shorting, dangling, mask bridge) and its unconnected count come from
routing that FA does not import.
