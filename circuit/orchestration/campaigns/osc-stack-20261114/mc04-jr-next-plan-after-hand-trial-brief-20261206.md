# MC-04 JR next plan after the hand-routing trial (DS-338)

Revision 1, 2026-12-06. Design authority DS-03. Decision brief; each step gets its own executor brief or addendum.

## Goal

Find out, with measured figures, whether JR can be completed on the present boards by moving parts inside their
regions with a looser bypass and node distance rule. If not, give the owner the figures for a board split or
area change. Then assemble the E20 owner-review package from results as they are.

Every board is an unvalidated draft. Scratch boards are not candidates. Nothing is adopted. #318 stays HOLD.
`design/grid/placements.lock.json` stays byte-equal (297300b0…8dbe8); no locked panel hardware moves. No outward
actions. Pushes by the manager only.

## Ordered steps

| # | Step | Where | Stop rule | Expected cost |
| --- | --- | --- | --- | --- |
| 1 | Record the pinned-oracle DRC of the hand-trial batch 9 board in `jr_hand_trial/`; label the folder as evidence only | cloud (running) | errors or a missing oracle are recorded as a failure; no repair of the board | minutes of desk work |
| 2 | Resume `jr_relief_guard` at stage 2: geometry, guards and native DRC on the R1 and R3 scratch boards | cloud, heavy slot | a fixed part moves, a met flag is lost, a new DRC error | about 1 h |
| 3 | Stage 3 trial, classes 1 to 6, on R1 and R3; report unsited signal pins against 229 and the hand trial's failed QFN pad 15/16 and SOIC pins by name | cloud, heavy slot | DRC error or parity after a class stops that run | about 2 h |
| 4 | Gate A: continue only if R3 or R1 has at most 150 unsited signal pins (ASSUMED threshold, about two thirds of 229) | desk | below the gate: go to step 7 | none |
| 5 | Classes 7 to 9 and the swap pass (refilled basis, standard vias) on the better scratch board; report open edges against 282 and the 6b sort | cloud, heavy slot | DRC error or parity; 6 h run budget | up to 6 h |
| 6 | Gate B: at most 140 open edges (ASSUMED, half of 282) means the relief works; write a brief to carry the rule into the placement generator and to test it on JL and K. More than 140 goes to step 7 | desk | none | none |
| 7 | Owner card on board split or area (DS-336 option 2), with the figures of steps 3 and 5 and the hand trial | desk, then owner | none; the owner decides | desk |
| 8 | E20 owner-review package: per board, what is drawn, what is open and why; JR 282 (routers), 275 (small via, not adopted), 247 (hand trial, not kept), relief figures; JL blocking items; K not routed; fabricator questions; the NOT RUN list | desk | no claim beyond the records; no fabrication files | desk |

Steps 2, 3 and 5 queue behind the JL fan-out check on the shared heavy slot. Step 8 can be drafted in parallel
and filled as results arrive.

## Owner Mac

No further hand routing is asked of the owner. The Mac is not used as a check: every DRC and parity figure in the
package comes from the pinned oracle.

## Not taken

- A Freerouting pass with the 36 hand routes locked (0 closed in three attempts, DS-336).
- A layer-stack change (most open edges lack a via site, not a channel; the stack is an owner decision).
- The 0.45/0.20 mm via (not adopted, DS-336).
- Hand copper in the tracked JR board.

## Stays NOT RUN

- Routing of K; JL beyond its fan-out check.
- Parity on the hand-trial board from the Mac runs.
- Any electrical check beyond the M1, M2 and M3 distance terms.
- KiCad DRC epsilon query.
- Fabricator answers on 2 oz rules; any order, quote or fabrication file.

## Revision log

| Rev | Date | Change |
| --- | --- | --- |
| 1 | 2026-12-06 | First issue (DS-338) |
