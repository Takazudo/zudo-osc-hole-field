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
