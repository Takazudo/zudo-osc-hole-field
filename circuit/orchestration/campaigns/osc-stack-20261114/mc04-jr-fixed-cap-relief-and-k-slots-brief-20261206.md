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
