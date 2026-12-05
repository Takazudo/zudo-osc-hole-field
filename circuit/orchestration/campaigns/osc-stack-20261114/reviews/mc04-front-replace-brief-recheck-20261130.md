# Focused re-check: front-board re-placement brief, Revision 2 (DS-272)

- Reviewed: `mc04-front-replace-brief-20261130.md` Revision 2 and the DS-272 row of `decisions.md`, at `8ff2f766`
  on `local/cloud-engineering-20261127`.
- Earlier review: `mc04-front-replace-brief-review-20261130.md` (commit `30940610`, ten findings).
- Reviewer: independent reviewer (subagent), 2026-11-30. Read only; no run was made and no board was changed.
- Status of everything reviewed: unvalidated draft. The reviewer does not decide adoption.

## Verdict: all ten findings are closed; one new defect remains (N1), so not yet a plain ACCEPT

Revision 2 can be executed once the front-face usable area includes the 1.0 mm clearance it requires elsewhere.
That is a one-line change. Four LOW notes follow; none blocks the brief.

## All ten earlier findings are closed

| # | Finding | Revision 2 | State |
| --- | --- | --- | --- |
| 1 | No recorded height for 87 % of parts | Height bases A to E, the front-today rule, and an adoption gate for classes C (unregistered), D and E | closed |
| 2 | Screen ignored the face rule; usable area undefined | Per-face screen, one usable-area definition, STOP above 0.90 on either face, need defined as courtyards times 1.05 without bands | closed, but see N1 |
| 3 | M3 had no definition or tool | Parts, nets, distance and threshold defined; reported goal of 50 %; the executor adds the measure | closed |
| 4 | Link-zone rule named no face | Rear-face courtyards plus through-hole pads and leads; a front-face part opposite a connector is allowed | closed |
| 5 | Reserves missing; GH headers unruled | Reserves named by id; GH headers kept with the reason; the screen also reports figures with each released | closed |
| 6 | STOP list short; no miss outcome | Overlap, reservation hit, face above 1.00, parity, unplaced part and hand-placed IC added; miss outcome, JL/JR independence and M1 limits of 4 and 3 pairs stated | closed |
| 7 | Sites assumed final before net allocation | Order change named in Scope; re-run triggers recorded | closed |
| 8 | No reusable placer; first plan unassigned | New placer in the study folder; `Block` field as function; INTERFACES rule; first plan drafted by the executor and checked by the design authority | closed |
| 9 | CLAUDE.md steps and the radial-search ban | `regen-all.sh`, `pnpm circuit:check` and the ban added | closed |
| 10 | Hashes, M2 gate, fill definition, re-runs | Four hashes quoted; M2 gate explained; fill uses the screen's definition; earlier runs reproduced once at the end | closed |

Verified against the repository:

- The four quoted hashes match the working tree and the K run 2h board. The Revision 1 hash in the revision log
  matches the file at `912e3267`.
- Every reserve id named exists in `partition.json` on the stated sides, for JL and JR.
- `evidence.json` has `heights.<part number>.max_mm`; only GRM188R71H104KA93D carries `registered: false`.
- Counts quoted (LEDs 43 and 59, `Block` values 20 and 19, M1 pairs 208 and 194, M2 baselines) match the extracts.

## New defect

### N1. MEDIUM: the front usable area leaves out the 1.0 mm clearance that the face rule requires

- The face rule keeps every front-face part at least 1.0 mm clear of the courtyard of every locked front-face
  part. Step 2 of the usable-area definition removes "fixed part courtyards" only.
- My count of the front face by the brief's definition (outline inset 0.30 mm, fixed courtyards, through-hole pad
  boxes, front reserves, 2.0 mm strips removed on a 0.25 mm grid):

  | Board | Courtyards only, as written | Courtyards grown by 1.0 mm |
  | --- | --- | --- |
  | JL | 10,254 mm² | 6,877 mm² |
  | JR | 7,693 mm² | 5,149 mm² |

- As written, the front usable area is overstated by about 49 % on both boards. The split would send parts to a
  front face that cannot hold them, the screen could pass at 0.90 on a figure the placer cannot reach, and the
  acceptance fill would use the same figure.
- Change: in step 2, grow locked front-face courtyards by 1.0 mm on the front face. The figures are indicative;
  my pad boxes are 2.4 mm squares, not the exact pads grown by 0.20 mm.

## The four points you asked me to look at closely

### Height class D is acceptable as a study assumption, with two notes

- It is labelled ASSUMED, records no figure as a component fact, and is closed by an adoption gate. It writes
  nothing to an owner bundle, so it does not breach the `circuit/WORKFLOW.md` rule against borrowing values from
  a family datasheet or memory. That holds only while the study record lists class D as an assumption and never
  as a height.
- Every movable SMD part on JL and JR falls in class A to D; class E is empty on these boards.

  | Class | JL | JR | On the front today (JL / JR) |
  | --- | --- | --- | --- |
  | A | 55 | 43 | 33 / 24 |
  | B | 75 | 55 | 24 / 24 |
  | C, registered | 317 | 333 | 96 / 115 |
  | C, unregistered (GRM188R71H104KA93D) | 208 | 194 | 80 / 72 |
  | D | 242 | 223 | 69 / 88 |

  Class D holds 465 parts: RC1210FR-07499RL 164, the 189 resistors with no part number, OPA4196IDR 61, LM393BIDR
  20, OPA4197IPWR 16, BAV199,215 9 and OPA4197IDR 6.
- Note L1 (LOW): "1210 chip" as a class also covers 1210 capacitors, whose bodies can approach 3.0 mm. The only
  1210 part on these boards is a resistor. Narrow the entry to "1210 chip resistor", or keep it and say so.
- Note L2 (LOW): the adoption gate asks for a recorded maximum per part number. The 189 unbound resistors have no
  part number, so the gate should also name binding their identity.

### The per-face usable-area definition is usable after N1, with one wording note

- Note L3 (LOW): "remove every remaining strip narrower than 2.0 mm" can be read two ways. State the operation,
  for example a morphological opening with a 2.0 mm square, and that obstacles are rounded outward on the grid.
  In my count the opening removes only 2 to 5 % of the front area, so the choice is not critical.
- The split minimises the higher face fill part by part. The face rule keeps an IC's bypass parts on its face, and
  M1 and M2 are measured on one face. A split by IC block would be closer to what the placer can do. The screen
  is a lower bound either way; say so in the report.
- Through-hole pad boxes are grown by 0.20 mm here; DS-245 (1) used pins plus 0.30 mm on K. Either is workable.
  The placer should use the same figure as the screen.

### The M3 definition is executable

- Parts, nets, distance, threshold, goal and status are all stated, and today's figure is reported with the same
  tool. It is a reported goal and no longer conflicts with block cohesion as a gate.
- Note L4 (LOW): say that a part with several qualifying pads takes its smallest distance, and name the supply
  and ground nets left out (the metrics tool already separates rails and ground).

### The STOP list is complete against DS-245 and DS-264

- Every DS-245 STOP is present, either in the STOP list or as an acceptance item with a stated outcome (the four
  hashes, links, footprint count).
- Exceeding the six permitted edge overlaps is not listed as a STOP. The Method section forbids it, which is
  enough; no change needed.
- "Any part unplaced after three rounds (an IC then gets a hand placement)" reads as STOP first, then a hand
  placement by the design authority under DS-264 (2). That is consistent.

## No new conflict with DS-239, DS-245, DS-248, DS-264 or CLAUDE.md

The order change against DS-248 (e) is now recorded with triggers. The six-IC edge-overlap cap is stricter than
DS-245 (4)'s fifteen. Keeping the GH headers follows rule 3 (the schematic is the source).

## Remaining findings

| Id | Severity | Change |
| --- | --- | --- |
| N1 | MEDIUM | Grow locked front-face courtyards by 1.0 mm in the usable-area definition |
| L1 | LOW | Narrow "1210 chip" to the resistor, or state that capacitors are included |
| L2 | LOW | Add identity binding of the 189 unbound resistors to the adoption gate |
| L3 | LOW | State the strip-removal operation and the grid rounding |
| L4 | LOW | M3: smallest distance over a part's qualifying pads; name the excluded nets |

With N1 applied the brief is ACCEPT. The LOW notes can be applied in the same edit or left to the executor's
record.

## NOT RUN

| Item | Reason |
| --- | --- |
| The step 0 screen | Read-only re-check; the area figures are my own indicative counts. |
| Any placer, DRC or link-check run | Not part of a brief re-check. |
| The rear usable area by the new definition | Not needed for the findings; the rear has no clearance rule beyond the link zones. |
