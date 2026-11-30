# MC-04 K replacement study

## Link checks on the run 2c fixed candidate: 61 of 62 links fail at least one check

`link_check_2c.py` checks the 62 placed flat links in `design/stack/geometry/links/link-gate.json`, with the re-sites in `link-resite-run2.json`. It checks them against the run 2c fixed K board (`.circuit-cache/mc04-k-replace/run2c/fixed/board/k-candidate.kicad_pcb`) and the current JL, JR, P (routed draft), O1, O3 and O5 boards. It reports only and does no routing. The checks are at courtyard level on unvalidated drafts. Physical fit is NOT RUN. The output is `link-check-run2c.json`.

```sh
python3 scripts/stack/studies/mc04_k_replace/link_check_2c.py scripts/stack/studies/mc04_k_replace/link-check-run2c.json
```

The figures used:

| Figure | Value | Source |
|---|---|---|
| Latch margin | 1.0 mm | `link-gate.json`, rule DS-88. No FH12 drawing is behind it, because the Hirose FH12 catalogue is UNAVAILABLE. |
| Exempt packages | 0603 and smaller chip parts, SOD-123, SOT-23 | `link-gate.json`. ASSUMED to sit lower than the 2.0 mm connector body. |
| Finger band | 3.0 mm free strip along the actuator side | ASSUMED. The actuator side is ASSUMED to be away from the cable opening. |
| Bend radius | 2.4 mm | `link-options.json`, DERIVED for a custom flex. No minimum bend radius is on record for C26618 or C32128, so the bend verdict is NOT ESTABLISHED. |
| Insertion depth | 4.0 mm | `link-options.json`, DERIVED. |
| Stiffened straight | 4.0 mm | `link-options.json`, DERIVED. |
| Cable circuits | per cable | `link-gate-options.json`, SOURCED st01h. |

### Results

| Check | Result | Failures |
|---|---|---|
| (1) Latch margin, front end | FAIL, 51 links | 35 on P, 8 on JL, 6 on JR, 1 on O1, 1 on O5 |
| (1) Latch margin, K end | PASS | 0 links |
| (1) Finger band, front end | FAIL, 59 links | 39 on P, 10 on JL, 7 on JR, 1 each on O1, O3 and O5 |
| (1) Finger band, K end | FAIL, 31 links | — |
| (2) Cable circuits | FAIL, 1 link | JL-K-JL-L03: the C32128 cable has 26 circuits but the connector is FH12-N40 |
| (2) Cable length | FAIL, 2 links | JL-K-JL-L07 and JL-K-JL-L08 are each 2.14 mm short (52.14 mm needed, 50 mm cable). L03 at 60 mm leaves a 2.66 mm loop. |
| (2) Twist | FAIL, 2 links | JL-K-JL-L07 and JL-K-JL-L08 have tails offset sideways by 7.15 mm, so they need a fold |
| (2) Bend | NOT ESTABLISHED | Room for two 2.4 mm bends exists on every link, but no bend radius is on record for the stock cables. |
| (3) Nets on both boards | FAIL, 7 links | See the three causes below. |
| (4) Re-sited JL connectors fit | FAIL, 5 of 5 | See the re-sited JL connectors below. |

The nets fail for three causes:

- **P does not carry the E-cell nets.** P-K-P-L01.01.02, P-K-P-L01.02.01 and P-K-P-L03.01 carry `/E1`–`/E6` `ENV_BUFFER`, `NOT_FALL` and `NOT_RISE`. These nets are on K but not on P; for example, `/E1/ENV_BUFFER` is on JR. The link-gate sites do not match the current P board.
- **P-K-P-L08 has planning placeholders.** It carries the planning-only `O2`/`O4` `SUB_SEL_A` and `SUB_SEL_B` placeholders, which are not nets on any board.
- **K has no JL-P pass-through.** JL-P-K-JL-L01, JL-P-K-P-L01.01.01.01 and JL-P-K-P-L01.01.01.02 carry `/H1`, `/H2` `SLEW_BUFFERED` and the `/X1`, `/X2` buffer and selector nets. JL and P both carry them, but the K candidate has no pass-through net.

The per-pin pad check is NOT RUN, because no FH12 footprint is placed on any board yet. Non-rail nets are compared through the `project_boards.net_token` hash.

### Re-sited JL connectors: none of the five fits on JL

The figures below are the parts that would need to be moved on JL's rear face. Each hit list also counts the JST GH link header that the flat link replaces (J9000xx).

- **L03 (not moved):** move 30 parts. The connector must also come off the J606–J608 and J706–J708 jack pins.
- **L05 (moved 69 mm):** move 17 parts. The connector must also come off the J701 and J702 pins.
- **L06 (moved 52 mm):** move 14 parts, including U2317 and U8217. No through-hole conflict.
- **L07 (moved 19 mm):** move 21 parts. The connector must also come off the J206, J207, J306 and J307 pins.
- **L08 (moved 29.6 mm):** move 12 parts. The connector must also come off the J406 and J407 pins.

JL was not edited.

## DS-249 re-run of the link check: 40 of 62 links still fail, mostly on unrevised front boards

`link_check_ds249.py` re-runs the check on the same inputs with the DS-248 (a) rules as corrected by DS-249. The output is `link-check-run2c-ds249.json`. It supersedes the finger-band results in `link-check-run2c.json`, which are void. Physical fit is NOT RUN, and the open-actuator height is NOT ESTABLISHED.

The rules, with their sources:

- **Actuator side.** The actuator and latch lip are on the cable-entry side and are operated by finger only (Hirose FH12 catalogue pp. 4 and 17; owner bundle `component-hirose-fh12-0-5sh`). No latch is recorded as reachable with a tool.
- **Connector body.** The body may not overlap any courtyard or through-hole pad.
- **Latch margin.** 1.0 mm on the cable side and short ends, and 0.35 mm on the front boards' lead side. Chip parts 0603 and smaller, SOD-123 and SOT-23 are exempt. JST GH headers are dropped.
- **Tail zone (10 mm from the cable-side edge).** From that edge to the far edge of the slot, nothing may stand on K. On the front boards, only through-hole leads trimmed to 1.0 mm may stand there; those parts are listed as `leads_to_trim`.
- **Goals.** The rest of the 10 mm zone, and 3 mm beyond the short ends on the cable side, are goals: no part over 2.0 mm.
- **Cable.** Loop at least 2.0 mm, and tail offset at most 0.5 mm. The LX length tolerance is reported.

Residuals, each link named in the JSON:

| Check | Links |
|---|---|
| Front connector body on parts | 26 |
| Front tail zone | 25 |
| Front latch margin | 10 (JL-K-JL-L01, L03, L04, L07, L08; JR-K-JR-L01, L04; P-K-P-L04.01.01.02, L04.02.01.01, L10.01.01.01) |
| K body / K latch margin | 0 / 0 |
| K tail zone | 1 (P-K-P-L07: C1607) |
| K tail zone in the PD20 cut-out | 2 (JL-K-JL-L03, L05) |
| Loop under 2.0 mm | 10 (JL-K-JL-L04, L07, L08; P-K-P-L04.01.01.01, L04.01.01.02, L04.01.02.01, L04.02.01.01, L06.01.01, L06.03.01, L12.01.02.02) |
| Tail offset over 0.5 mm | 2 (JL-K-JL-L07, L08: 7.15 mm) |
| Cable vs connector circuits | 1 (JL-K-JL-L03: C32128 is 26 circuits on FH12-N40) |
| Nets | 7 (three causes; see the run 2c section) |

Front-board failures by board: JL 10, JR 7, P 14. These boards have not been re-placed around the link sites yet, which is DS-248 (e) step 5. 22 links pass every hard rule.

## Net allocation regenerated from the board netlists: every crossing net has a position

`scripts/stack/geometry/link_net_allocation.py` (DS-248 d) writes `design/stack/geometry/links/link-net-allocation.json`. Use `--check` for drift. Link sites, sizes and geometry stay as in `link-gate.json`.

Each front board's links must carry the nets that appear on both that board and the K candidate; rails and AGND are excluded. The JL-P links carry the nets that appear on both JL and P but not on K. Order follows DS-62 with DS-77 to DS-79.

| Board | Nets to carry | Kept | Freed | Added | Spares |
|---|---|---|---|---|---|
| JL | 117 | 108 | 0 | 9 | 0 |
| JR | 134 | 118 | 0 | 16 | 0 |
| P | 246 | 246 | 18 | 0 | 4 |
| O1 / O3 / O5 | 7 each | 7 each | 0 | 0 | 0 |
| JL-P | 8 | 8 on each side | 0 | 0 | 0 |

- **Freed on P (18):** the `/E1` to `/E6` `ENV_BUFFER`, `NOT_RISE` and `NOT_FALL` nets. They are not on P; they are already carried on the JR links.
- **Added (25):** the new stage-indicator `_DRIVE` / `_SENSE` pairs, on JL-K-JL-L06/L08 and JR-K-JR-L04/L07, plus three unused op-amp pin nets (`flags`). The `_DRIVE` / `_SENSE` pairs replace the `_LED_A` / `_LED_K` nets of the earlier stacker era.
- **Spares:** the P-K-P-L08 positions 26, 27, 29 and 30 become labelled spares for O2/O4 `SUB_SEL_A/B`.
- **No STOP:** every crossing net found a free position on its own board's links.
- **Remaining:** P-K-P-L07, L08 and L13.01.01.01 keep the DS-78 outer-position preference miss they already had in `link-gate.json`. The JL-P pass-through still needs nets on K, which belongs to the FH12 source task.

## DS-250 study: the turned PD20 frees 1229 mm² of K, but none of the four legs can screw to JL

`pd20_rotate_study.py` (system python3, from the repository root; `--check` compares) writes
[`pd20-rotate-study.json`](pd20-rotate-study.json) and [`pictures/pd20-rotate-study.png`](pictures/pd20-rotate-study.png).
It reads zudo-pd only through `git show` at main `b74a6292` and branch `claude/project-thread-gmj204` at `2920bb1f`
(B20 and Board P r3 are identical at both). It is a report: K is not re-placed, and the DS-248 step 4 re-sites stay held.
The figures are courtyard level on unvalidated drafts. Physical fit is NOT RUN.

- **Envelope and cut-out.** The turn is a proper quarter turn: panel x = 1 + 85 − B20 y, panel y = −1.5 + B20 x.
  - B20 covers x 1–96, y −1.5–108.5. With the receptacle at the y-min wall (−2), the envelope is 95 × 110.5.
  - The receptacle spans panel x 56.0–65.0.
  - The K cut-out becomes x 4–98, y 8–110.5. Against run 2, K gains x 98–116, y 8–105 (1746 mm²) and loses x 4–98, y 105–110.5 (517 mm²).
- **Depth.** With a 1.0 mm pad compressed 20 %:
  - The planes are: plate face −39.2, B20 rear −35.0, B20 front −33.4 (1.2 mm behind K's rear), and P r3 −22.3 to −20.7.
  - P's tallest back part reaches −19.4, which is 7.8 mm from JL's rear. The same holds for J6/J7 at 14.0 mm, or 7.6 mm at the drawing maximum.
  - The H4–H7 button heads reach −41.35 (−41.52 with tolerances), which is past the case rear. That is a conflict.
  - Legs from the B20 front to the JL rear are 21.8 mm.
- **Screws on JL.** No corner has a clear spot within the 7 mm short offset:
  - H5 and H7 lie 21 mm above JL's top edge.
  - H4 lies under the JL-K-JL-L03 site.
  - H6's head would overhang JL's x = 4 edge, and its surroundings are full.
  - The panel-standoff fallbacks are 31.4 mm long, from the panel rear at −2 to the B20 front, at the four hole axes.
- **Displacement.** The new cut-out takes:
  - the K connector of JL-K-JL-L04 and the slots of L04 and L07;
  - K-SUP-1;
  - 19 K parts in the lost strip.
  The JL-K-JL-L03 re-site is no longer needed for K: its record K site clears the new cut-out.

### Correction: the L07/L08 tail offset and short cable were a checker error

The DS-249 check read each re-sited link's direction from the gate record rather than from its re-site. The run 2
re-sites of JL-K-JL-L07 and L08 turn those links to +y, so the check measured their tails across the wrong axis.

With the re-site direction, both links have offset 0 and need 39.34 mm. Their reported fold and 2.14 mm shortfall
were artefacts. The earlier `link_check_2c.py` has the same error.

Still 40 of 62 links fail. L07's K tail zone now shows reaching the cut-out, so three links fail that check:
L03, L05 and L07. The front tail zone fails on 26 links and the front latch margin on 8.

## Run 2d: K re-placed around the rotated PD20 cut-out; the DS-254 candidate meets the 15 mm PD20 goal on both faces

The setting `KR_RUN2D=1` (in `k_rows.py` and `run2c.py`) applies the run 2c method unchanged to the DS-250 cut-out
(x 4–98, y 8–110.5). Without the setting, run 2c reproduces byte for byte: `poses.json`, `plan-draft.json` and
`meta.json` all match. The results are in [`result-run2d.json`](result-run2d.json). The bulk files are in
`.circuit-cache/mc04-k-replace/run2d/`, listed in `bulk-manifest-run2d.json`. These are unvalidated drafts. Physical
fit is NOT RUN.

- **Inputs** (`step_2d.py`, which writes `link-resite-run2d.json`):
  - **Link re-sites (DS-248 step 4).** Six JL links are hand re-sited, each with an FH12-N40 connector, a 50 mm C26618
    cable, tails offset 0 and a loop of at least 2.0 mm. L03 gets the cable that matches its connector. L04 shifts
    5.0 mm along its long axis. The JL connectors of L05 to L08 move between 17.5 and 49.5 mm. Those moves are proposals
    only; no JL file is written.
  - **Power entry.** H7-Y is released. PE-J67 is reserved PROVISIONALLY at [98.3, 78, 108.3, 98], facing the P1
    terminals.
  - **K-SUP-1.** It moves from (25.5, 107.5) to (15.5, 113.0). No K fixing is reserved for PD20.
- **Re-plan.** Only the four bands that border the cut-out change (`area-plan-run2d-layout.json`):
  - F-upper and B-upper now start at x 98.5.
  - F-row1-left and B-row1-left now start at y 111.
  - The strip x 98.5–116.5, y 98.5–111 belongs to no band.
  - **F-upper order (second pass).** E1 now stands against the cut-out, then the H1/M4A/H2 column, then E3
    (`run2d_f_upper_order`). E1 has no DS-97 package on the front face: its REF5050AIDR, U4101, is on the rear. E1 is
    also wider than 15 mm. M4A and H2 have no front DS-97 package either, but they share the column with H1. The
    first pass put that column against the cut-out, and H1's REF5050AIDR U101 stood 2.28 mm from it. Every other
    run 2d input and rule is unchanged.
- **Placement result** (second pass; the first pass is kept under `first_pass` in `result-run2d.json`, with its
  pictures in `pictures/run2d/first-pass/`).
  - **Placement and edges:**
    - 3669 of 3669 parts are placed, with no courtyard overlap.
    - No IC lies outside its area. One IC crosses its edge: U7105 by 0.56 mm. U216 no longer does (first pass 1.26 mm).
  - **Driver and targets:**
    - The face move is H1, as in the first pass. The round 3 overlap pass completed without the U219 and U218 hand
      placements.
    - M1 is met on 618 of 629 pairs, as before. M2 is met on 681 of 988 pads (first pass 697).
    - 14 passives spilled (first pass 7). The new ones are six M4A diodes D8327–D8337 and RV6102. M4A's front area
      is now a 12.5 mm strip at 0.74 of its need. 3 far-feedback parts were hand-moved under DS-247, as before.
    - Four channels are narrowed (first pass five; F-upper is no longer narrowed). 48 pairs stand under 3 mm (first
      pass 54).
    - Ratsnest: signals 73538.6 mm (first pass 70608.5), AGND 7621.9 (7638.1), +12V 3762.5 (3785.4), −12V 3047.1
      (3033.4), +5V 3311.2 (3356.4).
  - **Native checks:**
    - Native DRC shows silk and text findings only (silk edge clearance 28, first pass 26).
    - Parity passes: 12598 pads, no differences.
  - **PD20 goal (15 mm, DS-97).**
    - Nearest DS-97 package: U8201 at 12.28 mm, a REF5050AIDR in M5B on the rear. The goal is missed by 2.72 mm.
      In the first pass U101 (REF5050AIDR, H1 front) stood at 2.28 mm and hid U8201, which was at 12.28 mm then too.
      No front DS-97 package now stands within 20 mm.
    - Nearest protected-net pad: R8221 at 43.91 mm, as in the first pass. That meets the goal.
    - The B-upper column H2/M5B still stands against the cut-out. N1 has no DS-97 package on the rear and is
      17.6 mm wide, so it could take that place. That reorder is not made here: only the F-upper reorder was
      authorised.
  - **Label.** The PD20 label now says what is drawn: B20 turned a quarter turn, component face to the front,
    cooler to the case rear, USB-C at the y-min wall. It sits inside the cut-out.
- **Link check** (DS-249 rules, `link-check-run2d-ds249.json`). One K-side failure remains, in both passes: P-K-P-L07's K tail zone holds
  C1607. Otherwise:
  - no K tail zone reaches the cut-out;
  - no cable mismatch.

  40 of 62 links still fail, all on the front boards (JL 10, JR 7, P 14), on the nets (7) and on the P loop (7). The
  JL failures on the re-sited links are SMD parts under the proposed sites, which the JL re-placement moves (DS-248 (b)).
- **Cables over PD20.** L03, L05 and L07 pass over B20's front face but not over P r3. The cable plane is at −13.6, at
  least 18.0 mm above the highest B20 part.
- **First pass PD20 figure, corrected.** The first-pass report called U101 an AS3340D. It is a REF5050AIDR in H1.
### Run 2d third pass: M4A gets its room; the N1 reorder STOPs under the unchanged method and is not kept

Two changes were authorised after the second pass: N1 against the cut-out in B-upper, and enough room for M4A on the
front.

- **M4A front room (kept).** The F-upper column weights change from H1 1.3 / M4A 0.85 to H1 1.13 / M4A 1.25. H2 and
  the column weight are unchanged. M4A F is now 54.3 × 19.7 mm at 1.172 of its measured need, against the DS-245
  need plus 5 %. H1 F has 1.174. E1 stays against the cut-out and the column keeps its x position.
- **N1 against the cut-out (STOP, not kept).** With every other rule unchanged, the reorder lowers the rear fill
  before moves from 0.9803 to 0.9786. The face-move rule takes the move that lowers the higher face fill most, so it
  prefers M5A (higher face 0.9419) to H1 (0.9433). With H1 left on the rear, the driver STOPs after round 3 and the
  edge-overlap pass. U118 (H1 B), U219 (H2 B) and U2207 (F2 F, short 397.8 mm²) have no room. The F-upper re-weight
  alone keeps the H1 move. `stop-run2d-third.json` records the STOP and the selection test. B-upper stays as in the
  second pass.
- **Probe (not adopted).** The N1 reorder plus the re-weight, with the face move fixed to H1 through
  `KR_PROBE_MOVES`, completes without STOP. Fixing the move is outside the run 2c method. Its layout is
  `area-plan-run2d-probe-n1-layout.json`, its result is `result-run2d-probe-n1.json` and its pictures are in
  `pictures/run2d/probe-n1/`. The probe settings are off by default and leave the driver path unchanged when unset (by
  inspection; run 2c was not re-run for this).

| Figure | First pass | Second pass | Third pass | Probe (not adopted) |
|---|---|---|---|---|
| PD20 nearest DS-97 package | U101 2.28 mm | U8201 12.28 mm | U8201 12.28 mm | U2101 21.78 mm |
| PD20 nearest protected-net pad | R8221 43.91 mm | R8221 43.91 mm | R8221 43.91 mm | U8208 51.57 mm |
| M4A F free over need | — | 0.74 | 1.172 | 1.172 |
| Placed / overlaps / outside area | 3669 / 0 / 0 | 3669 / 0 / 0 | 3669 / 0 / 0 | 3669 / 0 / 0 |
| ICs over edge | U216 1.26, U7105 0.56 | U7105 0.56 | U7105 0.56 | U7105 0.56 |
| M1 met (of 629) | 618 | 618 | 618 | 619 |
| M2 met (of 988) | 697 | 681 | 686 | 681 |
| Spilled passives | 7 | 14 | 8 | 7 |
| Ratsnest signals, mm | 70608.5 | 73538.6 | 73444.5 | 74850.7 |
| AGND / +12V / −12V / +5V, mm | 7638.1 / 3785.4 / 3033.4 / 3356.4 | 7621.9 / 3762.5 / 3047.1 / 3311.2 | 7611.1 / 3767.1 / 3031.8 / 3315.7 | 7590.1 / 3746.0 / 3035.6 / 3342.7 |
| Channels narrowed / pairs under 3 mm | 5 / 54 | 4 / 48 | 4 / 48 | 4 / 48 |
| DRC silk edge clearance (other findings unchanged) | 26 | 28 | 29 | 28 |
| Parity | pass, 12598 pads | pass | pass | pass |
| Link check failing | 40 / 62 | 40 / 62 | 40 / 62 | 40 / 62 |

In every column, the hand moves are R2395, R2393 and RB2117. The only K-side link failure is C1607 in
P-K-P-L07's K tail zone. Cables L03, L05 and L07 cross B20 with at least 18.0 mm clearance and none crosses P r3.
In the third pass, U8201 is still the only DS-97 package within 20 mm of the cut-out.

### DS-254 candidate: re-issued after every reproducibility run came out byte-identical

`result-run2d.json` now records the run 2d K candidate. It is the N1 probe with its two hand decisions written into
the area plan. It is an unvalidated draft, not adopted, and #318 stays HOLD. The earlier passes stay in the file
under `first_pass`, `second_pass`, `third_pass` and `third_pass_stop`.

- **Hand decisions** (`area-plan-run2d-layout.json`). `run2d_b_upper_order` puts N1 against the cut-out.
  `hand_face_moves` moves H1 to the front, decided by hand on the near-tie, and keeps the selection test. `run2c.py`
  reads both only under `KR_RUN2D`, which stays off by default. `KR_RUN2D_LAYOUT=area-plan-run2d-third-layout.json`
  re-runs the third pass. `run2d.sh` runs the whole candidate pipeline.
- **C1607** (`tail_zone_fix.py`). It moves 13.91 mm on the rear, from (135.46, 264.39) to (121.55, 264.35, 180°), out
  of the P-K-P-L07 K tail zone. The link check now fails on 39 of 62 links, with no K-side failure. No source names
  the IC that C1607 decouples. The schematic netlist has no Decouples field, and io-partition and the
  architecture-278 inventories hold `decouples_ref` null. Its role names OPA4197 pack 1, but nothing maps that index
  to a reference. It is listed under `open_items`. Its -12V pad stands 4.76 mm from U1602 pin 11 and 4.97 mm from
  U1604 pin 11, both on the same sheet and rail. Neither is within the 3 mm of M1, and M1 does not count C1607.
- **Reproducibility** (`reproducibility-run2d.json`, compared by `repro_compare.py`):
  - Run 2c is byte-identical.
  - The third pass, run twice, is byte-identical (51 of 51 files) and reproduces the STOP. Against the 65d3a1c3 run,
    only the PNGs differ, because the old files carry the time chunk.
  - The candidate, run twice, is byte-identical (90 of 90 files). The only exception is the one DRC run-date line,
    which the comparison removes, exactly once per `drc.json`.
  - Three fixes made this possible: `apply_k.py` derives the UUIDs of the 2824 items it adds with uuid5; the
    ImageMagick PNGs carry no time chunk; the PDF CreationDate digits are set to 0.
- **Checks C1 to C8** (pinned KiCad 10.0.6):
  - C1 pass. C2: 0 courtyard overlaps. C3 pass. C4 parity pass on 12598 pads. C5: the fixed inputs are equal to the
    run 2c record.
  - C6: M1 619 of 629, M2 681 of 988.
  - C7: signals 74850.7 mm.
  - C8: nearest DS-97 package U2101 at 21.78 mm, nearest protected-net pad U8208 at 51.57 mm.
- **M2 against the third pass.** 11 pads are lost and 6 gained, a net loss of 5 (686 to 681). The losses are on
  U4143, U4145, U6103, U8207, U8210 and U8313, at 5.07 to 7.47 mm. `m2_against_third_pass` lists each with both
  distances. `m2_worst_ten` holds the ten worst M2 distances, from U5109/U5105 at 72.9 mm, which is on the other
  face, to U4541/RV4507 at 20.95 mm.
- **Unassigned strip x 98.5–116.5, y 98.5–111.0.** No band is assigned there. It carries the re-sited JL-K-JL-L03
  link: its slot on both faces, and on the rear its K connector with latch margin, its tail and its connector channel
  (187.8 of 225 mm² reserved on the rear, 13.1 mm² on the front). No part is placed in it.

## Run 2e: K re-placed for the DS-256 panel trim; every part placed, but F1 and F2 lose room and M2 falls by 15

`result-run2e.json` records the run 2e K candidate under DS-256 and DS-257. It is an unvalidated draft, not adopted,
and #318 stays HOLD. `run2e.sh` runs the whole pipeline; `KR_RUN2E=1` selects it and is off by default, so runs 2 to 2d
are unchanged.

- **Geometry (study-local).** The panel is drawn from y 8 to 298. `placements.lock.json` stays byte-equal (sha256
  297300b0...), and `panel-params.json` and `partition.json` are unchanged. B20 sits at y 6.5 to 116.5, with the case
  inner top wall at y 6. The cut-out is x 4 to 98, y 8 to 118.5, and PE-J67 is at y 86 to 106. The title at y 9.2
  is an owner item.
- **Step 1** (`run2e-step1.json`). The fill with H1 is 0.954 front and 0.950 rear. L04 and L07 meet the strip that
  K loses, and K-SUP-1 lies in it.
- **Step 2 re-sites** (`step_2e.py`, `link-resite-run2e.json`):
  - L04 stays at -x and moves 8.0 mm from its run 2d site.
  - L07 is at +y, 14.24 mm from its run 2d site. One member is beyond its class distance (JL-K-10, 52.97 against 40
    mm), as in run 2d.
  - L03 is also re-sited (+x, 8.0 mm). DS-256 moves PE-J67 onto its run 2d K site, which then lies inside the 1.0 mm
    spacing. `step_2e.py` adds every link whose run 2d site meets PE-J67, and L03 is the only one.
  - K-SUP-1 moves to (15.5, 121.0).
  - Every re-site uses the 50 mm C26618 cable with a loop of at least 10.16 mm. The JL connector sites are proposals
    only.
- **Fill after the re-sites** (`run2e-fill-after-resites.json`): 0.9637 front and 0.9443 rear with H1. That is below
  the 0.97 STOP but above the 0.96 target on the front.
- **Placement.** All 3669 parts are placed, with no courtyard overlap. The round pattern is the same as run 2d: rounds
  1 to 3 stop, and the round 3 edge-overlap pass places everything (U7105 by 0.56 mm, U7305 by 0 mm). The DS-247 hand
  moves are R2395 and R2393. C1607 moves as in run 2d.
- **Checks C1 to C8** (pinned KiCad 10.0.6):
  - C1, C3 and C4 (parity on 12598 pads) pass. C2: 0 overlaps. C5: the fixed inputs are equal to the run 2c record.
  - C6: M1 620 of 629, M2 666 of 988.
  - C7: signals 75716.6 mm.
  - C8: nearest DS-97 package U2201 at 20.53 mm, nearest protected-net pad U8208 at 53.78 mm. Both meet the 15 mm goal.
  - DRC: silk edge 31, unconnected 499 (no copper), parity 0.
  - Link check: 38 of 62 links fail, with no K-side failure.
- **Cost of the trim.** F-row1-left and B-row1-left start at y 119 instead of 111:
  - F1 on the front drops from 0.87 to 0.70 of its need, and F2 on the rear from 0.95 to 0.67.
  - Spilled passives rise from 7 to 43, and 36 of them are U21xx and U22xx.
  - M2 against run 2d: 49 pads lost and 34 gained, a net loss of 15, mostly at U2111 to U2216 and U1113/U1114/U1210.
  - DS-256 limits the re-plan to the band edges, so no other band was re-balanced.
- **Reproducibility** (`reproducibility-run2e.json`). Run twice, the candidate is byte-identical on 90 of 90 files.
  The driver log is also identical. Only the DRC run-date line is removed.
- **PD20 re-check** (`pd20-rotate-study-run2e.json`):
  - Standoffs. No JL screw position exists for any of the four corners, as in run 2d.
  - H5 and H7 standoff axes, at (5, 10.5) and (92, 10.5), sit 2.5 mm below the trimmed panel edge and 4.5 mm from the
    wall. They pass above JL.
  - H4 (92, 112.5) and H6 (5, 112.5) lie inside JL's outline, so a panel standoff must pass through JL. At H4 it meets
    U5113, RB2213, an In2.Cu track and the new L03 JL connector. At H6 it is 1.0 mm inside JL's edge, beside J107.
  - The run 2d record said that every standoff passes above JL's top edge. That holds only for H5 and H7, so the
    statement was wrong for H4 and H6.
  - Depth: the tightest nominal gap is 8.10 mm (P substrate under JL U1401).
- **Cables over PD20.** L03, L05 and L07 cross B20 with 18.0 to 19.8 mm under the ASSUMED cable plane (JL rear less
  2.0 mm). None crosses P r3.
- **Open items:**
  - C1607's decoupled IC is still not named by the source.
  - J6 is drawn at its DS-252 position (B20 (94, -4)) and is pending under DS-258/DS-259. PE-J67 does not change.
- **Not run:** routing, ERC, physical fit and JL re-placement.
- **Record drift:** `pd20-rotate-study.json` (DS-250) no longer passes `--check`. `link-check-run2c-ds249.json` was
  regenerated after it, so its hash and the L05/L07 tail-zone rows differ. The record was left as committed.
- **3D preview** (`project/osc-hole-field/instrument-preview`, configuration `k-run2e-links-a20a2b23`):
  - It shows the run 2e K candidate and the run 2e link re-sites.
  - PD20 is turned, at y 6.5 to 116.5, and seen from its component face. P r3 sits in front of B20.
  - J6 and J7 are at their DS-252 positions, and J6 is marked pending.
  - The panel is drawn from y 8 to 298 and the case wall at y 6, both by configuration overrides only. `extract.py`
    reads `panel_override`, `enclosure_override` and the PD20 `b20_map` and `overrides`, and the run 2c snapshot is
    unchanged without them.
  - Two `test_extract.py` checks fail on JL/JR hash records, as they did before this change. The records name the
    metadata-only successor boards from 096a57fe, which are not checked out here.

## Run 2f (DS-262 re-balance pass): not adopted, 22 spilled passives against the limit of 15; run 2e stands

- **Area step** (`step_2f_area.py`, `run2f-area-step.json`, `area-plan-run2f-layout.json`):
  - Front: row 1, row 2 and the corner each move down 2.0 mm. Any larger drop takes A04 and A05 in the F-corner,
    which hangs from the row 2 edge, below 1.00 of need, and DS-262 forbids that. F1 rises only from 0.70 to 0.72.
  - Rear: the row 1 and row 2 lower edges each move down 8.0 mm. F2 rises from 0.64 to 0.85, and the rear row 2 and
    row 3 functions settle at 0.85 to 0.92.
  - No function falls below 1.00. But "every function at least 1.00" cannot be met under DS-262. The rear rows below
    row 1 need more than their usable area, and no allowed edge reaches the surplus in B-upper or B-right.
- **Placement** (`run2f.sh`, `KR_RUN2F=1`): all 3669 parts are placed with no overlap, C1, C3 and C4 pass, and the
  lock is byte-equal. M1 is 620, M2 704 (run 2e 666), C7 74356.0 mm, C8 28.28 mm (U2101), and the link check shows
  38 of 62 failing with none on the K side.
- **Acceptance** (`result-run2f.json`): it fails on 22 spilled passives against the limit of 15, 12 of them in F1
  (U21xx). The second identical run was not done, because one failed item already keeps run 2e. Run 2e stays the
  K candidate, and the shortage is recorded in `result-run2e.json` (`compromise_ds262`).
- **DS-262 (4) records** (`pd20-rotate-study-run2e.json`, `result-run2e.json`):
  - The panel-standoff fallback is marked "not used (DS-251)". H4 and H6 inside JL's outline are not a conflict.
  - The B20 front-face fasteners at H4 to H7 stay at most 6.0 mm tall and are captive or fitted before K and JL go in.
  - **Erratum, run 2d.** `pd20-rotate-study.json` says each panel-standoff fallback passes above JL's top edge. That
    is true for H5 and H7 only; H4 and H6 lie inside JL's outline (y 20 to 164). The fallback is not used, so nothing
    follows from it.
- **Preview.** The J6 note now cites DS-261: the owner hand-routes the -12 V feed to J6 at (94, -4), and J6 stays
  pending until that route is reviewed.

## Run 2g (DS-264): not adopted, M1 is 620 against 621 by one 0.018 mm near-miss; run 2e stands with the U6101 defect recorded

- **U6101 site** (`u6101_site.py`, `u6101-run2g.json`): rear, angle 0, pose (124.0, 20.0). It is the nearest pose to panel
  (124, 26) on a 0.5 mm grid whose courtyard, grown by 0.175 mm, lies inside N1 rear [100, 10, 135.3, 96] and clears
  every reservation on both faces (324 candidates inside the rectangle tested, 6.0 mm from the target).
- **Hand rule** (`k_rows.py`, `KR_RUN2G=1`): a hand-placed through-hole part reserves its courtyard on both faces before
  the area plan. Every hand-placed IC is tested against its function rectangle (`HAND_FUNCTION`), and outside it is a
  STOP; the plan records `hand_placed_check`. Hand parts count in `ics_outside_their_area` and in M1. U219 is
  tool-placed; the DS-246 hand pose is retired.
- **Block**: the tool places C6110, C6101, C6102, R6101, R6102 and C6103 on the rear within 9.6 mm of the U6101 centre.
  C6110's rail pad is 2.46 mm from the U6101 supply pad (run 2e: 143.86 mm).
- **Placement** (`run2g.sh`, from the run 2f layout): all 3669 parts placed with no overlap; C1, C3, C4 pass; the C5
  fixed inputs equal the run 2c record; the lock is byte-equal. M2 702, C7 signals 74501.3 mm, C8 28.28 mm, zero K-side
  link failures, fill F 0.965 and B 0.932, E1 front 1.016, and no function that was at least 1.00 in run 2f falls below.
- **Acceptance** (`result_run2g.py`, `result-run2g.json`): every item but one holds. M1 is 620 of 629 pairs against 621:
  C6110 is now met, but C4123/U4106 misses at 3.018 mm. The second identical run was not done, because a failed item
  already keeps run 2e. Pictures, the 3D preview and the durable candidate copies are not rebuilt.
- **Spills, two classes (DS-264 (3))**: 9 same-face spills (gate 10): C2101, D2140, D2142, Q2102, R2127, R2128, R2129,
  R2153, R301. 13 face-kept trimmers, reported with owner distances of 14.3 to 36.6 mm and not gated.
- **U6101 defect in run 2e** (`result-run2g.json`, `u6101_defect_record`): U6101 keeps the DS-245 (1) pose (278.0, 24.5)
  inside M4A rear, 141.6 mm from N1 rear, with C6110 143.86 mm from its supply pad. Under DS-264 (2) it counts as an
  IC outside its area.
- **Corrections (DS-264 (5))** (`pd20_rotate_study.py`, `pd20-rotate-study-run2e.json`, `result-run2e.json`):
  - Depth stack with the DS-251 pad, 4.0 mm free and 3.2 mm compressed: B20 rear -32.6, B20 front -31.0, P component
    face -19.9, P back -18.3. The screw-head CONFLICT is removed (0.88 mm margin). The tightest gap is 5.70 mm (P
    substrate under U1401); J7 and C36 tops are 5.4 mm from JL rear; cable clearances L03 17.4, L05 15.6, L07 16.6 mm.
    The B20 front plane now lies 1.2 mm ahead of K rear (-32.2), inside the cut-out.
  - J6/J7 come only from the B20 positions through the rotate transform: J7 (81, -4) to panel (90, 87.5); J6 candidate
    (94, -4) to panel (90, 100.5), OPEN (DS-263). The other readings are deleted from both records.
  - PE-J67 stays PROVISIONAL, and the 2.05 mm L03 margin depends on it.
  - `pd20_fixing_on_K`: "none: PD20 is fixed to the case floor (DS-251)"; `pd20_standoff_sites.verdict`: "not used
    (DS-251, DS-262 (4))".
  - `link-resite-run2e.json` is not regenerated and still carries the earlier PE-J67 status text; the `step_2e.py`
    string is corrected for its next run.

## Run 2g with the DS-265 bypass nudge: every acceptance item holds, and run 2g is the K candidate; run 2e is history

- **Nudge step** (`bypass_nudge.py`, after `tail_zone_fix.py` in `run2g.sh`; record `bypass-nudge-run2g.json`):
  - Scope: each bypass pair with its rail pad more than 3.0 mm and at most 3.2 mm from the IC supply pad.
  - Allowed move: the capacitor may move at most 0.5 mm (0.02 mm grid), on its own face and at its own angle, with its
    courtyard inside its function rectangle. It must clear every courtyard, reservation and K connector keep-out.
  - Choice: the smallest move that brings the rail pad within 2.98 mm, kept below 3.0 mm for rounding on apply.
  - Moved:

    | Pair | Before | After | Moved by |
    | --- | --- | --- | --- |
    | C4123/U4106 | 3.018 mm | 2.978 mm | 0.04 mm |
    | C4127/U4108 | 3.018 mm | 2.978 mm | 0.04 mm |
    | C4527/U4508 | 3.038 mm | 2.978 mm | 0.06 mm |

  - Not movable within the terms, so they keep their poses and stay M1 misses (`m1_unmet_after_nudge`):

    | Pair | Distance |
    | --- | --- |
    | C4223/U4206 | 3.038 mm |
    | C4227/U4208 | 3.118 mm |
    | C4327/U4308 | 3.038 mm |
    | C4423/U4406 | 3.038 mm |
    | C4427/U4408 | 3.038 mm |
    | C4523/U4506 | 3.118 mm |

- **Acceptance** (`result-run2g.json`): every DS-264 (6) item holds.
  - C1 to C5 pass, and the lock is byte-equal.
  - U6101 is inside N1 rear, and C6110 is 2.46 mm from the U6101 supply pad.
  - No IC is outside its area. The one edge overlap is U7305, at 0 mm.
  - M1 is 623 of 629 pairs, and M2 is 702.
  - There are 9 same-face spills, and the ratsnest is 74,501.3 mm.
  - C8 is 28.28 mm, and there are no K-side link failures.
  - Fill is F 0.965 and B 0.932. E1 front is 1.016, and no function falls below 1.00.
  - The two runs are byte-identical: 97 of 97 files (`reproducibility-run2g.json`).
- **Records:**
  - Pictures are in `pictures/run2g/`. The area plan is `area-plan-run2g-r3.json`, and the link check is
    `link-check-run2g-ds249.json` (38 of 62 failing, none on the K side).
  - `link-resite-run2e.json` is regenerated with the corrected PE-J67 text; only that status string changes.
  - Run 2e is recorded as history in `result-run2g.json` (`run2e_history`), and its U6101 defect is named there.
- **Not run:** routing, ERC, physical fit and JL re-placement. This is an unvalidated draft, and #318 stays HOLD.

## Run 2h (DS-266): every acceptance item holds with M1 at 629 of 629, and run 2h replaces run 2g as the K candidate

- **Exact, face-aware clearance test** (`exact_fit.py`, used by `tail_zone_fix.py` and `bypass_nudge.py` under
  `KR_RUN2H` only; earlier runs keep their code path):
  - A rear part is tested against the K connector bodies, tail zones and latch margins. A front part is tested
    against the slots.
  - Courtyards are tested as exact rectangles, needing a gap of at least 0.35 mm, in place of the outward-rounded
    0.1 mm cells.
  - Reservations, the outline, the cut-out, through-hole pads on the other face and the hand-placed through-hole
    courtyard (DS-264 (2)) are tested as before, on exact rectangles.
- **C1607 (DS-254) stays clear.** It is now at board (121.55, 264.55, 180), 0.2 mm from its run 2g pose, and the
  exact test after the move reads "clear". The -12 V pins of U1602 and U1604 are 4.93 mm and 4.86 mm away.
- **All nine bypass pairs are nudged** (`bypass-nudge-run2h.json`). Each now reaches 2.978 mm, keeps its face and
  angle, stays inside its function rectangle and has no overlap:

  | Pair | Before | Moved by | Smallest courtyard gap after |
  | --- | --- | --- | --- |
  | C4123/U4106 | 3.018 mm | 0.04 mm | 0.39 mm |
  | C4127/U4108 | 3.018 mm | 0.04 mm | 0.39 mm |
  | C4223/U4206 | 3.038 mm | 0.06 mm | 0.41 mm |
  | C4227/U4208 | 3.118 mm | 0.14 mm | 0.39 mm |
  | C4327/U4308 | 3.038 mm | 0.06 mm | 0.41 mm |
  | C4423/U4406 | 3.038 mm | 0.06 mm | 0.41 mm |
  | C4427/U4408 | 3.038 mm | 0.06 mm | 0.41 mm |
  | C4523/U4506 | 3.118 mm | 0.14 mm | 0.39 mm |
  | C4527/U4508 | 3.038 mm | 0.06 mm | 0.41 mm |

- **Acceptance** (`result_run2h.py`, `result-run2h.json`):
  - C1 to C5 pass, and the lock is byte-equal.
  - U6101 is inside N1 rear, and C6110 is 2.46 mm from the U6101 supply pad.
  - No IC is outside its area. The one edge overlap is U7305, at 0 mm.
  - M1 is 629 of 629 and M2 is 702.
  - There are 9 same-face spills, and the ratsnest is 74,501.3 mm.
  - C8 is 28.28 mm, and there are no K-side link failures.
  - Fill is F 0.965 and B 0.932. E1 front is 1.016, and no function falls below 1.00.
  - The two runs are byte-identical, 97 of 97 files (`reproducibility-run2h.json`).
  - The board is `bulk-manifest-run2h.json`, sha256 c12c1616.
  - The earlier runs still reproduce with the DS-266 code: run 2g gives 97 of 97 files and run 2e 90 of 90, each
    byte-identical to its earlier output.
- **Metrics:** `metrics.py` under `KR_RUN2H` leaves only locked parts out of the outside-area count, so hand-placed
  parts now count. The count is 37 parts, none of them ICs, the same as the reviewer's count.
- **Record corrections (DS-266, finding D):**
  - The run 2h plan labels U6101 "fixed by hand (DS-264)".
  - `u6101-run2g.json` gives the search rectangle (the run 2f N1 rear) and notes the run 2g N1 rear,
    [100, 10, 137.8, 96].
  - `result-run2e.json` names U6101 in `ics_outside_their_area`, and words U219 as the retired DS-246 hand pose.
  - `result-run2g.json` states the true reason for its six un-nudged pairs, a tool limit rather than geometry.
  - `bulk-manifest-run2g.json` is added.
- **Outputs:** the pictures are in `pictures/run2h/`, and the area plan is `area-plan-run2h-r3.json`. The link check
  is `link-check-run2h-ds249.json`: 38 of 62 links fail, none on the K side.
- **Not run:** routing, ERC, physical fit and JL re-placement. This is an unvalidated draft, and #318 stays HOLD.
