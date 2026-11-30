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
