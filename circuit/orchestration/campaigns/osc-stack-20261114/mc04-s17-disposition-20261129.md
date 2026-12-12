# MC04-S17 disposition: result accepted; front-face links with stock cables free one IC of five at rows level, and the gate stays negative

2026-11-29. Issue #367 (MC-04 paper gate). Design authority under DS-03 (Fable design agent at high effort, model
`claude-fable-5-2`). Written at head `a3cd1177` of `local/cloud-engineering-20261127`. Status: **draft, uncommitted,
pending the manager and the owner**.

Subject: the run of MC04-S17 (`mc04-s17-report-20261129.md`, as corrected with this disposition), brief Revision 3
(`b3b70625…13c488ef`, DS-230), independent result review `reviews/mc04-s17-result-review-20261129.md`
(`a11cbedb…0d83129`, ACCEPT AFTER CORRECTIONS).

Nothing is adopted. No board, schematic, specification, BOM, gate record, generator or generated file changes.
Every board and schematic stays an unvalidated draft, check 5 stays NEEDS_DESIGN and #318 stays HOLD. Panel
hardware stays at `design/grid/placements.lock.json`. Nothing is bought, built, quoted or ordered.

Every figure below is from the report or the result review. No new count or replay was made for this document.

## Ruling on the result: accepted as rows-level geometric evidence, on two assumed models

- The run verdict `0 OF FIVE FREED TOGETHER (JOINT), 1 MORE FREED ONLY IN PER-IC SCENES (BOUNDED)` is accepted.
  The review recounted the tallies, pools and scenes, and rebuilt the U5110 scenes with its own code.
- The run had no STOP. Pins, digests, cache and durable copy verify, and the end `--check` passes.
- It is evidence at rows level on the link gate's functions and on two cable models that are ASSUMED. A12, c6,
  checks 2 to 4, routing, DRC and ERC are `NOT RUN`. It says nothing electrical and nothing about assembly.

Two points of process, both accepted:

| Point | Ruling |
| --- | --- |
| A development dry run ended in STOP 4 before the pins, because the code was edited while it ran | not a stop of the recorded run: it lay on scratch paths only, Ruling F7 allows dry runs before pins, and the recorded run ran every control for real. Recorded in DS-231 |
| r1 and r2 are reported rounded half-even, where plain `r4` gives 8.6483 for the brief's M5 figure 8.6482 | accepted: the brief's printed figures hold, `r4` is kept for every rectangle, no test reads r1 or r2, and the choice was pinned and disclosed. The brief is a pinned source and is not edited; this row is the record |

## What the result shows

| IC | Verdict | What it rests on |
| --- | --- | --- |
| U5110 | `FREED AT ROWS LEVEL`, per-IC scenes only | 8 scenes (5 distinct row results) pass rows and stage 3 full: 4 on the S path with C51068, 4 on the U-fold with the record's cable C29534 |
| U5210 | `COVER CLEARED, STILL BLOCKED (BOUNDED)` | all 112 scenes clear the cover and fail A2: R8431, U8411 and R8444 (protected, DS-150), and U4507 and U8407 on K's front face |
| U1415 | `NO FRONT-FACE PLACE` | no candidate of L07 or L08 passes, on either path, in either arm; they fail on the front board and in the gap, before any K-side test |
| U8409 | `NO FRONT-FACE PLACE` | no candidate of L03.01 passes; the gap and protected parts under the K field |
| U5209 | `NO FRONT-FACE PLACE` | no candidate of L13.01.01.02 passes; the gap, K front keep-outs, other links' slots and protected parts |

- **The three negatives are complete inside their grids.** Arm A has no cap, and every arm B census finished
  (under 8 s each). No `(BOUNDED)` applies to them.
- **The alternatives paper's caution held.** It expected a crowded front face near these ICs. Four of the six
  links have no legal place there at all.
- **S12's binding cause is confirmed for U5210.** With the cover gone, the protected neighbours still block it.
- **No joint scene passes.** The joint failure is U5210's alone: moving U5110's link adds no failure.

## What the result does not show

- **That a front-face link can be built.** The U-fold and the S path are models. No bend radius is SOURCED for
  either stock cable: the U-fold assumes 8.5 mm and the S path two bends at 2.4 mm.
- **That U5110's U-fold scenes have margin.** The four replayed ones lie at the edge of the cable window: r2 is
  4.0232 to 4.3982 mm against the 4.0 mm minimum. They displace five footprints of K's front face, the trimmer
  RV5204 among them. The S-path scenes displace one or two, and need C51068, a new BOM line.
- **That U5110's scenes hold with other changes.** They are whole-K scenes with the other 61 links at their
  record. They have not been replayed with any remedy for the other four ICs.
- **Anything about assembly.** A latch closed unseen in a 17 mm gap; the 1.0 mm latch margin ASSUMED on the
  front face; access order, threading and K removal `NOT RUN`.
- **Pin numbering.** The K connector sits on the other face, and on the U-fold opens the other way, so its
  numbering against the conductors may be mirrored. `NOT RUN`.
- **Heights.** No footprint height is retained, so parts under a loop are listed and not judged.
- **Other parts and places.** A top-contact or dual-contact connector, a flex, a front opening beyond 36 mm of
  the record centre, or an offset between arm B's 1.0 mm steps.
- **U5210 beyond its pools.** 2 of 10 arm A candidates and 12 of 32 arm B spots were not replayed.

A note for a later study: the arm B census keeps tallies and pool candidates only, so its tallies can be
recomputed but not recounted from the cache (review, finding 11).

## What this means for the order gate

- **Four ICs stay open:** U8409, U5209, U5210 and U1415. Check 5 stays NEEDS_DESIGN and #318 stays HOLD.
- **U5110 has a candidate remedy on record, not a remedy.** It is unadopted, rests on an assumed model, and
  must be replayed together with whatever the other four get before it counts.
- **Stock parts are exhausted for the front face.** With the cables and connectors on record, the front-face
  route frees one IC of five at rows level.
- **After S12 to S17** no route with support on record closes the gate for all five: connector moves (S12, S15),
  node budgets (S13, S14), a re-plan of L03.01 (S16, S16b) and front-face links (S17).

## Where that leaves the five ICs

What is left is of three kinds, and none is a placement search with the parts and rules on record:

- **A new part.** A custom flex with a shaped tail, or a top-contact or dual-contact connector. Each needs an
  evidence task and a model the gate does not have. S17 shows what a shaped tail would have to avoid, and for
  L07 and L08 the obstacle is the front board's own rear face and the gap, which a different K connector does
  not change.
- **A redesign.** A partition change that moves circuits between boards. The link gate lists it as a remedy
  not evaluated; nothing on record costs it (`mc04-stack-alternatives-20261128.md`, alternative 7).
- **A fallback or an exception.** The cable harnesses, whose files at this head hold 200 harnesses and
  stack-era changes and whose state against the order gates has not been read; the rigid headers, which return
  197 hand-soldered stackers (DS-29, DS-37); or rule exceptions without evidence, which still leave U8409
  without a supported route (same paper, alternatives 3, 4 and 5).

The design authority's judgement: the stock-part routes for the 40 mm flat-link stack are now tested, and four
ICs remain. Before more study is spent on new parts or a redesign, the owner should know what the fallback
would really cost. The alternatives paper could not say: "Unknown until the state of the files is read."

## What is the owner's to decide

Whether to keep working toward the 40 mm stack with new parts or a redesign, to accept exceptions, or to look
at the fallback. The design authority rules on evidence and on rules of study; it does not choose the depth of
the instrument, a new part or an exception.

## Owner options

Question: What should happen next for the five ICs after front-face links freed only one?

| # | Label | Consequence |
| --- | --- | --- |
| 1 (recommended) | Review the cable fallback's real state | One desk review states what the cable design at this head holds and what an order review would still need. Nothing changes and the stack is not given up. You then choose with both costs known. |
| 2 | Study a flex or other connector | An evidence task for a custom flex or a top-contact connector, then a study for the three ICs with no place. New parts. U1415's links fail on the front board itself, so it may not help there. |
| 3 | Study moving circuits between boards | One desk study asks if moving circuits between the boards takes the crossings away from the four ICs. It is a redesign with no costing on record; several cycles and new board work if it holds. |
| 4 | Keep the stack; allow exceptions | You set limits for growth on sensitive nodes with no evidence behind them, per IC. U5110 could use the front-face link. U8409 still has no supported route, so the paper gate still fails. |

Recommended: 1. Reason: Seven studies found no stock-part route for four of the five ICs. Every remaining stack route needs a new part or a redesign. The cost of the fallback is the one figure still missing.

Byte counts: labels 38, 31, 36 and 32 (limit 40); consequences 192, 191, 192 and 186 (limit 200); reason 183 (limit 200).

Not offered: the rigid headers, because the owner asked to avoid that hand work (DS-37), and a wider search of
the same kind, because S17's negatives are complete on their grids. The owner can still ask for either. Option 1
adopts nothing and decides nothing about the stack: it is a reading of files, and the choice between the stack
and the cables stays with the owner afterwards. Options 2 and 3 each need a design-authority brief and an
independent review before anything runs, and option 2 may not ask a supplier anything without the owner. Any
adopted change is a separate reviewed task and an owner decision.

## Decision rows proposed for the manager

Not appended. The manager appends them.

| ID | Date | Decision | Decided by | Basis | Reverse by |
| --- | --- | --- | --- | --- | --- |
| DS-231 | 2026-11-29 | MC04-S17 (code and pins at 28ed1492, result at 396f0e9e, no STOP) is accepted as rows-level geometric evidence with its bounds, on two ASSUMED cable models: `0 OF FIVE FREED TOGETHER (JOINT), 1 MORE FREED ONLY IN PER-IC SCENES (BOUNDED)`. U5110 is `FREED AT ROWS LEVEL` in per-IC scenes only, on the S path with C51068 (a new BOM line) and on the U-fold with the record's C29534 at the edge of the cable window; U5210 is `COVER CLEARED, STILL BLOCKED (BOUNDED)` on R8431, U8411 and R8444 (DS-150) and on U4507 and U8407; U1415, U8409 and U5209 are `NO FRONT-FACE PLACE`, complete on the brief's grids for both stock paths and both arms. Nothing is said about a top-contact or dual-contact connector, a flex, an opening beyond 36 mm, bend radii (none SOURCED), blind latching, pin numbering, part heights or anything electrical. U5110's scenes are kept on record as a candidate, not adopted, and must be replayed with any remedy for the other four ICs before they count. Four ICs stay open, check 5 stays NEEDS_DESIGN and #318 stays HOLD. Also recorded: a development dry run ended in STOP 4 before the pins, on scratch paths only, and is no stop of the recorded run; r1 and r2 are reported rounded half-even where the brief's M5 reads 8.6482, with `r4` kept for every rectangle, and the pinned brief is not edited for it | Design authority (DS-03: Fable agent at high effort), owner notified | `mc04-s17-disposition-20261129.md`; `mc04-s17-report-20261129.md` as corrected; `reviews/mc04-s17-result-review-20261129.md` (a11cbedb…); DS-225 to DS-230 | Design-authority ruling |
| DS-232 | 2026-11-29 | Owner choice pending after S17: (1) review the cable fallback's real state (recommended), (2) study a flex or other connector for the ICs with no front-face place, (3) study moving circuits between boards, or (4) keep the stack and allow exceptions. Nothing is adopted, #318 stays HOLD and no rule, part or link changes until the owner answers | Owner (pending) | `mc04-s17-disposition-20261129.md`, "Owner options" | Owner message |

## Corrections made with this disposition

`mc04-s17-report-20261129.md`: the six required findings of the result review and advisories 7, 8, 9, 10 and
12, listed in its last section. The report is not a pinned source: `pins.json` pins one campaign file, the
brief. Advisory 13 asked for a brief erratum; the brief is pinned, so the rounding is recorded here and in
DS-231 instead.

## Not established

- Whether either cable model can be built, plugged, latched or inspected.
- Whether U5110's scenes hold together with a remedy for the other four ICs.
- Whether a flex, another connector type or a partition change frees any of the four.
- The state of the cable design's files against today's sources and the order gates.
- Anything electrical for any scene.
