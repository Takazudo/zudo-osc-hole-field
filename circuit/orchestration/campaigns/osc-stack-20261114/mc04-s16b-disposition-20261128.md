# MC04-S16b disposition: result accepted as bounded rows-level evidence; the end-check STOP does not void it; the stop rule holds

2026-11-28. Issue #367 (MC-04 paper gate). Design authority under DS-03 (Fable design agent at high effort, model
`claude-fable-5-2`). Written at head `c4b4a656` of `local/cloud-engineering-20261127`. Status: **draft, uncommitted,
pending the manager and the owner**.

Subject: run 2 of MC04-S16b (`mc04-s16b-report-20261128.md`, as corrected with this disposition), brief Revision 2
with erratum 1 (`fa8dde3e…e9dc0bb6`), independent result review `reviews/mc04-s16b-result-review-20261128.md`
(`d4dfd850…f50c6c`, ACCEPT AFTER CORRECTIONS).

Nothing is adopted. No board, schematic, specification, BOM, gate record, generator or generated file changes.
Every board and schematic stays an unvalidated draft, check 5 stays NEEDS_DESIGN and #318 stays HOLD. Panel
hardware stays at `design/grid/placements.lock.json`. Nothing is bought, built or ordered.

Every figure below is from the report or the result review. No new count or replay was made for this document.

## Ruling on the result: accepted as rows-level geometric evidence, with every bound

- The verdict `NO RE-PLAN FOUND (BOUNDED)` for U8409 is accepted. It is the only negative verdict the brief
  allows, and the review recounted every stated figure from the cache without the study code.
- 0 of 1800 replays pass A0 to A4 and A6. No scene reached stage 3, so there is no overlay judgement, no stage 4
  and no reading for U5210.
- It is evidence at rows level on the link gate's own functions. A12, the DS-122 pair ratio, checks 2 to 4,
  routing, DRC and ERC are `NOT RUN`. It says nothing electrical.
- It is not a finding that no re-plan exists.

## The end-check STOP stands on record and does not void the verdict

After the driver ended with its verdict, the end `s16b.py --check` failed on one digest,
`checkpoints/guard/run-2.json`. `finish()` digests the guard's summary while the guard is still running, and the
guard rewrites the file once more on exit. This is a defect in the pinned study code. Ruling Q5 makes that a
STOP, and the executor reported it as one, outside the driver, under DS-218.

**Ruling.** It is a STOP and it stays on record. It does not void the verdict. Grounds:

- **The digested file is rebuilt exactly.** The present file with `returncode` null, `finished` false and
  `wall_s` 4786.8 hashes to the digest in `result.json` (`a8fa948f…0a735d89`). Only those three fields changed.
- **The verdict came first.** The driver wrote `result.json` with rc 0 and `stop: null` before the guard's last
  write. No stage reads the guard summary.
- **Everything else verifies.** 35 of 36 checkpoint digests, 12 of 12 pins and 105 of 105 cached files match, in
  the cache and in the durable copy.
- **A re-run would add nothing.** The replays are deterministic, and K11 and the 3 re-run replays of `--check`
  are equal.

**Ruling Q6 fires, by decision row.** The words "no STOP" in Ruling Q6 were written for a run that ends without a
verdict: "A run that ends in a STOP has no verdict and does not trigger the rule." This run has a verdict. As the
author of that ruling I rule that this STOP, found after the verdict and touching no measured value, does not
keep the rule from firing. It fires by DS-220, not by the report and not by the driver's `stop_rule` text, which
does not test for a STOP. Until the manager appends that row, it has not fired.

**The defect is not fixed in this run.** `s16b.py` is a pinned source. Editing it would make the pins fail, and
new pins would be dated after the run they pin. The `--check` failure stays as a known, explained failure of this
run. A later study that reuses the driver leaves `guard/` out of its digests, as S16's `finish()` does. A note in
the study's `README.md`, which is not pinned, would help a later reader; that is the manager's to ask for.

**No stop record is written.** `stop.json` and `ruling.json` gate a restart. No restart is allowed or needed, and
adding files to `checkpoints/` after the run would change the recorded folder. The STOP is recorded in
`decisions.md` (DS-220). Run 1's stop record and its `ruling.json` (DS-219) stay as they are.

Other points the review raised:

| Point | Ruling |
| --- | --- |
| K3 was run for real twice before the pins; erratum E3 named one | accepted: both are disclosed, both precede the pins, and the recorded K3 is run 2's |
| `BRIEF_SHA` and `brief_sha256` in `result.json` hold the Revision 2 hash | accepted: erratum E5 allowed no other code change; `pins.json` holds the governing hash `fa8dde3e…` and was verified |

## What the result shows

- **No rows-level passer in an ordered sample.** 414 of the 502 live structures had at least one scene, on 191
  distinct block placements, with 857 distinct row digests. Every E1 spot was used by some structure.
- **The failures are the same few rows.** A2 fails in 1717 replays and A3 in 1774. R4275 is shifted in 1542,
  U4225 has no position in 1549, U4631 in 1350 and U4428 in 1262. In all 412 A4 failures RV4407 changes face.
- **Taken with S16:** in 3000 replays over the two runs, the only scenes that pass rows are the 24 of S16, all
  with the E1 block on C8443 and R7213, and all 24 fail A8 and A9. Away from those two parts, with class S
  respected, nothing has passed rows.

This is consistent with a reading that the E1 site's link has to stand near that one place for the neighbouring
protected rows to keep their positions. The runs did not test that reading, and it is not established.

## What the result does not show

The sample is small against its domain. From the result review:

| Bound | Size |
| --- | --- |
| Pool cut to 20 spots | 12 blocks; 309 of 709 spots; 439 of the 502 live structures hold a cut block |
| One survivor per spot | the 40 pools hold 400 of the 8380 in-domain survivors |
| Replay cap | 410 structures unfinished after 4 or 5 scenes; 246 of them did not try every E1 spot |
| "No legal completion" | 84 structures, within the pools only; 64 of them hold a cut block |
| Legality cap | 6 structures; 4 of them had no replay at all |
| Slots of other blocks on C8443 or R7213 | 748 survivors in the domain; 0 replays in S16b, 14 failed replays in S16 |
| Exclusions a to f | outside the domain; f rests on indirect evidence for R7213 alone |

So the result cannot say that no re-plan of P-K-P-L03.01 exists. It says that this ordered, bounded sample
found none.

## The stop rule holds, and it is a limit on what I propose, not a finding

Most of the domain was cut. That is a fair reason to ask whether "no further placement study for U8409" should
still hold. It should, for these reasons:

- **The rule was set for a bounded result.** DS-212 and Ruling Q6 say "whatever bounds the verdict names". The
  owner chose the run on those terms. Dropping the rule because the result is bounded would make it empty.
- **A complete answer is out of reach at this cost.** Uncut pools and every survivor give a search many times
  this one, and it would again end in a bounded verdict or a very long run.
- **The evidence points one way.** Two runs, different orders, one passing family, and that family fails on two
  protected parts.
- **A yes would free one IC.** U5110, U5209 and U1415 stay open whatever a search finds, and U5210 only gets a
  reading. A positive would also most likely add links and latches against DS-128, and would still need a
  generator change, a rewritten c6 pass, the full gate and their reviews.

What the rule is not: it is not evidence that the board cannot take U8409, and it does not bind the owner. The
owner may ask for a study at any time (DS-217, "Reverse by").

## What this means for the open ICs and for #318

- **U8409.** Open, and no placement study is proposed for it. No candidate scene exists.
- **U5210.** No reading. It stays blocked with U8409.
- **U5110, U5209, U1415.** Untouched by this study. Their position is as the route costing left it
  (`mc04-route-costing-20261128.md`, Revision 2): a part route exists for U1415 only, with candidates that are
  not in the inventory.
- **The five together.** After S12 to S16b no IC of the five is placed, and no route with support closes the gate
  for all five.
- **#318.** Stays HOLD. Check 5 stays NEEDS_DESIGN. Nothing in this result moves either.

## What is the owner's to decide

Whether to end placement work on U8409 and take up the stack question, to work on U1415's part route first, or to
ask for a wider search in spite of the stop rule. The design authority rules on evidence and on rules of study;
it does not choose among these.

## Owner options

Question: What should happen next for the five open ICs after the bounded S16b result?

| # | Label | Consequence |
| --- | --- | --- |
| 1 (recommended) | Stop U8409 placement; decide the stack | No more placement runs for U8409. The paper gate fails for five ICs. The earlier alternatives to the flat-link stack are set side by side for your decision. The order stays held. |
| 2 | Start with U1415's part route | An evidence task for a dual or smaller op-amp, then a room study. A new BOM line; frees U1415 at best. U8409 and the other three ICs stay open and the order stays held. |
| 3 | Run a wider U8409 search anyway | A longer run with uncut pools and more replays, many hours, against the agreed stop rule. Still bounded, and frees U8409 at best. Four ICs stay open and the order stays held. |

Recommended: 1. Reason: Two re-plan runs and 3000 replays found one family that passes rows, and it fails on two protected parts. A yes would free one IC of five. The stack choice decides more than another search can.

Byte counts: labels 38, 29 and 31 (limit 40); consequences 178, 168 and 174 (limit 200); reason 193 (limit 200).

Not offered: accepting the 24 S16 scenes by relaxing A8 or A9. That is growth on protected parts, which S13 and
S14 spoke against and nothing on record supports. The owner can still ask for it. Each option needs a
design-authority brief and, for options 2 and 3, an independent review before anything runs. Option 1 adopts
nothing: it asks for a paper, and the choice among the alternatives is a later owner decision. Any adopted change
is a separate reviewed task and an owner decision.

## Decision rows proposed for the manager

Not appended. The manager appends them.

| ID | Date | Decision | Decided by | Basis | Reverse by |
| --- | --- | --- | --- | --- | --- |
| DS-220 | 2026-11-28 | MC04-S16b run 2 (code and pins at 6e72c4b2, result at 9f3accec) is accepted as rows-level geometric evidence with its bounds: `NO RE-PLAN FOUND (BOUNDED)` for U8409, 0 of 1800 replays passing A0 to A4 and A6, no scene reaching stage 3, U5210 with no reading. After the driver ended with that verdict, the end `s16b.py --check` failed on one digest, `checkpoints/guard/run-2.json`: `finish()` digests the guard summary before the guard rewrites it on exit. That is a defect in the pinned study code and a STOP under Ruling Q5, met outside the driver and recorded here under DS-218. Ruling: the STOP stands on record and does not void the verdict. The result review rebuilt the digested file byte for byte (digest a8fa948f5c086242d510073836eea920fe073d9f712fd7964966839f0a735d89, three fields differ), the verdict was written before the defect appeared, no stage reads the file, and 35 of 36 checkpoint digests, 12 of 12 pins and 105 of 105 cached files match. Ruling Q6 fires by this row, not by the `stop_rule` text of `result.json` and `run.json`, which does not test for a STOP: the design authority proposes no further placement study for U8409. That is a limit on what it proposes, not a finding that no re-plan exists; the coverage bounds are in the disposition. No pinned source is edited and no new pins are written: the `--check` failure stays as a known, explained failure of this run, and a later study that reuses the driver leaves `guard/` out of its digests. No `stop.json` or `ruling.json` is written for this STOP, because those files gate a restart and no restart is allowed or needed; the driver is not run again in this directory. Also recorded: erratum E3 named one real K3 run before the pins and two were made, both disclosed; `pins.json` (brief at fa8dde3e…) governs, and `brief_sha256` in `result.json` is a stale constant. Nothing is adopted and #318 stays HOLD | Design authority (DS-03: Fable agent at high effort), owner notified | `mc04-s16b-disposition-20261128.md`; `mc04-s16b-report-20261128.md` as corrected; `reviews/mc04-s16b-result-review-20261128.md` (d4dfd850…); DS-217, DS-218 | Design-authority ruling; the owner may still ask for a study |
| DS-221 | 2026-11-28 | Owner choice pending after S16b: (1) stop U8409 placement and decide the stack (recommended), (2) start with U1415's part route, or (3) run a wider U8409 search anyway. #318 stays HOLD and no rule, part or link changes until the owner answers | Owner (pending) | `mc04-s16b-disposition-20261128.md`, "Owner options" | Owner message |

## Corrections made with this disposition

- `mc04-s16b-report-20261128.md`: the four required findings of the result review and advisories 5 to 8 and 12,
  listed in its last section. The report is not a pinned source (`pins.json` lists 12 files, none a report).
- `mc04-s16-report-20261128.md` and `mc04-s16-disposition-20261128.md`: a dated correction note on the P-K-E1
  sentence (170 live structures with that block alone; 15 searched, 155 not). Neither is a pinned source.

## Not established

- Whether any re-plan of P-K-P-L03.01 passes rows outside the sample, or stage 3.
- Whether the E1 site's link must stand near C8443 and R7213, as the pattern of failures suggests.
- Anything about a slot of a block without P-K-E1 on C8443 or R7213, beyond S16's 14 failed replays.
- Whether the A8 and A9 misses of the 24 S16 scenes matter electrically.
- Anything about a gate replay, a ruled conductor order, routing, DRC or ERC for any scene.
