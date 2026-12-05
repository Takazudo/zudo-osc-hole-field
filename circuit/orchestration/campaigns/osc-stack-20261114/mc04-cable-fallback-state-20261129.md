# MC04 cable fallback state: all five ICs have places in the cable boards, the files have moved since adoption, and the order is far in either design

2026-11-29. Issue #367 (MC-04 paper gate). Design authority under DS-03 (Fable design agent at high effort, model
`claude-fable-5-2`). Written at head `88a29d58` of `local/cloud-engineering-20261127`; **Revision 2**, edited at
head `43cd8cb0` after the independent review `reviews/mc04-cable-fallback-state-review-20261129.md` (ACCEPT AFTER
CORRECTIONS). Status: **draft, Revision 2 uncommitted, pending the owner**. The revision log is at the end.

Basis: the owner chose option 1 of DS-232, "Review the cable fallback's real state" (DS-233, 2026-11-29 08:55Z).

This is a desk reading. Files were read at head and, with `git show`, at `origin/main` (`e37e0e66`). Nothing was
run, regenerated or restored, and no file but this one changed. Nothing is adopted. Every board and schematic
stays an unvalidated draft, check 5 stays NEEDS_DESIGN and #318 stays HOLD. Nothing here is a purchase, a quote
or a supplier contact.

**Strength of claims.** A figure with a file or commit beside it was read there for this review, unless it says
"review" or "commit message", in which case it is quoted. Every cycle count is an estimate. No check was run, so
every statement about ERC, DRC or routing is what a record says, not a result. Passages marked "(review)" in
Revision 2 are the independent reviewer's readings and counts, taken over and not re-read here, except that the
22 crossings of `indicator_led_bridge_one_span` were re-counted (22 at head, 0 at `origin/main`).

## What "the cable design" is today

The head is 326 commits ahead of `origin/main` and 6 behind (`git rev-list --left-right --count`). The cable
partition "stays the adopted data" (DS-16), and the flat-link stack lives on candidate files under
`design/stack/`. The board files hold no FH12 connector at either revision (K board read at both). So the boards
at head are still cable boards. They are not the boards first adopted: the stack campaign changed the adopted
files too.

| Item | `origin/main` (`e37e0e66`) | Head (`88a29d58`) | Source |
| --- | --- | --- | --- |
| Harnesses | 195 | 200 | `design/partition/partition.json`, `counts` |
| Headers, header contacts | 390, 1830 | 400, 1910 | same |
| Signal and return conductors | 513, 380 | 533, 400 | same |
| Harness sizes | 127 of 3, 10 of 7, 58 of 8 contacts | 127, 10 and 63 | review of the alternatives paper, finding 4; re-counted (review) |
| Enclosure inside depth | 120 mm, "PROPOSAL; no selected case" | the same | `partition.json`, `enclosure` |
| Partition status | `CONDITIONAL UNVALIDATED DRAFT` | the same | `partition.json`, `status` |
| K board footprints | 3986 | 4069 | `boards/osc-core/osc-core.kicad_pcb` |
| K board track segments, vias | 86 502, 6964 | 86 309, 6918 | same |
| K board footprints by kind | | 83 more: 44 SOD-123, 12 C0603, 11 R0603, 6 SOIC-14, 5 GH8 headers, 5 service holes | (review) |
| K fitted rows | 2628 | 2695 | `design/reports/instrument-readiness.md` |
| JL, JR fitted rows | 1000, 956 | 977, 922 | same |
| Open edges on K, JL, JR | 2226, 184, 192 | `STALE/UNBOUND` for all three | same |
| Panel hardware | `placements.lock.json` | byte-equal (review of the S17 brief) | `design/grid/placements.lock.json` |

What changed the adopted files. Four commits changed board files since `origin/main` (`0805e6b2`, `f3e5b35c`,
`65c8dd88`, `23fa1221`), and seven changed `partition.json` (review):

- **Stage 7, part A (`1c786a17`, 2026-11-22).** The partition, floorplan, schematics, netlists and reports were
  regenerated for the K block move. Commit message: 27 JL-K and 30 JR-K GH headers, native board ERC 0 errors.
- **Stage 7, part B (`65c8dd88`, 2026-11-22).** JL, JR and K were synced, placed and had DRC-flagged copper
  stripped: loss JL 1.46 %, JR 0.70 %, K 0.45 %. Commit message: no new error-severity DRC item, schematic
  parity 0.
- **Stage 5 (`bd76809a`, 2026-11-21).** Outputs regenerated for the OPA4197IPWR swap of DS-143; no board
  file changed.
- **Stage 6 (`0805e6b2`, `f3e5b35c`, 2026-11-22).** JL and JR were synced with the swap and brought to
  their floorplan poses, and copper was stripped before stage 7. Commit messages: 217 routed items
  (117.5 mm on 48 nets) at the six swapped packages; then 129 items on JL (116.0 mm, 0.58 % of the
  pre-stage-6 routed length) and 21 on JR (1.1 mm); 34 JL and 9 JR parts moved. "The re-route of JL/JR
  is deferred to after stage 7 (OPEN)."
- **Stage 7, revision 13 (`23fa1221`, 2026-11-22).** JR step 7 redone; four parts moved, no copper
  stripped. The JL and JR boards at head are this commit's.
- Whether the stage 7 loss figures include the stage 6 strips was not read.
- **DS-143.** Stage 7 moved 73 K-block packages, and six input buffers became OPA4197IPWR with a +12 V margin
  of 0 mA. The 73 was not reconciled with the 83 footprints K gained, nor with the fitted rows (K +67, JL −23,
  JR −34).
- **Size of the difference.** `git diff --stat origin/main HEAD` over `boards` and `design/partition`: 55 files,
  the K, JL and JR boards and `partition.json` (366 lines) among them.

The move was a remedy of the stack. The owner chose option D of `mc04-remedy-decision-packet-20261120.md`
on 2026-11-21, and the stage 7 brief moved six front-board blocks (U1417, U2119, U2218, U4347, U4348,
U8318) to K because flat links displaced them. The brief calls the GH headers "the interim interconnect
that Gate A replaces with the stack links". For a cable design the record shows only costs: 5 more
8-contact harnesses, 20 more signal conductors, and 22 crossings of the new kind
`indicator_led_bridge_one_span` (`design/reports/io-partition.json`; none at `origin/main`). Those LED
nets sit inside op-amp feedback loops. Their margin was simulated for one cable of 7.2 pF against an
ASSUMED 45° (53.8° at 7.2 pF, 48.1° at 15 pF). No record read here compares a GH harness with that
capacitance. No benefit of the move to a cable design is on record. (Paragraph from the review, finding 2.)

## The five ICs are placed in the cable boards; check 5 is not applicable there, which is not a pass

Read in `boards/osc-core/osc-core.kicad_pcb` at both revisions:

| IC | Board position (mm), rotation, face | Equal at `origin/main` and head |
| --- | --- | --- |
| U5110 | (257.93, 297.72), 90, B.Cu | yes |
| U8409 | (303.2, 242.47), −90, B.Cu | yes |
| U5209 | (257.95, 256.58), −90, B.Cu | yes |
| U5210 | (280.97, 254.7), 180, B.Cu | yes |
| U1415 | (162.95, 272.97), −90, B.Cu | yes |

Position and face equal `s12.BASE_ICS` with the board's (100, 50) origin added. `BASE_ICS` holds no rotation;
the rotations are those of `design/partition/floorplan-candidate.json`, equal at both revisions (review). All
five are SOIC-14 footprints on K's rear face.

- **Placement: on record.** The five ICs stand in the cable board, unmoved by the campaign.
- **Neighbours: unchanged (review).** The parts within ±10 mm of each of the five IC centres are the same
  references at the same positions at both revisions (30, 33, 33, 28 and 33 neighbours); only
  `MH_K-SERVICE-*` references were renumbered.
- **Check 5: not applicable, which is not a pass.** Check 5 asks that every footprint a flat link
  displaces has a new position (DS-60). With no flat link nothing is displaced. In the cable design the
  same question is asked of every footprint by native DRC, under the native-boards gate, and that gate is
  open. Check 5 itself stays NEEDS_DESIGN for the stack.
- **Whether those poses are clean in the cable board: a record of 2026-11-22, NOT ESTABLISHED here.** The
  commit message of `65c8dd88` says no new error-severity DRC item on K.
  `mc04-s7-partb/drc-final-osc-core.json` (2026-11-22, the same board bytes as head) lists no error-severity
  row; `track_dangling` rose from 5 to 98 and `via_dangling` from 0 to 16; 499 unconnected items before and
  after (review). How 499 relates to the 2226 open edges of the readiness report was not read. No DRC was
  run for this review, and the readiness report marks K's open edges `STALE/UNBOUND` at head.

## What a return to cables would need

### 1. A baseline: head, `origin/main`, or head with stages 5 to 7 reverted

The first decision is which files are the cable design. There are three candidates and none is clean.

| Baseline | For it | Against it |
| --- | --- | --- |
| Head | holds the campaign's work after 2026-11-16; ERC 0 errors and parity 0 by commit message; K DRC with no error-severity row in the retained `drc-final-osc-core.json` | 200 harnesses; copper stripped on three boards in stages 6 and 7; open-edge counts not bound to the files; the K block move and the OPA4197IPWR swap (+12 V margin 0 mA) were made for the links and show no cable benefit on record; 22 LED-loop crossings not evaluated on a GH harness |
| `origin/main` | the 195-harness design as adopted; open edges counted (2226, 184, 192); the six input buffers in SOIC-14 with the +12 V margin kept on 2026-11-04; no LED-loop crossing | loses the campaign's work after the merge base `690366aa` (2026-11-16) unless it is carried over; EV-01 is already on `origin/main` |
| Head with stages 5 to 7 reverted in the sources and regenerated | keeps the later evidence and tools | not costed; needs `regen-all.sh` and the KiCad oracle, and a ruling on DS-143 from the owner |

The swap of DS-143 was the owner's card "Try a smaller chip package": TSSOP-14 in place of SOIC-14 on six
front-board input buffers, to make room beside the links. It takes the +12 V margin to 0 mA (+25.0 mA maximum
per analog rail), and no cable benefit is on record (review, finding 3).

This needs one reviewed desk task that proposes a baseline, and a ruling; whether DS-143 stays is the owner's.
It is not decided here, and option 1 below does not decide it. Scope of that task: the three candidates above;
the 22 LED-loop crossings on a GH harness; and the head's new GH header sites, which were chosen around stack
fixings. The stage 7 brief keeps a `KNOWN_FIXING_CONFLICTS` pin for JL-P utility header 4 against sleeve
SLV-L1, "OPEN for the Gate A mechanical review" (review, advisory 13). **Estimate: 1 cycle.**

### 2. Routing: the largest item, and it was open before the campaign

- At `origin/main` K has 2226 open edges, JL 184 and JR 192 (`instrument-readiness.md`). At head the counts are
  stale, and stages 6 and 7 stripped copper on JL, JR and K, so head is not ahead.
- The readiness report lists it as open at both revisions: "#311/#43: complete K routing, then fresh
  exact-byte native adoption evidence; JL/JR residual routing remains."
- **Two holds stand.** DS-06 holds K interface routing "until Gate A", and `plan.md` records "Existing routing
  holds and explicit owner DRC/fill hold". DS-06 holds K interface routing only, and its basis is "the copper
  features the stack replaces"; a return to cables answers that reason. Its lifting is then a consequence of
  the owner's choice, made by a campaign ruling (its "Reverse by" is "Campaign revision"), not a further owner
  decision. The DRC and fill hold stays the owner's.
- **Estimate: not given in cycles.** It is native board work under #311 and #43, larger than any study in this
  campaign, and no record sizes it.

### 3. The other pre-order gates

The eight gates of `doc/src/content/docs/verification/osc-release-gates.mdx` (unchanged between the
revisions), then two open requirements of `instrument-readiness.md`. All are open at both revisions. None is a
cable matter alone; the stack would need every one too, by name.

| Gate | What is open |
| --- | --- |
| Accepted source and circuitry (#59) | abstract source and protection boundaries to be replaced by exact circuitry; the rail and current ledger, tighter at head (+12 V margin 0 mA) than at `origin/main` |
| S&H and SLEW | source and model engineering must pass before order review |
| Native boards and copper (#38, #39, #43) | complete routing, ERC, DRC, parity; connected-copper evidence; the control board P is still a candidate |
| #55 selector design and process | dimensioned stack, tolerances, materials, criteria |
| #64 optical and thermal design | source-backed bounds, protocol and criteria |
| #57 source realization | exact realizable external supply and interface, programmed image, protections and first-power procedure |
| #65 assembly and process | provider acceptance of every part, connector and integration step; "No owner electrical soldering assumed" |
| Manufacturing package | checked revision, roster, BOM and CPL, drawings, hashes and independent review |
| Readiness report: #21 identities | incomplete fitted identity rows: K 1140, JL 94, JR 95, EL 48, P 14 at head |
| Readiness report: ENV G07 and D4233 | "Owner-confirmed ENV G07 semantics require implementation and timing verification; any provisional D4233/SEL acceptance remains separate" |

The gates are the same by name. What each must show differs between the designs and between the baselines. For
#65 and the manufacturing package the cable design needs provider acceptance and drawings for 200 (or 195)
crimped harnesses and 87 supports; the stack needs them for the links, and its own paper gate of five checks
besides (DS-41 as amended; Gate A-physical was withdrawn by DS-35).

### 4. Harness hand work, BOM and enclosure

- **Hand work.** For the 195-harness design review A3, F4 counts 390 plug operations, 1,822 crimps, 18 soldered
  wires and 87 supports (`reviews/da-03.md`, quoted from the review of the alternatives paper, advisory 12). For
  200 harnesses, DERIVED by the same rule from `partition.json` at head: 400 plug operations, 1,902 crimps
  (1910 − 2 × 4), 18 soldered wires and 87 supports (the last two counted at head by the review). #65 puts
  all of it with an external assembler.
- **BOM.** GH headers, mates, contacts and wire are in the cable design already. The readiness report says
  harnesses, mates, contacts, wire and supports are "separate assembly obligations" and not in the PCB
  population count. Supplier availability is "UNKNOWN" there.
- **Enclosure.** 120 mm inside depth, a proposal with "no selected case"; #65 stiffness and fit are `NOT RUN`
  (`partition.json`). The stack aimed at about 40 mm (DS-13).

### 5. What of the stack work carries over, and what is lost

| Work | Fate on a return to cables |
| --- | --- |
| `design/stack/` candidates, the link gate, studies S12 to S17 | not used; kept as the record of why the stack was set aside |
| Connector and cable evidence for FH12 and the flat cables (ST-01 tasks) | not used |
| Component evidence task EV-01 (DS-111) | carries over: facts of parts the instrument has in either design; already on `origin/main` |
| Design items of DS-185: eleven weak loops and the class G pre-gain stage in the model | carry over: they are about the circuit, not the stack. Not measured defects |
| OPA4197IPWR on six input buffers, +12 V margin 0 mA (DS-143) | an owner decision made for the links, with a rail cost and no cable benefit on record; whether it stays is the owner's to say with the baseline |
| Stage 7's K block move | made for the links; costs and no benefit for cables on record; part of the baseline question above |
| Thermal paper screen (DS-94) | its 120 mm case figures apply; a recorded risk, not a gate |
| Printed spacers and post lands of the stack (DS-38) | not used |

## Effort, as estimates, and what stays NOT RUN

| Step | Estimate |
| --- | --- |
| Reviewed baseline task and ruling (three candidates, DS-143, the K block move) | 1 cycle |
| Lifting DS-06 and the owner's DRC and fill hold | a ruling and an owner message |
| Restoring or regenerating the chosen baseline, with `regen-all.sh` and the KiCad oracle | 1 work cycle, more if `origin/main` is chosen and work is carried over; the reverted head is not costed |
| Routing K, JL and JR to completion (#311, #43) | not sized on record; the largest item |
| The other pre-order gates | not sized here; open before the campaign and needed by either design |

`NOT RUN` for this review, and still `NOT RUN` after it: ERC, DRC, parity, routing completion, copper
extraction, `regen-all.sh`, every physical test, and any check of the five ICs' poses against the cable
boards' own rules.

## Side by side with the stack's remaining routes

| | Cables | Flex or other connector | Moving circuits between boards | Exceptions |
| --- | --- | --- | --- | --- |
| The five ICs | placed in the board files today | unknown; U1415's links fail on the front board itself (S17) | unknown | U5110 and U5210 at rows level at best; U8409 has no supported route |
| The paper gate | not applicable (not a pass); native DRC open | still to pass, with a new model | still to pass, after a redesign | fails on record |
| New parts | none on record | a custom flex or a new connector, with an evidence task | none known | none, or C51068 for U5110 |
| First step (estimate) | 1 cycle: the baseline | 1 evidence task and 1 study cycle | 1 desk study | an owner limit per IC, set without evidence |
| What follows | lifting two holds, routing and the pre-order gates | a generator task, c6, checks 2 to 4, then K interface routing and the same pre-order gates | new boards, then the same | the same as the flex column, with bench risk |
| What it gives up | the 40 mm depth; about 400 plugged headers per unit | nothing yet | unknown | protection of sensitive nodes |
| Unverified | harness coupling (computed, never measured, DS-62); case fit (#65) | every property of the new part | everything | every growth figure |

Sources for the three stack columns: `mc04-s17-disposition-20261129.md` and
`mc04-stack-alternatives-20261128.md`.

## What the review shows

1. **The cable design has no blocker on record of the kind that stopped the stack.** All five ICs are
   placed at both revisions with unchanged neighbours. Whether their poses pass the cable boards' own DRC
   is a record of 2026-11-22, not a result of this review.
2. **It is not near an order.** Routing on K was 2226 open edges before the campaign and is not better now.
   All eight gates of the release-gates page are open, the native-boards gate with that routing among them.
   The stack would face the same gates by name, plus its own.
3. **The files are not the ones adopted, and the head carries stack remedies.** Stages 5 to 7 and the
   OPA4197IPWR swap were made for the links and bring a cable design only costs on record. A return starts
   with a reviewed baseline task among three candidates, not with routing.
4. **The cost of the fallback is depth and harness work,** both known in kind: a proposed 120 mm inside depth
   against about 40 mm, and an external assembler for some 400 plugged headers.
5. **The stack is not disproved.** S12 to S17 show that no route with parts and rules on record places four
   ICs. A flex, another connector or a redesign remains untested, and each starts with new evidence.

## What is the owner's to decide

Which design the engineering prototype is built on. The design authority can say that the cable boards hold all
five ICs and that every remaining stack route starts with a new part or a redesign. It does not choose the depth
of the instrument or the hand work. The recommendation is on the next engineering step only; depth and hand
work are the owner's to weigh. It is an engineering judgement: option 1 is the only route whose next step
needs no new part and no redesign. It is not shown to be the shorter way to an order.

## Owner options

Question: Which design should the engineering prototype go forward on?

| # | Label | Consequence |
| --- | --- | --- |
| 1 (recommended) | Return to cables for the prototype | The 40 mm stack is set aside, kept on record. A reviewed task proposes the cable baseline; this card does not pick it. Routing waits for DS-06 and the DRC and fill hold. Depth: the 120 mm proposal. |
| 2 | Study a flex or other connector | An evidence task for a custom flex or a top-contact connector, then a study for the three ICs with no place. New parts. U1415's links fail on the front board itself, so it may not help there. |
| 3 | Study moving circuits between boards | One desk study asks if moving circuits between the boards takes the crossings away from the four ICs. It is a redesign with no costing on record; several cycles and new board work if it holds. |
| 4 | Keep the stack; allow exceptions | You set limits for growth on sensitive nodes with no evidence behind them, per IC. U5110 could use the front-face link. U8409 still has no supported route, so the paper gate still fails. |

Recommended: 1. Reason: All five ICs have places in the cable boards. The work left there is known in kind, not sized; routing is the largest. Every stack route left needs a new part or a redesign first.

Byte counts: labels 34, 31, 36 and 32 (limit 40); consequences 197, 191, 192 and 186 (limit 200); reason 179 (limit 200).

On option 1: it adopts nothing by itself, and #318 stays HOLD. It does not choose the baseline. The baseline
is a real choice among three candidates (head, `origin/main`, or head with stages 5 to 7 reverted and
regenerated), and it is left to one reviewed baseline task and a ruling, with DS-143 put to the owner there.
The option set was re-checked for Revision 2 on that point: splitting option 1 by baseline would ask the owner
to choose between file sets that no task has yet compared, and would push the card past four places, so the
card stays at four. The baseline task, the lifting of DS-06 and each regeneration are separate reviewed steps,
and the first prototype would give the bench evidence that S13 and S14 lacked. The stack record stays, and the
owner can return to it. Options 2 to 4 are as in the S17 disposition. Not offered: the rigid headers, which
the owner asked to avoid (DS-37). The owner can still ask for them.

The owner can ask for the baseline task and the evidence task of option 2 together; neither starts routing.

## Decision row proposed for the manager

Not appended. The manager appends it.

| ID | Date | Decision | Decided by | Basis | Reverse by |
| --- | --- | --- | --- | --- | --- |
| DS-234 | 2026-11-29 | Owner choice pending after the cable fallback review: (1) return to cables for the prototype (recommended), (2) study a flex or other connector, (3) study moving circuits between boards, or (4) keep the stack and allow exceptions. Option 1 does not choose the cable baseline: head, origin/main (e37e0e66), or head with stages 5 to 7 reverted and regenerated is left to one reviewed baseline task and a ruling, with DS-143 put to the owner there; routing waits for DS-06 and the owner's DRC and fill hold to be lifted. The owner can ask for the baseline task and the evidence task of option 2 together. The review (Revision 2) is a desk reading of files at head and at origin/main; nothing is adopted, no file is regenerated or restored by it, and #318 stays HOLD until the owner answers and every pre-order gate passes | Owner (pending) | `mc04-cable-fallback-state-20261129.md` Revision 2, "Owner options"; its review `reviews/mc04-cable-fallback-state-review-20261129.md`; DS-16, DS-143, DS-233 | Owner message |

## Not established

- Which baseline is the better cable design, and whether the stage 7 crossings hold their model margin on a GH
  harness.
- The open-edge counts of K, JL and JR at head.
- Whether the five ICs' poses are free of DRC items in the cable boards today (a record of 2026-11-22 exists;
  no run here).
- The size of the routing work, and of every other pre-order gate.
- Anything measured, for either design.

## Revision log

- **Revision 1** (SHA-256 `500efb2b4bc58edbd59530f3fe34ac03ed17af38aa8d4400e4e9c57756ab74d3`, head `88a29d58`).
  First issue.
- **Revision 2** (edited at head `43cd8cb0`). After `reviews/mc04-cable-fallback-state-review-20261129.md`,
  ACCEPT AFTER CORRECTIONS: six required corrections and ten advisories, all re-counted figures confirmed. No
  count changed.

| Finding | Applied |
| --- | --- |
| 1 REQUIRED, change list incomplete | stages 5 and 6 and `23fa1221` added with the review's text; "stages 6 and 7 stripped copper on JL, JR and K" in section 2 |
| 2 REQUIRED, stage 7 motive | paragraph replaced with the review's text; first "Not established" bullet replaced |
| 3 REQUIRED, DS-143 a cable cost | baseline table replaced with the review's three rows (third baseline, EV-01 already on `origin/main`); carry-over row replaced |
| 4 REQUIRED, check 5 | bullet, item 1 of "What the review shows" and the side-by-side cell replaced with the review's text; section heading changed to match |
| 5 REQUIRED, option 1 consequence | "then board routing resumes" removed and the two holds and the 120 mm proposal named. The review's 195-byte text was changed on the coordinator's instruction so that the consequence says the baseline is left to a reviewed task; "#318 stays HOLD" moved from the consequence to the text under the card and to DS-234. Item 4 reads "a proposed 120 mm inside depth" |
| 6 REQUIRED, reason | replaced with the review's text, 179 bytes; the judgement sentence added under "What is the owner's to decide" |
| 7 ADVISORY | taken: retained DRC summary cited |
| 8 ADVISORY | taken: neighbour finding stated, as the review's count |
| 9 ADVISORY | taken: rotations cited to `floorplan-candidate.json` |
| 10 ADVISORY | taken: #57 has its own row, #21 and ENV G07/D4233 are marked as readiness-report items, the sentence on gate content added; "seven other gates" now reads "all eight gates of the release-gates page" |
| 11 ADVISORY | taken: hand work for 200 harnesses given as DERIVED; bullet dropped from "Not established" |
| 12 ADVISORY | taken: the 83 footprints and the fitted-row changes stated; 73 marked not reconciled |
| 13 ADVISORY | taken: the `KNOWN_FIXING_CONFLICTS` pin named in the baseline task's scope |
| 14 ADVISORY | taken: option 1 does not choose the baseline; the sentence on running the two tasks together added under the card, not as an option |
| 15 ADVISORY | taken: sentence added |
| 16 ADVISORY | taken: DS-06 lifting worded as a campaign ruling that follows the owner's choice; the DRC and fill hold stays the owner's |

Option set re-checked: four options kept, option 1 still recommended, baseline left to the reviewed baseline
task. DS-234 text updated.
