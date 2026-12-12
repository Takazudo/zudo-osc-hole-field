# Result review: EL joint parts (C) and SUB toggle source (D), 2026-12-01

Subject: wt-b branch `local/osc-el-joint-sub-toggle`, `088177bb..7befb02c` (12 commits). Briefs C and D Revision 7,
DS-295 to DS-302. Independent re-derivation with my own scripts. The only files I wrote are in the session scratchpad and
`wt-a/.circuit-cache/review-cd/`. Nothing in wt-b was written: `git status` is clean, and `find -newer` finds no file
newer than the start of my runs. Every board here is an unvalidated draft. Nothing is adopted, and #318 stays HOLD.

## Verdict: no BLOCKING finding; wt-b may merge as variant candidates once the DS-301 (6) ruling is made

Every figure I re-derived matches the executor's record. The seven notes below are records to add or adoption items.
None of them stops the merge. DS-301 (7) puts the CLT pad-to-NPTH ruling before the merge (note N1).

## Switch-off holds: 13 files, every changed line allowed

`git diff 088177bb..7befb02c -- boards schematic design symbols footprints` lists 13 files. None is under `boards/`
or `schematic/`, and nothing under `design/spec` changed. The changed files are:

- the two symbol sources, the two footprints and the two WRL files;
- the two new symbols in the aggregate library, with every existing block unchanged (additions only);
- `land-patterns.json`, with the four DS-297 fields of `clt-d-2x4`;
- `design/connectors/samtec-el-joint.json`;
- the two unpublished entries in `catalogue-publication.json`;
- hash lines that each follow an allowed file. I recomputed every hash at 7befb02c:
  - `inventory.json`: `df6a0435…`
  - `catalogue-publication.json`: `2514b195…`
  - `project_boards.py`: `5aa1d823…`
  - the aggregate symbols: `ad35caf3…`
  - the two new symbol sources: `78da9985…` and `be99caa2…`

`verify_cross_board.py` is not hash-pinned anywhere. I regenerated the tracked boards with the default hooks: at 7befb02c
in a shared clone, `project_boards.py` left 0 tracked files changed. The hooks therefore default to the tracked output.

## C library matches the retained Samtec figures, dimension by dimension

I read the figures myself from circuit-dev-resources `025f5c1` through `git show`. All file hashes equal the bundle
records.

| Feature | Print / layout | Footprint |
| --- | --- | --- |
| CLT pad, along × across | layout J fig 1 .035 [0.89]; fig 5 .055 [1.40] | 0.89 × 1.40 |
| CLT outer pad span | fig 1 .233 [5.92], carried to fig 5 | 2 × (2.26 + 0.70) = 5.92 |
| CLT NPTH | fig 5 Ø.034 +.002/−0 [0.86], hole rows 2.000 apart | 8 × Ø0.86 at y ±1.00; no `-A` hole |
| CLT pad edge to its own NPTH | 1.56 − 1.00 − 0.43 | 0.130 (raster check of fig 5: 7 px ≈ 0.13) |
| TW pads | layout C fig 2: .298 [7.57] outer, .155 [3.94] inner, .040 [1.02] | 1.02 × 1.815 at y ±2.8775; no `-A`/`-LC` hole |
| Pin 1 | CLT fig 1: 01 lower row at the right end; TW: 01 lower left, 02 upper left | CLT +x +y, TW −x +y |

The raster figures, re-read:

- **TW table 1 (DA sheet 1 image).** Lead style −02: MAX "A" .309 [7.85] with "B" ≥ 0, and "C" .377 [9.6]. Figure 1 shows
  "A" as the space option (−170 = 4.32 mm) and "B" as the post above the upper insulator. This confirms post top 7.85,
  body 4.32, insertion 7.85 − 4.91 = 2.94, 0.65 mm into EL, and body gap 0.59. The "A" datum stays ASSUMED.
- **CW sheet 1 (scan).** Body length n × 2.00 ± 0.25, as recorded.

Both courtyards equal their envelopes: CLT ±4.35 × ±3.21; TW ±4.38 × ±4.04 against ±4.375 × ±4.035, which is the
accepted 0.005 mm rounding per side.

## C tail-foot reading confirmed: the foot lies on any strip a trim would remove

I rendered section A-A of CT sheet 1 at 900 dpi. The scale comes from the printed 5.150 tip span: 730 px, so 141.75 px/mm.

- The flat underside of the foot starts 1.549 mm from the centreline on both sides. The executor read 1.538 mm; the
  1.5 px difference is within the reading method.
- The pad's NPTH-side edge is at 1.56 mm, so the flat starts on or just inside that edge in both readings.
- Both trim cases remove copper under the foot: 0.07 mm at the 0.2 mm fabricator row and 0.12 mm at the 0.25 mm board
  minimum, of a flat about 1.03 mm long.
- The print tolerance on the tip span (±0.254, so ±0.127 per side) is larger than any of these offsets.

The DS-302 trigger "tail foot on the strip a trim would remove" is met at nominal. The 28 DRC items stay unrelaxed.

## C pad check passes 48 of 48 by my own script

My script uses my own s-expression reader. At each `relief_holes[n]` centre (panel + (100, 50)), the EL B.Cu socket pad
and the P F.Cu stacker pad of that column and side both carry `pin_map[n-1]`, after resolving the token map. The result is
48/48 on the `eljs4` pair and 48/48 on `eljcut` EL with `subs3` P. Socket pin k meets stacker pin k. The row-mirror and
row-swap mutations fail at 48 holes, and a 1↔4 swap fails at 12.

The tabbed P outline is exactly the old outline plus the five `candidate.tabs` rectangles in the board frame:

- by rectilinear cell decomposition: 34,989.26 + tabs = 36,709.148 mm², symmetric difference 0;
- 30 segments, every vertex of degree 2;
- identical in `subs3`.

The stacker courtyards lie inside the tabbed outline: they run from y 217.96 to 226.04, inside `TAB-EL` and the old body.

## C EL reserve cut equals DS-31 in the panel frame

On `eljcut`, `UNSELECTED-BULK-2` and `-3` are [210.5, 169/173, 214.5, 172/176] in panel coordinates. Their area goes from
15 to 12 mm². `items_not_allowed` is 0 in my DRC. The NPTHs clear the reserve by 0.57 mm.

## D: the 194-pin difference and the declared list re-derived

I parsed `partition/master.net` (date-stripped `1eddb7ba…`) and `sub-master.net` myself and found 194 differing pins:

| Group | Pins |
| --- | --- |
| 34 added parts | 140 |
| SYNC HC14 U1207/U1407, five spare sections filled | 20 |
| PULSE_CMP pins 5, 6, 7 | 6 |
| PUL_SCALE IN+ (U1214/U1414.12) | 2 |
| R_OCT_SER pin 1 to AGND | 2 |
| SW201/SW401, selector to toggle | 24 |

This is the declared list of `spec.json`, with nothing outside it. The FF, NAND and HC14 pins equal the `divider` and
`gating` maps. The four U1221/U1421 spare sections have their inputs on AGND and their outputs open. No new connection
lands on a sensitive or reference net; only the retired `OSC_OCT0..5` pins are lost.

The designator table (RB*35–43, U*19–21, C*54–58; C59/C60 unused) does not collide: there are 0 duplicate references on
the K and P copies, and every UUID is unique (137,273 on K, 16,162 on P).

## D: L08 and DS-77 hold

`link-net-allocation-candidate-sub.json` differs from the unchanged candidate only at L08 positions 26, 27, 29 and 30
(spare → LOGIC). Grounds sit at 25, 28 and 31, and positions 1 and 40 are not used, so DS-77 holds.

On the boards:

- J704001.26/27/29/30 carry O2 A, O2 B, O4 A and O4 B.
- The K ends are J704002.15/14/12/11, consistent with the reversal 41 − pos.
- SW201 and SW401 have pin 1 on SEL_B, pin 2 on AGND and pin 3 on SEL_A, as in `spec.json`.

## D: U1412 is a field pick; the symbol blocks are equal

I compared every symbol block of the K and P sheets between `eljv` (before D) and `subv`. No undeclared reference differs.
All five U1412 units in `oscillator_O4_K.kicad_sch` are byte-equal, and their Role values are mixed:

| Unit | Role |
| --- | --- |
| 1 and 3 | `remote_buffer:A` |
| 2 and 4 | `bipolar_attenuverter:A` |
| 5 | `oscillator:package supply` |

The netlists pick unit 1 (tracked master), unit 2 (before D) and unit 3 (D).

## DS-302 question answered: no variant tool keys on Role or LogicalCellKey; two board tools in pcbgen do

| Tool | Reads from the netlist | Effect |
| --- | --- | --- |
| `fh12_variant/place_s3.py`, `el_joint_parts/place_joint.py`, `sub_toggle_variant/place_sub.py` | every `(fields …)` value, Role, LogicalCellKey and Island included | Copies the pick into the footprint for parity; does not key on it. U1412 and U1214 changed only in field values on the D K copy |
| `sub_toggle_variant/undeclared_check.py` | Role, LogicalCellKey | Reports the picks, by design |
| `scripts/pcbgen/sync.py` | the representative Role, LogicalCellKey and Island for `osc-core` and `osc-stage-optical` | Copies the pick; not imported by the variant studies |
| `scripts/pcbgen/place.py` | `role()` and `normalize_island()` | **Keys on them** for grouping, ordering and the Island lock target. Not in the variant path; it is in the adoption path (ST-11) |

`verify_cross_board.py`, `variant.py`, `check.py` and `extract.py` read neither field from a netlist.

## Link re-check reproduced byte for byte in both modes

| Run | Result | Hashes |
| --- | --- | --- |
| Connector-pads mode: `check.py` on the `ds302-repro` stage 3 extracts, in a scratch tree | 62/62, 7/7 mutations fail | `5ebaafc2…` and `54086360…`, equal to the tracked record |
| Stacker mode: `recheck_sub.py` with my own oracle extracts of `subs3` K and P (both byte-equal to the executor's) | 62/62, 9/9 mutations fail, `joint_rule` stacker | `2b2cc437…` and `836a89ba…`, equal to the executor's |

## D stage 3 boards confirmed by native DRC (KiCad 10.0.6)

I ran native DRC myself, serially, through `scripts/kicad/run.sh` with `--schematic-parity --severity-all`, on the copies
whose hashes equal `stage3-tree.sha256` and `ds301-cut-tree.sha256`. All three hash lists pass with 0 mismatches.

| Board | Parity | Courtyard overlaps | Violation counts by type, unconnected |
| --- | --- | --- | --- |
| K `subs3` | 0 | 0 | silk only, equal to the record; 499 unconnected |
| P `subs3` | 0 | 0 | equal to the record (clearance 499, shorting 83, …); 463 unconnected |
| EL `eljcut` | 0 | 0 | equal to the record; `items_not_allowed` 0; 22 unconnected |

Further checks on the boards:

- **Moved parts.** 0 existing parts moved on K, P or EL; the additions are exactly the 34, 2 and 6 planned parts.
- **M1.** 6/6 bypass rail pads within 3.0 mm (2.25 to 2.60 mm).
- **Toggles.** SW201 at (131.5, 235) and SW401 at (165.5, 235), F.Cu, rotation 0. Their courtyards lie inside
  `TAB-CONTROL-O2` and `-O4`.
- **RB1443.** Moved to F.Cu, with pad 2 directly over U1414.12 on B.Cu: 0.0 mm in plan.
- **Compromises.** The 24 compromises and the SUB-net table are as recorded.

## Notes

- **N1. The merge waits for a ruling.** DS-301 (7) orders: fixes, this review, then the CLT pad-to-NPTH ruling, then the
  merge. DS-302 (6) says the open item blocks only EL routing acceptance and the coupon. The design authority should state
  which of the two governs. My tail-foot reading supports an owner question over a silent trim.
- **N2. The DRC reports are capped, so some "no new item" rows rest on samples.** Several types stop at exactly 199
  (clearance 499, unconnected 499). On EL, `hole_clearance` shows only 28 of the 48 socket pad-to-own-NPTH pairs, so the
  28 / 91 / 26 / 54 classification covers 199 items, not all of them. The P rows "no new item naming an added part" are
  backed independently: I found no track, via or zone point in any of the five tabs on the P copy. The record should say
  which counts are capped.
- **N3. Check 1 leaves out one master-level field pick.** At master level, U1209 also changes field values: Role
  `package supply` → `OCT_RECEIVER`, LogicalCellKey `VEE_DRIVER.1` → `OCT_RECEIVER.1`, Island `IO_CORE` → `OSC_CORE`.
  It is an undeclared multi-unit field pick, and Check 1 lists only the identity changes of SW201 and SW401. Add it to the
  field-pick list. The board netlists show only U1412.
- **N4. `place.py` keys on unstable fields at adoption.** It will key on the netlist Role and Island of multi-unit packages
  (see the table above). Carry this into ST-11 with the DS-302 (1) finding.
- **N5. `recheck_sub.py` depends on another worktree's cache.** It reads the DS-269 record from the absolute path
  `/home/user/wt-a/.circuit-cache/front-evict/…`, an untracked file in another worktree. Record its hash in the result, or
  name the dependency, before the merge.
- **N6. The TW evidence leaves two things unrecorded.**
  - The DA locator says "no text layer". Only table 1 is raster; the rest of DA has a text layer.
  - Layout C note 3 is not recorded: Samtec recommends mechanical board spacers with gold-plated connectors. This bears on
    the joint mechanics now that DS-31 has withdrawn the standoffs. Add it to the TW facts as an open item.
- **N7. Two items for the K routing brief.** RB1443 pad 2 sits over U1414.12 on the other face, so that connection needs a
  via in or beside a pad. The tidy move turned the SUB_OUT logic-edge net (U1420.6 to RB1443.1) into a 39.1 mm run, which
  is in the over-25 mm table.

## NOT RUN

| Check | Reason |
| --- | --- |
| Full `regen-all.sh` and `--check` | Needs a git worktree; adding one writes repository metadata shared with wt-b. Only `project_boards.py` was run, in a shared clone (0 changes) |
| `pnpm circuit:check`, the bundle validator and unit tests | Not run in this read-only review: running them in wt-b could write there, and no clone with dependencies was set up |
| ERC on all 8 boards, gate-level replay, `frozen_studies.py` | Not re-run; the executor's records were read only |
| DRC on the C stage 4 copies (`eljs4`) and the refill copy | Only K, P and the EL cut were run, by instruction and machine load; the router was on 2 of the 4 CPUs |
| Re-extraction of the six unchanged stage 3 boards | The executor's oracle extracts were used for them; K and P were re-extracted |
| Study-level regions (tail zones, corridors, latch margins, cut-out margin) against added K parts | Not re-derived; only DRC rule areas were checked (0 `items_not_allowed` on K) |
| Physical mating, numbering, mated height, top entry through the `-BE` socket, platen, film and pad removal | Coupon and first-article items |
| Rail current and voltage drop, routing on EL, P and K, rip-up of void copper | Out of scope for this review |
| Orderability; the toggle contact map, VOL/VOH, bounce; simulation decks | Open evidence; no outward action |
