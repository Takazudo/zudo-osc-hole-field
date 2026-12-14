# FA stage 1b: sources (in progress; step 5 done under DS-366; the step 6 rebind is in under DS-371; step 6 next)

This is DS-350, Addendum 7, stage 1b, with DS-353 (FA approved), DS-354 (SUB in scope, open parts stay open) and DS-355 (SW201/SW401 rotation exception).
- Branch `local/fh12-adopt-20261207`, worktree wt-b.
- Every board is an unvalidated draft, and #318 stays HOLD.
- The lock stays byte-equal (`297300b0…8dbe8`).

## Records

- `records/board-remove-callers.txt`: pcbgen and panel tools that still call `BOARD.Remove()`. These are a known risk of the KiCad 10.0.6 binding quirk fixed in `sync.py` by `discard()` (19ce68f2). Any of them that stage 1b or 1c runs moves to `discard()`, with a test.

## Done (3b367d4f)

- **Rotation exception.** `design/grid/lock-exceptions.json` lists SW201 and SW401 at rotation 0 against the lock's 180, citing DS-355, for `osc-control` only.
  - `scripts/pcbgen/lock_exceptions.py` validates the list. `selected_hardware()` carries the exception, and the retained-placement extractor records it on fixed rows.
  - The lock is not edited.
- **P routed draft.** `111c5af7` is labelled superseded in `boards/osc-control/README.md`. No generator writes it.
- **O2 and O4** are listed as retired in `design/partition/retired-boards.json` and in their READMEs. Their files are left as they are.

## Not yet done: the source port for SUB in the spec, the FH12 family, the joint, tabs and EL cut, and the K apertures

**A SUB spec probe fails at the first consumer.** Record: `records/sub-spec-probe-regen.txt`.
- The probe was a scratch worktree at 3b367d4f, since removed. Its `instrument.specification()` returned `sub_core.transform()` of the finished spec.
- Running `regen-all.sh` there stops in `build_rail_ledger.py`: `package count mismatch O2 SN74HC14DR: 2 != 1`.
- The SUB parts (SN74HC74DR, SN74HC00DR, a second SN74HC14DR, and 34 K parts per pair of oscillators) are not in the power worksheets. The worksheet budget has to be extended from the owner bundles before the master can change.

**The cascade after that.** Changing the master moves every output that `regen-all.sh` owns:
- `io_partition60`, `connector_packing35`, the floorplan and `partition35` must place 34 more K parts and move SW201 and SW401 from O2 and O4 to P;
- `partition.json` (12 pinning records), the definitions, `board-erc.json`, `instrument-readiness.json`, and the hand-kept tests listed in the stage 0 map.

**Port order:**
1. SUB power worksheet rows, with figures from the bundles.
2. SUB in `oscillator.py`, `io_partition.py` and `instrument.py`, with `spec.json`. UNRESOLVED resistor values stay UNRESOLVED (DS-354).
3. Partition and floorplan placement of the SUB parts, with SW201 and SW401 on P carrying the DS-355 exception.
4. The link-family source value, read by `project_boards.interface_family` (the FH12 style and pin order), `connector_packing35.py` and `partition35.py`. That removes the GH headers and harnesses and puts the FH12 mounting pads on AGND.
5. Joint parts, P tabs and the EL reserve cut through `gen_samtec_el_joint.py`, `stack-candidate.json` and `partition-input.json`.
6. K service apertures, the cut-out and the hole set, through `partition-input.json` `boards.K`, with `COLLAR-K-SUP-1` removed.

Between steps, `regen-all.sh` regenerates and the variant chain trees in `.circuit-cache` (`fh12v-`, `eljv-`, `subv-`) are the reference for each step.

## Step 1 is done (5afc4369); step 2 needs the FH12 link family (step 4) first

**Step 1 (5afc4369).** The worksheet rows for the SUB packages are in, with `regen-all --check` green.
- SN74HC74DR uses `fact-flipflop-quiescent-table-max` and SN74HC14DR uses `fact-schmitt-quiescent-table-max`: quiescent ICC maxima from the owner bundles.
- SN74HC00DR, the switching currents and the SUB pull-up currents stay in `unquantified` as UNRESOLVED. The SN74HC00DR bundle holds no ICC figure.

**Step 2 work so far.** It is kept as `records/step2-sub-spec-wip.patch` against 5afc4369 and is not applied. The probe ran in a scratch worktree, since removed. It does five things:
- adds `design/spec/modules/sub_toggle.py`, the tracked port of `sub_core.py`, which `io_partition.split_tssop_instances()` applies;
- drops the global nets that the transformed family no longer uses, so O2 and O4 stop declaring OSC_OCT0..5 (`spec.json` `octave_input.reference_effect`);
- moves the SUB worksheet rows after the existing ones, so the existing load ids (instance:index) keep their meaning, and allocates O2:9, O2:10, O4:9 and O4:10 to feed A / EXT on +5 V;
- updates two hand-kept checks:
  - `protection58`: 0 OSC_OCT references for a SUB oscillator, 6 for the others;
  - `build_supply_architecture`: 18 reference receivers instead of 30, because 12 O2/O4 selector receivers are removed by DS-354;
- adds an io_partition60 crossing kind, `SUB toggle contact to pull-up`. It is traced like `SYNC_SELECT`: the throw (pin 1 or 3) with its common on AGND, plus exactly the K `R_SUB_*_PULL` (to +5 V) and `R_SUB_*_SER`. The pull-up is the source node.

**Where regeneration stops** (`records/step2-probe-regen.txt`): `connector_packing35.py` reports `GH header slots run short for /O2/SUB_SEL_A`. The four SUB contact nets cross P to K. In the FH12 design they ride L08 positions 26, 27, 29 and 30 (`fh12-allocation-candidate-sub.json`), but the GH packing has no slot for them. So step 2 cannot be green before step 4. The order should be: step 4 with the non-SUB allocation, then steps 2 and 3 with the `-sub` allocation, or steps 2 to 4 in one commit.

## Step 4, part a: the tracked FH12 link-family build is in; nothing consumes it yet

- **Module.** `scripts/partition/flat_links.py` is a tracked port of the DS-285 `variant.py` `build()` and `pin_order.py`. It reads only tracked inputs: the FA stage 1a copies, `link-gate.json`, `stack-candidate.json`, `partition.json` and the FH12 bundle. FH12 mounting tabs are on AGND (DS-304).
- **Equality with the study.** `test_flat_links` shows its output equals the study build, except for the allocation path string. The output has 62 links, 124 FH12 parts, 6 joint sites and 200 GH dispositions.
- **The L08 in the `-sub` allocation is `P-K-P-L08`, a P-K FH12-N40 link.** It is not the JR-K L08 that DS-357 keeps dropped. Positions 26, 27, 29 and 30 carry `/O2/SUB_SEL_A`, `/O2/SUB_SEL_B`, `/O4/SUB_SEL_A` and `/O4/SUB_SEL_B`. That allocation holds no JR-K L08 (tested), and `JL-K-JL-L08` is unchanged.
- **Accepted by DS-358.** The SUB-contact crossing kind, the OSC_OCT removal on O2/O4 and the counts (0 references for O2/O4; 30 to 18 receivers).

## Step 4b under DS-359: the build side is ready, and the switch and register are not started

- **The `flat_links` build now carries the EL-P joint.** `build_with_joint()` is a port of `variant_joint.build()`. The six CLT-104 sockets on EL and the six TW-04 stackers on P come from `design/connectors/samtec-el-joint.json` and the stack-candidate relief holes.
  - The module also provides the verifier helpers: `expected_pass_throughs` (26 nets), `joint_identity`, `joint_pairs` and `interface_symbols`.
  - Tests show the output equals the study build.
- **Remaining for step 4b, in order:**
  1. `design/partition/link-family.json`, with `family` and the `superseded_outputs` register.
     - Wire-harness outputs to register: `connector-packing-candidate.json`, `loom-candidate.json`, `mechanical-candidate.json`, `board-stack-candidate.svg`, the partition35 harness and return analyses, `design/reports/connectors.json` with `osc-connectors.mdx`, and the GH baseline.
     - Each row is checked against a reader search.
  2. A `board_partition()` in `project_boards` that returns the flat-link partition when the family is `fh12_flat_link`. `project_boards.main`, `verify_cross_board` (`verify_variant` with the helpers), `check_board_erc` (FH12/joint header pattern) and `build_board_docs` use it.
  3. The definition writer in `partition35` drops the GH reserves, the K service apertures and their collars.
  4. The status generators print SUPERSEDED rows, with the no-pass-from-registered-output test.
  5. Step 4c: the link-electrical ground-current and contact-rating checks.

## Step 4b item 1: the register is in, and its reader search stops on 9 readers outside the stage 0 map

- **Register.** `design/partition/link-family.json` declares `family: fh12_flat_link` (DS-353), the projection terms of DS-359 (builder `flat_links.build_with_joint()`, the non-SUB allocation for now, O2 and O4 retired, lock exceptions DS-355) and `superseded_outputs`.
  - 8 rows: `connector-packing-candidate.json`, `loom-candidate.json`, `mechanical-candidate.json`, `board-stack-candidate.svg`, `partition.json` `/power/GH_normal_return_bounds`, `partition.json` `/connectors` (with the GH counts), `design/reports/connectors.json` (page `osc-connectors.mdx`) and `gh-baseline-6093081c.json`.
  - Each row has `path`, `analysis`, `flat_link_record` (`link-gate.json`) or "NOT RUN for flat links", `decision` and the readers found by the search, each with a role.
  - The return-derating row says "NOT RUN for flat links" until step 4c cites its output.
- **Reader search.** `scripts/partition/test_link_family.py` runs `git grep` for every registered output (by file name; for the two `partition.json` pointers, by key) and for readers of `partition.json` `harnesses`. Study folders and campaign prose are excluded and listed as such. Any new reader fails the test.
- **DS-360 rulings on the 9 readers (done).** A new row registers `orientation-oracle.json` (GH header orientation; flat-link answer `link-gate.json` and the link re-check 62 of 62). None of the eight others reaches a board file, a board definition or a gate in regen-all. The four report-only scripts are superseded, the frozen regression and frozen study test are registered, and `foil_collar_geometry.py` is registered for step 5e. The power-post joint design and its test are rerun on flat-link return bounds in step 4c. `reader_rulings` records the consumer evidence for each.

## Steps 4b.2 to 4c are done; steps 2, 3, 5 and 6 stop on FA8

- **4c (84facb6f).** `fa_contact_bounds.py` writes `design/stack/link-electrical/fa-contact-bounds.json`. None of the bounds is over its limit:
  - branch return on FA ground counts: worst 0.2159 A (JR, all posts open), against FH12 0.5 A × 70 % (0.35 A); Addendum 11 T2 (DS-387) re-ran it on the S3 allocation, where the JR links carry 77 ground contacts instead of 111 (it was 0.1674 A, JL, before);
  - all links open: one AGND post at 4.6 A, 1.86 mV and 8.6 mW; no post current rating exists (#65);
  - O-K links 0.014 A; EL-P joints 0.176 A (the AGND contact: the 170 mA EL return sum plus the site's own signal returns) against CLT 4.2 A and TW 3.9 A, which hold for two pins powered only. The all-contacts derating stays a release gate.
  - These figures are the `summary` block of the JSON; `test_fa_contact_bounds.py` checks this list against it.
- **4b.2 and 4b.3 (396998c3).** `project_boards.board_partition()` projects the declared family. `verify_cross_board` passes (8 boards, 124 FH12, 12 joint parts, 0 GH, 26 pass-throughs). Board ERC: 0 errors, 228 master identities preserved. The K definition has no K-SERVICE holes.
  - JL and JR reserve cut-outs stay, because they equal the FA1 targets.
  - Against `eljv-` the only differences are the 248 FH12 mounting pins (no-connect there, AGND here; DS-304).
  - `partition.json` and `connectors.json` keep their bytes.
- **4b.4.** Readiness, the schematic status page and the connector page read the register and print each row as SUPERSEDED with its flat-link record or NOT RUN. `test_status_superseded.py` enforces it. Readiness lists the open release gates.
- **STOP for steps 2, 3, 5 and 6 (FA8).** `partition.json` embeds the assignment, the board outlines, `supports_mm`, the reserves and the supports. Each of these steps changes it through its named source:
  - the SUB port adds 34 K parts and moves SW201 and SW401 from O2 and O4 to P (assignment);
  - P tabs, the EL cut and the K cut-out and holes go through `partition-input.json` `boards`.
  - The SUB probe also fails in `connector_packing35.py` (GH slots for the SUB nets), which DS-359 says is not rewritten.

## DS-362 items 1, 2 and 4 are done; steps 2, 3, 5 and 6 stop for a ruling

- **(1) Register.** `design/partition/fa-test-register.json` pins the failure signature of each test that the flat-link projection breaks. `scripts/partition/test_fa_test_register.py` asserts that each fails in exactly that way, and that the rest of its module passes.
  - Four tests are superseded until stage 1c.
  - Three are baseline failures whose signature changed: the ruled source-inventory test, plus the stage-optical layout test and the K native-field inventory test, both found by the census.
  - The 79 control packages are a net figure: 127 BM03B GH headers leave, and 48 flat-link parts (42 FH12 and 6 TW-04) arrive.
- **(4) Packing freeze.** `FlatLinkFreeze` pins `connector-packing-candidate.json` to its pre-FA sha256. `test_gh_stable` is unchanged and is registered as passing by construction.
  - Its premise was read, not assumed. `candidate()` is live, so a change to the crossing set (step 2) changes the outcome of `test_gh_stable`.
- **(2) Census.** `records/census-ds362.json` compares ff82869c with 02f73029. There are 75 changed outcomes:
  - 60 are new tests;
  - 6 have an FA cause and a register row;
  - 4 are baseline failures with a changed signature;
  - 4 differ only by the worktree path;
  - 1 is a defect, fixed: 8eff970e left the readiness hash of `link-family.json` stale, and 9a9d9041 regenerates it.
  The census also covers readers that have no test. Its repeats after steps 2, 3, 5 and 6 are NOT RUN, because those steps stopped.
- **STOP.** `records/steps-2-3-5-6-stop.json` holds the evidence, the source patches for steps 5 and 6, and three options for the ruling:
  - **Steps 2 and 3:** the tier C `connectors` section cannot stay byte-equal. Its pins copy rows of the crossings that the SUB port changes. The lock domain of SW201 and SW401 also needs a ruling.
  - **Step 5:** the registered `board-stack-candidate.svg` and `loom-candidate.json` (its digest) change.
  - **Step 6:** the superseded mechanical analysis fails on GH header JL-K-19-K and gates `partition35`.

## Steps 2 and 3 are in under DS-363; the census repeat stops on 38 outcomes

- The SUB port and the `-sub` allocation are applied (P-K-P-L08 carries the four SUB_SEL nets). Under `fh12_flat_link`,
  `partition35` copies the GH sections and count rows from the retained pre-FA snapshot. Connector coverage no longer
  gates. The loom, packing, svg and orientation oracle keep their registered bytes.
- FA8: 44 tier A paths and 4 tier B paths, each with its cause, in `design/partition/fa8-gate.json` steps[2+3]. Tier C
  is byte-equal. The DS-358 items are in `records/step2-3-diff.json`:
  - gate check 4 on P-K-P-L08 is 0.8286; the largest pair with a SUB net is 0.7056;
  - the FA1 K pad nets equal the target, with 0 differences on 14074 pads;
  - the +5 V loads are reported, not called passing;
  - the contact map stays UNSOURCED, with a bench item;
  - the octave zero stays an open calibration item.
- SW201 and SW401 carry a domain exception (O to P, DS-363, owner decision pending). The lock is byte-equal.
- Census repeat (`records/census-step2-3.json`): 38 changed outcomes are returned for a ruling. They are mostly
  readers of `partition.json` that pin its digest, which no census classified before step 2. Steps 5 and 6 are not
  started. What has already been read for them is in `records/step2-3-diff.json` `read_ahead_for_steps_5_and_6`.

## DS-364 resolution is in (e650ae56); step 5 stops at the link gate

- `records/ds364-resolution.json` records the 38 outcomes resolved by group, and `records/reader-table.json` classifies the
  `partition.json` and floorplan readers.
- **Step 5 STOP** (`records/step5-stop.json`). The source change is `records/step5-source-wip-b.patch` against e650ae56.
  It adds the five tabs, the EL cut and the RV601 notch (666c755b), plus the drafted FA8 step record and the stackups pins.
  The tree is restored to e650ae56.
  - `partition35` regenerates with exit 0. Only tier A paths change (`boards/P/outline`, `boards/EL/reserves`,
    `boards/EL/board_bulk_reserve`), plus `power` (EL bulk rects). Tier C stays byte-equal.
  - **Fixed in the patch, needs review.** `generate.py` measured the tab edge on the P outline, so the adopted tabs
    collapsed to zero height. The patch measures the edge on `parameters.json` `p_body_outline` instead, and the tabs stay
    byte-equal.
  - **Stop.** `links_gate.py` refuses the c6 pass. With the adopted P outline, P-K-P-L03.02.02.01 moves 0.5 mm in -y
    (slot centre [184.5, 201.0] to [184.5, 200.5]), because its front field may now use TAB-POWER. With the body outline,
    the gate equals its c6 source (`records/step5-gate-probe.py`). The record lists three options for the ruling.
  - Not run: regen-all on the step 5 tree, the census repeat, step 6 and DS-362 (3).

## Step 5 is in under DS-366

- **Source.** The P tabs, the RV601 notch (666c755b) and the EL cut to x 214.5 are in `partition-input.json`.
  `parameters.json` `p_body_outline` is the one record of the P body. Four readers use it:
  - `generate.py`: the tab edge;
  - `links.py` Model: P front fields (option 1);
  - `stackgeom.py`: the P site grid anchor;
  - `check.py`: tab overlap, and the new `p_outline_composition` check (boards.P equals the body plus the five tabs
    and the notch).
- **Link gate.** All 72 links and the c6 block are byte-equal. Every P front field lies inside the real P outline at
  the gate's 0.3 mm margin. One field, P-K-P-L10.01.01.01, sits 0.3667 mm from the unchanged edge at y 292, inside
  0.5 mm; it is the same as at the pre-FA pin, and the test pins it.
  - P-K-P-L03.02.02.01 is a dissolved c6 link. The target P carries no FH12 for it.
- **Stage 1c question.** May FH12 links use the tabs?
- **Value changes.** The P plane outline goes from 6 to 30 vertices. P area goes from 349.8 to 367.1 cm². Two P
  interior sites are added in the tabs; the 26 existing sites are byte-equal.
- **Baseline.** The 112 `check.py` errors are registered in `fa-test-register.json` `baseline_check_failures`, with the
  error set pinned.
- **Record.** `records/step5-diff.json`. The census is `records/census-step5.json`.

## Step 6 stops on six JL-K links (DS-366 pre-ruling)

`records/step6-stop.json` lists six of the 62 recorded gate links that become illegal under the K cut-out
(x 4..98, y 8..118.5). Nothing is moved, and no step 6 source change is applied.

- JL-K-JL-L03: the slot sits 0.75 mm from the new edge at x 98, under the 2.0 mm web.
- JL-K-JL-L04: its rects lie inside the cut-out, and its K connector and K tail meet the moved K-SUP-1 collar.
- JL-K-JL-L05 to L08: their slots and K-side rects lie inside the cut-out.
  - L05 is the ruled notch, but its whole slot lies inside the cut-out. Whether the ruling covers it needs
    confirming.

The v8 target places these links below the cut-out.

## DS-367 (1): the three-way table finds 7 P-K links beyond the ruled six

`records/three-way-table.json` (from `three_way_table.py`) compares, for all 62 placed links, the gate fields, the
d5bd128a slot record and the target K and front-board FH12.
- **Six JL-K links (L03 to L08).** They differ as expected: these are the DS-367 (2) rebind.
- **Seven P-K links.** The target P FH12 sits 1.4 mm away in y. Their K ends and slots agree.
- **O-K links.** O1, O3 and O5 have no front target.
- **The other 46 links** agree.

The rebind waits for a ruling on the seven P-K links.

## The step 6 rebind (DS-367, DS-368) stops on 4 of 13 links at the gate's panel-hardware screens

`records/step6-rebind-stop.json` holds the evidence. Nothing is moved, and the c6 pins are not rebound.
- **Source change, not applied.** `records/step6-rebind-wip.patch` (against 2f9a79a9) adds `position_rebinds` to
  `links_gate.py`: a rebound link is built at its ruled slot, direction and tail extensions after the unchanged search
  and part 2, and is not searched. `link-gate-options.json` gets the 13 rebinds, derived from the three-way table.
- **Replay** (`c6_rebind.py`, `records/c6-rebind.json`). The new rectangles equal the target boards. The six JL links
  also equal the DS-248 hand re-site in `fh12-site-run2e.json`.
  - The signal and positions pins are unchanged, and c6's eight links keep their positions and riders.
  - The other 49 links keep every rectangle. Only the `latch_reach` remaining lists of JL-K-JL-L02 and JL-P-K-JL-L01
    change.
  - The O-K front ends of O1, O3 and O5 stay at the gate record.
- **Listed rules** (`rebind_checks.py`, `records/rebind-checks.json`). All 13 links pass on the cut K outline: slot
  web, 0.3 mm field margin, K-SUP-1 collar, hole webs, P outline, overlap, allocation and gate check 4 (ratios old =
  new).
  - JL-K-JL-L03's target slot is 2.37 mm from x 98.
  - JL-K-JL-L05 is covered by the DS-345 notch as DS-367 limits it.
- **STOP.** The gate's own panel-hardware screens refuse four target positions:
  - JL-K-JL-L03: the first 4.0 mm of the front tail meets J607 (0.585 mm);
  - JL-K-JL-L07: the front field meets J407 (0.275 mm);
  - JL-K-JL-L08: the front field meets J706 (0.055 mm);
  - P-K-P-L06.01.01: the first 4.0 mm of the front tail meets RV204 (1.15 mm).
- **Not run:** step 6 and DS-362 (3). Step 6 stays blocked while JL-K-JL-L03, L07 and L08 are inside the cut-out.

## Under DS-369 the rebind stops again: JL-K-JL-L07 and L08 also fail the tail screen, deeper than listed

`records/step6-ds369-stop.json` holds the evidence. The tree stays at the gate record.
- **Source change, not applied.** `records/step6-rebind-ds369-wip.patch` holds:
  - the 13 rebinds and the open-findings table;
  - the exact-depth gate check, with every panel-hardware screen evaluated;
  - the rebind-aware checker, with part 2 read at the searched positions;
  - the c6 pins copied from `records/c6-rebind.json`, and the tests.
- **What ran on it.** The replay and a second, byte-identical replay; the gate regeneration; regen-all (exit 0); the
  stack chain; and the link-gate reader tests. Only the stop below remained.
- **STOP.** The search reports only the first screen a link fails. With all screens evaluated, two links also put the
  first 4.0 mm of their front tails over the same jack pads:
  - JL-K-JL-L07: J407 at 2.475 mm, against the listed field depth of 0.275 mm;
  - JL-K-JL-L08: J706 at 2.675 mm, against the listed 0.055 mm.
- **Collar expectation.** `test_foil_collar_geometry` holds no COLLAR-K-SUP-1 coordinate. The collar follows the hole
  through `partition.json` `supports`.

## Under DS-370 the per-part screen report finds 4 unlisted rows on 3 listed links

`records/step6-ds370-stop.json` holds the evidence, and `screens_probe.py` produces it. The tree stays at the gate record.
- **Source change, not applied.** `records/step6-rebind-ds370-wip.patch` holds:
  - the 6-row table, keyed by link, screen and pad;
  - `all_screens`, which reports every failing screen of a link, per panel-hardware part;
  - the exact-depth matching, with stale rows failing;
  - the checker comparing the recorded screens, and the tests.
- **Listed rows.** All 6 DS-370 rows are met at exactly their depth.
- **STOP.** A second jack sits under three of the listed screens:
  - JL-K-JL-L03: tail over J608, 0.585 mm;
  - JL-K-JL-L07: tail over J408, 1.505 mm;
  - JL-K-JL-L08: field over J707, 0.055 mm, and tail over J707, 2.675 mm.
- **The other 9 rebinds** still meet no screen.

## The step 6 rebind is in under DS-371: 13 links, with 10 open-finding rows on 4 links

`records/step6-rebind-diff.json` is the record. Rectangles, causes and digests are in `records/c6-rebind.json`.
- **Gate.** The 13 links sit at the target boards. All 10 listed rows are open findings, not accepted exceptions,
  and they count in FA10.
- **Closing rule.** `all_screens_check` runs over every placed link. It finds exactly the 10 rows, on JL-K-JL-L03,
  L07, L08 and P-K-P-L06.01.01, and `test_position_rebinds` pins that list.
- **c6 pins.** They are copied from the replay record, and the second replay is byte-identical.
- **Stack chain.** `threading-procedure`, `gate-a-open-items` and `relocation-plan` change, following the rebound
  links.
- **Checks.** regen-all exits 0. The reader tests pass, apart from 4 baseline failures that also fail at HEAD.

## The rebind left thermal and two reader expectations behind; fixed in a follow-up commit

8caf87a0 did not refresh the thermal inputs, and two reader tests still held pre-rebind counts.
- **Thermal.** `extract_inputs.py` and `thermal_readme.py` now run. Only `link_figures.loop_plan_area_mm2` changes
  (5618.5474 to 5824.7974), so the cable-loop share of facing area moves from 7.1 % to 7.3 %.
- **`test_procedure`.** The counts follow the rebound links: holding hand 11 to 12, lengthened tails 32 to 34, latch
  NOT SHOWN 34 to 35, open 24 to 22, open after the displacement 4 to 5, JL parts with leads to cut 19 to 21,
  lowering stages 9 to 10, smallest slack 0.6602 to 2.0602 mm.
- **`test_gate_a_open_items`.** U1318 was displaced by JL-K-JL-L08's searched front field. Its row now lists no
  overlap at the rebound position; part 2 stays the record.

## Step 6 stops on two fixings in the K cut-out

`records/step6-k-stop.json` holds the evidence. The source change is in `records/step6-k-wip.patch`, not applied.
- **Patch contents.** The K cut-out and the moved K-SUP-1. GH-header terms are report-only (DS-363 STOP 3). The FA8
  step 6 record registers the 252 cut-out parts. The gate searches on the K body and checks legality on the real
  outline (DS-366).
- **What passes on it.** The partition regen. Every gate link is byte-equal, and all 62 are legal on the real
  outline. check.py keeps its registered 112-error baseline.
- **STOP.** Two items sit in the cut-out:
  - ruled sleeve SLV-U1 (DS-73, DS-76) at (74, 28): the fixings screen fails and the verdict goes to NEEDS_DESIGN;
  - the mechanics a5 sleeve set, with JL-SUP-1 at (6.5, 22.5): the grillage raises, and the mechanics README cannot
    regenerate.

## Under DS-372 the DS-76 comparison stops step 6 on ten displaced power posts

`records/ds76-comparison.json` holds the comparison and `records/step6-ds76-stop.json` holds the stop. Nothing is
moved, and the step 6 patch is not applied.
- **Method.** `ds76_holes.py` reads holes and power lands from the four target boards through `scripts/kicad/run.sh`.
  `ds76_compare.py` then matches each of the 22 fixings: a post to its numbered land, a sleeve to an MH_ hole.
- **Result.** 8 fixings are present, 10 displaced and 4 absent.
  - JR +5V and AGND1 to AGND3 sit 0.5 mm off on K and JR.
  - P +12V, -12V, +5V and AGND1 sit 4.0 mm off on P.
  - P AGND2 and AGND3 sit about 111 mm and 117 mm off.
  - All four sleeves are absent.
- **Cause, as read.** The fixing list takes its posts from `power-posts/joint-design.json`. That file carries
  accepted ST-04 and TAB-POWER re-sites that no target board carries. None of the ten comes from the cut-out.

## Step 6 is in under DS-372 and DS-373, with 24 open findings listed

`records/step6-diff.json` is the record and `design/partition/fa-open-findings.json` is the FA10 list.
- **Source change.** `boards.K` gains the DS-256 cut-out and K-SUP-1 moves to (15.5, 121). Only Tier A paths change,
  and the 252 cut-out parts are registered.
- **Gate.** It searches on the K body and checks legality on the real outline. Every link is byte-equal, and all 62
  are legal.
- **Open findings, 24 rows.**
  - 10 link rows.
  - 4 sleeve rows. No DS-76 sleeve exists on any target board.
  - 10 power-post rows, each "accepted, not applied": ST-04 item 4, TAB-POWER (flagged "lands 4.0 mm off axis, blocks
    assembly") and ST-04 item 6. Posts are compared against the target lands.
- **Return current.** FA11 and 4c read no post position. The P main-return figures in partition35 are computed on the
  target lands and do not change.
- **Stale.** The mechanics a5 case and the mechanics README; the failing tests are pinned in `fa-test-register.json`.
- **Checks.**
  - The chain reached a fixed point.
  - regen-all ran twice, byte-identical.
  - The census (`records/census-step6.json`) has 31 changed outcomes, all classified, with one defect fixed.

## DS-362 (3): stackups S-PART and S-GEOM refreshed, joint-design registered stale

`records/ds362-3.json` is the record.
- **Stackups.** Step 6 changes only the K outline and the supports fields of `partition.json`, and only
  `planes.K.outline` and the JL interior sites of `stack-candidate.json`. Stackups reads the K outline and supports
  only through the geometry block, which `--refresh-geometry` re-derives; its cited fields are byte-equal. So S-PART
  and S-GEOM are refreshed through `pins.json`. S-FIX and S-MECH changed in content and stay stale.
- **Joint design.** It is not refreshed. Its five failing source pins are registered in `fa-test-register.json`
  `stale_pending_reevaluation` until the P re-site step after stage 1c and step 5d.
- **Census defect.** `census.Recorder` records no subtest outcome, so the census never saw the joint-design pin
  failure. This is listed for a ruling, not fixed.

## DS-374: the census recorder sees subtests, and the 19f3ced9 bridge shows no STOP

- **Fix (c76090f4).** `census.Recorder` now writes one `test_id[subtest]` row per subtest. A test with a failed
  subtest counts as failed. `test_census_recorder.py` pins this on a fixture.
- **Three further gaps, found and fixed on the fixture:**
  - a cleanup or tearDown error after a failure replaced the failure; it is now kept under `also`;
  - an expected failure had no signature;
  - an import failure showed only "Failed to import test module" and not its cause.
- **Fidelity.** `census.before_ds374` rebuilds the earlier rows. On the ff82869c run it reproduces the earlier
  recorder's run on all 3,225 rows, apart from 4 that differ only in the scratch path.
- **Bridge for 19f3ced9** (`records/census-bridge-19f3ced9.json`, `bridge.py`). It has 99 newly visible non-pass
  rows and lists 1,899 passing subtests by count only.
  - 93 rows are unchanged from ff82869c.
  - 6 are the registered `test_power_posts` source pins: the test row and its five subtests (S-GEOM, S-P35,
    S-PART, S-SUPPLY, S-SUPPLY-PAGE).
  - None is unclassified, and none touches a gate.

## DS-374 bridges for 02f73029, 628ca9e8 and 9b272106 show no STOP

None of the three has an unclassified row or a row on a gate. The records are
`records/census-bridge-{02f73029,628ca9e8,9b272106}.json`.

| Commit | Newly visible non-pass rows | Unchanged from ff82869c | Registered `test_power_posts` source pins |
| --- | --- | --- | --- |
| 02f73029 (end of 4b) | 93 | 93 | none; the pins pass |
| 628ca9e8 | 98 | 93 | 5: S-PART, S-P35, S-SUPPLY and S-SUPPLY-PAGE, the first failures of this test |
| 9b272106 | 99 | 93 | 6: S-GEOM is added in step 5 |
