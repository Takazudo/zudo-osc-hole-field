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
