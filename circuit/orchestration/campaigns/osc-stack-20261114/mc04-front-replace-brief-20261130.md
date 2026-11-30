# Front-board re-placement around the FH12 sites (DS-271), Revision 3

Status: brief, Revision 3 after the independent brief review (ACCEPT WITH CHANGES, 30940610) and its focused re-check (c3ee8b5d). Unvalidated draft; nothing adopted; #318 stays HOLD. All limits are ASSUMED.

Author: DS-03 design authority. Recorded by the manager.

## Scope

- Re-place JL first, then JR. This is a new study folder working on copies, and its switch is off by default.
- P is not touched. It stays the DS-270 candidate, with C122/U102 at 5.31 mm recorded.
- The JL and JR eviction outputs of DS-269 and DS-270 are evidence only. They are not candidates.
- Order change against DS-248 (e): this re-placement runs before the net allocation. See "Triggers for a re-run".

## Before and after

- Start with `bash scripts/checks/regen-all.sh` and commit any tracked regeneration before task edits.
- Run `pnpm circuit:check` before and after.
- Run KiCad 10.0.6 only through `scripts/kicad/run.sh`.
- Write nothing under `design/`, `boards/` or `footprints/`.

## Fixed inputs

| Input | SHA-256 |
| --- | --- |
| `design/grid/placements.lock.json` | `297300b067fd646624b9e501791163fa2d60702862b61568753bf92e5b88dbe8` |
| `design/stack/geometry/links/link-gate.json` | `793b7f1962a1c14855b11a36cba57f7544f20ac7c889b3d2e3135ab96be54c9d` |
| `scripts/stack/studies/mc04_k_replace/link-resite-run2e.json` | `1bdd7248387c2bc2a4a424bb2ddad0e0b17fbe54b44e3b7b187a16d052269519` |
| K run 2h board (`k-candidate.kicad_pcb`) | `c12c16161c26b7686b1bbc8baa32d5262c3a9cdd795ce68ebf8bf7b015e3f21f` |

Fixed on each board:

- Every locked part. This includes the jacks, the panel LEDs (43 on JL, 59 on JR), the load-wire terminals and the GH headers.
- Every through-hole part, the test points, the outline and the holes.
- The link sites and slots from `link-gate.json` and `link-resite-run2e.json`.
- The `partition.json` reserves on their stated sides: `future-output-protection`, `seam-rear-carrier`, `seam-front-lip`, `UNSELECTED-BULK-1` to `-3` and `POWER-JL-1` to `-6` (JR: `POWER-JR-1` to `-6`).

**GH headers.** They are locked rear-face parts with no mate on K run 2h. They stay as fixed obstacles here, because removing them changes the schematic and the footprint count. That belongs to the FH12 source task.

## Step 0: screen before any placer work

**Need.** The sum of courtyard areas times 1.05 (DS-245 need plus 5 %). Decoupling bands are not counted.

**Usable free area, per face.** One definition, used for the screen and for the acceptance fill:

1. Start from the outline inset by 0.30 mm.
2. Remove every fixed obstacle on that face: fixed part courtyards (on the front face, locked front-face courtyards grown by 1.0 mm, matching the face rule), through-hole pad boxes grown by 0.20 mm, link bodies with their latch margins and hard tail zones (rear face), reserves and holes.
3. Rasterise the result on a 0.25 mm grid (a cell counts when wholly free) and apply a morphological opening with a 2.0 mm square; what the opening removes is not usable.

**Split.** Assign each movable part to a face under the face rule below, so that the higher of the two face fills is as low as possible. Bypass parts follow their IC's face, so a part-by-part split is a lower bound; the report says so.

**Report, per board:**

- rear fill and front fill for that split;
- rear fill if every part without a height basis of class A to C goes to the rear;
- the same figures with the GH header courtyards released;
- the same figures with `future-output-protection` released.

**STOP** if either face is above 0.90 for the best split. If the board passes only with the GH headers or the reserve released, say so; the brief then returns to the design authority.

## Faces

- The rear is preferred for ICs. An IC's bypass parts stand on the IC's face.
- The front may take an SMD part whose height is 3.0 mm or less on one of the bases below. It stands at least 1.0 mm clear of the courtyard of every locked front-face part, LEDs included.
- A part on the front face today may stay on the front, whatever its height basis.
- Through-hole parts keep their face. JL and JR carry no trimmers and no pots.
- The recorded planes give 8.0 mm between the board face (z −10) and the panel rear (z −2) on both JL and JR. This is a recorded plane, not a measured value.

**Height basis, in this order:**

| Class | Basis | Counts as |
| --- | --- | --- |
| A | Owner bundle, maximum height recorded | SOURCED |
| B | Owner bundle, nominal and tolerance | nominal plus tolerance |
| C | `scripts/stack/studies/mc04_c3_latch_heights/evidence.json`, `max_mm` | study evidence; an entry with `registered: false` is flagged |
| D | No exact record, package is a 0603 chip or 1210 chip resistor (a 1210 capacitor is not class D), SOD-123, SOT-23, SOT-363, SOIC-8, SOIC-14 or TSSOP-14 | ASSUMED under 3.0 mm as a package class; no figure is recorded as a component fact |
| E | Anything else | rear only, unless on the front today |

- The record lists every front-face part with its class.
- A footprint without a part number is class D by its package and is flagged "identity unbound".
- **Adoption gate, not a study gate:** every part number of class C (unregistered), D or E on the front face needs a bound identity (part number) and a recorded maximum height in its owner bundle under `circuit/WORKFLOW.md` before any adoption.

## Method

The K method applies (K brief Revision 3 step C, DS-245, the DS-264 hand-placement rule). `k_rows.py` is specific to K, so the executor writes a new placer in the study folder and reuses the generic K pieces.

- Function rectangles arranged in rows, each IC kept with its block, the six-step ownership rule, channels between the rows.
- A function is the footprint's `Block` field (JL 20 values, JR 19). A footprint without one joins the block it shares most signal nets with, and is named.
- `INTERFACES` parts are not a rectangle. Each joins the function of the IC it connects to. One that connects only to a jack or a connector goes in a loose-parts row beside it.
- A function's rectangle is sited near the jacks it serves, and its jack-side parts take the row on the jack side. A radial or nearest-to-jack search is not allowed (DS-239).
- DS-245 (4) applies: an IC may cross its rectangle edge into the channel by at most 1.5 mm, for at most 6 ICs per board.

**First area plan.** The executor drafts it from today's layout: each function's rectangle starts where its ICs stand today and is sized to need plus 5 %. The plan, as a picture and a JSON file, goes to the design authority for a check before round 1.

## Must-keeps

- **M1:** each bypass rail pad within 3.0 mm of its supply pad, on the same face.
- **M2:** inverting-node pads within 5.0 mm of the amplifier pin.

## M3, a reported goal

- **What counts:** resistors, capacitors, diodes and transistors with a pad on a signal net that also reaches a jack pin. Ground and supply nets are left out; the record lists every excluded net by name. ICs are not counted.
- **Distance:** pad centre to the nearest jack pin centre on that net, in plan, either face. A part with several qualifying pads takes its smallest distance.
- **Met:** 10 mm or less.
- **Goal:** 50 %. Today's figure is reported beside the result, measured with the same tool. The review's rough count is 17 % on JL and 8 % on JR.
- The executor adds this measure to the metrics tool. It is not a gate.

## Link zones

- The rule tests rear-face courtyards, plus through-hole pads and leads from either face.
- Nothing may sit in a connector body, latch margin or hard tail zone, except through-hole leads to be trimmed, which are listed.
- Only exempt low parts may sit in the goal zone.
- A front-face SMD part opposite a connector is allowed.

## Acceptance, per board

| Item | Term |
| --- | --- |
| Placement | 0 unplaced, 0 courtyard overlaps (box test and KiCad 10.0.6 DRC), parity 0, footprint count unchanged |
| Fixed inputs | The four hashes above unchanged; no fixed part moved; no reserve entered |
| Links | No body, latch-margin, tail-zone or loop failure on the board's links |
| M1 | At most 4 pairs missed on JL (of 208) and 3 on JR (of 194), each named |
| M2 | Not below today's board (JL 1 of 131, JR 4 of 156). This gate is weak by design; the goal of 60 % is reported, and a result under 40 % is named as a compromise |
| M3 | Reported against today's figure; goal 50 % |
| Fill | At most 0.95 per face, by the screen's definition |
| Same-face spills | At most 10 |
| Ratsnest | Reported against today's board; an increase over 10 % is named as a compromise |

Across all 62 links: at most 7 may fail, and all of those must be net-only.

**If an acceptance item is missed:** the board is not a candidate. The best round is recorded with the miss, and it returns to the design authority.

## Rounds and STOP

Each board gets three plan rounds.

STOP, and return to the design authority, if:

- the screen fails;
- a fixed part would have to move, or K would have to change;
- any courtyard overlap or reservation hit remains;
- a face is above 1.00 after re-planning;
- parity or the footprint count changes;
- any part is unplaced after three rounds (an IC then gets a hand placement);
- a hand-placed IC lies outside its rectangle (DS-264 (2)).

**JL and JR are independent.** JR runs whatever JL's result, unless JL stopped because a fixed part or K would have to change.

If the screen stops, the question for the owner is: move the link sites and re-run K, or change the links.

## Triggers for a re-run

- The net allocation or the FH12 source task (DS-248 (d), (e)) changes a connector size, a link count or a site on JL or JR: that board is re-run.
- The GH headers are removed in the schematic: the board may be re-run to use the freed area.
- A site that does not change keeps its result.

## Reproducibility

- Hash every input.
- Make two byte-identical runs per board, compared with `repro_compare.py`.
- Once, at the end: runs 2e, 2g and 2h, and the DS-269 and DS-270 runs, must still reproduce.
- `git status` must be clean on `design/`, `boards/` and `footprints/`.

## Review

One independent result review covers JL, JR and P together.

## NOT RUN

- The front-face height of any part against the panel. No hardware; the 8.0 mm gap is a recorded plane.
- Height records in the owner bundles for class C, D and E part numbers.
- Routing of JL, JR and P, zone refill and ERC. The routed drafts in the repository no longer match any candidate.
- Net allocation, FH12 footprints, lead trimming and physical fit.

## Revision log

- Revision 1 (SHA-256 `896a75ab75a03d77e715d123466c686ff74e5d7cd133afbcb5a0a294cab5bc8a`): first brief, DS-271.
- Revision 2: applies the brief review at 30940610, findings 1 to 10. Height bases A to E and the front-today rule (1). Per-face screen with one usable-area definition (2, 10). M3 defined and made a reported goal (3). Link zones given a face (4). Reserves, LEDs, terminals and GH headers named as fixed (5). STOP list completed, miss outcome, JL/JR independence, M1 rounding (6). Re-run triggers (7). New placer, block source and the first area plan (8). `regen-all.sh`, `circuit:check` and the radial-search ban (9). Hashes quoted, M2 gate explained, earlier runs reproduced once (10).
- Revision 3: applies the focused re-check at c3ee8b5d. N1: locked front-face courtyards grown by 1.0 mm in the usable-area definition. L1: class D 1210 limited to resistors. L2: the adoption gate names identity binding. L3: the strip rule stated as a 2.0 mm square opening on a 0.25 mm grid; split noted as a lower bound. L4: M3 smallest distance and excluded nets named. Applied by the manager as the re-check's wording; no ruling changed.
- Revision 4 (DS-275): the Method's function rectangles, the DS-274 rectangle siting, short-side, channel and offset-gate terms are replaced for JL and JR by territories grown on the usable-area grid, with IC seats, a 1.05 × need quota (1.00 named fallback), rear first and front from the rear centroid, and in-territory placement order ICs, bypass, inverting-node, net-sharing, jack-side, rest. The DS-275 row in decisions.md is the normative text of this revision.
- Revision 5 (DS-276): the 1.0 mm front grow is withdrawn for every SMD part; seat tests use exact courtyards; seats come before areas. Normative text follows.

## Revision 5 method (DS-276)

### Executable instruction: seats first, then patches (limits ASSUMED)

Everything in brief Revision 4 stays unless changed here.

1. **Obstacles.** Per face: fixed courtyards, through-hole pad boxes grown by 0.20 mm, link bodies with latch margins and hard tail zones (rear), reserves, keep-outs, outline inset 0.30 mm. No other grow.
2. **Keep legal ICs.** An IC whose exact courtyard is clear of every obstacle today keeps its pose and face.
3. **Seat the rest.** Each remaining IC takes the legal pose nearest its present position, on its present face, in four rotations. Process the ICs with the fewest legal poses within 40 mm first; ties by reference. Seats do not depend on any territory.
4. **Face change.** An IC with no seat on its face within 40 mm may take the nearest seat on the other face, if its height class allows the front. Each one is named.
5. **Bypass check.** For each seated IC, in the same order, give each bypass part a clear pose within M1 reach. If one has none, move that IC to its next nearest seat and try again, at most five seats.
6. **Patches.** Each seated IC is a seed. Grow all seeds together over the usable cells, nearest cell first, until each function holds 1.05 × its need. A function's area is the union of its ICs' patches and need not be connected. A function without an IC seeds at its start point.
7. **Fallbacks.** A function may stop at 1.00 × need, named. Below 1.00 it may take unclaimed usable cells anywhere within 25 mm of one of its seats.
8. **Gate before round 1:** every IC seated, every bypass part with a pose, every function at 1.00 × need or more. Pairing and offsets are reported, not gated.
9. **STOP:** an IC without a seat within 40 mm on either face (the owner condition above); a bypass part without a pose after five seats; a function under 1.00 × need after step 7.
10. **Record:** ICs kept, ICs moved with distance, face changes, patch areas, and the three fill figures per face.

If the gate holds, round 1 starts without another check from me.

### Owner condition

The honest reading is that the boards have room: fills are 0.55 and 0.72, and every IC fits alone. All four failures came from planning rules of mine, not from the link sites. One more change is justified because it removes rules instead of adding them. It is the last one.

**The condition.** If, with the instruction below, any IC on JL or JR has no legal seat within 40 mm of where it stands today, planning ends and the owner is asked:

"The jack boards cannot hold their parts around the flat-link connector sites. What should change?"

1. **Move the blocked link sites and re-run K** (recommended). Only the sites that block parts move; K is placed again around them. It costs one more K run and review.
2. **Fewer, wider links.** Merge links to cut the number of sites on the jack boards. The net allocation and K are redone.
3. **Cable harness for the jack boards only.** The 40 mm flat links stay for the control and octave boards; JL and JR return to the cable fallback and its depth.
