# FA stage 1c: the eight boards are written; K stops at FA4 on two bulk reserves (DS-376)

Every board is an unvalidated draft, and #318 stays HOLD. The eight tracked boards were written by
`scripts/pcbgen/apply_fa_stage1c.sh` with no OUT dir at 6e131406, under the DS-376 definitions. The lock is
`297300b0…8dbe8`, byte-equal throughout. The gates ran on copies of the tracked boards in `.circuit-cache/fa1c/run4`.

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

## DS-376 in the tree
- **K reserves.** `scripts/partition/k_reserve_cuts.py` writes `cuts` into the four K reserves of
  `partition-input.json` (tier A) around the K connector, tail and slot of each placed link and the support
  collars, grown 0.3 mm; receipt `design/partition/k-reserve-cuts.json`; `partition35` writes the pieces.
- **P zones.** `design/partition/control-layout/osc-control.json` owns the P keep-outs (six `POWER-*` terminal
  reservations admit their own land's vias, pad and footprint; no `load-power`). Outline, tabs, notch, holes and
  assignment stay with `partition-input.json`. The `agnd_feasibility` pours are copper and are not emitted.
- **Gate tools.** `drc_compare.py --pairs` (EL, O1) and `--no-copper` (P); FA1m moves one pose on EL and the O
  boards; FA6 starts from the pre-sync boards at `FA6_BASE` (bb199faa).
- **Retired rows.** The 2 `test_peripheral_ground_source` and 4 packer rows are history, "retired, historical,
  DS-376", replayed at their `frozen-studies.json` pins (31 tests pass).
- **FA7.** `records/fa7-consumers.json`: one row per outside consumer; all 15 are stale with their cause.

## Gate results on the tracked boards (run4)

| Gate | K | JL | JR | P | EL | O1 | O3 | O5 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| FA1 structure | pass | pass | pass | pass | pass | pass | pass | pass |
| FA1p pads | pass | pass | pass | pass | pass | pass | pass | pass |
| FA1m mutation | 10/10 | 10/10 | 10/10 | 10/10 | 1/1 | 1/1 | 1/1 | 1/1 |
| FA2 K | pass | | | | | | | |
| FA3 links | 62/62 links, 1212 pads and pairing, mounting pads on their netlist net, 10/10 mutations fail |
| FA4 DRC | **STOP** BULK-1/3 | pass | pass | pass, copper-independent | pass, pairs 152/152 | pass, pairs 6/6 | pass | pass |
| FA4 parity | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| FA5 lock | pass (0 locked) | pass | pass | pass, SW201/SW401 listed | pass | pass | pass | pass |
| FA6 second run | identical | identical | identical | identical | identical | identical | identical | identical |
| FA7 consumers | 15 rows, all stale with cause; test_copper_identity 18/18 (re-pinned) |
| FA8 tier C | 0 tier C paths; boards/K/reserves listed (tier A) |
| FA9 readers | pass |
| FA10 superseded | 0 open (6 retired) |
| FA11 contacts | pass (`fa_contact_bounds --check` current) |

- **FA4 counts.** Exact unconnected counts equal the targets on K (10,679), JL (1,799) and JR (1,712). P has
  1,115, equal to the netlist connection count; it is reported, not compared (the target is routed: 451).
- **P FA4** compares items_not_allowed, lib_footprint_issues and the silk types; `COPPER_TYPES` in
  `drc_compare.py` and unconnected items are excluded. The one item on both sides is J702501 in COLLAR-P-OPT-17.
- **EL and O1** pass on pair equality (`records/el-o1-pair-equality.json`): each clearance, hole_clearance or
  shorting_items violation keyed by its items, a pad by its footprint reference. The conflicts are listed
  defects of the DS-305 copper on both sides.
- **Census.** `records/census-21c01c64.json`: the fixed-recorder census at 21c01c64 against 19f3ced9 has no
  unclassified row. It found four parts439 metadata-successor receipts (K, JL, JR, EL) that bind the pre-sync
  board bytes; three are outside the 15-entry FA7 list and are recorded under `found_by_census`.
- **Re-sync.** Syncing an already synced P, EL or O board is not byte-identical (route 1 copper is dropped on
  EL and the O boards); FA6 therefore starts from the pre-sync boards.

## STOP: K FA4, UNSELECTED-BULK-1 and -3 would lose more than half their area
`records/k-keepout-check.json`. Under the DS-345 exception as DS-376 words it (slot cut and its link field),
future-rail-and-octave-protection loses 1163.07 of 5320 mm² (21.9 %, 14 links and COLLAR-K-SUP-8, which clears
MH_K-SUP-8) and UNSELECTED-BULK-2 loses 1.98 of 15 mm² (13.2 %). UNSELECTED-BULK-1 would lose 9.0 of 15 mm²
(60 %) to J705402 (P-K-P-L14.01.01.02) and UNSELECTED-BULK-3 9.3 of 15 mm² (62 %) to J705502
(P-K-P-L14.01.02.01): not cut. Those two connectors give K's 11 items_not_allowed (target 0). The `power`
figures (23.5 µF per rail new reserved bulk; after-reserved +12V 73.4, −12V 66.2, +5V 48.6 µF) are unchanged:
they count the reservations, whose rect, net and height stay.
