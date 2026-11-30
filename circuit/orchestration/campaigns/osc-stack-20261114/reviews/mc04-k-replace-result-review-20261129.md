# Review: MC04 K re-placement result — step C rejected, steps A and B and the pipeline stand

2026-11-29. Independent result review, read-only. Worktree head `9af1c096` (commits `8cab0b86`, `9af1c096`).
Brief `mc04-k-replace-brief-20261129.md`, SHA-256 `bccec07a…7a1b` (matches DS-242). Candidate board
`.circuit-cache/mc04-k-replace/final/board/k-candidate.kicad_pcb`, SHA-256 `8625ec25…f0ea` (matches
`bulk-manifest.json`).

**Verdict: REJECT** the step C placement as the candidate shown to the owner. The physical checks hold and
nothing is unsound in steps A and B, but about a third of the board was placed by the nearest-free-spot
fallback, the report understates that sevenfold, and a pose-only post-pass cannot recover the must-keeps.
Step C is re-run with the bounded changes of "Re-run specification" below; no new brief is needed.

What was run for this review: native DRC on the candidate under the pinned oracle (KiCad 10.0.6,
`scripts/kicad/run.sh`, output in the ignored `.circuit-cache/mc04-k-replace/review/`), and my own scripts on
`k-after.json`, `k-before.json`, `meta.json` and `plan-draft.json`. Pad positions were taken from KiCad's own
world coordinates in the extract. No tracked file other than this review was written. Everything remains an
unvalidated draft; #318 stays HOLD.

## The reported hard checks hold

| Check | Reported | My result |
| --- | --- | --- |
| C1 count | 3669 of 3669 | 3677 footprints = 3669 parts + 8 `K-SUP` holes, no duplicate reference; 196 GH headers and 196 `K-SERVICE` holes gone, nothing else dropped; no courtyard outside the outline less 0.30 mm or in the cut-out |
| C2 courtyards | 0 in native DRC | DRC re-run: same four warning types (199, 199, 20, 4), 499 unconnected, no `courtyards_overlap`; that check is at severity `error` in the project file, not ignored. Own box test per face: 0 overlaps and 0 gaps under 0.35 mm |
| C3 reservations | 0 hits | re-derived from `link-gate.json` and `link-resite.json`, not from the plan: 62 links, no courtyard on a connector with latch margin, tail or slot (rear) or slot (front) |
| C4 parity | 0 of 12,598 pads | method is sound (two-way net partition against `osc-core.net`); not re-derived |
| C5 fixed inputs | byte-equal | `git status` clean; hashes in `c5.json` equal before and after |
| H6 faces | — | no through-hole part and no trimmer changed face; all 629 bypass capacitors are on their IC's face |
| M1 / M2 | 513 of 629; 564 of 988 | reproduced exactly; today's K 628 and 19 reproduced |
| Protected nets | 1 grows | confirmed: `/W1/PRE_GAIN_SUM` 44.95 pF against 11.2 pF; the 8 nets over `C_lim` are all lower than on paper |
| PD20 distance | 15.17 mm | confirmed, `U2201` (REF5050AIDR) |

## Findings

### 1. 1235 parts are outside their function area, not 186

- `k_rows.py`, `near_free()` returns `pose, Rr is R`. For a block whose IC missed its shelves,
  `place_block(b, pose, None)` passes `R = None`, so `None is None` marks every satellite "in its area".
- 135 of the 186 reported parts are ICs. Their blocks hold 1551 further parts, none flagged.
- Geometric count on the candidate: 1235 of 3619 unlocked parts are not wholly inside the rectangle of their
  own function and face; 872 of them are more than 5 mm from it.
- **Correction:** return `Rr is R and R is not None`; report ICs and parts apart; add the geometric count to
  `metrics.py` so the figure does not depend on the placer's own flag.

### 2. A third of the IC blocks were placed by the discarded radial method

- 135 of 429 unlocked IC blocks went through `spill()`, which takes the free spot nearest a target point, and
  their satellites were then placed nearest-free with no area bound. That is the placement DS-239 discards.
- Inside every block, parts with no must-keep anchor target the block centre or the first placed pad
  (`layout_block`, `place_block`), again nearest-free. Blocks grow as clouds, not as rectangles.
- Rounds 2 and 3 could not help: the treemap divides a fixed face, so scaling `need` by 1.25 for a function
  only moves a boundary a little. "No gain" was built in.
- **Correction:** see the re-run specification, items R2 to R4.

### 3. The area plan is a script draft with one edit, and it has unusable rectangles

Ruling 5 asks for a plan the executor edits as a designer would. `area-plan.json` records one edit (F2 rear).

| Function, face | Rectangle (panel mm) | Defect |
| --- | --- | --- |
| M4B, rear | y 189.5 to 188.5 | negative height |
| POWER, front | x 88.8 to 87.2 | negative width |
| POWER, rear | y 171.6 to 171.6 | zero height |
| E2, rear; E3, rear | 46.7 × 0.1 mm; 63.0 × 0.5 mm | no part fits |
| OCTAVE_REF, rear | 3.5 mm wide | narrower than its parts |
| A04, front | 63.6 × 49.5 mm for 590 mm² of need | 2475 mm² of it is outside the outline (the cut at x 258, y 246) |
| W2, rear | 9440 mm² for 2229 mm² of need | 284 mm² outside the outline; four times oversized while other areas spill |
| A03, A05, M5B, front | 9.2, 9.8 and 6.9 mm wide strips | one SOIC wide; no room for a row with its parts |

- **Correction:** edit the plan by hand (R1). The small rear remainders of functions moved to the front are
  trimmers and through-hole parts kept on their face; they need no area of their own.

### 4. The M1 regression comes from IC pitch and placement order; a cap-only post-pass clears under half

- All 116 misses are C0603 on the right face, 3.0 to 7.8 mm from the pin, none flagged outside its area.
- Cause: blocks are placed one after another. An IC's cell (`s_ = sqrt(1.35 × area)`) is not reserved, so the
  next IC is pushed in wherever its own courtyard is free. 171 of 431 ICs stand less than 2 mm from another
  IC's courtyard; 36 of the 102 ICs with a miss do. A C0603 here has a 3.33 × 1.97 mm courtyard, so the best
  reachable pad-to-pin distance beside a SOIC-14 is about 2.6 mm: any neighbour within about 4 mm of the
  supply pin side makes 3.0 mm impossible.
- Estimates on the candidate, IC poses unchanged (my greedy search, 0.1 mm grid, 0.35 mm clearance,
  reservations and opposite-face through-hole pads as obstacles):

| Post-pass | M1 misses cleared, of 116 | M1 result |
| --- | --- | --- |
| Move only the missed capacitor | 25 | 538 |
| Also lift and re-place the 1308 rule 3 to 6 passives | 48 | 561 |
| Lift every 0603, place all must-keeps first | 51 | 564 |

- The remaining 65 or so need the ICs moved apart. Today's 628 is not reachable by a pose-only pass.

### 5. M2: no part is assigned to the wrong IC; the 121.9 mm miss is misdescribed

- No inverting net is shared by two amplifier pins (382 nets, 0 shared). No missed passive is owned by an IC
  other than the amplifier measured. Re-assigning owners would clear 0 misses.
- The 424 misses are: 367 passives owned by the right amplifier but 5 to 16 mm away; 46 trimmers on the
  other face (kept there by H6, so structural); 10 pads of other ICs; 1 other.
- The 121.9 mm miss is `U8407` pin 5 on the inverting net of `U8413`. Both are M4B. `U8413` was spilled out of
  its area; nothing in the method keeps connected ICs together (blocks are ordered by `Island`, then
  reference).
- With IC poses unchanged and must-keeps placed first, the same simulation as finding 4 reaches 740 of 988.
  Of the 248 left, 128 are pads of trimmers, ICs, diodes and transistors, which a passive pass cannot move.
- **Correction:** report M2 in classes (R6) and order ICs by shared nets (R4).

### 6. The ratsnest figure quoted is the signal nets only

- Signals +1.2 % (73,800 to 74,719 mm). Rails: +12 V +3.0 %, −12 V +9.2 %, +5 V +9.6 %; AGND +3.5 %.
  `result.json` has all of them; the summary line gives only the first.
- The measure ignores faces. 1402 parts changed face, so more nets now cross the board; the length does not
  show that. **Correction:** add the count of nets with pads on both faces, before and after.

### 7. The pictures do not show the owner's principle yet

- Rear: the upper-left areas read as rows of ICs, but with large empty rectangles beside crowded ones.
  The lower-right areas are ragged clusters with diagonal fronts.
- Front and 3D top: no function boundary can be read; part clouds run across area borders; empty patches of
  30 to 50 mm sit beside packed regions. Several IC columns stand courtyard to courtyard with their passives
  elsewhere.
- Channels are 2 mm against the brief's 5 mm, by a default in the code (`KR_FUNC_CH`), not by a shown need.
- Judged against the principle: rectangles by function — partly; rows — rear upper-left only; decoupling at
  the IC — worse than today; feedback at the op-amp — much better than today (19 to 564) but 37 % still out;
  no radial placement — not met (finding 2); compromises reported — understated (findings 1, 5, 6).

### 8. Smaller points

- Three parts stand in the 10 mm connector strips (`R1612`, `R1601`, `C1607`); reported, ASSUMED strip.
- The proposed JL connector of `JL-K-JL-L05` (y 97.95 to 104.05) lies over the `H7-Y` power-entry site
  (y 98.3 to 108.3) on K's front. Heights are not on record: NOT ESTABLISHED, add to the NOT RUN list.
- `metrics.py` C3 reads reservations from the placer's own plan. It agreed with my independent derivation
  here; make it read `link-gate.json` and `link-resite.json` directly.
- The rail-protection reserve stayed at its recorded site; the brief's goal (first rows beside the cut-out)
  is unmet and is reported as such.

## Re-run specification for step C (same brief, same files, same checks)

Steps A and B, `link-resite.json`, `pd20-requirements.json`, the extract, apply, verify and DRC pipeline are
kept as they are. Only `k_rows.py`, `metrics.py` and `area-plan.json` change.

| # | Change | Detail |
| --- | --- | --- |
| R1 | Hand-edit the area plan | every rectangle inside the outline and at least 12 mm on its short side; no rectangle for face-kept remainders (they go beside their owner block); size each area to `need` and give the rear's spare area (W2, the upper-left areas) to the functions that spilled (E4, W2, O4, E6 first); record each edit |
| R2 | Reserve each IC's cell | place an IC with a keep-clear band on its two pin sides of 3.0 mm (0.35 + 1.97 + 0.35 mm for a capacitor across, rounded up), closed to other blocks' parts; one IC orientation per row; row pitch from the tallest cell |
| R3 | Two phases per function | (1) all ICs on the shelves; (2) all rule 1 capacitors, each at the least pad-to-pin distance on a 0.1 mm grid; (3) all rule 2 parts; (4) rules 3 to 6, bounded to the IC's cell first, then the function area |
| R4 | No nearest-free-spot for ICs | order ICs in a function by shared signal nets, so connected ICs are neighbours; an IC that finds no shelf is a plan change (R1), not a `spill()`; `spill()` stays for single passives only and is counted |
| R5 | Fix the area flag | finding 1; geometric outside-area count in `metrics.py`; nets on both faces (finding 6) |
| R6 | Report M2 by class | 0603 passives; trimmers on their access face; IC-to-IC pads; diodes and transistors |

Targets, reported and not gated (the brief's stops are unchanged):

| Measure | Now | Target |
| --- | --- | --- |
| M1 met | 513 of 629 | at least 620, each miss named with what blocks it |
| M2 met | 564 of 988 | at least 740, the figure reachable even with today's IC poses |
| ICs outside their area | 135 | 0 |
| Parts outside their area (geometric) | 1235 | under 100 |
| Function channel | 2 mm | 5 mm, or the area arithmetic that shows it cannot fit at about 80 % fill |

If the face fill of about 80 % cannot carry the R2 bands, say so with the shortfall per function in mm²; that
is a finding for the owner (channel width, or parts moved to the other face), not a reason to drop the bands.

## NOT RUN in this review

- C4 parity was read, not re-derived. The 3D bottom picture was not opened.
- No estimate was made with ICs moved; the R2 to R4 figures are targets, not results.
- Routing, ERC, link latch reach, PD20 fit and every item of the result's own NOT RUN list remain open.

---

# Run 2 (2026-11-30): accepted as the candidate, with five record corrections and no run 3

Independent review of step C run 2, commits `757e794b` and `aa907904`, read at `aa907904`. Candidate board
`.circuit-cache/mc04-k-replace/run2/final/board/k-candidate.kicad_pcb`, SHA-256 `b7ebfad4…bb96` (matches
`bulk-manifest-run2.json`). Input change taken as given by the coordinator: B20 110 × 95 mm at zudo-pd
`b74a6292`, proposal `3c08a805`, cut-out x 4 to 116, y 8 to 105, `H7-Y` only, `L03` re-sited.

**Verdict: ACCEPT AS CANDIDATE.** The layout now follows the owner's principle closely enough to be shown.
The remaining misses are compromises a designer would also report, except two ICs that stand far from their
area; those are named below and are fixed by a plan edit at adoption, not by another full run. Everything
stays an unvalidated draft; nothing is adopted; #318 stays HOLD.

Run for this section: native DRC on the run 2 board under the pinned oracle (KiCad 10.0.6, output in the
ignored `.circuit-cache/mc04-k-replace/review2/`) and my own scripts on the run 2 extract, `meta.json` and
`plan-draft.json`. No tracked file other than this review was written.

## Run 2: every reported figure reproduces

| Claim | Reported | My result |
| --- | --- | --- |
| Count | 3669 of 3669 | 3677 footprints = 3669 parts + 8 `K-SUP` holes; only the 196 headers and 196 service holes are gone; none outside the outline less 0.30 mm or in the new cut-out |
| Courtyards | 0 | DRC re-run: no `courtyards_overlap` (severity `error`); 199, 199, 34, 4 warnings, 499 unconnected. Own box test: 0 overlaps, 0 gaps under 0.35 mm on either face |
| Reservations | 0 hits | re-derived from `link-gate.json` and `link-resite-run2.json`: 62 links (5 re-sited), 22 fixings, `H7-Y`, the bulk reserves and collars of `osc-core.json`: 0 hits; no reservation reaches into the cut-out |
| Faces | — | no through-hole part or trimmer changed face; 1402 parts flipped, as in run 1 |
| M1 | 619 of 629 | 619; the same ten misses, nine at 3.02 to 3.12 mm and `C8441` at 6.09 mm |
| M2 | 652 of 988 | 652; unmet 222 passives (153 at 5 to 7 mm, 56 at 7 to 10 mm, 13 over 10 mm), 83 trimmer pads, 21 diode and transistor pads, 10 IC pads |
| ICs outside | 13 | the same 13 references |
| Parts outside, geometric | 95 | 99 by my rule, plus 26 parts whose function has no area on their face (reported as 19 + 6); the difference of a few parts is tolerance at rectangle edges |
| Ratsnest | signals +4.5 %, −12 V +11.2 %, +5 V +13.6 % | signals 77,117.2 mm, rails 3739.9, 3028.1 and 3324.5 mm: equal |
| Nets on both faces | 1522 to 369 | equal |
| Area plan | 47 areas | none overlaps, none under 12 mm, none outside the outline or in the cut-out; least gap 3.0 mm |
| Parity (C4) | 0 of 12,598 | read, not re-derived |

## Run 2 findings

### R2-1. A whole-face nearest-free search for ICs remains, used 13 times; two ICs are far away

- `k_rows.py`, `run2()`, the `deferred` loop: an IC with no place in its area is put by `search()` over the
  whole face at the free spot nearest its area centre. It is flagged "plan change needed" and counted, so it
  is not hidden as in run 1, but it is the fallback R4 excluded.
- Where the 13 stand: eight straddle their own area's edge or sit in the channel beside it; `U4644` (E6) is
  in E3, `U219` (H2) in M5B, `U4444` (E4) in W1, each at the shared border. Two are away from their area:
  **`U6101` (NOISE2, N1 rear) is 228 mm away, inside O5**, and **`U118` (H1 rear) is 22.6 mm away, inside H2**.
- Cause, as the result says: with the 3.0 mm bands the rear needs 1.01 of its usable area at a 3 mm channel.
- Acceptable for a candidate: 13 of 429 blocks (3 %), all named. Not acceptable to adopt: `U6101` and `U118`.
- **Correction (record):** add each IC's distance to its area to `result-run2.json`; the count alone hides
  the 228 mm case. **At adoption:** move N1 (one IC, 945 mm²) and one of H1 or H2 from the rear to the
  front, where the fill is 0.93 and E2 and O1 show spare room, then place again; make the deferred loop a
  STOP so the plan is changed instead.

### R2-2. M1 is met in substance

- Nine misses are TSSOP-16 supply pins 1.60 mm inside the courtyard; the capacitor is 0.02 to 0.12 mm over
  the 3.0 mm figure. I treat them as met by a designer's reading; they stay listed.
- `C8441` at 6.09 mm from `U8412` with nothing within 3 mm is unexplained (the result says NOT ESTABLISHED).
  One part; fix by hand at adoption and find the cause before the placer is reused.

### R2-3. M2 at 652 is below the 740 target, and that is an acceptable trade

- The 740 target came from my run 1 simulation without the 3.0 mm decoupling bands. The bands took M1 from
  513 to 619 and take room beside the same pins.
- 153 of the 222 passive misses are within 7 mm of the pin, against an ASSUMED 5.0 mm. Today's K meets 19.
- The 83 trimmer pads (46 on the other face by H6), 21 diode and transistor pads and 10 IC pads are not
  movable by this method.
- **Correction (record):** name the 13 passives over 10 mm. Worst: `R1614` to `U1604` 43.4 mm (a block
  unlocked from a reservation); `R2392` to `R2395` at `U2314` 13.5 to 22.8 mm; `R2298`, `R2299` at `U2215`
  13.1 and 15.6 mm. These seven want a hand fix at adoption.

### R2-4. The rail-protection reserve and the rail ratsnest are acceptable as reported

- Reserve at its recorded site, 76 × 70 mm kept (Ruling 8). The brief's "first rows beside the cut-out" is a
  goal. With the cut-out now 97 mm tall and the rear full, no site beside it exists without moving a
  function; report it to the owner as it is.
- Rails: −12 V and +5 V grow about 0.3 and 0.4 m as a pad-centre tree. No routing or plane exists; the figure
  says little about rail copper. Signals grow 4.5 % while nets crossing faces fall from 1522 to 369, which is
  the better trade for routing. Neither needs a run.

### R2-5. The input change is not on record as a decision, and P3 now contradicts it

- `decisions.md` has no row for B20 110 × 95 mm, the pin `b74a6292`, the proposal `3c08a805` or the cut-out to
  y 105. DS-243 covers only the re-run spec. The brief (hash unchanged) still limits the cut-out to y ≤ 98.2
  and pins `3a55b4c5`.
- `pd20-requirements-run2.json` keeps P3 "no larger than 118 × 93 mm, y ≤ 96.2", which a 95 mm board at panel
  y 8 to 103 cannot meet.
- The placement rests on a zudo-pd proposal that is not adopted there. The result says so.
- The zudo-pd checkout stands at `3c08a805` on a proposal branch, not at a pinned commit; `c5.json` records
  that it was moved outside this task and was read with `git show` only. I confirm clean status there.
- **Correction (record):** a decision row for the input change (cut-out, pins, `H7-X` released, `L03`
  re-sited, depth under JL about 2.45 mm against 8.8 mm); P3 reworded to the new envelope.

### R2-6. Smaller points

- 21 ICs stand at 90° to their rows and 40 were fitted into their area after the rows were full: reported.
- 103 ICs are under 1 mm from another IC, end to end in a column; pin sides keep their bands, as M1 shows.
- Function channel 3 mm, with the arithmetic that 5 mm leaves the rear 3588 mm² short: a stated compromise.
- Depth under JL about 2.45 mm with the cooler plate is the coordinator's figure; NOT ESTABLISHED here. The
  `L03` and proposed `L08` JL connectors stand over `H7-Y`; heights not on record. Both are in the result's
  NOT RUN list.

## Run 2 against the owner's principle, from the pictures and the plan

| Principle | Run 1 | Run 2 |
| --- | --- | --- |
| Functional rectangles | partly; six unusable areas | yes: 47 areas in three bands per face, each readable in both pictures, 3 mm channels |
| Rows | rear upper-left only | yes: 376 of 429 ICs in rows, visible on both faces and in the 3D view |
| Decoupling at its IC | 513 of 629 | 619, and nine more within 0.12 mm |
| Feedback at its op-amp | 564 of 988 | 652; most misses within 7 mm |
| No radial nearest-to-centre | 135 IC blocks spilled | 13 ICs by the remaining fallback, two of them far (R2-1) |
| Compromises reported, never "no place" | understated | reported with figures; two record gaps (R2-1, R2-3) |

The front is denser and less regular than the rear (E3, E6 and F1 have ragged part groups between the IC
rows). It still reads as rows inside rectangles. The owner judges from the pictures.

## Run 2: what is asked now, and what waits for adoption

Now, as edits to the record only (no generator run):

1. IC distances in `result-run2.json` (R2-1).
2. The 13 passives over 10 mm named (R2-3).
3. A decision row for the input change, and P3 reworded (R2-5).

At adoption, if the owner accepts the pictures:

4. Plan edit moving N1 and one of H1 or H2 to the front; deferred ICs become a STOP (R2-1). Target 0 ICs
   outside their area.
5. Hand fixes for `C8441` and the seven far feedback parts (R2-2, R2-3).

## Run 2: NOT RUN in this review

- C4 parity was read, not re-derived. The 3D bottom picture was not opened.
- No trial of the item 4 plan edit; that it reaches 0 is an expectation from the fill figures, not a result.
- Routing, ERC, link latch reach for the five re-sited links, PD20 fit and depth, and every item of the
  result's own NOT RUN list remain open.
