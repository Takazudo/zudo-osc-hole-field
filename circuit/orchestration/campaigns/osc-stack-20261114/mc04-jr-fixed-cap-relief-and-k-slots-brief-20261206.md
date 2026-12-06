# MC-04 JR fixed-cap relief trial and K slot census (DS-339)

Revision 1, 2026-12-06. Design authority DS-03. Cloud only. Replaces steps 2 to 5 of the DS-338 plan; its
gates stand.

## Goal

A. Measure whether JR completes when only bypass capacitors and sensitive nodes keep a fixed distance cap and
   every other part may move within its block, including pour and unassigned area.
B. Establish, at the desk, how K's 62 link slots enter K's outline.

Every board is an unvalidated draft; scratch boards are not candidates. Nothing is adopted. #318 stays HOLD.
`design/grid/placements.lock.json` stays byte-equal (297300b0…8dbe8); locked panel hardware and FH12 connectors
do not move. KiCad 10.0.6 through `scripts/kicad/run.sh` only; a missing oracle is a failure. Heavy runs through
`heavy-guard.sh`. `pnpm circuit:check` before and after. No outward actions. Pushes by the manager.

## Part A: JR (worktree wt-a, folder `scripts/stack/studies/jr_relief_cap/`, scripts copied from `jr_relief_guard/` by edit table)

| # | Step | Stop rule or gate |
| --- | --- | --- |
| A0 | Desk. Write `placement-distance-rule.json`: C1 (M1 pairs, 3.0 mm, same face), C2 (M2 pads, 5.0 mm, same face), C3 built from the schematic specification and component owner bundles (5.0 mm ASSUMED unless a bundle gives a figure). Each row has pair, cap, source. List pairs over their cap on the base. Measure unassigned area on JR. | STOP if C3 cannot be built from the specification; report what is missing |
| A1 | Fix the seat search: widen the STRtree query by the 1e-4 mm touch tolerance. Rerun R0 (old guard). | Equal to level 2 of `1d8e7f4b`, or every difference listed and traced to the fix; else STOP |
| A2 | Level search with the new rule (run C): capped pairs within their cap, over-cap pairs not growing, other parts free in their instance's regions and unassigned area. Reserve rings as before. | STOP if a fixed part moves or a part enters another instance's region |
| A3 | Geometry on the scratch board: native DRC with zones refilled, no new error (courtyards included), parity 0. Report every capped pair's distance, pour area lost per face, pour islands, stitching vias removed, M3 before and after. | A new DRC error is a STOP; no hand repair |
| A4 | Trial, classes 1 to 6. Report unsited signal pins against 229, and the hand trial's failed QFN pad 15/16 and SOIC pins by name. | DRC error or parity after a class is a STOP |
| A5 | Gate A: at most 150 unsited signal pins. | Over the gate: report and end part A |
| A6 | Classes 7 to 9 and the swap pass (refilled basis, standard vias), 6 h run budget. Report open edges against 282 and the sort. | DRC error or parity is a STOP |
| A7 | Gate B: at most 140 open edges. | Result either way; no generator change in this brief |

Edit classes: board data, correctness, defect fix (DS-339), ruled method change (DS-339). "Other" empty, else STOP.
Run C once; a second run under the DS-287 terms only if the budget allows.

## Part B: K slots (desk, in parallel; folder `scripts/stack/studies/k_link_slots/`)

| # | Step | Stop rule |
| --- | --- | --- |
| B0 | Read the 62 slots from `link-gate.json`: position, size, link. Confirm they match the FH12 variant's K connector positions (`v8r2`/`mnta` K copies). | STOP if the record and the variant disagree; list the links |
| B1 | Census per slot against the K candidate: parts and courtyards inside, zones and planes cut, mounting holes, edge distance, fabricator slot width rule from the capture. | Listed result |
| B2 | Name the generator and specification file that own K's outline and state the edit needed. Do not make it. | Returns for a ruling before any edit |

Part B uses existing oracle extracts where they exist; one light oracle read of K's Edge.Cuts is allowed.

## NOT RUN by design

- Any change to `scripts/pcbgen/place.py`, tracked boards, definitions or generated pages.
- K routing; JL beyond its fan-out check; K outline edit.
- Electrical checks beyond the distance caps: loop area, stability, crosstalk.
- Freerouting, the 0.45/0.20 mm via, layer changes, hand copper.
- Any order, quote or fabrication file.

README headings state the verdict; end with a NOT RUN list with reasons.

## Revision log

| Rev | Date | Change |
| --- | --- | --- |
| 1 | 2026-12-06 | First issue (DS-339) |

## Addendum 1 (DS-340, 2026-12-06): cap rows after A0, and K slot preparation

All other terms of Revision 1 stand. Every board stays an unvalidated draft; nothing is adopted; #318 stays HOLD.

### Part A: rule file and restart

`placement-distance-rule.json` holds one limit per row:

| Row group | Limit | Face |
| --- | --- | --- |
| C1, base at or under 3.0 mm (189) | 3.0 mm | same face |
| C1, base over 3.0 mm (5) | base distance | as on base |
| C2, base at or under 5.0 mm (71) | 5.0 mm | same face |
| C2, base over 5.0 mm, same face (45) | base + 1.0 mm (ASSUMED) | same face |
| C2, base over 5.0 mm, other face (40) | base + 1.0 mm (ASSUMED) | either |
| C3 (41) | none; reported | free |

- A1 is accepted. Resume at A2 with this file. Steps A2 to A7 and gates A (150) and B (140) are unchanged.
- A2 also reports seats rejected by each row group, and parts without a seat with the courtyard area and count.
- A3 also reports every C3 row's distance before and after, and unassigned area used against 770 mm² (F) and
  1,142 mm² (B).
- STOP if a row count differs from the table; report the count found.

### Part B: slot preparation (wt-b, unmerged; no heavy run)

| # | Step | Stop rule |
| --- | --- | --- |
| B3 | Slot geometry: 62 slots with full round ends r 0.75 mm (ASSUMED). Check straight length against cable width + 1.0 mm (ASSUMED); lengthen where short and recheck web (2.0 mm) and copper. `JL-K-JL-L05` becomes a notch into the DS-256 cut-out. | A lengthened slot under 2.0 mm web or meeting a part returns for a ruling |
| B4 | Add a slot field to the definition format, checks in `scripts/pcbgen/definition.py` (outline, web, holes, keep-outs with a listed-exception term) and drawing in `sync.py`. Existing definitions must load and regenerate byte-identical. | Any tracked generated output changes: STOP |
| B5 | Test on a scratch copy of `osc-core.json` carrying the DS-256 cut-out, the candidate's hole set and the 62 slots, with the nine keep-out cuts as listed exceptions. Report reserved keep-out area lost in mm². | Check failures are listed, not waived |
| B6 | Apply the slots to a scratch copy of the K candidate; native DRC on the oracle; report K area lost and Edge.Cuts loops (62 less the notch). | DRC error is a listed result |

- Tracked `design/boards/osc-core.json`, tracked K boards and the preview are not changed here. They change with
  the DS-256 adoption, by a separate brief.
- Add to the owner's fabricator question list: router tool diameter for inside corners and slot ends.

### NOT RUN by design

- K routing, K placement changes, link re-siting.
- Merge of the slot format into wt-a.
- C3 list for K.

| Rev | Date | Change |
| --- | --- | --- |
| Addendum 1 | 2026-12-06 | DS-340: C3 report-only; over-cap limits; slot geometry and preparation steps B3 to B6 |

## Addendum 2 (DS-341, 2026-12-06): no seat window; via-in-pad measurement

All other terms of Revision 1 and addendum 1 stand. Cloud only. Every board is a scratch draft; nothing is
adopted; #318 stays HOLD.

### Rule changes

- Remove the seat window (region box + 5.0 mm). Seats: any region of the part's instance, shared area included,
  and unassigned area. Report each move over 10 mm.
- Keep C1, C2 and C3 as in addendum 1. Other-face under-cap rows count as over-cap, other face.
- New in-pad rung (class "ruled method change", DS-341), last in the class 6 ladder for a Default signal pin with
  no other site: one standard 0.6/0.3 mm via with its hole wholly inside the pin's own pad (ASSUMED term). The via
  must pass every clearance check on every layer, the exact filter included. Not on FH12 lands, through-hole pads
  or locked hardware.

### Steps

| # | Step | Stop rule or gate |
| --- | --- | --- |
| C1 | Desk census on the base and run C boards: for each unsited pin, whether an in-pad via is legal at 0.6/0.3 mm and at 0.45/0.20 mm, by part type and pad size. | Listed result |
| C2 | Base board, classes 1 to 6 with the in-pad rung. Report unsited signal pins against 229 and in-pad vias by part type. | DRC error or parity after a class is a STOP |
| C3 | Run D: level search without the window, then A3 checks. Report unassigned area used against 770 / 1,142 mm² and seats rejected per row group. | New DRC error, fixed part moved: STOP |
| C4 | Run D board, classes 1 to 6 with the in-pad rung. | As C2 |
| C5 | Gate A on the better of C2 and C4: at most 150 unsited signal pins. | Over the gate: report and end |
| C6 | Classes 7 to 9 and the swap pass, 6 h budget; gate B: at most 140 open edges against 282. | DRC error or parity is a STOP |

- The 0.45/0.20 mm via is counted in C1 only. It is not routed.
- The README separates the gain of the in-pad rung (C2 against 229) from the gain of placement (C4 against C2).

### NOT RUN by design

- Cost or quote for via-in-pad; any fabricator contact.
- Assembly effect of vias in pads (solder, fill and cap quality).
- JL, K, generator changes, tracked boards.

| Rev | Date | Change |
| --- | --- | --- |
| Addendum 2 | 2026-12-06 | DS-341: window removed; in-pad rung; steps C1 to C6 |
