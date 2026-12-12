# JR fixed-cap relief trial (DS-339 part A)

This is an unvalidated draft study. Every board here is a scratch relief, not a candidate. Nothing is adopted, and #318 stays HOLD.

- Brief: `circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-fixed-cap-relief-and-k-slots-brief-20261206.md`, Revision 1.
- Decision: `decisions.md` row DS-339.
- Start commit: `0b87387d`; run C from `41d80b57` (DS-340, brief Addendum 1).
- Scratch folder: `.circuit-cache/jr-relief-cap/`.
- Run D and C1 to C5 from `78f81557` (DS-341, brief Addendum 2); C6 from `c36dad2f`.

## Gate B failed: C6 on the C4 board ends at 293 refilled open edges against 282 (gate 140)

C6 ran under a manager decision dated 2026-12-06. That decision treats gate A as an ASSUMED threshold and runs C6 as a measurement while the owner card is open. C6 ran on the C4 board (run D with the in-pad rung, `b100543f…`). It used classes 7 to 9 and the swap pass, standard vias only, within a 6 h budget. The 0.45/0.20 mm via was not routed; it waits for the owner's answer. Gate B (at most 140) is also ASSUMED.

The runner is `c6_run.sh`, with records in `c6/`. It ran in a fresh copy of the C4 trial folder, after checking that folder's hash list and its board hash.

| Step | Result |
| --- | --- |
| Class 7, link | 139 of 183 completed (budget 34, no channel 10); 555 s process |
| Class 8, dist | 19 connections failed (17 AGND, +5V, one signal); 2,134 s process |
| Class 9, rest | 1,218 of 1,786 completed (no channel 568; 9 of 45 retries completed); 4,395 s process |
| DRC after each class | 0 errors, parity 0, FH12 clearance 0; earlier copper unchanged |
| Refilled open edges after class 9 | 305 (no via site 135, no channel 170) |
| Swap pass | 12 swaps kept in pass 1 (10 no channel, 2 no via site), all closing one edge; safety stop in pass 2 at queue position 13 |
| Swap checks | classes 1 to 6 and 8 unchanged (8,529 items); class 7 and 9 copper not lifted unchanged (22,876); queue equal to the after-class-9 list |
| Final refill DRC | 0 errors, parity 0; footprints: 0 moved, missing or added against the start board |
| Final refilled open edges | 293 (no via site 132, no channel 161); worst regions M4B 41, E6 29, M4A 26 |
| Gate B (at most 140, ASSUMED) | FAILED: 293 |
| Wall time | 20,384 s of the 21,600 s budget |

The swap pass's safety stop was 12,114 s of process time: the time left in the budget less a 1,800 s reserve for the final stage 3 (ASSUMED split).

### Fewer unsited pins did not lower the open edges: the no-channel count rose

| Measure | Pilot 6 / 6b (base placement) | C6 (run D, in-pad rung) |
| --- | --- | --- |
| Unsited signal pins after class 6 | 229 | 161 |
| Refilled open edges after class 9 | 293 (no via site 177, no channel 116) | 305 (no via site 135, no channel 170) |
| Final refilled open edges after the swap pass | 282 (175, 107) | 293 (132, 161) |

The in-pad rung and the placement change cut 42 edges with no via site. Edges with no channel rose by 54, to 161. More pins now reach a site, but their nets find no route.

### Method additions for C6 (`apply_changes.py`, 41 edits; "other" empty)

- **Imported scripts:**
  - `s2_padshapes.py` from `jr_pilot6` at `3d613e7a`.
  - The swap and stage 3 tools of `jr_pilot6b` at `d23e1bc1`: `s2b_run.sh`, `s2b_swap.py`, `s6b_clusters.py`, `s0_edges.py`, `s3_run.sh`, `s3_sort.py`, `s3_ends.py`, `s3_figures.py`, `s3_dangling.py` and `s3_pictures.sh`.
  - Copy rule: `jr-pilot6b` to `jr-relief-cap`.
- **Class "adaptation (C6)":** 3 edits. Two change the scratch-folder guards. One lets `S3_START_BOARD` stand in for the stage 1 board, because `trial.sh` has no stage 1 folder.
- **Class "ruled method change (C6)":** 2 edits. These set the swap safety stop from `JRC_SWAP_SAFETY_SEC`.
- **Swap queue sorts:** taken from this board's own after-class-9 list (`c6/open-edges-after-9.json`), not from pilot 6's.
- **First launch:** this attempt was killed after 3 s, when the session-bound background job was stopped; it had read only the pad shapes. The runner recreates its folder, so no partial output was reused. That log is kept as `logs/C6-aborted-launch.log`.

## Gate A failed again: the better board (run D with the in-pad rung) leaves 161 unsited signal pins (gate 150), so Addendum 2 ends at C5

C1 to C4 passed every stop rule. Gate A did not.

| Step | Result |
| --- | --- |
| C1 desk census | base: 46 of 229 unsited signal pins take a legal 0.6/0.3 mm in-pad via, 77 take a 0.45/0.20 mm one; run C: 50 and 83 of 212 |
| C2 base, classes 1 to 6 with the in-pad rung | 183 unsited signal pins against 229; 46 in-pad vias; 0 DRC errors and parity 0 after every class |
| C3 run D, windowless search | 180 parts moved, 2 face changes; 0 fixed parts moved; 0 entries into other-only region area; 0 new DRC errors; every capped row within its limit; 127 parts without a seat; 257 s |
| C4 run D, classes 1 to 6 with the in-pad rung | 161 unsited signal pins; 49 in-pad vias; 0 DRC errors and parity 0 after every class |
| C5 gate A (at most 150, better of C2 and C4) | FAILED: 161 (C4) |
| C6 | Run later under the manager decision of 2026-12-06; see the gate B section above |

### The in-pad rung removes 46 unsited pins, and placement without the window removes 22 more

| Measure | Unsited signal pins | Change |
| --- | --- | --- |
| Base, no in-pad rung (DS-338 record) | 229 | |
| C2: base with the in-pad rung | 183 | in-pad gain −46 |
| C4: run D with the in-pad rung | 161 | placement gain −22 against C2 |
| Run C without the in-pad rung (for reference) | 212 | |

The class 6 signal pin count is 1,183 on C2 and 1,219 on C4, because earlier classes leave a different set of open pins on the moved board. `c2-c4-inpad.json` (rule `inpad_summary.py`) lists every in-pad via with its pin, pad size and site.

| Part type | C1 base legal at 0.6/0.3 | C2 in-pad vias | C4 in-pad vias |
| --- | --- | --- | --- |
| SOIC-14 3.9 × 8.7 mm | 32 | 32 | 33 |
| SOIC-8 3.9 × 4.9 mm | 7 | 7 | 9 |
| R0603 | 4 | 4 | 1 |
| SOD-123 | 2 | 2 | 4 |
| R1210 | 1 | 1 | 2 |
| Total | 46 | 46 | 49 |

C2 placed a via at every pin the C1 census found legal; the census and the rung use the same checks.

### At 0.45/0.20 mm another 31 base pins would take an in-pad via (counted only, not routed)

`c1-census.json` (rule `c1_census.py`) tests each unsited pin on the dump after class 6. It reports the hole wholly inside the pin's own pad, every clearance on every layer and the exact filter.

| Part type (base) | Unsited signal pins | Legal at 0.6/0.3 | Legal at 0.45/0.20 |
| --- | --- | --- | --- |
| TI_RRP0016A | 72 | 0 | 18 |
| SOIC-14 | 58 | 32 | 37 |
| TSSOP-14 | 29 | 0 | 7 |
| R0603 | 18 | 4 | 4 |
| SOIC-8 | 14 | 7 | 7 |
| SOD-123 | 10 | 2 | 3 |
| LED0402 white and red (locked hardware) | 23 | excluded | excluded |
| Other | 5 | 1 | 1 |

There are 26 excluded pins in all: 23 LED0402 pins in the placement lock and 3 load-wire terminal pins, which are through-hole. The pad-size breakdown is in the JSON. On run C the totals are 50 and 83 of 212.

### Without the window, run D moves 5 parts differently from run C and uses 3.6 mm² of unassigned area

- **Search bound:** no search bound was needed, so no ASSUMED item applies. Each part's seat search covers the union of its instance's regions and the unassigned area of each face.
- **Speed change:** the seat search was vectorised to keep the run time down (class "correctness"). Replaying run C with the vectorised search (run Cv) gave byte-equal moves and `levels.json`, in 192 s against 547 s.
- **Moves:** 33 moves are longer than 10 mm; the largest is D7405 at 32.7 mm. All are listed in `run-d/a2-check.json`. Only D5224, R5213, R5214, R5215 and R5272 differ from run C.
- **Shared region area:** 6 parts entered region area shared with their own region; they are listed apart.
- **Unassigned area added:** F 1.65 mm² of 770.1 and B 1.95 mm² of 1,142.0.
- **Pour:** AGND B.Cu lost 5.6 mm² and AGND F.Cu gained 10.6 mm², with no island added. The planes and M3 (5 of 43) are unchanged.
- **Unseated parts:** the 127 parts without a seat are the same set as in run C.

| Row group | Seats rejected by pad-centre test | Seats rejected by exact test |
| --- | --- | --- |
| C1 at or under cap | 284,655,054 | 340 |
| C1 over cap | 2,522,738 | 0 |
| C2 at or under cap | 22,603,927 | 689 |
| C2 over cap, same face | 9,989,200 | 2,450 |
| C2 over cap, other face | 2,455,504 | 0 |

### Method changes for Addendum 2 (`apply_changes.py`, 36 edits; "other" empty)

| Change | Class | What it does |
| --- | --- | --- |
| `JRD_NO_WINDOW=1` | ruled method change (DS-341) | removes the 5.0 mm reach |
| `JRD_INPAD=1` | ruled method change (DS-341) | adds the in-pad rung, last in the class 6 ladder |
| `seat_offsets` and `find_seat` vectorised | correctness | the Cv replay shows the result is unchanged |

The in-pad rung applies to Default signal pins with no other site. It places one 0.6/0.3 mm via with the hole wholly inside the own pad (ASSUMED term) and the copper disk clear of the FH12 rows. The via passes `s2_exact.inpad_via_ok`, which applies every `via_ok` test with only the own pad excepted. The rung skips FH12 lands, through-hole pads and parts in the placement lock.

## Gate A failed: run C leaves 212 unsited signal pins against 229 (gate 150), so part A ends at A5

Run C used the DS-340 rule file. A2 to A4 passed every stop rule; gate A did not.

| Step | Result |
| --- | --- |
| Rule file | 6 row groups; every count equals the Addendum 1 table (189, 5, 71, 45, 40, 41) |
| A2 level search | 180 parts moved, 2 face changes, 29 moves of parts of another instance; 0 fixed parts moved; 0 parts entered another instance's own-only region area; 127 parts without a seat (2,112.8 mm² of courtyard); 547 s |
| A3 geometry | 0 new DRC errors (14 on base, 14 now, all FH12 keep-out items), parity 0, courtyard overlaps 0; every capped row within its limit |
| A4 trial classes 1 to 6 | 0 DRC errors and parity 0 after every class; 212 unsited signal pins against 229 (R0: 222) |
| A5 gate A (at most 150) | FAILED: 212 |
| A6, A7 | NOT RUN: part A ends at gate A |

### The C1 row group (3.0 mm, same face) holds most parts that found no seat

That is the DS-340 reverse clause, "one row group rejecting most seats", so C1 goes back for a ruling.

- **Who is unseated:** of the 127 parts without a seat, 88 are C1 bypass capacitors, 27 are C1 ICs, 14 are C2 parts, and 5 carry no capped row. Some parts fall in more than one class.
- **Which group dominates:** C1 at or under cap rejects the most seats for 113 of the 127 parts on both faces.
- **Share of the pad-centre filter:** C1 at or under cap makes 70.6 M of the 80.7 M rule rejections; C2 at or under cap makes 6.4 M.
- **Full rule checks:**

  | Group | Rejections |
  | --- | --- |
  | C2 over cap, same face | 2,450 |
  | C2 at or under cap | 689 |
  | C1 at or under cap | 340 |

- **Other blockers:** 23 parts were blocked by the rule alone on their other face. The other parts also met courtyard, region or reserve rejections.

### Shared region area was read as the part's own region; no part entered another instance's region outside its own

The definition's instance regions overlap: their sum is 37,006 mm² against a union of 16,719 mm² on F.Cu, and 48,884 against 18,445 on B.Cu.

- **How the check reads it:** the A2 check counts entry into area that belongs to other instances and not to the part's own instance. That count is 0.
- **Entries into shared area:** 7 parts entered area shared by their own and another instance's region. They are listed in `run-c/a2-check.json`: C8344, D7203, D7204, D7411, R5213, R5272, RB4407.
- **Long moves:** R5272 moved 25.5 mm, D7411 21.3 mm and RB4407 16.8 mm.

### A3 figures

| Item | Base | Run C |
| --- | --- | --- |
| C1 rows within limit (189 + 5) | 194 | 194 (46 rows changed, largest growth 1.311 mm) |
| C2 rows within limit (71 + 45 + 40) | 156 | 156 (19 rows changed) |
| M1 met / M2 met | 189 / 71 | 189 / 72 |
| M3 met / counted movable (reported) | 5 / 43 | 5 / 43 |
| AGND F.Cu fill | 16,535.1 mm², 1 island | 16,545.8 mm², 1 island (+10.7) |
| AGND B.Cu fill | 14,425.5 mm², 4 islands | 14,419.9 mm², 4 islands (−5.6 lost) |
| Planes In1, In4, In5 | unchanged | unchanged, 1 island each |
| Stitching vias | 0 (the base copy has none) | 0 removed |
| Unassigned area used by moved parts | F 770.1 free, B 1,142.0 free | F +1.6 mm², B +1.9 mm² |

**C3 rows (reported, not capped).** 5 of 41 grew and 0 shrank; no face changed.

| Row | Base | Run C |
| --- | --- | --- |
| U7308.3 to R7334.1 | 12.736 mm | 29.534 mm |
| U7209.12 to R7226.1 | 8.972 mm | 14.225 mm |
| U7107.2 to R7134.1 | 14.151 mm | 14.692 mm |
| U7408.3 to R7433.2 | 14.476 mm | 14.655 mm |
| U7606.8 to R7626.1 | 3.596 mm | 4.221 mm |

**The proof's old region term flags 5 parts.** C4617, R7605, R7606, R7610 and R7631 moved partly out of their region into unassigned area, which DS-339 allows. The proof's level 2 geometry therefore reads `pass: false` on a term that DS-339 withdrew.

### A4: the named hand-trial pins (`named-pins-c.json`, rule `named_pins.py`)

Of 41 QFN pad 15/16 and SOIC pins:

| Run | Sited | Unsited | Other |
| --- | --- | --- | --- |
| Run C | 5: U4204.16, U4402.16, U7302.16, U8302.16, U8314.3 | 33 | 2 not in the class 6 pin list (U4447.2, U7609.12); 1 skipped (U7609.10, already touching its net's copper) |
| Base | 0 | 40 | – |
| R0 (DS-338 record) | 6 | 33 | – |

**Causes of the 240 unsited pins.**

| Cause | Run C | Base (259 unsited) |
| --- | --- | --- |
| The part's own same-face pads | 132 | 145 |
| Earlier copper | 68 | 74 |
| Opposite-face pad | 20 | 20 |
| Keep-out | 14 | 15 |
| Inverting-node copper | 5 | 5 |
| Board edge | 1 | – |

Records:

- `a2_rule.py` (rule file groups);
- `a2_check.py`, `run-c/a2-check.json`;
- `a3_report.py`, `run-c/a3-report.json`;
- `run-c/levels.json`, `run-c/moves-L2.json`, `run-c/cost.json`.

The proof record `proof-jr.json` (2.1 MB) is in the durable copy only.

### Method changes for run C (`apply_changes.py`, class "ruled method change (DS-339)", 18 edits; "other" empty)

- **Rule file:** with `JRC_RULE` set, the rule file's rows replace the relief guard in the seat search, the pad-centre prefilter and the family guards. M3 is reported, not guarded. Without `JRC_RULE`, R0's code path is unchanged.
- **Where a part may lie:** in its own instance regions, or in unassigned area (outline less every instance region of that face). The region term compares the area outside that allowed area with the base.
- **Search window (ASSUMED search bound, not ruled):** the region box grown by 5.0 mm (`JRC_UNASSIGNED_REACH_MM`). The unassigned area used stayed small (3.5 mm²), so a part could seat farther away only with a wider window.
- **Other-instance search:** on (as R1 and R3 of DS-338). Rings as before. Slack 0.
- **`named_pins.py`:** lists run C beside the base and R0.

## A0 stopped for a ruling on C3, resolved by DS-340 (C3 reported, not capped)

C3 can be built from the specification.

- **Source:** `design/reports/master-audit.json` `sensitive_nets`, the families' `sensitive_nets` carried by `scripts/schgen`.
- **What it holds on JR:** 18 nets with members on JR, `CLIP_HALF`, `OUT_INTERNAL` and `RESTORE_NODE` of offset blocks A01 to A06. They give 41 rows; 12 more rows duplicate C2 rows and are listed under C2 only.
- **Contradiction:** the nets hold 35 parts, none of them capacitors. JR carries no timing, hold, OTA bias or reference capacitor. Those nets and parts sit on K, for example `ENV_STORAGE`, `EOC_C` and `HOLD_CAP`.
- **Value:** no owner bundle gives a distance figure. The seven bundles read are listed in `placement-distance-rule.json`. The 5.0 mm cap stays ASSUMED.

DS-339 sent this case back for a ruling; DS-340 made C3 a reported list and set the row-group limits (rule file above).

| Class | Rule | Rows | Over cap on the base | Of those, other face |
| --- | --- | --- | --- | --- |
| C1 | bypass capacitor to IC supply pad (M1), 3.0 mm, same face | 194 | 5 | 4 |
| C2 | pads on an op-amp inverting-input net (M2), 5.0 mm, same face | 156 | 85 | 40 |
| C3 | specification sensitive nets on JR, 5.0 mm ASSUMED, same face | 41 | 39 | 23 |

Under DS-339, pairs that are over their cap on the base may not grow. That applies to 129 rows. For C3, 39 of its 41 rows would be frozen, so in practice the class would act as a fixed list.

Unassigned area of JR (board outline minus every instance region of that face):

| Face | Board mm² | Regions mm² | Unassigned mm² | Unassigned, free of courtyards mm² | Pieces |
| --- | --- | --- | --- | --- | --- |
| F.Cu | 19,656.0 | 16,718.6 | 2,937.4 | 770.1 | 2 |
| B.Cu | 19,656.0 | 18,445.2 | 1,210.8 | 1,142.0 | 1 |

Records:

- `placement-distance-rule.json` (rule and rows);
- `a0.json` (counts, over-cap rows, C3 nets and finding, unassigned area);
- `a0_rule.py`.

## A1 passed: with the touch-tolerance fix, R0 still equals level 2 of `1d8e7f4b`

The fix was applied by `apply_changes.py` (source `739e6255`, `scripts-diff.json`). It made 6 edits: 5 are class "defect fix (DS-339)", 1 is class "correctness", and none is "other".

- `touch()` uses one constant, `TOUCH_MM = 1e-4`.
- Every courtyard STRtree query widens its envelope by `TOUCH_MM`: `rb_lib.py` three places, `levels.py` one place.

R0 ran with the old guard (slack 0, other-instance search off, level 1 not run). `a1-compare.json` compares it with the durable `jr-block-relief/` copy:

| Item | Durable | R0 | Equal |
| --- | --- | --- | --- |
| `moves-L2.json` | `40d3a574…` | `40d3a574…` | yes |
| scratch board | `4cd89664…` | `4cd89664…` | yes |
| `levels.json` level 2 section (canonical) | `89b255c4…` | `89b255c4…` | yes |
| `levels.json` board, board SHA-256, grid | equal | equal | yes |
| class 6 proposal | `a7004c88…` | not rerun | NOT RUN |

The class 6 proposal was not rerun because the trial's input board is byte-equal to the durable jr-L2 board (`4cd89664…`), whose trial gave `a7004c88…`. `run_one.sh` uses the same rule: it skips a trial when the board equals an earlier run's board by hash. With that, `compare_r0.py` exits 1, and its first difference is the missing proposal file.

No difference needs tracing to the fix. The fix is meant for gaps of about 2e-14 mm between courtyard envelopes, as seen for R8405/U8402 in R1 and R3 of `jr_relief_guard`, and R0 has none.

The pinned KiCad oracle could not start at R0 step 2 because the Docker daemon was not running. `dockerd` was restarted and only step 2 was rerun; `logs/R0.log` records this. The pinned image is unchanged.

## NOT RUN

| Step | Reason |
| --- | --- |
| A1 class 6 proposal rerun | the input board is byte-equal to the durable jr-L2 board; see A1 |
| A6 classes 7 to 9 and the swap pass | gate A failed (212 > 150); the brief ends part A there |
| A7 gate B (at most 140 open edges) | follows A6 |
| Second run under the DS-287 terms | the brief allows it only if the budget allows; part A ended at gate A |
| R0 trial in this study (named pins) | not rerun; the DS-338 record is quoted |
| Loop area, stability, crosstalk, Freerouting, layer changes, hand copper | outside the brief |
| Any order, quote or fabrication file | never |
| Swap pass 2 beyond queue position 13 | the safety stop set from the 6 h budget |
| Routing with the 0.45/0.20 mm via | Addendum 2 counts it in C1 only |
| Via-in-pad cost or quote, fabricator contact, assembly effects (solder wicking, filling or capping) | NOT RUN by design (DS-341) |
| JL, K, generator changes, tracked boards | outside Addendum 2 |
