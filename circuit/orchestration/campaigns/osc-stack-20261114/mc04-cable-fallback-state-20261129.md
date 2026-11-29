# MC04 cable fallback state: all five ICs have places in the cable boards, the files have moved since adoption, and the order is far in either design

2026-11-29. Issue #367 (MC-04 paper gate). Design authority under DS-03 (Fable design agent at high effort, model
`claude-fable-5-2`). Written at head `88a29d58` of `local/cloud-engineering-20261127`. Status: **draft, uncommitted,
pending an independent review and the owner**.

Basis: the owner chose option 1 of DS-232, "Review the cable fallback's real state" (DS-233, 2026-11-29 08:55Z).

This is a desk reading. Files were read at head and, with `git show`, at `origin/main` (`e37e0e66`). Nothing was
run, regenerated or restored, and no file but this one changed. Nothing is adopted. Every board and schematic
stays an unvalidated draft, check 5 stays NEEDS_DESIGN and #318 stays HOLD. Nothing here is a purchase, a quote
or a supplier contact.

**Strength of claims.** A figure with a file or commit beside it was read there for this review, unless it says
"review" or "commit message", in which case it is quoted. Every cycle count is an estimate. No check was run, so
every statement about ERC, DRC or routing is what a record says, not a result.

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
| Harness sizes | 127 of 3, 10 of 7, 58 of 8 contacts | 127, 10 and 63 | review of the alternatives paper, finding 4 |
| Enclosure inside depth | 120 mm, "PROPOSAL; no selected case" | the same | `partition.json`, `enclosure` |
| Partition status | `CONDITIONAL UNVALIDATED DRAFT` | the same | `partition.json`, `status` |
| K board footprints | 3986 | 4069 | `boards/osc-core/osc-core.kicad_pcb` |
| K board track segments, vias | 86 502, 6964 | 86 309, 6918 | same |
| K fitted rows | 2628 | 2695 | `design/reports/instrument-readiness.md` |
| JL, JR fitted rows | 1000, 956 | 977, 922 | same |
| Open edges on K, JL, JR | 2226, 184, 192 | `STALE/UNBOUND` for all three | same |
| Panel hardware | `placements.lock.json` | byte-equal (review of the S17 brief) | `design/grid/placements.lock.json` |

What changed the adopted files:

- **Stage 7, part A (`1c786a17`, 2026-11-22).** The partition, floorplan, schematics, netlists and reports were
  regenerated for the K block move. Commit message: 27 JL-K and 30 JR-K GH headers, native board ERC 0 errors.
- **Stage 7, part B (`65c8dd88`, 2026-11-22).** JL, JR and K were synced, placed and had DRC-flagged copper
  stripped: loss JL 1.46 %, JR 0.70 %, K 0.45 %. Commit message: no new error-severity DRC item, schematic
  parity 0.
- **DS-143.** Stage 7 moved 73 K-block packages, and six input buffers became OPA4197IPWR with a +12 V margin
  of 0 mA.
- **Size of the difference.** `git diff --stat origin/main HEAD` over `boards` and `design/partition`: 55 files,
  the K, JL and JR boards and `partition.json` (366 lines) among them.

The move put more circuits on K, so more signals cross by cable: 5 more 8-contact harnesses and 20 more signal
conductors. Whether that move helps a cable design or only served the links was not read for this review.

## The five ICs are placed in the cable boards; check 5 does not exist there

Read in `boards/osc-core/osc-core.kicad_pcb` at both revisions:

| IC | Board position (mm), rotation, face | Equal at `origin/main` and head |
| --- | --- | --- |
| U5110 | (257.93, 297.72), 90, B.Cu | yes |
| U8409 | (303.2, 242.47), −90, B.Cu | yes |
| U5209 | (257.95, 256.58), −90, B.Cu | yes |
| U5210 | (280.97, 254.7), 180, B.Cu | yes |
| U1415 | (162.95, 272.97), −90, B.Cu | yes |

These are the paper poses of `s12.BASE_ICS` with the board's (100, 50) origin added. All five are SOIC-14
footprints on K's rear face.

- **Placement: on record.** The five ICs stand in the cable board, unmoved by the campaign.
- **Check 5: not applicable.** Check 5 asks that every footprint a flat link displaces has a new position
  (DS-60). With no flat link nothing is displaced. The paper gate is a gate of the stack, not of the cables.
- **Whether those poses are clean in the cable board: NOT ESTABLISHED here.** The last record is the commit
  message of `65c8dd88` (no new error-severity DRC item on K). No DRC was run for this review, and the
  readiness report marks K's open edges `STALE/UNBOUND` at head.

## What a return to cables would need

### 1. A baseline: head, or `origin/main`

The first decision is which files are the cable design. Neither is clean.

| Baseline | For it | Against it |
| --- | --- | --- |
| Head | holds every owner decision since adoption (DS-143 among them), ERC 0 errors and parity 0 by commit message | 200 harnesses; copper stripped on three boards; open-edge counts not bound to the files; the K block move may serve nothing without links |
| `origin/main` | the 195-harness design as adopted; open edges counted (2226, 184, 192) | 326 commits behind: loses the campaign's source fixes and evidence tasks unless each is carried over by hand |

This needs one desk task and a ruling. It is not decided here. **Estimate: 1 cycle.**

### 2. Routing: the largest item, and it was open before the campaign

- At `origin/main` K has 2226 open edges, JL 184 and JR 192 (`instrument-readiness.md`). At head the counts are
  stale, and stage 7 stripped copper, so head is not ahead.
- The readiness report lists it as open at both revisions: "#311/#43: complete K routing, then fresh
  exact-byte native adoption evidence; JL/JR residual routing remains."
- **Two holds stand.** DS-06 holds K interface routing "until Gate A", and `plan.md` records "Existing routing
  holds and explicit owner DRC/fill hold". A return to cables needs DS-06 lifted by a campaign ruling and the
  owner's word on the DRC and fill hold.
- **Estimate: not given in cycles.** It is native board work under #311 and #43, larger than any study in this
  campaign, and no record sizes it.

### 3. The other pre-order gates

All from `doc/src/content/docs/verification/osc-release-gates.mdx` and `instrument-readiness.md`, open at both
revisions. None is a cable matter alone; the stack would need every one too.

| Gate | What is open |
| --- | --- |
| Accepted source and circuitry (#57, #59) | abstract source and protection boundaries to be replaced by exact circuitry; the external supply |
| S&H and SLEW | source and model engineering must pass before order review |
| Native boards and copper (#38, #39, #43) | complete routing, ERC, DRC, parity; connected-copper evidence; the control board P is still a candidate |
| #55 selector design and process | dimensioned stack, tolerances, materials, criteria |
| #64 optical and thermal design | source-backed bounds, protocol and criteria |
| #65 assembly and process | provider acceptance of every part, connector and integration step; "No owner electrical soldering assumed" |
| #21 identities | incomplete fitted identity rows: K 1140, JL 94, JR 95, EL 48, P 14 at head |
| Manufacturing package | checked revision, roster, BOM and CPL, drawings, hashes and independent review |

### 4. Harness hand work, BOM and enclosure

- **Hand work.** For the 195-harness design review A3, F4 counts 390 plug operations, 1,822 crimps, 18 soldered
  wires and 87 supports (`reviews/da-03.md`, quoted from the review of the alternatives paper, advisory 12). No
  count exists for 200 harnesses. #65 puts all of it with an external assembler.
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
| Component evidence task EV-01 (DS-111) | carries over: facts of parts the instrument has in either design |
| Design items of DS-185: eleven weak loops and the class G pre-gain stage in the model | carry over: they are about the circuit, not the stack. Not measured defects |
| OPA4197IPWR on six input buffers, +12 V margin 0 mA (DS-143) | an owner decision made for the links; whether it stays is the owner's to say with the baseline |
| Stage 7's K block move | part of the baseline question above |
| Thermal paper screen (DS-94) | its 120 mm case figures apply; a recorded risk, not a gate |
| Printed spacers and post lands of the stack (DS-38) | not used |

## Effort, as estimates, and what stays NOT RUN

| Step | Estimate |
| --- | --- |
| Baseline ruling (head or `origin/main`, DS-143, the K block move) | 1 cycle |
| Lifting DS-06 and the owner's DRC and fill hold | a ruling and an owner message |
| Restoring or regenerating the chosen baseline, with `regen-all.sh` and the KiCad oracle | 1 work cycle, more if `origin/main` is chosen and fixes are carried over |
| Routing K, JL and JR to completion (#311, #43) | not sized on record; the largest item |
| The other pre-order gates | not sized here; open before the campaign and needed by either design |

`NOT RUN` for this review, and still `NOT RUN` after it: ERC, DRC, parity, routing completion, copper
extraction, `regen-all.sh`, every physical test, and any check of the five ICs' poses against the cable
boards' own rules.

## Side by side with the stack's remaining routes

| | Cables | Flex or other connector | Moving circuits between boards | Exceptions |
| --- | --- | --- | --- | --- |
| The five ICs | placed in the board files today | unknown; U1415's links fail on the front board itself (S17) | unknown | U5110 and U5210 at rows level at best; U8409 has no supported route |
| The paper gate | not applicable | still to pass, with a new model | still to pass, after a redesign | fails on record |
| New parts | none on record | a custom flex or a new connector, with an evidence task | none known | none, or C51068 for U5110 |
| First step (estimate) | 1 cycle: the baseline | 1 evidence task and 1 study cycle | 1 desk study | an owner limit per IC, set without evidence |
| What follows | routing and the pre-order gates | a generator task, c6, checks 2 to 4, then K interface routing and the same pre-order gates | new boards, then the same | the same as the flex column, with bench risk |
| What it gives up | the 40 mm depth; about 400 plugged headers per unit | nothing yet | unknown | protection of sensitive nodes |
| Unverified | harness coupling (computed, never measured, DS-62); case fit (#65) | every property of the new part | everything | every growth figure |

Sources for the three stack columns: `mc04-s17-disposition-20261129.md` and
`mc04-stack-alternatives-20261128.md`.

## What the review shows

1. **The cable design has no blocker of the kind that stopped the stack.** All five ICs are placed, and no
   gate of the cable design asks what check 5 asks.
2. **It is not near an order.** Routing on K was 2226 open edges before the campaign and is not better now,
   and seven other gates are open. The stack would face the same gates, plus its own.
3. **The files are not the ones adopted.** A return starts with a ruling on the baseline, not with routing.
4. **The cost of the fallback is depth and harness work,** both known in kind: 120 mm against about 40 mm, and
   an external assembler for some 400 plugged headers.
5. **The stack is not disproved.** S12 to S17 show that no route with parts and rules on record places four
   ICs. A flex, another connector or a redesign remains untested, and each starts with new evidence.

## What is the owner's to decide

Which design the engineering prototype is built on. The design authority can say that the cable boards hold all
five ICs and that every remaining stack route starts with a new part or a redesign. It does not choose the depth
of the instrument or the hand work.

## Owner options

Question: Which design should the engineering prototype go forward on?

| # | Label | Consequence |
| --- | --- | --- |
| 1 (recommended) | Return to cables for the prototype | The 40 mm stack is set aside and kept on record. One task fixes which cable files are the baseline, then board routing resumes. The prototype is 120 mm deep. The order review stays held. |
| 2 | Study a flex or other connector | An evidence task for a custom flex or a top-contact connector, then a study for the three ICs with no place. New parts. U1415's links fail on the front board itself, so it may not help there. |
| 3 | Study moving circuits between boards | One desk study asks if moving circuits between the boards takes the crossings away from the four ICs. It is a redesign with no costing on record; several cycles and new board work if it holds. |
| 4 | Keep the stack; allow exceptions | You set limits for growth on sensitive nodes with no evidence behind them, per IC. U5110 could use the front-face link. U8409 still has no supported route, so the paper gate still fails. |

Recommended: 1. Reason: All five ICs already have places in the cable boards. What is left there is known work, mostly routing, which the stack needs too. Every stack route left needs a new part or a redesign first.

Byte counts: labels 34, 31, 36 and 32 (limit 40); consequences 186, 191, 192 and 186 (limit 200); reason 191 (limit 200).

On option 1: it adopts nothing by itself. The baseline ruling, the lifting of DS-06 and each regeneration are
separate reviewed steps, and the first prototype would give the bench evidence that S13 and S14 lacked. The stack
record stays, and the owner can return to it. Options 2 to 4 are as in the S17 disposition. Not offered: the
rigid headers, which the owner asked to avoid (DS-37). The owner can still ask for them.

## Decision row proposed for the manager

Not appended. The manager appends it.

| ID | Date | Decision | Decided by | Basis | Reverse by |
| --- | --- | --- | --- | --- | --- |
| DS-234 | 2026-11-29 | Owner choice pending after the cable fallback review: (1) return to cables for the prototype (recommended), (2) study a flex or other connector, (3) study moving circuits between boards, or (4) keep the stack and allow exceptions. The review is a desk reading of files at head and at origin/main (e37e0e66); nothing is adopted, no file is regenerated or restored by it, and #318 stays HOLD until the owner answers and every pre-order gate passes | Owner (pending) | `mc04-cable-fallback-state-20261129.md`, "Owner options"; DS-16, DS-233 | Owner message |

## Not established

- Which baseline is the better cable design, and whether stage 7's K block move serves a cable design.
- The open-edge counts of K, JL and JR at head.
- Whether the five ICs' poses are free of DRC items in the cable boards today.
- The size of the routing work, and of every other pre-order gate.
- The hand work for 200 harnesses.
- Anything measured, for either design.
