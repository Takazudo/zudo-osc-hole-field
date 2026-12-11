# FA stage 1c: the eight boards are written; FA rows pass, the link generators diverge on the re-placed boards (DS-377)

Every board is an unvalidated draft, and #318 stays HOLD. The eight tracked boards were re-synced by
`scripts/pcbgen/apply_fa_stage1c.sh` (no OUT dir) under the DS-377 definitions, on top of the DS-376 sync. The lock is
`297300b0…8dbe8`, byte-equal throughout. The gates ran on copies of the tracked boards in `.circuit-cache/fa1c/run5`.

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

## DS-377 in the tree
- **Bulk re-site.** `scripts/partition/k_bulk_resite.py` moves UNSELECTED-BULK-1 and -3 (not cut) to the nearest
  free K site on a 0.1 mm grid: inside the K outline; clear of link connector, tail and slot fields (+0.3 mm),
  support collars, other K reserves, B-side and through-hole courtyards of the synced K, and the
  `partition35_mechanical` terms (service apertures, hardware pads, load pads, +0.25 mm). BULK-1
  [140,288,145,291] → [147.1,285.0,152.1,288.0] (7.708 mm), BULK-3 [152,288,157,291] → [148.9,282.0,153.9,285.0]
  (6.754 mm); receipt `design/partition/k-bulk-resite.json`. `board_bulk_reserve` follows; the `power` figures
  are unchanged (23.5 µF per rail; 73.4, 66.2, 48.6 µF). FA8 lists both tier A paths.
- **Sync fixed point.** `scripts/pcbgen/sync.py` runs single passes in fresh processes until one leaves the file
  byte-identical (at most 3), else restores the original bytes and exits 3. A pass that would lose a track, arc,
  via or unowned zone refuses before saving. P, EL and the O boards settle in two passes (six link-part fields
  gain `(thickness 0.15)` on P and EL; the O boards reorder their route 1 segments). No copper was lost: the
  DS-376 note that a re-sync dropped route 1 copper was wrong, the segment and via counts were equal. Tests:
  `scripts/pcbgen/test_sync_fixed_point.py` (no KiCad) and `scripts/pcbgen/test_sync_idempotence.sh` (EL and O1,
  from the tracked boards and from bb199faa).
- **Generators.** `generate.py` reads a removed GH header from the partition land courtyard (J900001 fixed);
  the link gate ignores the links' own FH12 parts (`stackgeom.link_part_refs`); `link_net_allocation.build()`
  returns the record without writing. `fresh_eval.py` runs all of them in check mode into
  `records/fresh-eval-ds377.json` (below).
- **Readers.** `k_bulk_resite.py` reads only `K_service_apertures` of `connector-packing-candidate.json`, the term
  `partition35_mechanical` gated bulk reservations against; it and `test_ds377_generators.py` are registered in
  `link-family.json`. DS-378 (2) answered the open question: the term is report-only under fh12_flat_link (below).
- **Census.** `records/census-dc4ed948.json`: 60 rows differ from 21c01c64, all classified (19 new tests, 16
  scratch-path subtest names, 14 stale rows quoting the new partition.json or K bytes, 4 errors with a scratch path,
  2 discovery-root flips, 2 geometry setUpModule errors, 1 now passing, 1 rename, 1 reader defect fixed after
  dc4ed948).
- **FA7.** Rows 1, 2, 4 and 5 carry the fresh-evaluation causes; the K, JL and JR metadata-successor receipts are
  rows 16 to 18 (stale, no writer).

## Fresh evaluation of the ruled records (records/fresh-eval-ds377.json)

| Record | Fresh evaluation on the synced boards | Ruled record |
| --- | --- | --- |
| link-gate.json | check mode: every placed link re-screened, 0 screen errors; 106 board-list errors (59 displaced, 47 under the tails). Regeneration diverges (LegalPlace on P-K-P-L13.01.01.01, rebind screens JL-K-JL-L01/L05/L06/L07 and JL-P-K-JL-L01, then K outline legality for JL-P-K-JL-L01) | stale, fixed link input |
| link-net-allocation.json | same 3 errors, positions identical: P-K-P-L07, P-K-P-L08, P-K-P-L13.01.01.01, each the DS-78 outer-rank preference; no stop. Targets: JL 117→116, JR 134→118, P +8, JL-P 8→0 (synced K netlist) | stale |
| c6 source, c6-pass.json | `c6_report.py --check` stale already at d5bc7dd6 (c6-pass predates 73771f3f); rows identical, two hashes differ | stale |
| stack-candidate.json | J900001 fixed; stops at the O2 SUB pair window, filled by K front parts of the retained placement | stale |

Regeneration failures are classed in the record: with FH12 parts as obstacles three screens name another link's
FH12 part (tool fix); after the fix every failure is a regeneration divergence, since the ruled placement passes
check mode. None is one of the ten listed open findings by its panel part, and check mode shows no new conflict.

## Gate results on the tracked boards (run5)

| Gate | K | JL | JR | P | EL | O1 | O3 | O5 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| FA1 structure | pass | pass | pass | pass | pass | pass | pass | pass |
| FA1p pads | pass | pass | pass | pass | pass | pass | pass | pass |
| FA1m mutation | 10/10 | 10/10 | 10/10 | 10/10 | 1/1 | 1/1 | 1/1 | 1/1 |
| FA2 K | pass | | | | | | | |
| FA3 links | 62/62 links, 1212 pads and pairing, mounting pads on their netlist net, 10/10 mutations fail |
| FA4 DRC | pass, 0 items_not_allowed | pass | pass | pass, copper-independent | pass, pairs 152/152 | pass, pairs 6/6 | pass, pairs 3/3 | pass |
| FA4 parity | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| FA5 lock | pass (0 locked) | pass | pass | pass, SW201/SW401 listed | pass | pass | pass | pass |
| FA6 from bb199faa | identical | identical | identical | identical | identical | identical | identical | identical |
| FA6 from d5bc7dd6 | identical | identical | identical | identical | identical | identical | identical | identical |
| FA7 consumers | 18 rows, all stale with cause; test_copper_identity re-pinned (K) |
| FA8 tier C | 0 tier C paths; boards/K/reserves and boards/K/board_bulk_reserve listed (tier A) |
| FA9 readers | pass |
| FA10 superseded | 0 open (6 retired) |
| FA11 contacts | pass |

- **O3 FA4.** The type counts swap one conflict between `clearance` and `shorting_items` (KiCad names it by item
  order, which the fixed-point segment order changed); its pairs are equal 3/3.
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

## K FA4: the re-sited bulk reserves hold no item
`records/k-keepout-check.json`. future-rail-and-octave-protection loses 1163.07 of 5320 mm² (21.9 %) and
UNSELECTED-BULK-2 1.98 of 15 mm² (13.2 %) to their cuts; UNSELECTED-BULK-1 and -3 are re-sited and clear. K shows
0 items_not_allowed (target 0); the 16 collar zones each hold only their own support hole.

## DS-378 and the review of e1b21029

- **P board (item A).** `stackgeom.BOARD_FILES`, `link_net_allocation` and `links_gate` REQUIRED_INPUTS read P
  from `osc-control-layout.kicad_pcb`, the synced FA board with the 42 LinkId parts (DS-350 (3)). Readers that stay
  on the routed draft are listed with their cause in `records/p-board-readers.json`; `test_p_board_readers.py` fails
  on an unlisted one. On the layout board check mode keeps 0 screen errors and the regeneration failures are the
  same divergence events, so no new P conflict exists (`records/fresh-eval-ds378.json`).
- **List split (DS-378 (1)).** `list_split.py` → `records/list-split-ds378.json`. On the layout board there are
  109 list errors (61 displaced, 48 under the tails; 106 = 59 + 47 when P was read from the routed draft). The
  physical test uses the gate's own obstacle model: courtyards grown 0.35 mm on their own face, through-hole pads
  0.3 mm on the opposite face, holes 0.3 mm, panel hardware, and the K latch band of `links_gate.displaced`. Result:
  173 physical cases on 50 links (98 slot, 42 front connector field, 33 K latch band). None is on a jack, control or
  lock-placed part, so there is no STOP. Each link has one row in `fa-open-findings.json` `list_physical`; the rows
  close in 5b or 5d. The remaining 854 entries on 59 links are name differences: 846 parts the record names that the
  synced boards moved or removed, and 8 under a front tail beyond its first 4 mm. The first version of the record
  (556140a7) used raw courtyards without growth and no latch test, and so found no physical case.
  `test_list_split.py` pins the classes on fixtures.
- **Regeneration divergence.** This is the fourth class. A regeneration re-runs the search on the re-placed boards
  and diverges, while the ruled placement passes check mode. The cases are LegalPlace on P-K-P-L13.01.01.01, rebind
  screens on JL-K-JL-L01, L05, L06 and L07 and on JL-P-K-JL-L01, and a stop in K outline legality for JL-P-K-JL-L01.
  `link-gate.json` stays stale with this cause (FA7 row 2). The closing gate: at the end of step 5d, links_gate
  regenerates on the boards and must equal its record.
- **Service apertures (DS-378 (2)).** Under fh12_flat_link, `K_service_apertures` is report-only in
  `k_bulk_resite.py` (the receipt lists the apertures a site meets) and in `partition35_mechanical`
  (`K_service_aperture_terms_report_only`). Re-site: BULK-1 is unchanged at [147.1,285.0,152.1,288.0] (7.708 mm).
  BULK-3 moves from [148.9,282.0,153.9,285.0] to [151.4,282.0,156.4,285.0] (6.030 mm from [152,288,157,291]) and
  meets the report-only aperture K-P-123-K. The power figures are unchanged (23.5 µF per rail; 73.4, 66.2 and
  48.6 µF). FH12 actuator finger access is a step 5d follow-up, NOT RUN (`fa-open-findings.json` follow_ups): the
  FH12 bundle gives a qualitative rule only (thumb or index finger, no thin tool).
- **FA4 tools (items B, C).** `drc_compare.py --pairs` requires run parity 0, a target with pairs, and equal
  non-copper types and courtyard items. `--no-copper` asserts that the exact unconnected count (`unconnected.py`)
  equals the netlist connection count. Every mode exits 1 on failure. `compare.py` fails when a run board has no
  target, or a target has no run board.
- **Bridge (item D).** `bridge.py` classes a row as registered only by its full test id plus a registered outcome
  and signature, read from the register at the bridged commit. Re-run: 11 rows are newly unclassified. They are the
  `test_power_posts` source pins at 628ca9e8 (5) and 9b272106 (6), committed as registered before the register named
  them (`../fa_stage1b/records/census-bridge-reclassified.json`). This is a DS-374 STOP for a ruling.
- **Items E to G.** `test_lock_exceptions.py` fails on a load error and asserts the ten osc boards. The sync copper
  census compares identities, not only counts. `census.py` writes `<ROOT>` and `<TMP>` for scratch paths; earlier
  records keep theirs, and the 15 such rows at dc4ed948 are known path noise in any comparison against them.
- **Gate results after the fixes (run6, `.circuit-cache/fa1c/fa-run6.sh`, not tracked).** FA1 and FA1p pass on
  all 8 boards. FA1m alters 10 poses on K, JL, JR and P and 1 on EL and the O boards; every mutation fails as
  required. FA3 passes 62/62 links and 10/10 mutations. FA4 passes under the strict tool: K 0 items_not_allowed;
  JL, JR and O5 plain; EL, O1 and O3 pairs 152/152, 6/6 and 3/3 with equal non-copper types; P no-copper with
  1,115 unconnected = 1,115 netlist connections. Parity is 0 everywhere. FA5 passes. FA6 is identical on all 8
  from 10e62e22 and from bb199faa. The sync identity census refused nothing; the K re-sync changes only the
  BULK-3 keep-out polygon, and the four BULK zones hold no item. `records/fresh-eval-ds378.json` was evaluated
  on K a6519366; the re-sync after it moves only that keep-out, which no link reader uses.
- **Merge census (DS-380).** `records/census-241af2fa.json`: the census at 241af2fa against ff82869c, with the
  fixed recorder and classifier, has 0 unclassified rows (92 baseline at ff82869c, 6 registered, 2 ruled DS-376
  FA cause). The two `test_metadata_successor` rows have history entries bound to 21c01c64 and dc4ed948 only, so
  the record carries their rulings with the same exact outcome and signature. Every registered row fails on
  exactly its registered signature: 19 rows in the plain census, and all 26 `test_stack_mechanics` rows in the uv
  numerical environment. All 70 rows that differ from dc4ed948 are classified. Earlier census runs found three
  defects. At 215b5705, the mc04 snapshot replays read a P layout board that their snapshot lacks; the
  mechanical-candidate.json superseded digest was also stale. Both were fixed in bd99788b: `stackgeom.board_files`
  reads the routed draft when the layout board carries no LinkId part. At bd99788b, two `test_stack_mechanics`
  rows were off their registered signature, and 241af2fa registers them.
