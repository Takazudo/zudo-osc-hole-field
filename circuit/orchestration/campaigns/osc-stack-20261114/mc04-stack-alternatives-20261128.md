# MC04 stack alternatives: no alternative is ready to adopt; the harnesses are the only one with files, and those files have changed; a front-face connector for the blocking links is the smallest untested change

2026-11-28. Issue #367 (MC-04 paper gate). Design authority under DS-03 (Fable design agent at high effort, model
`claude-fable-5-2`). Written at head `3eb2c97f` of `local/cloud-engineering-20261127`. Status: **Revision 2, draft, uncommitted,
pending the reviewer's re-check and the owner**.

Review applied: `reviews/mc04-stack-alternatives-review-20261128.md` (`6682eb4d…8caf440d`), ACCEPT AFTER
CORRECTIONS on the first issue (`42f46bf1…0eb8cc7`). All 8 required findings are applied and the 8 advisories
are ruled on; see "Revision 2 changes".

Basis: the owner chose option 1 of DS-221, "Stop U8409 placement; decide the stack" (DS-222, 2026-11-28 21:33Z).
DS-60 and DS-128 say that a negative paper gate returns the alternatives to the owner with a recommendation.

This is a desk comparison from the campaign record. No search, replay, simulation, docker or KiCad run was made
for it, and it changes no file but itself. Nothing is adopted. Every board and schematic stays an unvalidated
draft, check 5 stays NEEDS_DESIGN and #318 stays HOLD. Panel hardware stays at
`design/grid/placements.lock.json` in every alternative (project rule 1). Nothing here is a purchase, a quote or a
supplier contact.

**Strength of claims.** A figure with a citation is quoted from that record, and the record's own status applies
(most are DERIVED on ASSUMED terms, or rows-level geometry). Every effort figure, and every statement of which
IC an alternative "would plausibly free", is this author's estimate. None is a result.

## Where the flat-link stack stands

- **The working design.** Stock 0.5 mm flat cables between Hirose FH12 connectors, each on a Z path through a
  slot in K, latched on K's rear face (DS-61). The owner accepted it at 61 links and 122 latches (DS-128). The
  record now holds 62 links and 124 latches (DS-143).
- **The gate.** Check 5 of Gate A-paper asks that every displaced footprint has a free position or a named
  remedy (DS-60). Five OPA4196IDR quads on K's rear face have none: U5110, U8409, U5209, U5210 and U1415. Each
  has a rear field, tail, slot or latch margin of a P-to-K link on it (`mc04-route-costing-20261128.md`, "The five ICs and
  what blocks each").
- **The blocking links.** Six links have a rear rectangle on one of the five at the S12 base: L07 and L08
  (U1415), L12.02.01.02 (U5110), L03.01 (U8409), L13.01.01.02 (U5209) and L13.01.01.01 (U5210). A seventh,
  L13.01.02.01, stands on none of them; it holds the only slots L13.01.01.02 could move to. L03.01 also
  blocks the slots of L13.01.01.01 under the present rules (S12 brief, base table; S12 disposition; route
  costing).
- **What was tried.** Connector moves (S12, S15), node capacitance budgets (S13, S14) and a re-plan of L03.01
  (S16, S16b). None placed an IC. The owner ended placement study for U8409 (DS-222). A re-plan of the other
  blocking links (route costing, option 2) was never run, and it is moot while U8409 holds the gate.
- **What the gate still lacks beyond these five.** c6, checks 2, 3 and 4, latch access and threading are
  `NOT RUN` for any changed link, and the two design items of DS-185 stand (route costing, "What the comparison
  shows", item 4).

## The alternatives on record

The list is that of design review A3, continuation c1, section G1 (`reviews/da-03.md`, "The options on record"),
with the card of DS-68 and the routes of the route costing. Each was ruled on once, on 2026-11-14 or 2026-11-15, with the
room study's link counts but before the re-placement search of check 5 had run.

DS-60 returns "the alternatives of owner item 1": a custom flex where a link has no place, the rigid
headers and the cable harnesses. The front-face connector is the authority's second choice in G1 and was
never on an owner card. Three G1 rows are not repeated here: smaller stock links on P (taken; it is the
present design), fields across panel pins (refused) and a path around K's edge (refused).

| # | Alternative | Ruling on record | Source |
| --- | --- | --- | --- |
| 1 | K connector on K's front face, no slot | "Not taken; second choice if K cannot take the rear fields" | `reviews/da-03.md` G1 |
| 2 | A flex circuit with a shaped tail, for a link | reserved for a link with no place (way 5); "the owner decides at the gate" | `reviews/da-03.md` G1; DS-84 |
| 3 | The rigid stack (stacking headers) | "Not recommended (owner item 1)" | `reviews/da-03.md` G1; DS-11, DS-13, DS-29 |
| 4 | The cable harnesses | "Stay the adopted data and the last way back" | `reviews/da-03.md` G1; DS-16 |
| 5 | Flat links kept, with rule exceptions | not offered; evidence against B and C; D and G concern U1415 only | route costing, routes B, C, D, G |
| 6 | Floating board-to-board connectors | "Not taken"; cannot serve the P joint | `reviews/da-03.md` G1 |
| 7 | Fewer signals crossing between P and K | "Not taken"; changes the partition; unevaluated for the five (link gate) | `reviews/da-03.md` G1 |

Alternatives 6 and 7 are set aside below with their reasons. Alternatives 1 to 5 are compared.

## Side by side

| | 1. Front-face K connector for the blocking links | 2. Shaped flex for the blocking links | 3. Rigid headers | 4. Cable harnesses | 5. Flat links with exceptions |
| --- | --- | --- | --- | --- | --- |
| Physical change | six K connectors move to K's front face; their slots go; other links stay | six custom flex circuits replace stock cables; K fields move off the ICs | all 62 links go; 197 stacker pairs return | the 40 mm stack ends; 195 harnesses as first adopted, 200 in the files today, and a 120 mm case | none to the stack; a rule changes |
| Plausibly frees | takes the direct cover off all five; room on K's front face untested (estimate) | unknown; depends on a field place existing | all five as far as links go (estimate); its own displaced parts are separate | all five (estimate): no link stands on K | U5110 and U5210 at rows level at best; U1415 by a part route; not U8409 |
| Evidence for that | none for; S9 found no IC pose within 24 mm on either face, which speaks for a crowded front face | none; never studied | none for these ICs; 20 of 115 displaced footprints had no position in ST-04 | the harness partition is the adopted data (DS-16), since changed on this branch | S15 screen rows; S13 and S14 speak against growth |
| New parts or BOM lines | none expected (estimate) | one custom flex design per link, or a shared one | MMS and TW-SM family, from outside usual stock (DS-13) | none new on record | none, or one line for U1415 |
| Owner decisions | accept blind latching for those links | a custom part | hand soldering the owner asked to avoid (DS-37) | give up the 40 mm depth | a growth limit set without evidence |
| First step (estimate) | 1 cycle | 1 cycle, after or with alternative 1 | 1 cycle to state what returns | 1 cycle to state what the files are | 1 cycle per rule |
| To a reading on the stack question (estimate) | 3 to 5 cycles | 4 to 6 cycles | 6 or more cycles | 2 to 4 cycles | not reachable for U8409 on record |

A cycle is as the route costing defines it: a brief, an independent review, one run, a result review and a
disposition. The S16 and S16b runs had a ceiling of 4.5 hours each; the session time around a run is not on
record. All cycle counts are estimates.

## 1. A front-face K connector for the blocking links only

- **On record.** For all links, review A3 wrote: "Its merit is real: the fields would stand where 191 deleted
  headers free 11,484 mm², and no slot is cut. But with a 50 mm cable the boards are at most 46 mm apart at a
  link while its second end is plugged, up to about 140 mm from the nearest edge, and a lock closed unseen cannot
  be inspected afterwards. The catalogue names skewed insertion as the fault to avoid" (`reviews/da-03.md`, G1).
  It was ruled the second choice if K cannot take the rear fields.
- **What is new here.** Applying it to the six blocking links only is this paper's framing. It is not
  on record and was never studied.
- **What changes physically.** For those links the K-side FH12 connector sits on K's front face, the face toward
  the front boards. No slot is cut for them and no field or tail lies on K's rear face. The front-board side of
  each link, the cable, the other 56 links and all panel hardware stay as they are.
- **Which ICs it would plausibly free.** All five sit on K's rear face, each with a rear field, tail, slot or
  latch margin on it.
  With those gone, no link rectangle would lie on any of the five. That removes the direct cover and
  nothing more. S12 found the binding causes to be the protected parts beside each link and, for U1415,
  L08's class distances; both apply to a field on the front face too. The S9 search found no pose for any of
  the five within 24 mm on either face, and two front-face poses were withdrawn because block members on
  the other face collided. The record therefore gives some reason to expect a crowded front face near these
  ICs. This is an inference from geometry, not a result. DS-110 also moved 55 footprints to K's other face
  (the figure of 2026-11-15; the gate record at head reads more), and they may be in the way. Which
  rectangle lies on which IC is cited from the S12 brief's base table, not from `link-gate.json` at head.
- **What it needs.** One feasibility cycle: a room study for six fields on K's front face under the
  gate's rules, the displaced footprints there, and a design-authority ruling on access, since these links would
  be latched with K held at most 46 mm from the front board. Then a generator task, c6, checks 2 to 4 and the
  threading procedure for the changed links.
- **Effort (estimate).** 1 cycle to learn if it works; 3 to 5 cycles to a gate reading.
- **What stays unverified.** Room on K's front face; whether a latch can be closed and checked there; the
  threading order with two kinds of link; coupling (check 4) for any link whose neighbours change; whether the same cable and connector serve a
  folded path between two facing connectors, and the bend radius of the stock cable, which review A3 c1
  lists as UNSOURCED; and how K comes off again when six latches cannot be reached (K off about 10 times, c1
  owner item 2). "No new parts expected" in the table rests on that. No physical
  test exists for any FH12 latch in this stack; DS-35 withdrew the physical gate.
- **Cost to the order.** #318 stays held for the feasibility cycle at least, and for the rest only if it is
  positive.

## 2. A shaped flex circuit for the blocking links

- **On record.** "A flex circuit does not shorten the field, because the connector and the pitch are the same.
  Its one advantage is a shaped tail, which lets a field sit in a window that is not in line with a slot"
  (`reviews/da-03.md`, G1). The factory makes 1-, 2- and 4-layer flex and no rigid-flex (DS-39, SOURCED). Way 5
  of DS-84 reserves a flex for a link with no place, and the owner decides at the gate. No link reached way 5
  (DS-110).
- **What changes physically.** A custom flex replaces the stock cable of a blocking link, so that its K field
  can sit away from the slot and off the IC.
- **Which ICs.** Unknown. It helps only where a free field place exists near enough, and S12, S15 and S16 found
  the region crowded. For L08 the limit is the class distance of its nine sites, which a shaped tail does not
  change.
- **What it needs.** A flex design rule and an evidence task for the flex as a part; then the same room study
  as alternative 1, on the rear face.
- **Effort (estimate).** 4 to 6 cycles. Best studied as a second arm of alternative 1's cycle, not alone.
- **Unverified.** Everything about the flex: stack-up, bend, latch fit, price and lead time. None is on record
  and none may be asked of a supplier without the owner.
- **Cost to the order.** As alternative 1, plus a custom part in the first-article package.

## 3. The rigid stack

- **On record.** MMS sockets on the front boards and TW-SM stackers on K, gaps of 12.8, 17.0 and 18.8 mm, depth
  about 40 mm (DS-11, DS-13). All 197 K-joint stackers are soldered by hand in a second operation, on a
  registration plate (DS-29). The worst pair misses the sourced 0.07 mm limit on paper, at 0.27 mm or more; the
  owner accepted that risk and declined the test board (DS-35). Review A3: "It returns 197 hand-soldered
  stackers, the plate, about 48 fixings and the accepted misalignment."
- **The owner's word.** "the big connector is simply terrible hand work" (DS-37). This alternative was not
  recommended for that reason, and the reason stands.
- **Which ICs.** No flat link would stand on K, so no link rectangle would lie on any of the five
  (estimate). The stackers' own footprints are another matter.
  The 115 K footprints of DS-41 (116 at the DS-44 positions, DS-54) lie in the keep-outs of the 18 power
  posts, which both designs have (`reviews/da-03.md`, G2); 20 of them had no free position. None of the five
  ICs is in the retained lists of ST-04 attempts a1, c1 and a2 or in any version of `fixing-sites.json`.
  What the 197 stacker footprints and the 17 to 18 added sites would displace on K is not on record, and
  every screen predates stage 7.
- **What it needs.** The link-era state is not the rigid-era state: stage 7 moved 73 K-block packages and six
  input buffers became OPA4197IPWR (DS-143). A return means a cycle to state what comes back and what stays,
  then generator tasks for K and the front boards, a new gate rule, and the part evidence for a connector
  family from outside the usual stock (DS-13).
- **Effort (estimate).** 6 or more cycles. The widest range in this paper.
- **Unverified.** Mating at the computed misalignment (the coupon was declined); the plate; hand soldering of
  197 parts per unit; the re-placement of its own displaced footprints.
- **Cost to the order.** The largest of the five.

## 4. The cable harnesses

- **On record.** "The cable partition stays the adopted data" (DS-16). 195 harnesses: 127 of 3 contacts, 10 of
  7 and 58 of 8, with 513 signal and 380 return conductors (manager count from
  `design/partition/partition.json`, recorded with ST-04 attempt a3).
  Those are the counts at `origin/main` (`e37e0e66`). At this head `partition.json` holds 200 harnesses (127
  of 3, 10 of 7 and 63 of 8 contacts), 400 headers, and 533 signal and 400 return conductors, because stage 7
  moved 73 blocks to K and regenerated the partition, schematics and netlists (`1c786a17`), and JL, JR and K
  were synced, placed and had DRC-flagged copper stripped (`65c8dd88`). The cable design was not routed to
  completion before the campaign either (#38; routing and DRC/fill holds in `plan.md`). The case is 120 mm deep against the
  stack's 40 mm (`reviews/da-03.md`, G1; DS-94). Review A3 calls it "the last way back".
- **Which ICs.** No link field stands on K, so all five keep a place (estimate). This is the only alternative
  with design files, and those files are no longer the ones first adopted.
- **What it needs.** One cycle to state the condition of the harness-era files against today's sources: which
  later decisions (the OPA4197IPWR swap of DS-143, the S&H and other engineering gates of the release page)
  apply to them, and what the order review of #318 would then read. `osc-release-gates.mdx` says that no current
  file is declared order-ready.
- **Effort (estimate).** 2 to 4 cycles to know what returns and in what state. This is not a count to an
  order review: routing, ERC, DRC, copper extraction and #65 were open for the cable design before the
  campaign.
- **Unverified.** The harness coupling level was computed, never measured (DS-62). Assembly of the harnesses is
  hand work of another kind: review A3, F4 counts 390 plug operations, 1,822 crimps, 18 soldered wires and 87
  supports for 195 harnesses, and the release page (#65) assumes no owner electrical soldering. The owner has
  not been asked to weigh it against the stackers. The 120 mm
  depth is a product property the stack was meant to remove.
- **Cost to the order.** Unknown until the state of the files is read. It gives up the campaign's purpose.

## 5. Flat links kept, with rule exceptions

The route costing compared these in full; the S16 and S16b results do not change them.

- **Bounded growth of protected nodes (route C).** Rows-level slots exist for U5110 (5.5 mm largest growth) and
  U5210 (11.1 mm); U5209 is unlikely (19.7 mm); U8409 has none. S13 and S14 found no model headroom for growth.
- **Relaxing A8 and A9 for U8409.** S16's 24 scenes pass rows and fail only there: C8443, the decoupler of
  U8413, ends on the other face or at 16.672 mm against 5.690 mm, and R7213 ends 0.7 to 1.4 mm farther from
  U7204 (`mc04-s16-disposition-20261128.md`). Nothing on record says either is acceptable.
- **A part change for U1415 (route D) or a class-distance exception for L08 (route G).** U1415 only.
- **Taken together** these could at best cover the five by four separate exceptions, each set without electrical
  evidence. That is growth on protected parts, which S13 and S14 spoke against.
- **Cost to the order.** One cycle per exception, and bench evidence would carry what the paper cannot.

## Set aside

- **6. Floating board-to-board connectors.** A 20-contact socket is 17.4 mm long and does not fit the P windows;
  it "could serve JL and JR only, where the flat links already place" (`reviews/da-03.md`, G1). All blocking
  links are P-to-K links, so it frees none of the five.
- **7. Fewer signals crossing.** 99 of P's signals are pot wipers read on K. Review A3 ruled a change of the
  adopted partition "outside this campaign" (`reviews/da-03.md`, G1). Stage 7 has since moved 73 blocks to K
  on this branch (DS-143), and the link gate lists "a partition change" as a remedy to weigh for each of the
  five, not evaluated. It is set aside here because nothing on record costs it for these links, not because
  it is out of scope. The owner may ask for it.

## What the comparison shows

1. **No alternative is ready.** Each needs at least one cycle before anyone can say it closes the gate.
2. **Only the harnesses exist as files, and not as first adopted.** The partition at this head holds 200
   harnesses and stack-era changes; every other alternative is a ruling and a few figures.
3. **The front-face connector is the one change aimed at the direct cover.** Six links have a rear
   rectangle on one of the five ICs. It would take those off the ICs and keep the rest. Whether the fields
   find room on the front face is untested, and S12's binding causes may meet it there. Its known
   weakness, a latch closed unseen, is an assembly risk the owner would have to accept.
4. **The rigid stack and the harnesses each give up something the owner asked for:** no large hand-soldered
   connectors (DS-37), and a 40 mm instrument.
5. **Exceptions cannot close the gate on record,** because U8409 has no supported route among them.

## What this costs the E20 order

Owner decision E20 selects an externally assembled engineering prototype for the first manufacturing review
(`doc/src/content/docs/verification/osc-release-gates.mdx`). No dated order schedule was found on record, so the
cost is given in cycles before the stack question stops being a reason for the hold, all estimates; #318
leaves HOLD only when every pre-order gate of the release page passes: alternative 4, 2 to 4; alternative 1, 3 to 5 if
its first cycle is positive; alternative 2, 4 to 6; alternative 3, 6 or more; alternative 5, not reachable for
all five on record. In every case the order review reads more than check 5.

## What is the owner's to decide

Which stack the instrument has. The design authority can say what each alternative rests on and which is
cheapest to test. It does not choose the depth of the instrument, the hand work the owner will do, or a rule
exception without evidence.

## Owner options

Question: Which way should the stack go after the paper gate failed for five ICs?

| # | Label | Consequence |
| --- | --- | --- |
| 1 (recommended) | Study front-face links for the blockers | One desk study asks if the six links that stand on the five ICs can latch on the control board front face, with no slot. Room there is untested; blind latching is a known risk. Nothing changes yet. |
| 2 | Go back to rigid headers | The 197 hand-soldered stackers, the registration plate and the accepted misalignment return. The link work is set aside. Several study cycles follow; the other order-review gates stay open. |
| 3 | Fall back to the cable harnesses | Back to cables and a 120 mm case; the 40 mm stack ends. The files now hold 200 harnesses, not the 195 first adopted, and stack-era changes. A review must first state what returns. |
| 4 | Keep flat links; allow exceptions | You set a growth limit for sensitive nodes with no evidence behind it. At best two ICs clear at rows level. U8409 has no supported route this way, so the paper gate still fails. |

Recommended: 1. Reason: It is the one change that takes the blocking connectors off the face the five ICs sit on and keeps the other links. Room on the front face is untested; one desk study checks it first.

Byte counts: labels 39, 24, 32 and 33 (limit 40); consequences 197, 189, 179 and 177 (limit 200); reason 183 (limit 200).

**Why these four.** DS-60 promised three alternatives: a custom flex, the rigid headers and the harnesses. Two
are options 2 and 3. The flex is not an option of its own: alone it has less to rest on than any other, since it
helps only where a free field place exists and does nothing for L08's class distances. It is offered as a second
arm of option 1's study, if the owner says so. A partition change is not an option because nothing on record
costs it; the owner may ask for it. Option 4 is kept so that staying with the present links is on the card.

If the study of option 1 is negative, options 2 and 3 return unchanged. Each option needs a design-authority brief and an independent review
before anything runs. Nothing is bought, built or ordered, and any adopted change is a separate reviewed task
and an owner decision.

## Decision row proposed for the manager

Not appended. The manager appends it.

| ID | Date | Decision | Decided by | Basis | Reverse by |
| --- | --- | --- | --- | --- | --- |
| DS-223 | 2026-11-28 | Owner choice pending on the stack after the negative paper gate for five ICs: (1) study front-face links for the six links that stand on the five ICs (recommended; a custom flex may ride as a second arm), (2) go back to rigid headers, (3) fall back to the cable harnesses, or (4) keep flat links and allow exceptions. DS-60 promised the flex, the rigid headers and the harnesses; the front-face connector was the authority's second choice and was never on an owner card. The comparison is a desk paper; nothing is adopted, no study is admitted by it, and #318 stays HOLD until the owner answers | Owner (pending) | `mc04-stack-alternatives-20261128.md` (Revision 2), "Owner options"; `reviews/mc04-stack-alternatives-review-20261128.md`; DS-60, DS-128, DS-222 | Owner message |

## Not established

- Whether K's front face has room for six FH12 fields, and whether a latch can be closed and checked
  there. Nothing on record studies it.
- What the rigid design's own stacker footprints and added sites displace on K today. The retained post and
  fixing lists hold none of the five ICs.
- The state of the harness-era files against today's sources and the release gates.
- Any cycle count in this paper. They are estimates from S12 to S16b.
- Any price, lead time or stock for any part. None was asked for.
- Anything electrical or physical about any alternative. No alternative has a measurement.
- A dated schedule for the E20 prototype order.

## Revision 2 changes

| Review finding | Change |
| --- | --- |
| 1 (required) | Section 1 no longer says the cause is gone for all five: the review's text on S12's binding causes and S9's no-pose result is in; table cell and comparison item 3 reworded |
| 2 (required) | Six blocking links (L07 in, L13.01.02.01 named as the seventh that stands on none); "six" and "56" throughout |
| 3 (required) | The 115 footprints are the shared power-post keep-outs; none of the five ICs is in a retained list; "Not established" reworded |
| 4 (required) | Harness figures at head (200; 127, 10, 63; 533 and 400) beside those first adopted; "stands" and "adopted data" reworded; title changed |
| 5 (required) | No cycle count reaches the order review; row renamed; harness effort and cost reworded; the review's consequence texts and reason used |
| 6 (required) | "before the room study existed" replaced |
| 7 (required) | What DS-60 promised, that the front-face connector was never on an owner card, and the three G1 rows left out |
| 8 (required) | Alternative 7 set aside as uncosted, not as out of scope |
| 9 (advisory) | accepted: the folded path, bend radius and K removal are added to what stays unverified |
| 10 (advisory) | accepted: the 55 is dated, and the head reads more |
| 11 (advisory) | accepted: rectangles are cited from the S12 brief's base table |
| 12 (advisory) | accepted: the harness hand-work figures of review A3, F4 and the #65 line are added |
| 13 (advisory) | accepted: "evidence against B and C; D and G concern U1415 only" |
| 14 (advisory) | accepted: one line that route A for the other four was never run and is moot |
| 15 (advisory) | accepted through finding 3's text |
| 16 (advisory) | accepted: the review is in the Basis cell of DS-223 |

Also changed: a paragraph "Why these four" under the options, after the re-check of the option set that findings
7 and 8 called for. The four options and their order are unchanged. The figures added by the review (head
partition counts, the retained lists, commit ids) are the reviewer's readings; the author did not re-read them.
