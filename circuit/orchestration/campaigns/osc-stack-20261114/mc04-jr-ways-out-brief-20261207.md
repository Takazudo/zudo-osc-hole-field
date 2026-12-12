# MC-04 JR ways out: circuit-move census and 10-layer scratch run (DS-342)

Revision 1, 2026-12-07. Design authority DS-03. Cloud only.

## Goal

Give the owner measured figures for moving circuits off JR (option 1) and for adding layers (option 3), and a
checked statement on enlarging JR (option 2).

Every board is an unvalidated draft; scratch boards are not candidates. Nothing is adopted. #318 stays HOLD.
`design/grid/placements.lock.json` stays byte-equal (297300b0…8dbe8); jacks, controls and FH12 connectors do
not move. KiCad 10.0.6 through `scripts/kicad/run.sh` only; a missing oracle is a failure. Heavy runs through
`heavy-guard.sh`. `pnpm circuit:check` before and after. No outward actions. Pushes by the manager.
Folder: `scripts/stack/studies/jr_ways_out/` in wt-a. No edit to `design/partition/partition-input.json`,
definitions, tracked boards or generated pages.

## Stage 1: desk census (no heavy run)

1a. Option 1, per JR instance (17), from the specification, the partition input and existing extracts:

| Field | Content |
| --- | --- |
| Parts | count, courtyard area per face, fine-pitch parts |
| Panel ties | nets that reach a jack or control on JR; any locked part |
| Link change if moved | nets newly crossing JR-K, less present link nets that become local to K; grounds at the present ratio |
| Sensitive nets | C2 and C3 rows that would cross a link, by name |
| Open edges held | from the 6b list and the C6 list, by kind |

Then for S1 (M4B, M4A), S2 (S1 + E6, E5) and S3 (S2 plus the instances with the most open edges per added link
signal): link signals against 51 unused positions, added 40-way links, and area needed on K against K's free
area on the run 2h candidate with the DS-340 slots counted.

1b. Option 2: for each JR edge, what lies beyond it (board, panel edge, enclosure, mounting), with distances.
State the area that could be gained, or that none can.

1c. Option 3: from the fabricator capture only, what is stated for 10 layers at 2 oz (thickness, stack-up,
minimum rules). List what is not stated as an owner question. No contact, no quote.

STOP and return for a ruling if a candidate instance holds locked parts, or a C2 inverting-node net would cross
a link.

## Stage 2: 10-layer scratch run on JR (heavy slot; can start with stage 1)

1. Scratch copy of the C4 board, transformed as in pilot 4 from 8 to 10 layers: two added signal layers; AGND,
   -12V and +12V planes kept; 1.6 mm kept in the file with thickness marked "not modelled".
2. Classes 1 to 9 and the swap pass as in C6, 6 h budget. In-pad rung and rule file as in DS-341.
3. Report open edges by kind and by instance beside 293.

Gate L: at most 140 open edges (ASSUMED). STOP on a DRC error or parity item after a class.

## Stage 3: scratch move on JR (after the manager's go on a set from stage 1)

1. On a scratch copy of the C4 base (8 layers), delete the set's parts and copper; keep panel hardware.
2. Add the crossing nets to JR-K link positions, unused positions first, ground pattern kept.
3. Re-place the remaining instances with the DS-340/DS-341 rule; native DRC with no new error. Parity is
   against a scratch netlist with the set removed; state this plainly.
4. Classes 1 to 9 and the swap pass, 6 h budget. Report beside 293 and beside stage 2.

Gate C: at most 140 open edges (ASSUMED). Same STOPs as stage 2, plus a locked part moved.

## Stage 4: one comparison table (desk)

Per option: JR open edges measured or "not measured", links added, K area and parts added, layer count,
thickness question, work to redo. No recommendation text beyond the figures.

## NOT RUN by design

- K placement or routing; K outline or slot edits; JL; P; a new board.
- Partition input, definitions, generated boards and pages.
- Electrical effect of moved nets on flat links; any 10-layer impedance or thermal figure.
- Any quote, order or fabrication file.

README headings state the verdict; end with a NOT RUN list with reasons.

| Rev | Date | Change |
| --- | --- | --- |
| 1 | 2026-12-07 | First issue (DS-342) |

## Addendum 1 (DS-343, 2026-12-07): panel ties, link terms and the stage 3 set

All other terms of Revision 1 stand. Cloud only. Every board is a scratch draft; nothing is adopted; #318 stays HOLD.

### Stage 1 correction

- The stop "a candidate instance holds locked parts" is withdrawn. Locked hardware stays on JR; its nets are
  panel ties that cross JR-K. STOP only if a set would require a locked part to move.

### Stage 1d: tie census for S3 (desk, before stage 3)

Per panel tie (75): net, hardware part and pin, kind (jack input, jack output, switch contact of a jack, LED,
pot end, pot wiper, other), what drives it, and the parts on the net that stay on JR or move to K.

- Confirm for each jack input that its input resistor and protection parts move to K. A tie that is the node
  side of an input is a STOP.
- Assign link positions: a wiper or other high-impedance tie has a ground position on both sides; an LED net has
  a ground position beside it and no audio or CV tie beside it. Existing position classes of `link-gate.json`
  are kept.
- Recount positions and added links under these terms. STOP if more than one added 40-way link is needed.
- List LED currents where the specification gives them, else "NOT AVAILABLE".

### Stage 3: set and terms

- Trial S3: M4A, M4B, E5, E6, E3, W1.
- Place the added FH12 40-way connector on the JR scratch board (rear face, as the others), with its lands and
  courtyard, at a site reported with its reason. Its K side and slot are listed, not placed.
- Route each tie as a link net in class 7. Report ties completed of 75, beside the earlier link nets.
- Report open edges by kind and instance beside 293 and beside stage 2, and separately: edges of removed
  instances that are gone, edges of ties that are new, and the change on the remaining 11 instances.
- Gate C: at most 140 open edges (ASSUMED).
- S2 is run after S3 only if S3 ends at or under 100 open edges (ASSUMED) and the budget allows.

### NOT RUN by design (added)

- Signal level, crosstalk, noise and cable-length effects of panel ties on the flat links.
- LED current return paths on K.
- K placement of the 357 moved parts and K's routing load.

| Rev | Date | Change |
| --- | --- | --- |
| Addendum 1 | 2026-12-07 | DS-343: stop rule corrected; tie census and link terms; S3 trial with the added link |

## Addendum 2 (DS-344, 2026-12-07): path from the owner's choice to tracked sources

The study part of this brief is closed at `c9192e94`. Cloud only. Every board is an unvalidated draft; a
regenerated board is a candidate only after review; nothing is called validated. #318 stays HOLD.
`design/grid/placements.lock.json` stays byte-equal (297300b0…8dbe8). KiCad 10.0.6 through
`scripts/kicad/run.sh` only. Start each task with `bash scripts/checks/regen-all.sh` and commit tracked
regeneration before task edits. `pnpm circuit:check` before and after. No outward actions. Pushes by the
manager. Each step below gets its own bounded brief; this addendum sets order and gates.

### Order

| # | Step | Where | Gate or stop |
| --- | --- | --- | --- |
| 1 | Tie electrical review (desk) | review agent, read only | per-tie verdict; a "not acceptable" tie changes step 4 |
| 2 | `k_capacity` (running) | wt-a scratch | report as measured; no change to its 3 h budget |
| 3 | K slot ruling (DS-345) from `k_capacity` and the slot records | design authority | slot set, L08 slot site, cut-out and hole set fixed on paper |
| 4 | Source change, stage 0: name every file that owns instance-to-board assignment, link allocation, definitions, regions and placement; list expected regenerated outputs | wt-b, desk | STOP if an owner file cannot be named or an output is hand-kept |
| 5 | Source change: partition input (S3 to K, hardware on JR), link allocation (L08, 75 ties, DS-343 terms), `placement-distance-rule.json` under `design/`, K slots and DS-256 outline per DS-345; regenerate | wt-b | regeneration reproducible on a second run (DS-287 terms); lock byte-equal; `pnpm circuit:check` passes |
| 6 | JR: placement by the generator, then the routing chain of stage 3 | wt-b, heavy slot | gate J1: at most 150 open edges (ASSUMED); DRC 0 errors, parity 0 against the real netlist |
| 7 | K: gate K1, then K2 | wt-b, heavy slot | below |
| 8 | Review, then merge to wt-a by the manager | – | no adoption before the review |

Steps 1 and 2 run now. Step 4 may start now. Steps 5 to 7 wait for step 3.

### Step 1: tie review scope

- Inputs: stage 1d tie table, `link-gate.json` position classes, the schematic specification, component owner
  bundles, `circuit-spec-integration`.
- Per tie: kind, driver and load impedance, level, bandwidth, neighbours in the link, cable length, verdict.
- LED nets: current where the specification gives it, return path on K and in the link.
- Crosstalk: neighbour pairs ranked by aggressor edge rate and victim impedance; no number is invented.
- Output: `reviews/mc04-s3-tie-review-20261207.md`. A paper review; simulation and measurement stay NOT RUN.

### Gates for K

| Gate | Condition |
| --- | --- |
| K1 capacity | slots, cut-out and holes applied; S3 parts seated; courtyard DRC clean; C1 and C2 caps met; unseated parts listed (target 0) |
| K2 fan-out | classes 1 to 6: FH12 lands and bypass pairs complete, each shortfall a named blocking item (at most 3 to continue); unsited signal pins per 100 pins beside JR's |
| K3 remainder | first measured open-edge figure for K; ruled when seen |

### JR remainder after gate J1

In order, each under its own ruling: the two named shortfalls; a 10-layer trial on the regenerated JR (owner
decision before any definition change); a hand work list. Hand copper enters only as a committed source
applied by a generator (DS-338).

### NOT RUN by design

- Routing of K beyond classes 1 to 6; JL beyond its fan-out check; P and EL.
- Electrical simulation or measurement of ties; thermal effect of 357 more parts on K.
- Carrier and clip geometry (#65); any 10-layer definition.
- Any quote, order or fabrication file.

| Rev | Date | Change |
| --- | --- | --- |
| Addendum 2 | 2026-12-07 | DS-344: owner chose the S3 move; source path, order, tie review, gates J1 and K1 to K3 |

## Addendum 3 (DS-345, 2026-12-07): K slot geometry, conflicts, L08 and step 5 slot gates

This fills step 3 of Addendum 2. Cloud only. Every board is an unvalidated draft; nothing is adopted; #318 stays
HOLD. `design/grid/placements.lock.json` stays byte-equal (297300b0…8dbe8). KiCad 10.0.6 through
`scripts/kicad/run.sh` only. `pnpm circuit:check` before and after. No force push, no amend. Pushes by the
manager.

### S1: slot form (wt-b, on `local/k-link-slots-prep-20261206`)

1. Follow-up commit to the slot field: add a corner-fillet form (rectangle with four fillets of radius r, slot
   inside the recorded rectangle) beside the full-round form. Notch far-wall corners use the same r.
2. `straight-over-cable` check becomes: recorded length at least cable width + 1.0 mm, and end flat
   (width − 2 r) at least cable thickness + 0.2 mm (ASSUMED). Cable width and thickness from the FH12 owner
   bundle; if thickness is not there, use 0.3 mm and mark it ASSUMED.
3. Existing definitions load equal and regenerate byte-identical, as in B4.
4. STOP if any tracked generated output changes.

### S2: rerun B3, B5 and B6 with r 0.5 mm and the recorded rectangles

Report: slots meeting a courtyard or a pad, webs, definition findings, `copper_edge_clearance` errors at the
0.5 mm board rule with the parts named, K area lost, keep-out area lost.

- Expected from B1 and B3: 0 courtyard conflicts, webs of 2.0 mm or more. A difference is listed, not waived.
- A conflict with a fixed item (connector, hole, outline, another slot) returns for a ruling.
- A conflict with a movable part is listed for the step 5 placer.

### S3: review and merge of the slot field

One focused code review of `1fedea04` plus the follow-up commit. Fix or explain the failing
`test_foil_collar_geometry` before step 5. Merge by the manager after the review.

### S4: L08 (after the owner's answer on the LED nets)

- If L08 is not needed, no slot is added and this step closes.
- Otherwise search JR rear-face sites for J702001 and K sites for its connector and slot together. Fixed on K:
  the 62 slots (2.0 mm web), all K link connectors, holes, outline, keep-outs. Movable K parts in the way are
  listed for the placer. Report the pair with the fewest moved parts, its JR lands and courtyard check, and the
  distance to the LED pads it serves.
- The pair returns for a one-line ruling before step 5.

### Step 5 slot gates

| Gate | Condition |
| --- | --- |
| G1 definition | `osc-core.json` carries the DS-256 outline, the hole set, 61 slots, the notch and L08 if ruled; `load_definition` returns 0 findings; `COLLAR-K-SUP-1` removed |
| G2 exceptions | every keep-out cut is a listed exception; lost keep-out area reported |
| G3 placement | each slot is a placer keep-out grown by 0.5 mm; no part or pad inside it |
| G4 DRC | regenerated K: 0 `copper_edge_clearance` errors at 0.5 mm, 0 errors in all; silk-to-edge warnings counted |
| G5 regeneration | second run reproducible under the DS-287 terms; the other definitions regenerate byte-identical |
| G6 area | K area lost and free area per face reported beside `k_capacity_s3` |

These add to gates K1 to K3 of Addendum 2. `k_capacity_s3`'s fit is a courtyard fit only; guards and fan-out
reserves are measured under K1 and K2.

### NOT RUN by design

- Router tool diameter and slot tolerance from the fabricator: owner question, no contact.
- Cable bend and insertion check through a filleted slot on hardware.
- K routing; P-side and JL-side connector sites.

| Rev | Date | Change |
| --- | --- | --- |
| Addendum 3 | 2026-12-07 | DS-345: recorded rectangles with r 0.5 mm fillets; conflicts by re-seating; L08 after the owner's answer; slot field merge terms; gates G1 to G6 |

## Addendum 4 (DS-346, 2026-12-07): step 5 in five parts, STOP resolutions and rule changes

This replaces step 5 of Addendum 2 and corrects its source path. Worktree wt-b. Cloud only. Every board is an
unvalidated draft; nothing is adopted; #318 stays HOLD. `design/grid/placements.lock.json` stays byte-equal
(297300b0…8dbe8). KiCad 10.0.6 through `scripts/kicad/run.sh` only. Start with `bash scripts/checks/regen-all.sh`
and commit tracked regeneration first. `pnpm circuit:check` before and after. No force push, no amend. Pushes
by the manager. Each part is its own commit series and ends with a second regeneration that is reproducible
under the DS-287 terms.

### Source path (correction)

The move is declared as blocks in `design/partition/k-block-relocation.json`, one block per IC package with its
bypass parts, applied by `io_partition.relocate_instances`. `jack_split.right_instances` keeps the six names.

### 5a: tools, with no change to any tracked output

| Item | Change | Gate |
| --- | --- | --- |
| Slot field | merge per DS-345 S3 (fillet form, code review) | all definitions load equal; boards regenerate byte-identical |
| `sync.py` | optional pose source for existing footprints; unused when no poses file exists | byte-identical |
| Allocation generator | reads the tracked K board; records input hashes; exits non-zero on a missing input | output equal to the tracked file, or every difference listed with its cause |
| Rule code | new crossing kinds and allocation terms present but matching nothing yet | `io-partition.json` and `link-gate.json` byte-identical |
| Failing test | `test_foil_collar_geometry` fixed or explained | test suite state recorded |

STOP if a tracked output changes without a listed cause.

### 5b: K outline and slots (no parts move)

1. `partition-input.json` `boards.K`: DS-256 outline and hole set; `COLLAR-K-SUP-1` removed through its source.
2. `links_gate.py` writes the K slot list (recorded rectangles, fillet r 0.5 mm ASSUMED, notch for
   `JL-K-JL-L05`, keep-out exceptions). `partition35.py` reads it into `osc-core.json`.
3. `k_block_poses.py`: slots grown by 0.5 mm are obstacles; parts in the way are re-seated.
4. Gates G1 to G6 of Addendum 3. In addition, a second full pass leaves the slot list and the definitions
   unchanged (fixed point). STOP if it does not.

### 5c: crossing rule, blocks, ties and allocation

Starts only after the owner's answer on the LED nets and the L08 ruling.

- `io_partition60.crossing_kind`, new kinds, each limited to instances marked as panel-tie blocks in the
  relocation file and to hardware on a front board:

| Kind | Admitted when |
| --- | --- |
| `panel_tie_input` | the net joins a jack tip only to a TMUX7412 S1 on K |
| `panel_tie_output` | the net joins a jack tip only to the last 499 Ω resistor of an output cell on K |
| `panel_tie_clip_pair` | both nets of one clip LED, with the comparator and anode resistor on K |
| `panel_tie_led_pair` (way B only) | both nets of one magnitude LED, with the complete bridge on K |

- Every other `_TIP` net stays forbidden. `--require-cut` must exit 0 with exactly the ruled ties admitted;
  the count per kind is reported beside 22, 15, 4 and 34.
- `inputs.json`: classes `TIE_INPUT`, `TIE_OUTPUT`, `LED`, `CLIP`, assigned by crossing kind. Under way B the
  14 existing JR-K LED nets are reclassed from ANALOGUE to `LED`.
- `links_gate.allocation_errors`, new terms, errors on links that carry a tie class and listed elsewhere:

| Term | Rule |
| --- | --- |
| T1 | a `TIE_INPUT` has only grounds, unused positions or `TIE_INPUT` within two positions, and is never at the first or last position |
| T2 | `LED` and `CLIP` nets of one LED are adjacent, with a ground or unused position on each outer side, never at the first or last position |
| T3 | `LED` and `CLIP` nets are at least two positions from `TIE_INPUT`, PRECISION and non-LED ANALOGUE lines |
| T4 | a `TIE_OUTPUT` is never at the first or last position; one that is a gate (role from the specification) is at least two positions from a `TIE_INPUT` |

- Existing terms (DS-62, DS-77 to DS-79, DS-120) and baseline link ids stay. Gate check 4 is recomputed for
  every changed link.
- Trace the drivers of `E3/BIP_TIP`, `E3/STG_TIP` and `E3/EOC_TIP` before they are admitted.
- Way B: amend the `magnitude_indicator` note in `design/standard/electrical-standard.json` through its owner,
  citing the decision, and add a bench item for LED-edge crosstalk.
- Way A: the indicator sections are not in the blocks. A desk step first settles shared packages; then stage 3
  of the study is rerun on the reduced set and gate C applies again. 5c does not start before that result.

STOP: a tie rejected by the cut rule that the ruling admits, or admitted that it does not; an allocation that
needs more than the ruled links; a baseline link id that changes.

### 5d: poses

- K: `k_block_poses.py` seats the moved blocks with the class rule (C1 3.0 mm, C2 5.0 mm, same face) and the
  slot obstacles. Gate K1 of Addendum 2.
- JR: the promoted re-seat script reads the class rule and the generated rows, writes the JR poses file, and
  `sync.py` applies it. Its result is compared with the stage 3 scratch placement: parts moved, rows over cap,
  unassigned area used.
- Distance rule: class rule under `design/standard/` (hand-kept, no part references). Rows per board are
  generated from the netlist; the base distance of an over-cap row comes from a snapshot extracted from a named
  commit of the tracked board, recorded with its hash.
- Retained copper on nets of moved or re-seated parts is removed by a tracked step; counts before and after are
  reported. No routed copper is added.
- Gates: native DRC 0 errors on both boards; parity 0 against the regenerated netlists; lock byte-equal.

### 5e: hand-kept expectations

`test_partition35.py`, `test_io_partition60.py` and any consumer that hashes the two boards are updated, each
with the reason and the old and new value. A consumer survey (thermal, link-electrical, trimmers, mc02 checks)
lists what goes stale; stale records are marked, not silently refreshed.

### After step 5

Step 6 (JR routing against gate J1) and step 7 (K gates K2, K3) use the study routing chain on the regenerated
boards. Their copper stays in study folders.

### NOT RUN by design

- Promotion of the routing chain to tracked scripts.
- Bench check of LED-edge crosstalk and ground offset on the flat links.
- JL, P and EL changes; any order or fabrication file.

| Rev | Date | Change |
| --- | --- | --- |
| Addendum 4 | 2026-12-07 | DS-346: source path corrected; STOP items resolved by tracked generators; four rule changes; parts 5a to 5e; LED way A and way B branches |

## Addendum 5 (DS-348, 2026-12-07): LED way B, L08 decision and the start of 5b

All other terms of Addenda 2 to 4 stand. Cloud only. Every board is an unvalidated draft; nothing is adopted;
#318 stays HOLD.

### 5b starts now (wt-b, from `d5bd128a`)

- First: look for the FFC drawings (C26618, C81339, C29534) in circuit-dev-resources. Record path and hash, or
  "not retained" for the owner's list. Thickness and width stay UNSOURCED until then.
- Edit `links_gate.py` only for the slot list. Allocation code is 5a's.
- Gates G1 to G6 and the fixed-point gate of Addendum 4.

### 5c under way B

1. `crossing_kind`: admit `panel_tie_led_pair` and `panel_tie_clip_pair` as defined in Addendum 4.
2. `inputs.json`: class `LED` by crossing kind, including the 14 existing JR-K LED nets; class `CLIP` for the
   2 clip pairs.
3. Standard: amend the `magnitude_indicator` note. Keep "Driver stays with LED on its board; only buffered
   MONITOR plus adjacent analog return cross a connector" as the default and add: "Exception (DS-348, owner
   decision 2026-12-07): both LED nets may cross a flat link when the complete bridge is on the other board
   and the pair is allocated under link terms T2 and T3. Unvalidated; see the bench item." Add to the cell's
   verification list: "Bench: LED-edge crosstalk on a flat link, at an unpatched jack input and at a mixer
   output, indicators driven at audio rate. OPEN."
4. Regenerate the standard's dependants; list every generated page that changes.

### 5c allocation: L08 decision

| Run | Links | Outcome |
| --- | --- | --- |
| A7 | L01 to L07 | 0 allocation errors under T1 to T4 and the existing terms, and gate check 4 holds on every changed link: L08 is dropped |
| A8 | L01 to L07 plus one new cluster | run only if A7 fails; report which term failed in A7 and by how many positions |

- Report for the chosen run: nets moved between links, positions per class per link, LED pairs per link, and
  the longest added JR distance from a part to its connector (straight line) against the stage 1d order.
- Baseline ids of L01 to L07 do not change.
- A8 siting: `link-gate-options.json` `slot_holds` for the new cluster. Fixed on K: slots with a 2.0 mm web,
  link connectors, holes, outline, keep-outs. Fixed on JR: locked hardware, the seven FH12 connectors, regions
  of the remaining instances. Movable parts in the way are listed for 5d. Return the pair with the fewest moved
  parts for a ruling before 5d.
- STOP if A8 also fails; report the shortfall.

### NOT RUN by design

- The bench item (no hardware).
- Any crosstalk simulation.

| Rev | Date | Change |
| --- | --- | --- |
| Addendum 5 | 2026-12-07 | DS-348: way B recorded; standard note and bench item; reclass of 14 nets; L08 by allocator runs A7 and A8; 5b released |

## Addendum 6 (DS-349, 2026-12-07): FH12 adoption step FA before 5b to 5e

Steps 5b to 5e of Addenda 4 and 5 wait for FA. Cloud only. Every board is an unvalidated draft; "adoption" here
means the tracked draft sources, not validation; #318 stays HOLD. `design/grid/placements.lock.json` stays
byte-equal (297300b0…8dbe8). KiCad 10.0.6 through `scripts/kicad/run.sh` only. Start with
`bash scripts/checks/regen-all.sh`. `pnpm circuit:check` before and after. No force push, no amend. FA runs on a
new branch in wt-b; the manager merges only after the owner's yes and one focused review.

### Runs now

- 5a: continues unchanged.
- 5c run A7: dry run of the allocation with L01 to L07 under T1 to T4, outputs to scratch, nothing committed.
  Report as in Addendum 5. If it needs K part seats, STOP and say so.
- FA stage 0.

### FA stage 0: source map (desk, no source edit)

For every difference between the tracked instrument and the durable FH12 candidates (K run 2h
`c12c1616…` and its eight-layer copy `2d6ddeaa…`; JR and JL `v8r2`; P `40c306e1…`; O1, O3, O5; EL):

| Field | Content |
| --- | --- |
| Item | GH headers, service apertures, FH12 connectors and lands, mounting pads on AGND, joint parts, K cut-out and holes, placements, rules |
| Owner | the tracked file and generator that would produce it |
| Variant source today | the script of the variant chain that makes it (`run_variant.sh`, `rules_s3.py`, `run_sub_s3.sh`, `run_mount.sh`, replacement studies) |
| Placement route | 1 promoted scripts that reproduce the candidate, or 2 tracked import of poses pinned by hash |
| Outputs | generated files that change, inside and outside `regen-all.sh` |
| Hand-kept | test expectations and records that change |

Also state whether the SUB toggle can be left out of FA, and list every consumer that hashes a board.

STOP items are listed as in step 4. The map returns for a ruling before stage 1.

### FA stage 1: sources and generators

- The link family becomes a declared source value; GH harness generation for the affected joints and the K
  service apertures leave through their sources.
- Placement route 1 or 2 per board, as ruled after stage 0. Under route 2 the import script, the candidate's
  path and its SHA-256 are tracked, and the README states "retained placement".
- No routed copper is imported.

### FA stage 2: regenerate and compare

| Gate | Condition |
| --- | --- |
| FA1 identity | each regenerated board equals its durable candidate in footprint set, poses, pad nets and outline, item for item; differences listed with cause |
| FA2 K | 0 GH headers and 0 service apertures on K; DS-256 cut-out and hole set present; `COLLAR-K-SUP-1` gone |
| FA3 links | link re-check 62 of 62; 248 mounting pins on AGND |
| FA4 checks | native DRC per-type counts equal to the candidate's as multisets; parity 0 on every board; ERC 0 errors |
| FA5 regeneration | second run reproducible under the DS-287 terms; lock byte-equal |
| FA6 records | test expectations updated with old value, new value and reason; stale consumers marked, not refreshed |

STOP on any FA1 difference without a cause, or a parity item.

### FA stage 3: review, owner answer, merge

One focused review. The merge into wt-a needs the owner's yes on the FA card.

### After FA

5b (slots, where the cut-out and holes are then already in the sources), 5c, 5d and 5e as written, on the FA
branch or after its merge.

### NOT RUN by design

- Routing of any board; the order package (#318); fabrication files.
- The wire-harness design after FA: it remains in Git history only.
- Bench items of the FH12 bundle and the joint coupon.

| Rev | Date | Change |
| --- | --- | --- |
| Addendum 6 | 2026-12-07 | DS-349: FH12 adoption step FA before 5b to 5e; stage 0 map; gates FA1 to FA6; A7 dry run |

## Addendum 7 (DS-350, 2026-12-07): FA stage 1 scope, STOP rulings and checks

This fills FA stages 1 and 2 of Addendum 6. Branch `local/fh12-adopt-20261207` in wt-b. Cloud only. Every board
is an unvalidated draft; #318 stays HOLD. `design/grid/placements.lock.json` stays byte-equal (297300b0…8dbe8).
KiCad 10.0.6 through `scripts/kicad/run.sh` only. Start with `bash scripts/checks/regen-all.sh`.
`pnpm circuit:check` before and after. No force push, no amend. No merge into wt-a before the owner's answers
on FA, SUB scope and the toggle rotation, and one focused review.

### Targets and routes

| Board | Target (durable) | Route |
| --- | --- | --- |
| K | `v8-osc-core` 2d6ddeaa… | 2, poses from run2h c12c1616… |
| JL | `v8r2-osc-jack-left` 4035ce51… | 2, poses from run282 b219e112… |
| JR | `v8r2-osc-jack-right` fb58d7d5… | 2, poses from run282 ac724e99… |
| P | `mnta-osc-control` e1a075eb… | 2, poses from 40c306e1… plus joint, tab and toggle sites |
| EL | `cltptm-osc-stage-optical` d0f450b0… | 1 |
| O1, O3, O5 | `mnta-osc-octave-{1,3,5}` | 1 |

### Stage 1a: tools, with every tracked output unchanged

- Pose applier: a tracked step that sets x, y, rotation and face from `design/partition/retained-placement/
  <board>.json`. With no pose file it does nothing.
- Pose extractor: writes each pose file from its durable source board, recording path and SHA-256.
- Rule generator: writes a marked block in `boards/<id>/<id>.kicad_dru` from a tracked rule list (FH12 rules
  1 and 2, the CLT hole clearance rule). With an empty list the files stay byte-identical.
- Link inputs: the site record and allocation inputs copied to `design/stack/geometry/links/` with hashes;
  `links_gate.py` and `link_net_allocation.py` read only tracked inputs and exit non-zero on a missing one.
- Gate: `regen-all.sh --check` passes and all boards regenerate byte-identical.

### Stage 1b: sources

- Link family declared as a source value; GH headers and their harness leave through
  `project_boards.interface_family`, `connector_packing35.py` and `partition35.py`.
- K: service apertures, DS-256 cut-out and hole set through `partition-input.json` `boards.K`;
  `COLLAR-K-SUP-1` removed through its source. Panel height sources are not changed.
- FH12 parts, mounting pads on AGND, joint parts, P tabs and the EL reserve cut through their tracked owners.
- SUB toggle (on the recommended option): through `oscillator.py`, `io_partition.py`, `instrument.py` and
  `design/stack/sub-toggle/spec.json`. Parts without an identity enter the inventory as UNRESOLVED lines by the
  component audit's new-component workflow. Records that pin the changed spec files are listed and marked
  stale.
- Toggle rotation (on the recommended option): a tracked exception list names SW201 and SW401 with rotation 0
  and the decision; the lock check reads it. The lock file is not edited.
- The P routed draft `111c5af7…` is labelled superseded in its README and left out of regeneration.
- O2 and O4 are listed as retired and left as they are.

### Stage 1c: placement

Apply the pose files to K, JL, JR and P; seat EL and the O boards by route 1. No routed copper is imported.
Retained copper of the wire-harness era is removed by a tracked step and counted.

### Stage 2: gates (replace FA1 to FA6 where they differ)

| Gate | Condition |
| --- | --- |
| FA1 structure | footprint set, pad nets, outline, layer table and rule files equal the target, item for item; differences listed with cause |
| FA1p pads | oracle extract: every pad centre, angle and layer equals the target's |
| FA1m mutation | ten altered poses in an import file make FA1p or FA4 fail |
| FA2 K | 0 GH headers, 0 service apertures; cut-out and hole set present |
| FA3 links | link re-check 62 of 62; 248 mounting pins on AGND |
| FA4 checks | native DRC per-type counts, courtyard items and unconnected counts equal the target's durable report as multisets; parity 0; ERC 0 errors |
| FA5 lock | every locked part equals the lock, except the listed exceptions; lock byte-equal |
| FA6 regeneration | second run reproducible under the DS-287 terms |
| FA7 records | `test_copper_identity`, `test_partition35*`, `test_io_partition60` updated with old value, new value and reason; the 15 outside consumers and frozen records marked stale, not refreshed |

STOP on an FA1 or FA1p difference without a cause, a parity item, or a lock difference outside the exception
list.

### If the owner answers otherwise

- SUB not in FA: stage 1b stops for SUB; a SUB-free K and P candidate chain is needed first and returns for a
  ruling.
- No rotation exception: SW201 and SW401 return for a ruling with the pin map and fit at 180.

### NOT RUN by design

- Routing; the order package; fabrication files.
- Part selection for UNRESOLVED lines; the bench and coupon items of the bundles.
- Panel height change of DS-256.
- Refresh of stale consumers (each is its own task).

| Rev | Date | Change |
| --- | --- | --- |
| Addendum 7 | 2026-12-07 | DS-350: targets and routes; STOP rulings; stages 1a to 1c; independent checks of the pose import; owner branches |

## Addendum 8 (DS-351, 2026-12-07): gate check 4 terms for tie classes, L08, and the 5c fix

All other terms of Addenda 4 to 7 stand. 5c still waits for FA. Every board is an unvalidated draft; nothing is
adopted; #318 stays HOLD.

### 5c additions

1. `inputs.json`: add aggressor and victim entries for TIE_INPUT, TIE_OUTPUT, LED and CLIP as in DS-351, each
   with status ASSUMED and its reason. `tie_classes.rules` maps `indicator_led_bridge_one_span` and
   `panel_tie_led_pair` to LED.
2. Before using the CLIP edge, read the LM393B owner bundle; before using the ANALOGUE slew for LED and
   TIE_OUTPUT, read the OPA4196 and OPA4197 bundles. A retained figure replaces the assumed one and is cited.
3. `link_ratios`: pair terms for the four classes. LED and CLIP are aggressors only. The two nets of one LED
   are not a pair. Existing class terms and the recorded baseline ratios stay unchanged; show that they
   reproduce.
4. Gate check 4 on every JR-K link of the A7 order, with TIE_INPUT at 100 kΩ. Report the worst ratio per link,
   the pair, and the same with TIE_INPUT at 1 kΩ.
5. A pair above 1.0: add spacing from unused positions and rerun. L08 is added only if a pair stays above 1.0;
   that returns for a ruling with the figures.
6. `panel_tie_kind`: pass the relocated assignment, not the raw spec row, to the bridge check. Add a test in
   which a relocated bridge classifies as it does in the emulated case, and confirm the real route reproduces
   22, 15, 4, 30 + 4 and 14.

STOP: baseline ratios that no longer reproduce; counts that differ from A7 without a listed cause.

### NOT RUN by design

- Any measurement of coupling on the flat links; the ratios are a paper bound on assumed terms.

| Rev | Date | Change |
| --- | --- | --- |
| Addendum 8 | 2026-12-07 | DS-351: tie class pair terms; L08 dropped provisionally; OPA4197 pairs within way B; `panel_tie_kind` fix in 5c |

## Addendum 9 (DS-352, 2026-12-07): jack input fix, clip nets and gate check 4

All other terms of Addenda 4 to 8 stand. 5c still waits for FA and now also for the owner's answer on the input
fix. Every board is an unvalidated draft; nothing is adopted; #318 stays HOLD.

### Desk step now (no source edit)

For each of the 22 S3 jack inputs, from the schematic specification and the jack owner bundle:

| Field | Content |
| --- | --- |
| Cell variant | `summing_node_input` or `high_impedance_input`; what the input feeds and at what gain |
| TN today | the net on pad TN, or unconnected |
| TN evidence | what the bundle and any retained drawing say about the tip-normal contact; UNSOURCED if nothing |
| Standard | whether `no_inter_module_normals` or any other rule bears on a ground normal |
| Other jacks | how many other jack inputs in the instrument have the same open TN (count only) |

STOP if a TN pad already carries a signal net on any of the 22.

### Gate check 4 rerun on scratch (wt-c study)

- Victim cases for TIE_INPUT: unpatched with TN to AGND (source taken as the contact resistance, ASSUMED
  0.05 Ω unless the bundle gives a figure); patched at 1 kΩ (gate); patched at 10 kΩ and 25 kΩ (reported).
- TIE_INPUT as aggressor is unchanged.
- Apply the L06 clip pair move to L07 and term T5.
- Report per link the worst ratio per case, and the 0.1 µs CLIP sensitivity.
- Gate: every pair at or under 1.0 for the unpatched and 1 kΩ cases at the nominal CLIP edge.

### 5c changes, on the owner's yes to the fix

1. Jack input cell: TN to AGND for the 22 S3 inputs, through the cell definition and its owner, with the
   decision cited. Whether it applies to all jack inputs is a separate question and is not done here.
2. Jack owner bundle: the TN mapping stays UNSOURCED; add a bench item "TN is a normally-closed tip contact;
   continuity with no plug, open with a plug".
3. `inputs.json`: TIE_INPUT victim cases as above, status ASSUMED. Add T5 to `tie_classes.terms` and to
   `allocation_errors`.
4. Standard: add the bench item "LM393 output edge on a clip LED net" to `clip_detector`.
5. JR routing note: each TN pad needs an AGND connection; count them in gate J1's class 1 report.

### On the owner's choice of the alternative

5c stops. A desk step lists the parts that stay on JR per input, including the added buffer on mixer inputs,
and stage 3 is rerun on the reduced set against gate C before anything else.

### NOT RUN by design

- Bench check of the TN contact, of LED and clip edges, and of crosstalk on a flat link.
- Extension of the TN change to jacks outside S3.

| Rev | Date | Change |
| --- | --- | --- |
| Addendum 9 | 2026-12-07 | DS-352: 100 kΩ term stands; TN to AGND proposed for the owner; clip pair to L07 and term T5; CLIP edge assumed with a bench item |

## Addendum 10 (DS-357, 2026-12-07): gate check 4 result, clip pairs on L07, standard exception for TN

All other terms of Addenda 4 to 9 stand. 5c waits for the FA branch and for the review and merge of the gate-4
study. Every board is an unvalidated draft; nothing is adopted; #318 stays HOLD.

### 5c: allocation

- Encode T5 and the extended DS-78 preference in `links_gate.py`:
  outermost signal on a link with tie classes goes to LED or CLIP first, then wiper, single logic line,
  analogue, precision last. A miss is listed, not an error.
- The allocator must produce a JR-K order by rule that passes T1 to T5 and gate check 4 at or under 1.0 for the
  unpatched (TN grounded) and 1 kΩ cases, at CLIP edges of 0.3 µs and 0.1 µs. The scratch scenario (both clip
  pairs on L07) is the reference; a different passing order is accepted and its differences are listed.
- No position is entered by hand. STOP if no rule-made order passes.
- L08 is not created.

### 5c: standard and bundles

1. `electrical-standard.json` `signals`: keep `jack_switch_contacts` "unused"; add an exception list with the
   22 S3 jack inputs, "TN to AGND", DS-356. If `check_standard.py` needs a schema change for the list, make it
   in the same commit with a test.
2. `high_impedance_input` notes, for the listed inputs: "Jack line crosses a flat link to K. Unpatched: held at
   AGND by TN. Patched from a source above about 1 kΩ: coupling exceeds the paper limit (10 kΩ 6.1, 25 kΩ 15.2
   on ASSUMED terms). Known limit; bench item open."
3. `release_gates`: add "WQP518MA tip-normal contact verified as normally closed to tip, from the part's own
   drawing or on a physical part, before any order".
4. Jack owner bundle: TN mapping stays UNSOURCED. The PJ398SM drawing may be named only as a related family.
   Search circuit-dev-resources for a WQP518MA drawing; if absent it goes on the owner's list.
5. `inputs.json`: TIE_INPUT victim cases (grounded 0.05 Ω ASSUMED, 1 kΩ gate, 10 kΩ and 25 kΩ reported), the
   retained OPA4197 and OPA4196 slew figures with their sources, CLIP edges ASSUMED.
6. Regenerate the standard's dependants and list every generated page that changes.

### 5c: schematic

- The jack cell of the 22 inputs gains TN to AGND through its specification owner. ERC 0 errors; the other
  158 jacks unchanged.

### Step 6 note

- Class 1 report counts the 22 TN pads connected to AGND on JR and names any that are not.

### For the owner (status, no card)

- The added cable L08 is no longer needed.
- Unused inputs are grounded and pass the check. An input fed from a high-impedance source, such as a passive
  attenuator, can pick up signals from neighbouring cable lines; this is recorded as a known limit.
- The jack's spare contact must be confirmed on a real part before anything is ordered.

### NOT RUN by design

- Bench checks: TN contact, LED and clip edges, crosstalk with a high-impedance source.
- TN change on jacks outside the 22.

| Rev | Date | Change |
| --- | --- | --- |
| Addendum 10 | 2026-12-07 | DS-357: rerun accepted; both clip pairs on L07; DS-78 preference extended; TN exception and release gate; high-impedance source limit recorded |

## FA brief amendment (DS-359, 2026-12-07): the link family switches at board projection

This amends Addendum 7 (FA stage 1b). All other terms stand. Every board is an unvalidated draft; nothing is
adopted; #318 stays HOLD.

### Replaced wording

Addendum 7, stage 1b, first bullet is replaced by:

- The link family is declared in `design/partition/link-family.json` (`family`: `fh12_flat_link`, decision
  DS-353). `project_boards.interface_family` and the board-definition writer of `partition35.py` read it and
  build links with `scripts/partition/flat_links.build()`. GH headers, GH reserves, the 196 K service
  apertures and their collars are not emitted for the affected joints.
- `partition.json` is not changed by FA. Its `harnesses` list is the crossing-net demand. No key is renamed.
- `connector_packing35.py` and the wire-harness analyses of `partition35.py` are not rewritten.

### Step 4b: register and status

1. `link-family.json` also holds `superseded_outputs`: one row per wire-harness output with `path`,
   `analysis`, `flat_link_record` (a tracked path) or `"NOT RUN for flat links"`, and `decision`.
   The list is built from the stage 0 consumer map and checked against a search for readers of the harness
   reports; a reader not in the list is a STOP.
2. Generators of `instrument-readiness.json`, the schematic status and the generated connector and board
   pages read the register. A registered result prints as:
   "SUPERSEDED (wire-harness family, DS-353): not a check of the current design", followed by the flat-link
   record or "NOT RUN for flat links".
3. Test: no status record reports a pass, a count or a margin taken from a registered output.
4. The registered report files keep their bytes. Their pinned hashes are not refreshed.

### Step 4c: flat-link counterpart of the gating check

- Rerun the link-electrical ground-current and contact-rating checks on FA's link record and cite the outputs
  in the register rows for return derating.
- STOP if they do not answer the question for every joint, or a result exceeds its limit.

### Gates added to stage 2

| Gate | Condition |
| --- | --- |
| FA8 demand | `partition.json` byte-equal to its pre-FA state |
| FA9 register | every wire-harness output is registered; no unregistered reader; test of item 3 passes |
| FA10 readiness | no pass rests on a registered output; each such item shows superseded with its counterpart or NOT RUN |
| FA11 return current | step 4c results within limits and cited |

### NOT RUN by design

- Flat-link replacements for the loom, mechanical and drawing analyses.
- Renaming `harnesses` or retiring the wire-harness generators (later cleanup under its own ruling).

| Rev | Date | Change |
| --- | --- | --- |
| Amendment | 2026-12-07 | DS-359: switch at board projection; register of superseded outputs; status generators read it; gates FA8 to FA11 |

## Addendum 11 (DS-381, 2026-12-11): steps 5b to 7 on the FA base, closing the FA open findings, and the E20 review package

Base: wt-a `81845861` (FA merged). This replaces the order of Addendum 4 and keeps its content where not
changed here. Cloud only. Every board is an unvalidated draft; nothing is adopted; #318 stays HOLD.
`design/grid/placements.lock.json` stays byte-equal (297300b0…8dbe8). KiCad 10.0.6 through
`scripts/kicad/run.sh` only; a missing oracle is a failure. Each task starts with
`bash scripts/checks/regen-all.sh` (tracked regeneration committed first) and `pnpm circuit:check`, and ends
with both again. No force push, no amend, fresh branch names, pushes and merges by the manager.

### Standing rules for every task

| Rule | Content |
| --- | --- |
| R1 truth | The tracked sources at `81845861` are the truth. The v8 target boards are no longer a reference. |
| R2 census | Each task ends with the fixed census against its own base: 0 unclassified rows (DS-374, DS-379). |
| R3 partition | `partition.json` Tier C stays byte-equal (DS-361, DS-363). Superseded wire-harness records keep their bytes. |
| R4 closing a finding | A row of `fa-open-findings.json` closes only when its own check shows 0, in a commit that names the row and the measured value. Rows are never edited by hand to close. |
| R5 re-site accepted without a ruling | New site passes: every panel-hardware screen 0 for the link; field margin 0.3 mm; slot web 2.0 mm, fillet r 0.5 mm (ASSUMED), copper to edge 0.5 mm; contacts and allocation unchanged; gate check 4 at or under 1.0 for the link; no lock row moves; every displaced part has a free position; distance at most 20 mm from the current position (ASSUMED). The passing site nearest the current one is taken. |
| R6 no passing site | That item only returns, with its best site and remaining conflict in millimetres (DS-239). Other work continues. |
| R7 stale records | A stale consumer is regenerated when its generator runs clean and changes only values with a listed cause. Otherwise it stays stale with cause and is listed in the E20 package. |
| R8 pins | Pins change only through their tools (`refresh_pins.py`, the c6 replay). Generated files are never hand-edited. |
| R9 unsourced facts | A needed component fact that is not in an owner bundle makes the check NOT RUN with a release gate. It is not a STOP and is never filled from memory. |

STOP in any task: a lock row would have to move or the lock differs; Tier C changes; ERC errors or a
cross-board netlist failure; gate check 4 over 1.0 on a ruled case; a hard allocation term (DS-77, DS-120,
T1 to T5) with no rule-made order; a power, post or return figure over its DS-360 limit; a result that
contradicts an owner decision (DS-344, DS-348, DS-353 to DS-356).

### Order and worktrees

| Wave | wt-b (K, JR, partition, links) | wt-c (desk, JL, P, package) |
| --- | --- | --- |
| 1 | T2: 5c | T1: site plan (desk and scratch) |
| 2 | T3: 5b definitions (after T1 is merged) | T4: JL and P front re-sites |
| 3 | T5: 5d K and JR re-seat (after T4 is merged) | T6: mechanics, joint design, finger access |
| 4 | T7: 5e, stale consumers, gate equals record | (review of T5) |
| 5 | T8: step 6, JR routing | T9: step 7, K fan-out and remainder |
| 6 | | T10: E20 review package |

wt-b merges to wt-a once, after T5 passes its gates; T2 and T3 leave K in a pinned intermediate state and are
not merged alone. wt-c tasks merge one by one. After every merge: `regen-all.sh`, and conflicts in generated
files are regenerated, not hand-merged. Link rebinds (the c6 source and the gate options) are edited only in
wt-b. T8 and T9 both go through the heavy guard, which queues them.

### T1: site plan (wt-c, no tracked board or definition changes)

One record, `scripts/stack/studies/a11_site_plan/site-plan.json`, with a row per item: current position, new
position, checks passed, parts displaced.

| Item | Method | Closing rule |
| --- | --- | --- |
| JL-K-JL-L03 | start from about 0.8 mm in -x (DS-369, DS-371) | R5 |
| JL-K-JL-L07 | site search on the JL rear face; start from about 12.7 mm in -x, 16.1 mm in +x, or a quarter turn (DS-370) | R5 |
| JL-K-JL-L08 | start from about 4.3 mm in -x (DS-371) | R5 |
| P-K-P-L06.01.01 | back to the earlier gate record, 1.4 mm in -y | R5 |
| Four sleeves | ST-03 and ST-08 on the cut K; candidates (159, 38), a site near the cut-out corner, and the ruled SLV-U2, SLV-L1, SLV-L2 | Accepted set: on K and front-board material; passes the `fixings.py` edge rule (3.80 mm) and the panel-side test of DS-73; meets the ST-03 and ST-08 criteria as written in their tracked sources; at most four sleeves. Otherwise the table returns for a ruling. |
| P posts +12V, -12V, +5V, AGND1 | TAB-POWER: P lands to y 175, on the K axis | Both lands on one axis within 0.05 mm |
| JR posts (ST-04 item 4) | read the ST-04 ruling; apply its value if its reason still holds on the FA boards | If the reason is gone, the row closes as "re-site withdrawn" with the measurement; the record's 227.5 is corrected through its generator |
| P-AGND2, P-AGND3 (ST-04 item 6) | AGND2 to (98.5, 175); AGND3 at the free site nearest x 110 | P main-return and spreading figures at or under their limits, old and new reported |
| Front-field and latch-band cases | count per board and per link from `list_physical` | Input to T4 and T5 |

Also in T1: search the FH12 owner bundle and circuit-dev-resources for an actuator access drawing. If none,
finger access is UNSOURCED (R9).

Gate S: every row has a passing site or is returned under R6; no lock row among displaced parts.

### T2: 5c (wt-b)

As Addenda 4, 5, 8 and 10, on the FA base.

1. Crossing kinds in `io_partition60.crossing_kind`: `panel_tie_input` 22, `panel_tie_output` 15,
   `panel_tie_clip_pair` 4 nets, `panel_tie_led_pair` 34 nets (way B, DS-348), the SUB kind unchanged at 4.
2. `design/partition/k-block-relocation.json`: the S3 set (M4A, M4B, E5, E6, E3, W1; 357 parts).
3. `inputs.json`: tie classes, TIE_INPUT victim cases, CLIP edges, retained slew figures (Addendum 10 item 5).
4. `links_gate.py`: T1 to T5 and the extended DS-78 preference. No position by hand. L08 is not created.
5. `electrical-standard.json`: the `magnitude_indicator` exception (DS-348), the `jack_switch_contacts`
   exception list for the 22 inputs (DS-356), the `high_impedance_input` note, the release gate on the WQP518MA
   TN contact. Dependants regenerated; changed pages listed.
6. Jack cell: TN to AGND for the 22 inputs through its specification owner; the other jacks unchanged.

Gates: `--require-cut` exits 0 with exactly the ruled ties; ERC 0; gate check 4 at or under 1.0 (TN grounded
and 1 kΩ, CLIP edges 0.3 and 0.1 µs); allocation hard terms 0; baseline link ids unchanged.
Allowed intermediate state: the 357 parts sit at staging on K, count pinned by a test, until T5.

### T3: 5b definitions (wt-b, after T1)

1. `partition-input.json` `boards.K`: the 61 slots and the L05 notch from the link gate, sleeve holes and post
   lands from the site plan. `boards.P` and `boards.JL`/`JR`: holes and lands from the site plan.
2. The c6 source is rebound for the four re-sited links through the replay tool (DS-369 (c)).
3. Slots become placer keep-outs grown by 0.5 mm. No part is moved in T3.

Gates: G1, G2, G5, G6 of Addendum 3. G3 and G4 move to T5.
Allowed intermediate state: parts standing on slots, equal to the pinned slot list of `list_physical`.
STOP: a part on a slot that is not in that list; a slot failing the web or edge rule.

### T4: JL and P front re-sites (wt-c, parallel to T3)

- Pose files `design/partition/retained-placement/JL.json` and `P.json`: the re-sited FH12 connectors, the P
  post lands, and parts displaced by them or standing in a front field.
- P zones: the POWER-* reservations follow their lands.
- The JL fan-out check of the earlier JL chain is rerun as a study; unescaped lands and incomplete bypass
  pairs are listed.

Gates: all panel-hardware screens 0 on JL and P; DRC parity of copper-independent types at or better than the
T4 base; ERC 0; after merge with T3, front positions equal the gate's c6 source.

### T5: 5d K and JR re-seat (wt-b, after T4 is merged)

One re-seat per board.

- K, by `k_block_poses.py` into the K pose file: parts off the slots and latch bands; the ten trimmers with
  calibration access checked against the trimmer relocation plan; the 357 S3 parts with C1 3.0 mm and C2
  5.0 mm on the same face; the O2 and O4 SUB-pair windows kept free so `generate.py` completes; an
  actuator-side strip of connector length by 2.0 mm (ASSUMED) kept clear at every FH12 as a placer rule.
- JR, by the promoted re-seat script: the remaining JR parts; the L07/L08-type front cases on JR if any.
- Retained copper on nets of moved parts is removed by the tracked step; counts reported. No copper is added.

Gates: K1 (Addendum 2); G3 and G4; DRC 0 errors and parity 0 on K and JR; all 173 `list_physical` rows and
the 10 link rows at 0; a second run is a fixed point.
Closing rules: a part with no site under the caps is listed as unseated (target 0, at most 3 to continue,
each a named blocking item); a trimmer without access is reported with its best site (DS-380).

### T6: mechanics, joint design, finger access (wt-c, after T3 is merged)

- ST-03 and ST-08 rerun on the applied holes; `fixing-sites.json` back to DONE or the difference listed.
- `joint-design.json` re-evaluated on the applied lands, then its pins refreshed (DS-362 (3)); the
  `test_power_posts` register row closes.
- Finger access: checked if T1 found a drawing; otherwise NOT RUN with a release gate.

Gates: the 4 sleeve rows and 10 power-post rows at 0; no figure over a DS-360 limit.

### T7: 5e and closing (wt-b)

- Hand-kept expectations updated with old value, new value and reason.
- `links_gate` regenerates on the boards and equals its record: 0 screen rows, 0 physical cases (DS-378).
- FA7 consumers handled under R7; `stack-candidate.json` must regenerate.
- `fa-open-findings.json`: every row closed under R4, or the file lists what remains with cause.

### T8 and T9: steps 6 and 7 (study routing; copper stays in study folders)

| Task | Gate |
| --- | --- |
| T8 JR | J1: at most 150 open edges (ASSUMED); DRC 0 errors; parity 0; class 1 report counts the 22 TN pads on AGND |
| T9 K | K2: FH12 lands and bypass pairs complete in classes 1 to 6, each shortfall a named blocking item (at most 3 to continue). K3: first measured open-edge figure for K, ruled when seen |

A missed J1 or K2 is a listed result that goes into the package; it does not stop T10.

### T10: E20 owner-review package (wt-c)

Folder `circuit/orchestration/campaigns/osc-stack-20261114/e20-review/`. Prepared, not sent, not deployed.

| May contain | Must not contain |
| --- | --- |
| Status page: what is drafted, what is open, model and tool versions | Gerber, drill, placement or panel files |
| Schematic and board views as PDF or SVG marked "DRAFT, NOT FOR FABRICATION" | A BOM in an order format, order forms, quotes, supplier contact |
| ERC, DRC, parity and gate tables with commit and oracle version | Any wording "validated", "qualified", "released" or "order-ready" |
| Open routing figures (J1, K2, K3) | Site deployment or Cloudflare access |
| Remaining findings, assumptions, NOT RUN list, release gates, bench items | |
| Owner decisions taken and the questions still open, as plain-text cards | |

Gate E: FA open findings 0, or each remaining row listed with cause on the first page; census 0 unclassified
at the package commit; `regen-all.sh --check` and `pnpm circuit:check` pass; lock byte-equal; an independent
review of the package text against the tracked records.

### NOT RUN by design

- Fabrication outputs, orders, quotes, supplier contact, site deployment.
- Bench checks: WQP518MA TN contact, LED and clip edges, crosstalk with a high-impedance source, 2MS3 contact map.
- CLT and TW all-contacts derating, FFC cable drawings, FH12 actuator access, router tool diameter: unsourced.
- Promotion of the routing chain to tracked scripts; routed copper on K and JR in tracked boards.

| Rev | Date | Change |
| --- | --- | --- |
| Addendum 11 | 2026-12-11 | DS-381: ordered tasks T1 to T10 on the FA base; standing rules R1 to R9; slots and K re-seat joined; closing rules for every FA open finding; E20 review package contents and gate E |

Manager note (2026-12-11): the SW201/SW401 owner card was answered under DS-365. The CI "Native DRC gate (osc-jack-right)" fails at 81845861 with 14 items_not_allowed in the JR `future-output-protection` keep-outs; its fix is handled before T2 as a separate item and recorded in its own DS row.

### Amendment (DS-382, 2026-12-11)

- R10: before any merge into wt-a, every required CI job is run locally or on the branch and passes; where a CI gate requires 0 errors, the task gate is the same command and threshold (`scripts/pcbgen/summarize.py`: errors 0, parity 0). Parity with a target is not enough.
- T4: the JL gate is the JL CI gate.
- T5: the GH header envelopes still subtracted from the JL and JR protection reserves are a listed follow-up.
- The JR CI repair is a separate fix before T2 (cut of `future-output-protection` around the FH12 link fields; links do not move).
