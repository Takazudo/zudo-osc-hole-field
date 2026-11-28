# MC04 stack alternatives review: ACCEPT AFTER CORRECTIONS (8 required, 8 advisory)

2026-11-28. Independent review of the draft `mc04-stack-alternatives-20261128.md` (SHA-256
`42f46bf1df3993f70de219b47d2659aace14b39c9cfabadf8ea7e264d0eb8cc7`, verified, 19,359 bytes, uncommitted) at head
`3eb2c97f` of `local/cloud-engineering-20261127`. The reviewer is not the author. Read-only, except for this file.
No search, replay, simulation, docker or KiCad run was made. Records were read as files, JSON included, and
earlier versions were read with `git show`. Desk review only: every board and schematic stays an unvalidated
draft and nothing is adopted.

## The recommendation survives, as one desk study and no more

Option 1 is the cheapest question on the table and keeps what the owner asked for (no large hand-soldered
connectors, a 40 mm stack). That is enough to recommend one feasibility study. The paper claims more than that
in three places (findings 1, 2 and 3), and the harness option is described from figures that the files at this
head no longer hold (finding 4). All eight required findings are wording corrections. None changes the order of
the options.

## Option 1's framing is fair to the record once its origin and its limits are stated

- **Fair.** Review A3 ruled the front-face connector "second choice if K cannot take the rear fields"
  (`reviews/da-03.md`, G1). For five ICs K has not taken them. Applying the second choice to the links that
  stand on those ICs is a narrower use of the same ruling, and the paper says plainly that the partial form is
  its own framing and was never studied.
- **Not stated.** DS-60 returns "the alternatives of owner item 1". Owner item 1 of c1 lists (b) a custom flex
  where a link has no place, (c) the rigid headers and (d) the cable harnesses. The DS-68 card carried the
  rigid headers and the harnesses. The front-face connector was never on an owner card (finding 7).
- **"Plausibly frees all five" is not weak enough** where the text says "the cause on record is gone for all
  five" (finding 1).
- **Rear face and rear rectangles: confirmed.** The S12 brief's base table gives all five on B, with these link
  rectangles on each grown courtyard: U1415, L07 K field and latch margin and L08 K field, K tail and latch
  margin; U5110, L12.02.01.02 K field and latch margin; U8409, L03.01 slot and K tail; U5209, L13.01.01.02
  K field and latch margin; U5210, L13.01.01.01 K field, K tail and latch margin. The S9 packet says "K, B.Cu"
  for all five. So "a rear field or slot" should read "a rear field, tail, slot or latch margin".

## The harness option is described from figures the files at this head no longer hold

`design/partition/partition.json` at `3eb2c97f` counts 200 harnesses (127 of 3, 10 of 7 and 63 of 8 contacts),
400 headers, 533 signal and 400 return conductors. The 195, 390, 513 and 380 of the paper are the counts at
`origin/main` (`e37e0e66`) and in ST-04 attempt a3. Stage 7 regenerated the partition, floorplan, schematics and
netlists (`1c786a17`) and synced, placed and stripped JL, JR and K (`65c8dd88`: DRC-flagged copper stripped,
JL 1.46 %, JR 0.70 %, K 0.45 %). The diff from `origin/main` to head touches `partition.json` (366 lines) and
the JL, JR and K board and sheet files. The branch is 316 commits ahead of `origin/main` and 6 behind.

Before the campaign the cable design was not near an order either. The partition page reads "half-board
routing remains NOT RUN #38"; `plan.md` keeps "Existing routing holds and explicit owner DRC/fill hold";
the release page asks for complete routing, ERC, DRC and parity, joined copper extraction (#38, #39, #43) and
the #65 assembly process before order review. `moya-codex-resume-20261116.md` line 262: "#318 remains HOLD
until implementation and applicable pre-order gates genuinely pass."

## None of the five ICs is in any retained displaced list of the rigid-era screens

Established as far as the records go.

- **Power-post keep-outs (ST-04).** The three retained K lists were read in `design/stack/power-posts/README.md`
  at `4b7f9422` (a1: 33 F.Cu and 90 B.Cu, 24 without a position), `fde437ed` (c1: 32 and 83, the "115", 20
  without) and `d1363b5e` (a2, unchanged at head: 34 and 82, 20 without). U5110, U8409, U5209, U5210 and U1415
  appear in none of them, and in no version of `envelopes.json`. The 20 without a position at a2 are C1247,
  D4530, D4634, D4635, Q4502, R1277, R4578, R4595, U1207, U1210, U1214, U1215, U4506, U4518, U4520, U4545,
  U8210, U8309, U8310 and U8311.
- **Fixing part moves (ST-08).** None of the five appears in `design/stack/fixings/fixing-sites.json` at
  `4f1d6d5f`, `0ce7f626`, `0fcabe86` or head.
- **Limits.** (a) These keep-outs belong to the 18 power posts, which the flat-link design keeps: review A3,
  G2, "The post keep-outs exist in both designs". They are not the rigid design's own. (b) The retained ST-08
  lists are for the flat-link fixing plan (10 and then 12 part moves); the "13 part moves" of DS-54 and DS-60
  is not retained as a list of references that this review could find. (c) No record lists what the 197
  stacker footprints and the "17 to 18 added sites" of the rigid design displace on K. (d) Every screen read
  `osc-core.kicad_pcb` at `7311cd8e…`, before stage 7 moved 73 block packages to K.

## The cycle estimates are labelled as estimates; two are not comparable with the others

Every count is marked "(estimate)" in the table, in each section, in "Strength of claims" and in "Not
established". The 1 cycle and 3 to 5 cycles of alternative 1 match the route costing's range for route A and
are reasonable. The harness figure "2 to 4 cycles to an order review reading" and the sentence "cycles before
#318 can leave HOLD" are not: no stack alternative brings #318 out of HOLD by itself (finding 5).

## The two set-aside alternatives: one fairly, one on a reason the campaign has since overtaken

Floating board-to-board connectors are fairly set aside: 17.4 mm against the P windows, and every blocking link
is a P-to-K link. "Fewer signals crossing" is set aside as "outside this campaign", which was true on
2026-11-14 and is not true of this branch (finding 8). Three G1 rows are left out without a word (finding 7).

## The options are balanced and inside the limits; three consequences need new wording

Byte counts recomputed in UTF-8: labels 39, 24, 32 and 33; consequences 185, 184, 171 and 177; reason 182. All
match the paper and all are inside 40, 200 and 200. The corrected texts below are 197, 189, 179 and 183 bytes.
Panel hardware stays at `design/grid/placements.lock.json` in every option. Nothing is called validated,
qualified or released. Nothing is bought, quoted or asked of a supplier. DS-223 is free: the last row of
`decisions.md` is DS-222.

## Figure check

| # | Quoted figure or row | Source read | Result |
| --- | --- | --- | --- |
| 1 | 61 links, 122 latches accepted | DS-128 | CONFIRMED |
| 2 | 62 links, 124 latches now; 73 K-block packages; six OPA4197IPWR | DS-143; `link-gate.json` summary at head | CONFIRMED |
| 3 | Check 5 wording; "20 of 115" | DS-60 | CONFIRMED |
| 4 | Negative gate returns the alternatives with a recommendation | DS-60; DS-128 "Reverse by" | CONFIRMED |
| 5 | Five OPA4196IDR quads on K's rear face | S9 packet item 1; S12 brief base table | CONFIRMED |
| 6 | Blocking links, "six, or seven with L07" | route costing table; S12 brief base table | NOT CONFIRMED as composed (finding 2) |
| 7 | S12 to S16b placed no IC; DS-222 ends U8409 placement | dispositions S12 to S16b; DS-220 to DS-222 | CONFIRMED |
| 8 | Two design items of DS-185 | DS-185 | CONFIRMED |
| 9 | Front-face quotation and ruling | `reviews/da-03.md` line 328 | CONFIRMED, verbatim |
| 10 | Flex quotation; 1-, 2- and 4-layer, no rigid-flex | `reviews/da-03.md` G1; DS-39 | CONFIRMED |
| 11 | Way 5, "the owner decides at the gate"; no link took way 5 | DS-84; DS-110 | CONFIRMED |
| 12 | 55 footprints on K's other face | DS-110 | CONFIRMED for 2026-11-15; head reads 58 from K B and 3 from K F |
| 13 | Gaps 12.8, 17.0, 18.8 mm; depth about 40 mm; family from outside usual stock | DS-13 | CONFIRMED |
| 14 | 197 stackers by hand, second operation, registration plate | DS-29 | CONFIRMED |
| 15 | 0.07 mm limit, 0.27 mm or more; test board declined | DS-35 | CONFIRMED |
| 16 | "the big connector is simply terrible hand work" | DS-37 | CONFIRMED, verbatim |
| 17 | Rigid-stack quotation "197 hand-soldered stackers, the plate, about 48 fixings" | `reviews/da-03.md` G1 | CONFIRMED |
| 18 | 115 displaced K footprints plus 13 part moves | DS-41, DS-60, `reviews/da-03.md` G2 | CONFIRMED as quoted; DS-54 reads 116 plus 13, 129 in all; not the rigid design's own (finding 3) |
| 19 | "The cable partition stays the adopted data" | DS-16 | CONFIRMED |
| 20 | 195 harnesses: 127, 10, 58; 513 signal and 380 return conductors | `st-04.md` lines 154 and 166; DS-62 row; `partition.json` at `origin/main` | CONFIRMED for those records; NOT CONFIRMED for `partition.json` at head, which holds 200, 63 of 8, 533 and 400 (finding 4) |
| 21 | 120 mm against 40 mm | `reviews/da-03.md` G1 and F4; DS-94; `partition.json` `enclosure.inside_depth_mm` | CONFIRMED |
| 22 | Harness coupling computed, never measured | DS-62 | CONFIRMED |
| 23 | E20; "No current file is declared order-ready" | `osc-release-gates.mdx` lines 9 and 49 | CONFIRMED |
| 24 | Route C: 5.5, 11.1 and 19.7 mm; U8409 none | route costing, route C | CONFIRMED against the route costing; `screen.json` not re-read |
| 25 | S16: 24 scenes; C8443 of U8413 at 16.672 against 5.690 mm; R7213 0.7 to 1.4 mm farther from U7204 | `mc04-s16-disposition-20261128.md` lines 73 to 78; DS-210 | CONFIRMED |
| 26 | 4.5 hour ceiling for S16 and S16b | S16 disposition line 132; S16b brief line 289 | CONFIRMED |
| 27 | S13: 38 of 64 rows fail at zero stray; S14 no headroom | S13 disposition line 22; S14 disposition | CONFIRMED for the 38; the S14 figures NOT CHECKED beyond the route costing |
| 28 | 17.4 mm socket; "JL and JR only"; 99 pot wipers; "outside this campaign" | `reviews/da-03.md` G1 | CONFIRMED, verbatim |
| 29 | DS-68 card: rigid headers and cable harnesses | DS-68 | CONFIRMED |
| 30 | Each alternative "ruled on once, on 2026-11-14, before the room study existed" | `reviews/da-03.md` G1; DS-84 | NOT CONFIRMED (finding 6) |
| 31 | Byte counts of the options | recomputed | CONFIRMED |
| 32 | Session time around a run "not on record" | not searched | NOT CHECKED |

## Required findings

1. **REQUIRED. "The cause on record is gone for all five" claims more than the record gives.** The rear
   rectangles would leave the ICs. The binding causes that the S12 disposition records are different: "The
   blockers are the protected parts next to each link and, for U1415, L08's own class distances." A link on
   the front face still needs a field place, DS-150 protects front-face parts as it does rear-face ones, and
   L08's class distances bind its connector on either face. The S9 packet also records that all five have "no
   legal pose within 24 mm ... both faces", and `link-gate.json` withdrew the front-face poses of U1415 and
   U5110 because "other-face block members collide", so the front face near these ICs is known to be crowded
   and to carry members of their own blocks. In "1. A front-face K connector", bullet "Which ICs it would
   plausibly free", replace the second and third sentences with:

   > With those gone, no link rectangle would lie on any of the five. That removes the direct cover and
   > nothing more. S12 found the binding causes to be the protected parts beside each link and, for U1415,
   > L08's class distances; both apply to a field on the front face too. The S9 search found no pose for any of
   > the five within 24 mm on either face, and two front-face poses were withdrawn because block members on
   > the other face collided. The record therefore gives some reason to expect a crowded front face near these
   > ICs. This is an inference from geometry, not a result.

   In "Side by side", row "Evidence for that", column 1, replace "none; never studied for these links" with
   "none for; S9 found no IC pose within 24 mm on either face, which speaks for a crowded front face". In
   "What the comparison shows", item 3, replace "It removes those and keeps the rest." with "It would take
   those off the ICs and keep the rest; whether the fields find room on the front face is untested."

2. **REQUIRED. The list of blocking links mixes links that stand on an IC with one that does not.** At the
   S12 base L07's K field and latch margin lie on U1415, so L07 is not optional for a front-face move.
   L13.01.02.01 lies on none of the five; it holds the only slots L13.01.01.02 could move to (S12
   disposition). Replace the bullet "The blocking links" with:

   > **The blocking links.** Six links have a rear rectangle on one of the five at the S12 base: L07 and L08
   > (U1415), L12.02.01.02 (U5110), L03.01 (U8409), L13.01.01.02 (U5209) and L13.01.01.01 (U5210). A seventh,
   > L13.01.02.01, stands on none of them; it holds the only slots L13.01.01.02 could move to. L03.01 also
   > blocks the slots of L13.01.01.01 under the present rules (S12 brief, base table; S12 disposition; route
   > costing).

   Then replace "six or seven" with "six" throughout sections 1 and 2, the side-by-side table, "What the
   comparison shows" and "Not established", and "55 or 56" with "56". Option 1's consequence is in finding 5.

3. **REQUIRED. The 115 footprints are not the rigid design's own, and the question left open can be closed.**
   In "3. The rigid stack", bullet "Which ICs", replace the last two sentences with:

   > The 115 K footprints of DS-41 (116 at the DS-44 positions, DS-54) lie in the keep-outs of the 18 power
   > posts, which both designs have (`reviews/da-03.md`, G2); 20 of them had no free position. None of the five
   > ICs is in the retained lists of ST-04 attempts a1, c1 and a2 or in any version of `fixing-sites.json`.
   > What the 197 stacker footprints and the 17 to 18 added sites would displace on K is not on record, and
   > every screen predates stage 7.

   In "Not established", replace the second bullet with "What the rigid design's own stacker footprints and
   added sites displace on K today. The retained post and fixing lists hold none of the five ICs."

4. **REQUIRED. The harness figures and "stands" describe `origin/main`, not this head.** In "4. The cable
   harnesses", bullet "On record", after the sentence that ends "recorded with ST-04 attempt a3)." add:

   > Those are the counts at `origin/main` (`e37e0e66`). At this head `partition.json` holds 200 harnesses (127
   > of 3, 10 of 7 and 63 of 8 contacts), 400 headers, and 533 signal and 400 return conductors, because stage 7
   > moved 73 blocks to K and regenerated the partition, schematics and netlists (`1c786a17`), and JL, JR and K
   > were synced, placed and had DRC-flagged copper stripped (`65c8dd88`). The cable design was not routed to
   > completion before the campaign either (#38; routing and DRC/fill holds in `plan.md`).

   In bullet "Which ICs", replace "This is the only alternative whose design exists as adopted data." with
   "This is the only alternative with design files, and those files are no longer the ones first adopted." In
   "What the comparison shows", replace item 2 with "**Only the harnesses exist as files, and not as first
   adopted.** The partition at this head holds 200 harnesses and stack-era changes; every other alternative is a
   ruling and a few figures." In the side-by-side table, row "Physical change", column 4, replace "195
   harnesses" with "195 harnesses as first adopted, 200 in the files today". In the title, replace "the
   harnesses are the only one with files" with "the harnesses are the only one with files, and those files
   have changed". The option text is in finding 5.

5. **REQUIRED. No cycle count in this paper reaches the order review, and the harness count reads as if it
   did.** In "Side by side", rename the last row "To a gate again (estimate)" to "To a reading on the stack
   question (estimate)". In "4. The cable harnesses", replace the bullet "Effort (estimate)" with
   "**Effort (estimate).** 2 to 4 cycles to know what returns and in what state. This is not a count to an
   order review: routing, ERC, DRC, copper extraction and #65 were open for the cable design before the
   campaign." Replace "**Cost to the order.** Probably the least delay. It gives up the campaign's purpose."
   with "**Cost to the order.** Unknown until the state of the files is read. It gives up the campaign's
   purpose." In "What this costs the E20 order", replace "so the cost is given in cycles before #318 can leave
   HOLD, all estimates:" with "so the cost is given in cycles before the stack question stops being a reason
   for the hold, all estimates; #318 leaves HOLD only when every pre-order gate of the release page passes:".
   Replace the option consequences with:

   - Option 1 (197 bytes): "One desk study asks if the six links that stand on the five ICs can latch on the
     control board front face, with no slot. Room there is untested; blind latching is a known risk. Nothing
     changes yet."
   - Option 2 (189 bytes): "The 197 hand-soldered stackers, the registration plate and the accepted
     misalignment return. The link work is set aside. Several study cycles follow; the other order-review
     gates stay open."
   - Option 3 (179 bytes): "Back to cables and a 120 mm case; the 40 mm stack ends. The files now hold 200
     harnesses, not the 195 first adopted, and stack-era changes. A review must first state what returns."
   - Reason (183 bytes): "It is the one change that takes the blocking connectors off the face the five ICs
     sit on and keeps the other links. Room on the front face is untested; one desk study checks it first."

   Update the "Byte counts" line to: consequences 197, 189, 179 and 177; reason 183.

6. **REQUIRED. "Before the room study existed" is wrong.** G1 rules "in numbers from the room study", and
   DS-84 is dated 2026-11-15. Replace the sentence "Each was ruled on once, on 2026-11-14, before the room
   study existed." with "Each was ruled on once, on 2026-11-14 or 2026-11-15, with the room study's link counts
   but before the re-placement search of check 5 had run."

7. **REQUIRED. The reader is not told which alternatives the record promised to return, or which G1 rows are
   left out.** After the sentence added by finding 6, add:

   > DS-60 returns "the alternatives of owner item 1": a custom flex where a link has no place, the rigid
   > headers and the cable harnesses. The front-face connector is the authority's second choice in G1 and was
   > never on an owner card. Three G1 rows are not repeated here: smaller stock links on P (taken; it is the
   > present design), fields across panel pins (refused) and a path around K's edge (refused).

8. **REQUIRED. Alternative 7 is set aside on a reason the campaign has overtaken.** Stage 7 moved 73 function
   blocks between boards and regenerated `partition.json` on this branch (DS-143), and `link-gate.json` at head
   lists "a partition change" among the remedies to weigh for each open IC, with `evaluated: false`. Replace
   the bullet "7. Fewer signals crossing" with:

   > **7. Fewer signals crossing.** 99 of P's signals are pot wipers read on K. Review A3 ruled a change of the
   > adopted partition "outside this campaign" (`reviews/da-03.md`, G1). Stage 7 has since moved 73 blocks to K
   > on this branch (DS-143), and the link gate lists "a partition change" as a remedy to weigh for each of the
   > five, not evaluated. It is set aside here because nothing on record costs it for these links, not because
   > it is out of scope. The owner may ask for it.

   In the table "The alternatives on record", row 7, replace "changes the adopted partition" with "changes the
   partition; unevaluated for the five (link gate)".

## Advisory findings

9. ADVISORY. Section 1, "What stays unverified": add "whether the same cable and connector serve a folded
   path between two facing connectors, and the bend radius of the stock cable, which review A3 c1 lists as
   UNSOURCED; and how K comes off again when six latches cannot be reached (K off about 10 times, c1 owner
   item 2)". The side-by-side cell "none expected (estimate)" rests on that.
10. ADVISORY. Section 1: "DS-110: 55 footprints moved to K's other face" is the figure of 2026-11-15. The gate
    record at head reads 58 from K's rear face and 3 from its front face at step 2, more at step 3.
11. ADVISORY. `link-gate.json` at head is the S10 Revision 1 regeneration (`a30b7770`, `4c0ec4aa`), which was
    returned. In it U5209 and U5210 read "At paper position in the S10 candidate gate" and no live link lists
    them as displaced. Cite the S12 brief's base table for which rectangle lies on which IC, not the head file.
12. ADVISORY. Section 4, "Unverified": the record has figures for the harness hand work. Review A3, F4:
    390 plug operations, "1,822 crimps and 18 soldered wires", 87 supports, for 195 harnesses. The release
    page (#65) adds "No owner electrical soldering assumed".
13. ADVISORY. Table "The alternatives on record", row 5: "evidence against two of three" names four routes
    (B, C, D, G). Say "evidence against B and C; D and G concern U1415 only".
14. ADVISORY. Section 5 or "Where the flat-link stack stands": one line that route A for the other four ICs
    (route costing, option 2) was never run and is moot while U8409 holds the gate.
15. ADVISORY. Section 3: DS-41's "115" became 116 at the DS-44 positions, and the return criterion 129
    (DS-54). Finding 3's wording carries this.
16. ADVISORY. DS-223 row: add `reviews/mc04-stack-alternatives-review-20261128.md` to the Basis cell, and
    replace "six or seven" wording if the manager copies any into the row. The row itself is accurate.

## Not checked

- The cached S15 `screen.json` behind the route C figures; they were compared with the route costing only.
- Whether K's front face has room for any field. No geometry was computed for this review.
- GitHub issues #318, #38 and #65 themselves; the GitHub connector was unavailable, and the repository files
  that quote them were read instead.
- The session time around the S16 runs.

## `pnpm circuit:check` passes before and after

Before and after this file was written: `PASS: component-spec contract; 84 lines; offline=True;
refreshed=none`, with the scope line "inventory provider=manual; schematic/placement binding not performed (84
lines, 445 declared placements unverified); pin-asset check performed". The check does not read this paper.
KiCad, ERC, DRC, regeneration and every stack study: NOT RUN (forbidden for this review).

## Re-check of Revision 2: ONE REQUIRED FIX, then ADMIT TO OWNER without a further re-check

2026-11-28. Revision 2 of `mc04-stack-alternatives-20261128.md`, SHA-256
`d139e254b8cbd27dba446639c5503d9f1b3a2d892a644071388665d551607c50` (verified, uncommitted), at head `bb5802c1`.
That commit adds this review file only, so every reading taken at `3eb2c97f` still holds. Same limits as the
first pass: read-only except this file, and no run of any kind.

### All eight required texts landed and close their findings

| Finding | Where it landed | Closed |
| --- | --- | --- |
| 1 | Section 1, "Which ICs it would plausibly free"; side-by-side "Evidence for that"; comparison item 3 body | Yes in section 1 and the table; the heading of item 3 still contradicts it (fix below) |
| 2 | "The blocking links" bullet; "six" and "56" throughout. No "six or seven", "55 or 56" or "seven" remains | Yes |
| 3 | Section 3, "Which ICs"; "Not established", second bullet | Yes |
| 4 | Section 4, "On record" and "Which ICs"; comparison item 2; side-by-side "Physical change"; title | Yes |
| 5 | Row renamed; section 4 effort and cost; E20 sentence; options 1 to 3 and the reason | Yes |
| 6 | "The alternatives on record", first paragraph | Yes |
| 7 | Same section, second paragraph | Yes |
| 8 | "Set aside", bullet 7; table row 7 | Yes |

All eight advisories were taken as well, and each reads correctly where it was placed.

### "Why these four" is accurate

Owner item 1 of c1 lists the custom flex, the rigid headers and the harnesses, so "DS-60 promised three" is
right, and options 2 and 3 are two of them. The reason given for folding the flex into option 1 matches section
2 (a field place must exist; L08's class distances are untouched). The partition change is described as
uncosted with the owner free to ask, as "Set aside" says. Keeping option 4 is sound: without it the card would
have no way to stay with the present links.

### The softened rigid-stack sentence and the "Plausibly frees" cell are sound

"No flat link would stand on K, so no link rectangle would lie on any of the five (estimate). The stackers' own
footprints are another matter" claims only the direct cover, which is all the record supports. The cell for
alternative 1, "takes the direct cover off all five; room on K's front face untested (estimate)", agrees with
section 1.

### The options table and the DS-223 text are inside the limits and match the paper

Recomputed in UTF-8: labels 39, 24, 32 and 33; consequences 197, 189, 179 and 177; reason 183. All match the
paper's own line and the limits of 40, 200 and 200. DS-223 is still free (the last row is DS-222). Its text
names six links, the flex as a second arm, what DS-60 promised and that nothing is adopted, and its Basis cell
cites this review. Nothing in it is called validated and it admits no study.

### One new defect: the heading of comparison item 3 undoes finding 1

Item 3 of "What the comparison shows" is still headed "The front-face connector is the one change aimed at the
cause", and its body now says "untested" twice. Section 1 says the change "removes the direct cover and nothing
more". An owner who reads only the numbered list gets the stronger claim.

1. **REQUIRED.** Replace item 3 of "What the comparison shows" with:

   > 3. **The front-face connector is the one change aimed at the direct cover.** Six links have a rear
   >    rectangle on one of the five ICs. It would take those off the ICs and keep the rest. Whether the fields
   >    find room on the front face is untested, and S12's binding causes may meet it there. Its known
   >    weakness, a latch closed unseen, is an assembly risk the owner would have to accept.

No other defect was found. Section 1's "3 to 5 cycles to a gate reading" and the table's renamed row say the
same thing in two wordings; that is tolerable.

### `pnpm circuit:check` passes before and after the re-check

`PASS: component-spec contract; 84 lines; offline=True; refreshed=none`, with the same scope line as before
(schematic/placement binding not performed; 445 declared placements unverified). KiCad, ERC, DRC, regeneration
and every stack study: NOT RUN (forbidden for this review).
