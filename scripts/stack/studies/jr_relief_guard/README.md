# JR relaxed-guard relief study (DS-337)

Unvalidated draft study. Brief: `circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-relief-guard-study-brief-20261205.md`
Revision 2. Every board here is a scratch relief, not a candidate. Nothing is adopted; #318 stays HOLD.

## Stopped after stage 1: the owner chose option 0 ("Route the rest by hand")

The owner answered the DS-336 card with option 0. Under DS-337's reverse clause the study stopped at the next stage boundary.
At that point R0 was complete through its trial, and R1 to R4 had finished stage 1 (level search and scratch board).
R1's stage 2 oracle was still waiting in the heavy queue behind the JL check, after at least 2,641 s, and had not started.
The queued chain was stopped there (`logs/STOPPED-owner-option-0.txt`). No R1 to R4 heavy step ran.
`attempts.json` and `result.json` record the stop.

## R0 reproduces level 2 of `1d8e7f4b` by hash

`compare-r0.json` matches the durable `jr-block-relief/` copy on the following items:

- the move list `moves-L2.json` (`40d3a574…`);
- the scratch board (`4cd89664…`);
- the jr-L2 class 6 proposal (`a7004c88…`);
- the level record's level 2 section (canonical JSON) and its board, board SHA-256 and grid fields.

R0 also gives the expected figures:

- 114 parts moved and 4 face changes;
- 204 entries without a seat (191 distinct parts), of which 135 were searched with no legal seat and 69 entries (67 parts) were unsearched;
- 12 of the 135 searched parts were rejected by the guard alone;
- 222 unsited signal pins against 229 on the base.

The comparison lists two items apart:

- Level 1 is NOT RUN by design (`JRG_SKIP_LEVEL1`).
- The record's `brief` field still reads DS-327, because the copied script text is unchanged.

## DS-338 resume: R1 and R3 both stopped at stage 2 on one new DRC error; no trial ran

DS-338 steps 2 and 3 resumed the study on HEAD `962c3be3` for R1 and R3 only (`resume_ds338.sh`). Each scratch board first matched its recorded hash.

On both boards, stage 2 found one new native DRC error against the base: `courtyards_overlap` R8405 / U8402 on F.Cu, with zero area (a touch).
Everything else in the stage 2 gate passed (`stage2-gate-R1.json`, `stage2-gate-R3.json`):

- no fixed part in the move list, and no unmoved part changed;
- FH12 parts identical to the base;
- guards pass at the run's slack;
- 0 met flags lost and 0 M3 changes;
- parity 0.

Under the DS-338 stop rule, both runs are recorded as stopped and were not repaired. Stage 3 (classes 1 to 6) did not run.
Oracle run time was 84 s (R1) and 77 s (R3).

Cause, read from the records:

- **The move.** R8405 (M4B) moves by (5.375, 8.375) mm in both runs. In R0 it moves by (0, -0.5) mm. At the new seat its courtyard touches U8402's: the gap is 2.8e-14 mm in the search model and 0 on the board.
- **Why the seat test missed it.** `rb_lib.touch` counts any gap up to 1e-4 mm as an overlap, but the seat test only tests parts returned by the courtyard STRtree query. Their envelopes miss by 2e-14 mm (129.66500000000002 against 129.665), so the touch was never checked.
- **Status.** This is a defect in the copied level search, not a ruled change. It was not repaired, because DS-338 says record as stopped.

| Run | Slack (mm) | Stage 2 | New DRC errors | Parity | Fixed part moved | Met lost | Unsited signal pins after class 6 | Against 229 |
|---|---:|---|---:|---:|---|---:|---|---|
| R0 | 0 | pass | 0 | 0 | no | 0 | 222 | -7 |
| R1 | 0 | STOPPED | 1 (courtyards_overlap R8405/U8402) | 0 | no | 0 | NOT RUN | NOT RUN |
| R3 | 1.0 | STOPPED | 1 (courtyards_overlap R8405/U8402) | 0 | no | 0 | NOT RUN | NOT RUN |

### Named pins: R1 and R3 NOT RUN; on R0, 6 of 39 listed pins are sited

The hand trial's failed QFN pad 15/16 and SOIC pins are listed in `named-pins-ds338.json`, with the rule in `named_pins.py`.
The list has 41 pins: 25 QFN pads 15/16 on TI_RRP0016A parts, and 16 SOIC/TSSOP pins.

- **R1 and R3:** NOT RUN, because they have no class 6 record.
- **Base:** 40 unsited, and U4447.2 is not in the class 6 pin list.
- **R0:** 6 sited: U4204.16, U4402.16, U7302.16, U7603.16, U8302.16 and U8418.1. 33 are unsited. U4447.2 and U8402.15 are not in R0's class 6 pin list.

## Stage 1: a looser guard seats more parts, and pairs grow by at most the slack

These figures come from the level search only; R1 to R4 have no trial. Run figures are in `cost-R*.json`. Growth is base against moved, measured with `front_evict/metrics_front.py`.

| Run | Slack (mm) | Other-instance search | Parts moved | Face changes | Without a seat: entries / distinct | Searched, no seat | Guard-only of searched | M1 grown | M2 grown | Median growth (mm) | Largest growth (mm) | Met lost | M3 changes | Level search (s) |
|---|---:|---|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| R0 | 0 | off | 114 | 4 | 204 / 191 | 135 | 12 of 135 | 0 | 0 | 0 | 0 | 0 | 0 | 221 |
| R1 | 0 | on | 133 | 5 | 181 / 168 | 162 | 20 of 162 | 0 | 0 | 0 | 0 | 0 | 0 | 296 |
| R2 | 0.5 | on | 152 | 5 | 162 / 150 | 144 | 0 of 144 | 18 | 10 | 0.179 | 0.483 | 0 | 0 | 291 |
| R3 | 1.0 | on | 179 | 4 | 135 / 128 | 121 | 0 of 121 | 42 | 12 | 0.6225 | 0.944 | 0 | 0 | 250 |
| R4 | 2.0 | on | 181 | 4 | 133 / 126 | 119 | 0 of 119 | 44 | 13 | 0.624 | 1.992 | 0 | 0 | 257 |

Notes on the table:

- **Other-instance search.** With the search on, 21 (R1) or 29 (R2 to R4) other-instance parts moved. In R1 to R4, 6 or 7 entries are parts already moved once that still sit in a reserve; they are not moved again.
- **Distances after the moves.** The largest M1 distance after the moves is 9.159 mm, against 8.987 mm on the base. The largest M2 distance is unchanged at 35.77 mm.
- **Guards at the run's slack.** `rb_lib.guards` passes at each run's slack on every run.
- **Courtyard area of searched parts without a seat** (mm², with the part count it covers):
  - R0: 1,699.6 (135)
  - R1: 2,528.9 (162)
  - R2: 2,263.1 (144)
  - R3: 2,119.7 (121)
  - R4: 2,107.2 (119)

## No owner sentence: no relaxed run reached its trial

The owner sentence needs the unsited signal pins of a relaxed run, which stage 3 measures. R1 to R4 are stopped before stage 2, so that figure is NOT RUN.

The figure the study measures is unsited signal pins, meaning class 6 Default-class pins with no via site. It is not open connections. When parts move, class 6 works on a different connection set, so the figures are not on one set.

## R0 trial: classes 1 to 6 with 0 errors and 0 parity after each class

R0 trial figures:

- escapes 280 of 280;
- M1 194 of 194;
- M2 nodes 53 of 56 complete;
- class 6: 2,163 connections, 1,916 completed;
- unsited pins: Default 222, Ground 23, Rails 2.

Stage 2 on the R0 board:

- no new courtyard overlap;
- no fixed part moved;
- FH12 parts identical to the base;
- no new DRC error and 0 parity;
- guards pass.

The picture `pictures/R0.svgz` shows the base against the R0 board. Moved parts are orange. Unsited signal pins are red circles on the base (229) and blue crosses on R0 (222).

## Acceptance

| Row | Result |
|---|---|
| Inputs | `seed.py` copies equal their pins (`logs/inputs-before.json`); base proof, trial and demand copies hash-checked against `jr-block-relief/SHA256SUMS` (`logs/inputs-extra.json`); lock byte-equal `297300b0…8dbe8` before and after |
| Changes | `scripts-diff.json`: 15 edits, 2 correctness and 13 ruled method change (DS-337); "other" empty. New files: `apply_changes.py`, `run_one.sh`, `cost.py`, `compare_r0.py`, `run_picture.py`, `result.py`, `durable.sh` |
| Control | R0 equals level 2 of `1d8e7f4b` (`compare-r0.json`) |
| Level search | R1 to R4 recorded with the distance cost; each within the 45 min cap |
| Geometry and guards | R0 pass; R1 and R3 (DS-338) fail on one new courtyards_overlap DRC error, stopped and not repaired; R2 and R4 NOT RUN |
| Trials | R0 classes 1 to 6 with 0 errors and 0 parity per class; R1 and R3 NOT RUN (stopped at stage 2); R2 and R4 NOT RUN |
| Result | stage 1 table above; owner sentence NOT RUN; picture for R0 only |
| Run time | 2,807 s of the 6 h budget: R0 1,713 s (level search 221 s, oracle 68 s, trial 1,424 s) and R1 to R4 level searches 1,094 s. Heavy-queue wait is apart: at least 300 s for R0 and at least 2,641 s for R1 before the stop |
| Durable copy | `/mnt/project-files/osc-fh12-variant/jr-relief-guard/`: 238 files after the DS-338 resume, `durable-files.sha256` re-read equal after the write (`durable-check.json`) |
| `pnpm circuit:check` | before exit 0, after exit 0; DS-338 resume: before exit 0, after exit 0 |

## NOT RUN

- R1 and R3 stage 3 (classes 1 to 6), unsited signal pins after class 6, and the named-pin status: both runs stopped at stage 2 under DS-338 (a new DRC error), not repaired.
- Classes 7 to 9 and Gate A: the coordinator's call after this report.

- R2 and R4 stage 2 and stage 3: stopped after the DS-336 option 0 answer and not resumed by DS-338.
- The owner sentence, and pictures for R1 to R4: these need the stage 3 figures.
- Level 1: not run in this study, by design.
- Classes 7 to 9 and the swap pass; any electrical check beyond the M1, M2 and M3 distance terms; K and JL. All by design.
- A reproducibility repeat of the best run.
