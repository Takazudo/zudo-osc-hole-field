# Focused re-check: K run 2g candidate (DS-264 (7), DS-265)

- Reviewed commit: `77be13f6` on `local/cloud-engineering-20261127`
- Reviewer: independent result reviewer (subagent), 2026-11-30
- Scope: the seven items of the DS-264 (7) re-check request. This is not a new full review.
- Board: `.circuit-cache/mc04-k-replace/run2g/fixed/board/k-candidate.kicad_pcb`,
  SHA-256 `0d7837449a0a2720a172df7eccc6a268d9b277b4460d18f1df77bccf1a7cdc2e`.
- Status of everything reviewed: unvalidated draft. Nothing here validates, qualifies or releases a board.
  The reviewer does not decide adoption.

## Verdict: run 2g holds every DS-264 (6) item; ACCEPT WITH RECORD CORRECTIONS

The run 2e HIGH finding (U6101) is closed on the board. No finding below changes an acceptance item. One MEDIUM
finding concerns the reason recorded for the six un-nudged bypass pairs; the rest are LOW record items.

## 1. C1 to C8 hold, re-derived in full on the run 2g board

All figures come from my own scripts reading the board extract, not from `metrics.json`, unless stated.

| Check | Record | Re-derived | Result |
| --- | --- | --- | --- |
| C1 count | 3669 placed | 3677 footprints = 3669 parts + 8 K-SUP; none missing or extra; none outside the outline less 0.30 mm; none in the cut-out; no tracks, vias or zones | equal |
| C2 courtyards | 0 overlaps | own box test: 0 overlaps, 0 gaps under 0.35 mm (F 2080, B 1589 parts); native KiCad 10.0.6 DRC from my own run: 0 courtyard violations (`silk_edge_clearance` 23, `text_height` 4, `silk_overlap` 199, `silk_over_copper` 199; 499 unconnected, expected without routing) | equal |
| C3 reservations | pass | 62 link sites (6 re-sited), fixings, PE-J67 [98.3, 86, 108.3, 106], core keep-outs: 0 hits; no through-hole part or trimmer changed face | equal |
| C4 parity | pass | every pad net of all 3677 footprints (12,606 pads) equals today's K board, with equal UUID, value and footprint; DRC `schematic_parity` 0 | equal |
| C5 fixed inputs | 13 files | all 13 SHA-256 values match the working tree | equal |
| Lock | `297300b0…` | `297300b067fd646624b9e501791163fa2d60702862b61568753bf92e5b88dbe8` before and after my run | byte-equal |
| C6 M1 | 623 of 629 | 623 of 629 | equal |
| C6 M2 | 702 of 988 | 702 of 988 | equal |
| C7 ratsnest | 74,501.3 mm | 74,501.3 mm; rails 3745.1 / 2998.3 / 3307.0 mm; nets on both faces 367 | equal |
| C8 PD20 distance | 28.28 mm (U2101) | 28.28 mm (U2101, REF5050AIDR), over 29 DS-97 packages | equal |

- Outline and cut-out match DS-256. The 46 plan areas do not overlap (smallest gap F 2.0 mm, B 3.0 mm).
- Link check re-run on the record board is byte-identical to `link-check-run2g-ds249.json`: 38 of 62 failing,
  no `K_end` failure, no front-face part over a slot.
- Area fill: no function at or above 1.00 in run 2f is below 1.00 in run 2g; E1 front is 1.016.

## 2. U6101 is inside N1 rear with its block, and the DS-264 (2) test is in the code

- U6101: pose panel (124.0, 20.0), rear, angle 0. Courtyard [122.925, 10.775, 132.695, 21.605] lies inside N1
  rear [100, 10, 137.8, 96].
- C6110 rail pad to the U6101 supply pad: 2.46 mm (run 2e: 143.86 mm).
- Block: C6110, C6101, C6102, C6103, R6101 and R6102 are on the rear, inside N1 rear, 6.3 to 9.6 mm from the
  U6101 courtyard centre.
- Through-hole reserve: no front-face courtyard overlaps the U6101 courtyard, and none lies within 0.5 mm of a
  U6101 pad.
- DS-264 (2) test (`k_rows.py`, `KR_RUN2G`): each hand-placed IC is tested against its function rectangle before
  placement and a part outside is a STOP; the plan records `hand_placed_check` (U6101 inside: true).
  `ics_outside_their_area` is empty; the one edge overlap is U7305 at 0.0 mm.
- U219 is tool-placed and `hand_fixed` lists U6101 only, as DS-264 (4) says.

## 3. The three DS-265 nudges meet their terms; the six un-nudged pairs are listed as misses

Compared `fixed-ds254/poses.json` with `fixed/poses.json`: exactly three poses differ, and nothing else.

| Pair | Move | Face and angle kept | Inside its rectangle | Smallest courtyard gap after | M1 before | M1 after (board) |
| --- | --- | --- | --- | --- | --- | --- |
| C4123/U4106 | 0.04 mm | yes | E1 B, yes | 0.39 mm (U4106) | 3.018 mm | 2.978 mm |
| C4127/U4108 | 0.04 mm | yes | E1 B, yes | 0.39 mm (U4108) | 3.018 mm | 2.978 mm |
| C4527/U4508 | 0.06 mm | yes | E5 F, yes | 0.41 mm (U4508) | 3.038 mm | 2.978 mm |

- Each move is at most 0.5 mm, with no overlap and no reservation hit. The distances equal the record.
- `bypass-nudge-run2g.json` is byte-equal in content to the run's `fixed/bypass-nudge.json`.
- The six un-nudged pairs are in `m1_unmet_after_nudge` and are exactly my six M1 misses: C4223/U4206 3.038,
  C4227/U4208 3.118, C4327/U4308 3.038, C4423/U4406 3.038, C4427/U4408 3.038, C4523/U4506 3.118 mm.

## 4. The two spill classes are as recorded; the outside-area count is unchanged with the hand part included

- Same-face spills: 9 (gate 10): C2101, D2140, D2142, Q2102, R2127, R2128, R2129, R2153, R301. Equal to the
  record.
- Face-kept trimmer spills: 13, all TC33X trimmers (11 rear, 2 front), reported and not gated. Equal to the
  record.
- Outside-area count by the `metrics.json` rule, re-counted by me with U6101 included: 37 parts, 0 ICs, 25
  parts without an area on their face. `metrics.json` gives the same figures. See finding C.

## 5. Depth stack, J6/J7 and the stale fields are corrected

- Depth stack (`pd20-rotate-study-run2e.json`): pad 4.0 mm free, 3.2 mm compressed; cooler plate face −36.8,
  B20 rear −32.6, B20 front −31.0, P component face −19.9, P back −18.3, JL rear −11.6. The arithmetic checks.
  Tightest gap 5.70 mm (U1401 over the P substrate); J7 and C36 tops 5.4 mm from JL rear. The screw-head entry
  reads "no conflict (DS-251)", margin 0.88 mm. No "CONFLICT" text remains.
- J6/J7: panel x = 86 − y, panel y = x + 6.5 gives J7 B20 (81, −4) → (90, 87.5) and J6 B20 (94, −4) →
  (90, 100.5), J6 OPEN (DS-263). The readings (89.5, 81.5), (89.5, 94.5), (89.5, 102.5) and (89.5, 89.5) are gone
  from `result-run2e.json`, the rotate study and `link-resite-run2e.json`. PE-J67 (y 86 to 106) covers both.
- `pd20_fixing_on_K`: "none: PD20 is fixed to the case floor (DS-251)". `pd20_standoff_sites.verdict`: "not used
  (DS-251, DS-262 (4))". Both corrected.
- All depths are ASSUMED; physical fit is NOT RUN. The B20 front plane is 1.2 mm ahead of K rear, inside the
  cut-out; this is stated in the record.

## 6. Reproducibility holds: my run in another directory gives the same board

`run2g.sh` into `.circuit-cache/mc04-k-replace/review-2g/run` (6 min 48 s, exit 0), compared with
`repro_compare.py`.

- Board SHA-256 `0d783744…a7cdc2e` in both.
- 84 of 97 files are byte-identical. The other 13 differ only in the output directory string; the two
  `fp-lib-table` files also differ by one `../` of relative depth. After replacing the directory string, 11 have
  no remaining difference and the two `fp-lib-table` files differ in that one line.
- `git status` in this repository is clean after the run.

## 7. The preview configuration `k-run2g-ds265` matches the record

- `configuration.json`: id `k-run2g-ds265`, source commit `8109052b`, K board file and hash equal to the record.
  All 11 pinned board hashes match the working tree.
- `view-data.json` embeds the same configuration. All 3677 K footprints in the view have the pose of the run 2g
  board (0 mismatches); U6101 is at (124.0, 20.0).
- `instrument-3d.html` carries the same data as `view-data.json` plus the panel artwork.
- PD20 depths (−31.0, −18.3), the DS-251 pad note and the J6/J7 positions equal the corrected records. J6 is
  marked OPEN.
- The 3D pictures were not compared pixel by pixel. See NOT RUN.

## Findings, ranked by severity

### A. MEDIUM: the reason recorded for the six un-nudged pairs is a tool artefact, not a geometric limit

The record says each of the six has "no pose within 0.5 mm … clear of every courtyard, reservation and K
connector keep-out". By my own test on the real courtyards, all six have a pose that meets the DS-265 terms:

| Pair | Move needed | Rail pad after | Smallest courtyard gap after | Why `bypass_nudge.py` refuses |
| --- | --- | --- | --- | --- |
| C4223/U4206 (F) | 0.06 mm | 2.978 mm | 0.41 mm | keep-out test: stands over P-K-P-L15.01.02.01 body and latch margin and P-K-P-L15.01.01.02 tail zone |
| C4227/U4208 (F) | 0.14 mm | 2.978 mm | 0.39 mm | keep-out test: P-K-P-L14.02.01.02 tail zone |
| C4423/U4406 (F) | 0.06 mm | 2.978 mm | 0.41 mm | keep-out test: P-K-P-L13.01.01.01 body and latch margin |
| C4427/U4408 (F) | 0.06 mm | 2.978 mm | 0.41 mm | keep-out test: P-K-P-L03.01 tail zone |
| C4327/U4308 (F) | 0.06 mm | 2.978 mm | 0.41 mm | occupancy grid |
| C4523/U4506 (B) | 0.14 mm | 2.978 mm | 0.39 mm | occupancy grid |

- Keep-out test: `bypass_nudge.py` tests the K connector body, tail zone and latch margin without regard to
  face. The K connectors are rear-face reservations, and the link check tests rear-face parts only. These four
  capacitors are on the front face and already stand inside those rectangles at their present pose, so every
  candidate pose is refused, the present one included. C3 and the link check pass for them as they stand.
- Occupancy grid: cells are 0.1 mm and rectangles are rounded outward. A move that leaves 0.39 to 0.41 mm of
  real courtyard gap (limit 0.35 mm) is refused when the two grown rectangles share a cell.
- My test: same face and angle, courtyard inside its function rectangle, gap of at least 0.35 mm to every
  same-face courtyard, no opposite-face through-hole pad within 6 mm, nearest slot 1.89 mm or more away.
- Effect: none on acceptance. M1 623 meets the limit of 621, and DS-265 permits these nudges without requiring
  them. M1 629 of 629 appears reachable within DS-265's own terms.
- Correction: either state the real reason in `bypass-nudge-run2g.json` and `m1_unmet_after_nudge` (tool limits,
  not geometry), or make the keep-out test face-aware and re-run. A re-run changes the board and needs its own
  two-run comparison; that is for the design authority.

### B. LOW: `tail_zone_fix.py` uses the same face-blind keep-out test

`bypass_nudge.py` copies the test from `tail_zone_fix.py`. I did not examine whether it limited the DS-254 C1607
move. Reported for a later look.

### C. LOW: the `metrics.json` outside-area count still leaves the hand part out

`metrics.py` skips every part whose placement note starts with "fixed", which includes U6101 ("fixed by hand").
DS-264 (2) says hand parts count in the outside-area check. The gap is covered for ICs by `hand_placed_check`
and it has no effect on this board (finding 4 above), but a hand-placed part that is not an IC would be skipped.
The rule text also still reads "locked parts left out".

### D. LOW: remaining record wording

- The run 2g plan labels U6101 "fixed by hand (DS-245)"; the pose is the DS-264 one.
- `u6101-run2g.json` gives `function_rect` [100, 10, 135.3, 96] (the run 2f rectangle the site search used); the
  run 2g N1 rear is [100, 10, 137.8, 96]. U6101 is inside both.
- `result-run2e.json` still gives `ics_outside_their_area: []`; the U6101 defect is named only in
  `result-run2g.json` (`run2e_history`).
- `result-run2e.json` still words the DS-254 decision "as the hand placements U6101 (DS-245) and U219 (DS-246)".
- Spill owner distances in `result-run2g.json` differ from my origin-to-origin figures by up to 0.34 mm (a
  different reference point); no class or count changes.
- There is no `bulk-manifest-run2g.json`. The candidate board hash is pinned in `result-run2g.json` and the
  preview configuration; the other bulk outputs are covered by the two-run comparison only.

## NOT RUN

| Item | Reason |
| --- | --- |
| Routing, ERC, connected-copper evidence | The candidate has no copper; outside this step. |
| Physical fit, heights, cable loops on hardware | No hardware; all depths and pads are ASSUMED. |
| Pixel comparison of the 3D preview pictures and a rebuild of the preview | Not requested; the configuration and view data were compared with the board instead. |
| A re-run of `bypass_nudge.py` with a face-aware test | It would produce a different board; not a reviewer action. |
| The DS-254 C1607 move under finding B | Outside the re-check scope. |
| J6 position against zudo-pd | zudo-pd is read-only and J6 is OPEN (DS-263). |
| JL re-placement for the proposed JL connector sites | Not part of run 2g; the 38 front-board link failures stand until it is done. |

## Review artefacts (not tracked)

- `.circuit-cache/mc04-k-replace/review-2g/run/` and `run.log`: my reproduction.
- Scratch scripts and an instrumented copy of the nudge step under the session scratchpad only. No file was
  written outside the repository cache and the scratchpad.
