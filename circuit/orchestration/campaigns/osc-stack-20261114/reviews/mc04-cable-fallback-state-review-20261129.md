# MC04 cable fallback state review: ACCEPT AFTER CORRECTIONS

2026-11-29. Independent reviewer (Fable agent, model `claude-fable-5-2`). Reviewed at head `88a29d58` of
`local/cloud-engineering-20261127`, against `origin/main` (`e37e0e66`).

| Item | Value |
| --- | --- |
| Paper | `mc04-cable-fallback-state-20261129.md`, uncommitted, SHA-256 `500efb2b4bc58edbd59530f3fe34ac03ed17af38aa8d4400e4e9c57756ab74d3` (re-hashed, equal) |
| Basis | DS-233; `decisions.md` DS-06, DS-16, DS-60, DS-143, DS-220 to DS-233 |
| Compared | `mc04-s17-disposition-20261129.md`, `mc04-stack-alternatives-20261128.md` and its review, `reviews/da-03.md`, `plan.md`, `osc-release-gates.mdx`, `design/reports/instrument-readiness.md`, `design/partition/partition.json`, the K, JL and JR board files, commits `1c786a17`, `65c8dd88`, `0805e6b2`, `f3e5b35c`, `23fa1221`, `bd76809a` |

Every figure in the paper that was re-counted is right. Six passages need a correction. They concern what the
head carries for a cable design and how option 1 is worded; none changes a count. Every board and schematic
stays an unvalidated draft, nothing is adopted, check 5 stays NEEDS_DESIGN and #318 stays HOLD.

## What this review did: file reads and read-only counts, no run

`git show`, `git diff --stat`, `git log` and file reads. Read-only counting with `/home/user/venv312/bin/python`
on copies of `partition.json`, `instrument-readiness.md` and the three board files written to the session
scratch directory from both revisions (regular-expression counts of `(footprint`, `(segment`, `(via`, and the
`Reference`, `at` and `layer` fields). No KiCad, no docker, no DRC, no ERC, no regeneration, no commit, no push.
The only file written in the repository is this review.

| Check | Result |
| --- | --- |
| `pnpm circuit:check` before the review | PASS, return code 0 (84 lines; schematic and placement binding not performed, as printed) |
| `pnpm circuit:check` after the review | PASS, return code 0 (same output) |
| ERC, DRC, parity, routing, copper extraction, `regen-all.sh` | NOT RUN: outside a desk review, and forbidden by the brief of this review |

## Figures: all re-counted figures confirmed at both revisions

| # | Figure | `origin/main` | Head | Verdict |
| --- | --- | --- | --- | --- |
| 1 | Commits ahead, behind | | 326, 6 | CONFIRMED (`git rev-list --left-right --count`) |
| 2 | Harnesses | 195 | 200 | CONFIRMED (`counts` and the length of `harnesses`) |
| 3 | Headers; header contacts | 390; 1830 | 400; 1910 | CONFIRMED (`counts`, and my sum over `connectors`) |
| 4 | Signal; return conductors | 513; 380 | 533; 400 | CONFIRMED (`counts`) |
| 5 | Harness sizes of 3, 7 and 8 contacts | 127, 10, 58 | 127, 10, 63 | CONFIRMED (my count from each harness's header) |
| 6 | Enclosure inside depth and status | 120 mm, "PROPOSAL; no selected case; …" | the same | CONFIRMED |
| 7 | Partition status | `CONDITIONAL UNVALIDATED DRAFT` | the same | CONFIRMED |
| 8 | K footprints | 3986 | 4069 | CONFIRMED |
| 9 | K track segments; vias | 86 502; 6964 | 86 309; 6918 | CONFIRMED |
| 10 | K fitted rows | 2628 | 2695 | CONFIRMED |
| 11 | JL; JR fitted rows | 1000; 956 | 977; 922 | CONFIRMED |
| 12 | Open edges K, JL, JR | 2226, 184, 192 | `STALE/UNBOUND` ×3 | CONFIRMED |
| 13 | Incomplete identity rows at head | | K 1140, JL 94, JR 95, EL 48, P 14 | CONFIRMED (at `origin/main`: 1129, 98, 102, 48, 14; the paper gives head only) |
| 14 | `placements.lock.json` | | byte-equal | CONFIRMED (`git diff --quiet`) |
| 15 | No FH12 in the board files | 0 | 0 | CONFIRMED for all 14 `boards/*/*.kicad_pcb`, not only K |
| 16 | `git diff --stat` over `boards` and `design/partition` | | 55 files; `partition.json` 366 lines | CONFIRMED |
| 17 | Commit-message figures of `1c786a17` and `65c8dd88` | | 27 JL-K and 30 JR-K headers; loss 1.46 %, 0.70 %, 0.45 % | CONFIRMED as quoted; 27 and 30 also counted in `partition.json` (25 and 27 at `origin/main`) |
| 18 | "5 more 8-contact harnesses and 20 more signal conductors" | | | CONFIRMED |
| 19 | A3, F4 hand work for 195 harnesses: 390 plugs, 1,822 crimps, 18 soldered wires, 87 supports | | | CONFIRMED in `reviews/da-03.md` lines 126 to 129; 1,822 = 1830 − 2 × 4 unwired positions |
| 20 | Five IC positions, rotation, face, SOIC-14 | equal | equal | CONFIRMED, all five (table below) |
| 21 | Positions equal `s12.BASE_ICS` + (100, 50) | | | CONFIRMED for x, y and face; `BASE_ICS` holds no rotation (advisory 9) |
| 22 | DS-143: "73 K-block packages" | | | CONFIRMED as a quotation; NOT CHECKED against the files (advisory 12) |
| 23 | Byte counts of the card: labels 34, 31, 36, 32; consequences 186, 191, 192, 186; reason 191 | | | CONFIRMED (UTF-8 bytes) |
| 24 | Loss percentages, ERC 0 errors, parity 0 | | | NOT CHECKED: commit messages, no run |
| 25 | JL and JR footprints, segments, vias (not in the paper) | 1108, 26 828, 2592; 1068, 35 750, 2638 | 1081, 26 302, 2476; 1027, 35 371, 2578 | my count, for finding 1 |

The five ICs in `boards/osc-core/osc-core.kicad_pcb`, read at both revisions:

| IC | Position (mm), KiCad angle, layer | `BASE_ICS` + (100, 50) | Equal at both revisions |
| --- | --- | --- | --- |
| U5110 | (257.93, 297.72), 90, B.Cu | (257.93, 297.72), B | yes |
| U8409 | (303.2, 242.47), −90, B.Cu | (303.2, 242.47), B | yes |
| U5209 | (257.95, 256.58), −90, B.Cu | (257.95, 256.58), B | yes |
| U5210 | (280.97, 254.7), 180, B.Cu | (280.97, 254.7), B | yes |
| U1415 | (162.95, 272.97), −90, B.Cu | (162.95, 272.97), B | yes |

## The five ICs: placement confirmed, neighbours unchanged, and a DRC record exists that the paper does not cite

- **Neighbours.** Within ±10 mm of each IC centre the K board holds the same references at the same positions
  at both revisions (30, 33, 33, 28 and 33 neighbours). The only differences are `MH_K-SERVICE-*` references,
  renumbered by the five added headers. None of the 83 footprints added to K stands in those windows.
- **Floorplan.** `design/partition/floorplan-candidate.json` holds the same five poses at both revisions, so
  board and source agree.
- **DRC record.** The K board at head is byte-equal to the output of `65c8dd88` (the only commit that touched
  it since `origin/main`). `mc04-s7-partb/drc-final-osc-core.json`, retained with that commit, lists warnings
  only: no error-severity row, no courtyard, clearance or short row. This is a record of a run on 2026-11-22,
  not a result of this review, and it is a summary without item positions.

## Required findings

1. **REQUIRED. The list of what changed the adopted files is incomplete: stages 5 and 6 and a later stage 7
   commit are missing.** Four commits changed board files since `origin/main`, not one: `0805e6b2` and
   `f3e5b35c` (stage 6, JL and JR), `65c8dd88` (K, JL, JR) and `23fa1221` (JR). Seven commits changed
   `partition.json`. Add after the "Stage 7, part B" bullet:

   > - **Stage 5 (`bd76809a`, 2026-11-21).** Outputs regenerated for the OPA4197IPWR swap of DS-143; no board
   >   file changed.
   > - **Stage 6 (`0805e6b2`, `f3e5b35c`, 2026-11-22).** JL and JR were synced with the swap and brought to
   >   their floorplan poses, and copper was stripped before stage 7. Commit messages: 217 routed items
   >   (117.5 mm on 48 nets) at the six swapped packages; then 129 items on JL (116.0 mm, 0.58 % of the
   >   pre-stage-6 routed length) and 21 on JR (1.1 mm); 34 JL and 9 JR parts moved. "The re-route of JL/JR
   >   is deferred to after stage 7 (OPEN)."
   > - **Stage 7, revision 13 (`23fa1221`, 2026-11-22).** JR step 7 redone; four parts moved, no copper
   >   stripped. The JL and JR boards at head are this commit's.
   > - Whether the stage 7 loss figures include the stage 6 strips was not read.

   In "2. Routing", replace "stage 7 stripped copper" with "stages 6 and 7 stripped copper on JL, JR and K".

2. **REQUIRED. The record says why stage 7 was done; the paper says it "was not read".** Replace the paragraph
   "The move put more circuits on K … was not read for this review." with:

   > The move was a remedy of the stack. The owner chose option D of `mc04-remedy-decision-packet-20261120.md`
   > on 2026-11-21, and the stage 7 brief moved six front-board blocks (U1417, U2119, U2218, U4347, U4348,
   > U8318) to K because flat links displaced them. The brief calls the GH headers "the interim interconnect
   > that Gate A replaces with the stack links". For a cable design the record shows only costs: 5 more
   > 8-contact harnesses, 20 more signal conductors, and 22 crossings of the new kind
   > `indicator_led_bridge_one_span` (`design/reports/io-partition.json`; none at `origin/main`). Those LED
   > nets sit inside op-amp feedback loops. Their margin was simulated for one cable of 7.2 pF against an
   > ASSUMED 45° (53.8° at 7.2 pF, 48.1° at 15 pF). No record read here compares a GH harness with that
   > capacitance. No benefit of the move to a cable design is on record.

   In "Not established", replace the first bullet with "Which baseline is the better cable design, and whether
   the stage 7 crossings hold their model margin on a GH harness."

3. **REQUIRED. The baseline table lists DS-143 as a point for head; for cables it is a cost on record.** The
   swap was the card "Try a smaller chip package": TSSOP-14 in place of SOIC-14 on six front-board input
   buffers, to make room beside the links. It takes the +12 V margin to 0 mA (+25.0 mA maximum per analog
   rail). No cable benefit is on record. In the table "1. A baseline", replace the two rows with:

   > | Head | holds the campaign's work after 2026-11-16; ERC 0 errors and parity 0 by commit message; K DRC with no error-severity row in the retained `drc-final-osc-core.json` | 200 harnesses; copper stripped on three boards in stages 6 and 7; open-edge counts not bound to the files; the K block move and the OPA4197IPWR swap (+12 V margin 0 mA) were made for the links and show no cable benefit on record; 22 LED-loop crossings not evaluated on a GH harness |
   > | `origin/main` | the 195-harness design as adopted; open edges counted (2226, 184, 192); the six input buffers in SOIC-14 with the +12 V margin kept on 2026-11-04; no LED-loop crossing | loses the campaign's work after the merge base `690366aa` (2026-11-16) unless it is carried over; EV-01 is already on `origin/main` |
   > | Head with stages 5 to 7 reverted in the sources and regenerated | keeps the later evidence and tools | not costed; needs `regen-all.sh` and the KiCad oracle, and a ruling on DS-143 from the owner |

   In the table "What of the stack work carries over", row "OPA4197IPWR …", replace the fate with "an owner
   decision made for the links, with a rail cost and no cable benefit on record; whether it stays is the
   owner's to say with the baseline".

4. **REQUIRED. "Check 5: not applicable" must not read as a pass, and one sentence of the summary is wrong.**
   The cable boards do have a gate that asks whether every footprint stands free: native DRC under the
   native-boards gate, open at both revisions. Replace the "Check 5" bullet with:

   > - **Check 5: not applicable, which is not a pass.** Check 5 asks that every footprint a flat link
   >   displaces has a new position (DS-60). With no flat link nothing is displaced. In the cable design the
   >   same question is asked of every footprint by native DRC, under the native-boards gate, and that gate is
   >   open. Check 5 itself stays NEEDS_DESIGN for the stack.

   Replace item 1 of "What the review shows" with:

   > 1. **The cable design has no blocker on record of the kind that stopped the stack.** All five ICs are
   >    placed at both revisions with unchanged neighbours. Whether their poses pass the cable boards' own DRC
   >    is a record of 2026-11-22, not a result of this review.

   In the side-by-side table, row "The paper gate", cable column: "not applicable (not a pass); native DRC
   open".

5. **REQUIRED. Option 1 says "then board routing resumes"; two holds and an unselected case stand between.**
   The paper's own section 2 says DS-06 and the owner's DRC and fill hold must be lifted first, and 120 mm is
   a proposal with "no selected case". Replace the consequence of option 1 with (195 bytes):

   > The 40 mm stack is set aside, kept on record. One task fixes the baseline cable files. Routing waits for DS-06 and the DRC and fill hold to be lifted. Depth: the 120 mm proposal. #318 stays HOLD.

   Update the byte-count line to "consequences 195, 191, 192 and 186". In item 4 of "What the review shows",
   write "a proposed 120 mm inside depth against about 40 mm".

6. **REQUIRED. The reason overstates what is known: "known work, mostly routing".** The paper sizes neither
   the routing nor the seven other gates, so "mostly" has no figure behind it, and the work is known in kind
   only. Replace the reason with (179 bytes):

   > All five ICs have places in the cable boards. The work left there is known in kind, not sized; routing is the largest. Every stack route left needs a new part or a redesign first.

   Update the byte-count line to "reason 179". With corrections 2 to 6 the recommendation of option 1 is
   justified as an engineering judgement: it is the only route whose next step needs no new part and no
   redesign. It is not shown to be the shorter way to an order, and the paper should not be read to say so.

## Advisory findings

7. ADVISORY. Cite the retained DRC summary, not only the commit message. In the bullet "Whether those poses
   are clean", add: "`mc04-s7-partb/drc-final-osc-core.json` (2026-11-22, the same board bytes as head) lists
   no error-severity row; `track_dangling` rose from 5 to 98 and `via_dangling` from 0 to 16; 499 unconnected
   items before and after." How 499 relates to the 2226 open edges of the readiness report was not read.
8. ADVISORY. State the neighbour finding: the parts within ±10 mm of each of the five ICs are the same at
   both revisions (this review's count).
9. ADVISORY. "These are the paper poses of `s12.BASE_ICS`": `BASE_ICS` holds position, face and courtyard, no
   rotation. Cite `floorplan-candidate.json` for the rotations (equal at both revisions).
10. ADVISORY. "Same pre-order gates in either design" holds by gate name, not by content. Tested against
    `osc-release-gates.mdx` (unchanged between the revisions) and the readiness report:
    - The page has eight gates. The paper folds "#57 source realization" into the first row and adds #21,
      which is an open requirement of the readiness report, not a row of the page. Give #57 its own row; the
      count in "seven other gates" then becomes eight.
    - The readiness report's item on ENV G07 semantics and the provisional D4233 is missing from the table.
    - #65 and the manufacturing package differ in content: for cables, provider acceptance and drawings for
      200 crimped harnesses and 87 supports; for the stack, the links, and Gate A-physical with its coupon
      (DS-16), which the paper covers only as "plus its own".
    - The rail ledger of the first gate is tighter at head (+12 V margin 0 mA) than at `origin/main`.
    Suggested sentence under the table: "The gates are the same by name. What each must show differs between
    the designs and between the baselines."
11. ADVISORY. Hand work for 200 harnesses follows from the same rule and `partition.json` at head: 400 plug
    operations, 1,902 crimps (1910 − 2 × 4), 18 soldered wires and 87 supports (the last two counted at head).
    Give them as DERIVED by the rule of A3, F4, and drop the bullet from "Not established".
12. ADVISORY. K gained 83 footprints (44 SOD-123, 12 C0603, 11 R0603, 6 SOIC-14, 5 GH8 headers, 5 service
    holes); K's fitted rows rose by 67, JL's fell by 23 and JR's by 34. "73 K-block packages" of DS-143 was not
    reconciled with these.
13. ADVISORY. The head's new GH header sites were chosen around stack fixings (stage 7 brief, Revisions 4 to
    6). The brief keeps a `KNOWN_FIXING_CONFLICTS` pin for JL-P utility header 4 against sleeve SLV-L1, "OPEN
    for the Gate A mechanical review". Name it in the scope of the baseline task.
14. ADVISORY. Options not on the card. (a) Head against `origin/main` is left to the baseline task, which is
    sound, but say under the card that option 1 does not choose the baseline. (b) The baseline task and the
    evidence task of option 2 do not exclude each other: no routing starts in either. The card has four
    places and options 2 to 4 are the reviewed text of the S17 disposition, so add one sentence under the
    card: "The owner can ask for the baseline task and the evidence task of option 2 together; neither starts
    routing."
15. ADVISORY. "The design authority … does not choose the depth of the instrument or the hand work" stands
    beside a recommendation that leads to both. Add: "The recommendation is on the next engineering step
    only; depth and hand work are the owner's to weigh."
16. ADVISORY. DS-06 holds K interface routing only, and returning to cables answers its reason ("the copper
    features the stack replaces"). Say so in section 2, so that the lifting reads as a consequence of the
    owner's choice and a campaign ruling, not as a further owner decision. The DRC and fill hold stays the
    owner's.

## Estimates and NOT RUN: honest as written

- Every cycle figure is labelled an estimate, and routing and the other gates are "not sized".
- The NOT RUN list is complete for a desk review and agrees with what was done.
- Project rules: panel hardware unchanged (`placements.lock.json` byte-equal); no draft is called validated;
  no order file, quote or supplier contact; English throughout.
- The proposed DS-234 row is the next free ID and says nothing is adopted.

## Overall: ACCEPT AFTER CORRECTIONS

Six required corrections (1 to 6), all wording; no count changes. The largest is the framing of the baseline:
the record shows that stage 7 and the OPA4197IPWR swap were made for the links and bring a cable design only
costs, and the paper should say so before the owner reads option 1.

## Re-check of Revision 2: ONE REQUIRED FIX REMAINS, caused by this review's advisory 10; ADMIT TO OWNER once it is applied

2026-11-29. Same reviewer, same read-only limits. Revision 2 re-hashed:
`5ecdc06df5f96c8783dfb8ab63c7c5ec3175625b10ddc6901df6f05d7a3cc4ea` (equal), read at head `43cd8cb0`.
`git diff --quiet 88a29d58 43cd8cb0 -- boards design doc/src/content/docs/verification` is clean, so every count
of the first pass still holds. `pnpm circuit:check` before and after this re-check: PASS, return code 0. Nothing
else was run.

| Point | Result |
| --- | --- |
| (a) Required findings 1 to 6 | All six landed with the review's text. Finding 5: the author's 197-byte consequence is ACCEPTED. It removes "then board routing resumes", names both holds and the 120 mm proposal, and adds that the card does not pick the baseline. "#318 stays HOLD" under the card and in DS-234 is enough: "Routing waits …" already keeps the card from reading as an order, and no other option's consequence carries the hold |
| (b) Baseline paragraph and task scope | CORRECT. Three candidates, the 22 crossings on a GH harness, the header sites and the `KNOWN_FIXING_CONFLICTS` pin are in scope. The reason for not splitting option 1 is sound: no task has compared the file sets, and the card has four places |
| (c) Lifting DS-06 as a campaign ruling | RIGHT per the record. DS-06: decided by the manager, basis "these are the copper features the stack replaces", reverse by "Campaign revision; lifted or confirmed at Gate A"; DS-32 (design authority) kept it "as written". No owner decision is in its chain. `plan.md` line 20 keeps the DRC and fill hold as the owner's, as Revision 2 says |
| (d) Gate table | Eight rows match the eight rows of `osc-release-gates.mdx`; the two readiness-report rows are marked as such and the G07 quotation is exact; "(or 195)" is right for an undecided baseline. One sentence under the table is wrong (fix 1 below) |
| (e) Card and DS-234 | Labels 34, 31, 36, 32; consequences 197, 191, 192, 186; reason 179 (re-counted, UTF-8). DS-234 is the next free ID and agrees with the card and the text under it |
| (f) New defects | One, below. Cosmetic only: stage 7 is listed before stages 5 and 6 |

1. **REQUIRED. Gate A-physical does not exist any more; advisory 10 of this review was wrong to name it.**
   DS-35 withdrew Gate A-physical when the owner declined the coupon, and DS-41 replaced DS-16 with one gate on
   paper with five checks ("Gate A-physical stays withdrawn"). The mistake is this reviewer's, not the
   author's. In section 3, replace

   > the stack needs them for the links, and Gate A-physical with its coupon (DS-16) besides.

   with

   > the stack needs them for the links, and its own paper gate of five checks besides (DS-41 as amended;
   > Gate A-physical was withdrawn by DS-35).

   Advisory 10, third bullet, of this review is corrected by this finding.

No other change is needed. With that one replacement, made verbatim, Revision 2 is admitted to the owner
without a further re-check; the project manager can confirm the passage. Everything stays an unvalidated
draft, nothing is adopted, check 5 stays NEEDS_DESIGN and #318 stays HOLD.
