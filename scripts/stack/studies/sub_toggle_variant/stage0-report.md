# SUB toggle source, stage 0 inventory (brief D, Revision 2 13d9ad36, checked against Revision 3 6aac1bb9)

Status: read-only inventory on unvalidated drafts. Limits ASSUMED. Nothing adopted, and #318 stays HOLD. Under
Revision 3 (DS-295, 6aac1bb9) stage 1 may run, stage 2 follows brief C stage 3 and stage 3 follows brief C stage 4
(tabbed P copy). Revision 3 leaves the stage 0 items unchanged; it admits the DS-286 hash line of
`project_boards.py` in `design/reports/instrument-readiness.json` and names the declared list in the net STOP.

Start: same worktree, cache, `regen-all.sh` and `pnpm circuit:check` as brief C stage 0 (start commit 088177bb).
- `stage0.py` writes `stage0-data.json` and `O2-k-room.svg` / `O4-k-room.svg`.
- It reads the same oracle part extracts (KiCad 10.0.6 through `scripts/kicad/run.sh`).
- Nothing under `design/` or `.circuit-cache/partition/` was written.

## 1. The transform can act on two families of its own, but needs finish()'s designator and bypass steps: a ruling is needed

The owner files are confirmed:
- `design/spec/modules/oscillator.py`: `family()` decorated `@refined`, `Builder.finish()` at line 99.
- `design/spec/instrument.py`: `specification()` at line 17.
- `design/spec/modules/io_partition.py`: `region()` line 18, `refine()` line 52, `split_tssop_instances()` line 346.

Records that pin them by full SHA-256:

| File | SHA-256 | Pinned in |
| --- | --- | --- |
| `oscillator.py` | `18393b0a…4377` | `design/reports/instrument-readiness.json`, `scripts/checks/mc02_passive_options/source-pins.json`, `design/power/protection58-audit.json`, `design/stack/sub-toggle/spec.json`, `design/architecture-278/implementation/stage37/family-reuse/proposal.json`, `…/stage38/mult-common-board/layout.json`; cited in `st-06.md`, `mc02-precision-constraints-20261117.md`, `mc02-u1518-remedy-brief-20261117.md`, `design/stack/trimmers/access-options.md` |
| `instrument.py` | `a499b182…894f` | `instrument-readiness.json`, `protection58-audit.json`, `scripts/stack/studies/mc04_s13_node_cap_budget/result.json` |
| `io_partition.py` | `a4d0190b…02c0` | `instrument-readiness.json`, `protection58-audit.json`, `design/reports/spice/envelope.json`, `design/reports/spice/wavefolder.json`, `mc04_s13_node_cap_budget/result.json` |

### Where the transform can act
- `instrument.specification()` already returns O2 and O4 on their own families: `oscillator_tssop_o2` and `oscillator_tssop_o4`, 301 parts each. Those are the TSSOP clones of `split_tssop_instances`.
- O1 and O3 share `oscillator`, and O5 has `oscillator_tssop_o5`. A transform on the returned `(families, instances)` that edits only those two families leaves O1, O3 and O5 untouched.
- Those families come after `finish()` and `refine()`. The pin changes of `spec.json` `parts.changed` are plain pin rewrites. Removing `OCT_SELECTOR` (SW, ordinal 1) is a deletion.

### What the SUB parts need from `finish()` and `refine()`
- **+5 V bypass branch (`finish()`, lines 121–134).** `finish()` gives SN74HC74DR and SN74HC00DR the ±12 V branch. Only SN74HC14DR gets +5 V. `spec.json` lists the three bypass capacitors as explicit parts (`C_DEC_SUB_FF`, `_NAND`, `_SCHMITT`, +5 V to AGND). A post-finish transform can add them as parts, without re-running that branch.
- **Designators (`finish()`, lines 136–150).** Ordinals are assigned per prefix, and number > 99 moves to the `B` prefix.
  - In both families the `R` ordinals are already full: R1201–R1299, and 34 more as `RB`.
  - The nine added resistors would have to become RB35–RB43 (O2) and RB35–RB43 (O4). U would be 19 to 21 and C 54 to 60.
  - Assigning these outside `finish()` repeats its numbering rule.
- **Spare Schmitt sections (`refine()`, lines 52 onward).**
  - The SYNC SN74HC14DR (`gate_trigger_input_J_O1_1V_SYNC__U_INV`) has units 2 to 6 spare: input AGND, output open.
  - `spec.json` fills those five and adds one package with 2 used and 4 spare sections.
  - Rewriting the five spare units is a pin change. Building the added package with its power unit and spare convention repeats `refine()`'s packing, unless `refine()` itself is called on a rebuilt family.

**Ruling needed.** As worded, the STOP "without repeating the logic of `finish()` or `refine()`" is likely to be met by the designator assignment and the added Schmitt package. The ruling between option (a) and option (b) of D2 is the design authority's.

## 2. The four traps of `spec.json`, and how each meets the transform

| Trap (`implementation_notes_for_ST11`) | Meeting it under DS-293 |
| --- | --- |
| SUB variant must compose with the O4 split | O4 is already its own family (`oscillator_tssop_o4`) after the split; the transform acts on it, as on `oscillator_tssop_o2` |
| `finish()` puts SN74HC74DR / SN74HC00DR on the ±12 V bypass branch | the three +5 V bypass capacitors are explicit parts of `spec.json`; added by the transform (see item 1) |
| `b.cell("switch_button_input")` is a CONTROL_CELL and moves parts to P | the transform adds parts with oscillator roles; `region()` sends only `PanelUid` C:/J:/L: and CONTROL_CELLS away from core |
| exact contact-resistor part numbers via CATALOG, not `b.r()` | the transform writes the exact MPN of each line (RC0603FR-0710KL, RC0603FR-071KL) into the part attributes |

## 3. Every part has an inventory line; three sit on a series line as UNRESOLVED

17 parts per oscillator on K and 1 on P. `spec.json` `area_K`: 3 SOIC-14, 9 R0603 and 5 C0603, 299.0 mm² of courtyard,
equal to ST-06.

| Key | Line | MPN | Owner skill | Identity / source | Symbol | Footprint |
| --- | --- | --- | --- | --- | --- | --- |
| U_SUB_FF | line-flipflop | SN74HC74DR | component-ti-sn74hc74dr | VERIFIED / AVAILABLE | yes | SOIC-14_3.9x8.7mm_P1.27mm |
| U_SUB_NAND | line-nand | SN74HC00DR | component-ti-sn74hc00dr | VERIFIED / AVAILABLE | yes | SOIC-14 |
| U_SUB_SCHMITT1 | line-schmitt | SN74HC14DR | component-ti-sn74hc14dr | VERIFIED / AVAILABLE | yes | SOIC-14 |
| R_SUB_A/B_PULL | line-contact-pullup-r | RC0603FR-0710KL | component-yageo-rc0603fr-0710kl | VERIFIED / AVAILABLE | yes | R0603 |
| R_SUB_A/B_SER | line-contact-debounce-r | RC0603FR-071KL | component-yageo-rc0603fr-071kl | VERIFIED / AVAILABLE | yes | R0603 |
| C_SUB_A/B_DB, C_DEC_SUB_× 3 | line-c-bypass | GRM188R71H104KA93D | component-passives-family | VERIFIED / SOURCE UNAVAILABLE | yes | C0603 |
| R_SUB_TH_TOP/BOT | line-r-precision | RT0603BRD07100KL | component-passives-family | VERIFIED / AVAILABLE | yes | R0603 |
| R_SAW_PULL (4.7 kΩ), R_SUB_TH_HYS (1 MΩ), R_SUB_ISO (4.7 kΩ) | line-r-precision | UNRESOLVED (series representative, value not exact) | component-passives-family | carried as UNRESOLVED | no exact symbol | R0603 |
| SUB_TOGGLE (P) | line-2ms3 | 2MS3T1B1M2QES | component-dailywell-2ms3t1b1m2qes | UNRESOLVED / SOURCE UNAVAILABLE | yes | Toggle_Dailywell_2MS_T1B1M2 |

Under DS-293 a series line counts as an inventory line, so no part falls under the inventory STOP.

**Record mismatch.** `rail_delta` says `added_schmitt_packages: 0`, while `parts.added_K`, `area_K` and `gating.schmitt_packing` add one SN74HC14DR. The records disagree.

## 4. L08 meets DS-77 on paper at positions 26, 27, 29 and 30

P-K-P-L08, FH12-N40, cable C26618, 50 mm:

| Position | 24 | 25 | 26 | 27 | 28 | 29 | 30 | 31 | 32 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Kind | /O5/SYNC_GATE | ground | spare O2:SUB_SEL_A | spare O2:SUB_SEL_B | ground | spare O4:SUB_SEL_A | spare O4:SUB_SEL_B | ground | /O5/PWM_REMOTE |

Each run of two logic lines has a ground on both sides and includes neither position 1 nor 40. On the stage 3 boards
the four spares are AGND at both ends (DS-248 d). Stage 2 turns them into signals.

## 5. Each toggle courtyard fits its tab with at least 2.63 mm; selector courtyards are 3.085 mm away

The lock rows are kept as they are:
- SW201: uid `C:O2.OCT`, (31.5, 185.0), rot 180, `alps-srbv160803`, hole 7.0 mm, domain O.
- SW401: uid `C:O4.OCT`, (65.5, 185.0), same fields.

| Toggle | Tab | Courtyard (rot 0) | Margin to tab left / top / right / bottom | Gap to SW101 / SW301 / SW501 courtyard | Point to those courtyards |
| --- | --- | --- | --- | --- | --- |
| SW201 | TAB-CONTROL-O2 | 27.18, 181.75 – 35.82, 188.25 | 2.63 / 4.77 / 2.63 / 5.75 | 3.085 / 3.085 / 37.085 | 7.405 / 7.405 / 41.405 |
| SW401 | TAB-CONTROL-O4 | 61.18, 181.75 – 69.82, 188.25 | 2.63 / 5.32 / 2.63 / 5.75 | 37.085 / 3.085 / 3.085 | 41.405 / 7.405 / 7.405 |

- **P outline:** both points lie 9.0 mm outside the P candidate outline, on the tabs. No P part lies within 10 mm.
- **Different boards:** the selector courtyards are on O1, O3 and O5 (z −16), not on P (z −12).

## 6. K has 960 to 1,350 mm² free within 25 mm of each PULSE_CMP, at courtyard level

`PULSE_CMP` is found by its `/Ox/PULSE_LOGIC` pin through `design/reports/board-net-tokens.json`. The function area is
the convex hull of the courtyards of the core's K parts (designators x12nn / x14nn). It is DERIVED.

| Core | PULSE_CMP | Face | Centre (panel) | K parts of the core | Free within 25 mm, same face | Free, opposite face | Core hull, same face (free inside) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| O2 | U1208 | B.Cu | 116.50, 167.51 | 167 | 1,344.2 mm² of 1,963.4 | 1,354.7 mm² | 3,245.1 mm² (2,791.6) |
| O4 | U1408 | B.Cu | 30.10, 193.81 | 170 | 1,028.2 mm² of 1,963.4 | 962.9 mm² | 3,927.1 mm² (2,817.3) |

The 17 added parts need 299.0 mm² of courtyard. Pictures: `O2-k-room.svg` and `O4-k-room.svg`.

Limits of the free-room figures:
- Free means outside every K courtyard on that face and inside the K outline.
- Copper, holes, link slots and keep-outs are not subtracted.
- The core hulls are wide because the cores are spread across K, so the hull is not a placement area.

## 7. All nine evidence needs of `spec.json` stay open

| Part | Need |
| --- | --- |
| AS3340D (3) | saw levels, shape and drive; pulse polarity and PW span; sync reset behaviour |
| LM393BIDR | VOL at 1.1 mA, input common-mode at 12 V, response time |
| SN74HC00DR | VOH/VOL rows, input transition limit, propagation delay |
| SN74HC74DR / SN74HC14DR | VOH/VOL and 5 V threshold rows; unused-input rule |
| 2MS3T1B1M2QES | contact map, break-before-make, bounce, suffix equivalence |
| OPA4196IDR | input bias current |
| 1x3 board-to-board pair | no connector selected (ST-01); not used by the FH12 variant, which carries SUB_SEL on L08 |

## 8. The verifier and `project()` raise at five points; the rail producer cannot show the SUB delta

| Where | Line | Raises on |
| --- | --- | --- |
| `scripts/schgen/verify_cross_board.py` `verify_variant` | 306–307 | assignment plus retired packages differ from the master physical packages (added packages; a reference both assigned and retired) |
| same | 309–310 | retired packages not exactly those of the retired boards |
| `scripts/schgen/project_boards.py` `project()` | 48 | floorplan and assignment reference sets differ |
| same | 72 | a physical package without a board assignment |
| same | 86 (`floorplan[ref]`, KeyError), 88, 105 | a reference missing from `floorplan-candidate.json`; side/board mismatch; assignment mismatch |

### Rail producer
`spec.json` names `build_oscillator_current`, `design/spec/modules/build_oscillator_current.py`.
- **It runs only on the tracked path:**
  - `main()` writes the tracked `design/reports/current/oscillator.json`.
  - `build()` reads `family()` directly.
  - `scripts/schgen/build_master_budget.py` writes the tracked `design/power/rail-budget.json`.
- **A variant can call it into the cache:** `sheet(f, copies)` takes a family and could be called on the transformed family from the variant study.
- **It would not show the SUB delta:**
  - `sheet()` counts only op-amp, switch and comparator packages per package.
  - HC logic is inside a fixed "5 V conditioning reserve" (0 / 0 / 3 mA typical, 0 / 0 / 6 mA planning).
  - The SUB +5 V delta (3.594 mA planning per oscillator) would therefore read 0.
- Unless a producer that counts the HC packages is named, the Rails row is NOT RUN, with this reason.

## NOT RUN

- Stage 1 to 3, as the brief orders.
- The `fh12v-lib` rebuild. Stage 0 reads no schematic.
- K copper, holes and slots in the free-room figures. They are courtyard-level only.
- `frozen_studies.py discover scripts/stack/sub_toggle`. It is a stage 2 precondition, not a stage 0 item.
