# JR pilot 6 result review (DS-317): ACCEPT WITH RECORD FIXES

Reviewer: independent result review, read-only apart from this file. Result reviewed: `scripts/stack/studies/jr_pilot6/`
at 3d613e7a against brief `mc04-jr-pilot6-finishing-brief-20261202.md` (3f96fc51). Every board is an unvalidated draft;
nothing here validates, qualifies or releases a board.

## Verdict: ACCEPT WITH RECORD FIXES; one record fix blocks citing the swap gain

The gates hold when checked independently: preparation, neck-down geometry, classes 1 to 5, the swap rules, both
replays, the interruption record and the durable copy. The swap pass followed the brief's liftable-copper and lift
rules. However, 82 of its 89 kept swaps closed edges that the refilled ratsnest already counts as joined through a
plane. The real gain is 7 edges (293 to 286). The record must say so in the Swap pass row before the swap result is cited.

## Acceptance rows and STOPs: all hold as recorded, apart from the findings below

| Row | Reviewer check | Result |
| --- | --- | --- |
| Inputs | result.json Inputs evidence; `git diff 39b23683..3d613e7a` changes 86 files, only `decisions.md` (manager 7e830f7f) outside the study | holds |
| Scripts | copied-script diffs against d583550e recorded; no `scripts/pcbgen` edit | holds |
| Placement | after class 9 and final: 1004 footprints, 0 moved, rotated, flipped or added | holds |
| Preparation | independent top-level block diff of the durable `prep/board-stage1.kicad_pcb` against pilot 5 aaea92b8, and of `8l-copy` against 6fa391a5: only `zone` differs, 44 added `pcbgen:osc-jack-right:neckdown` areas, none removed, no fill; rule file hashes equal | holds |
| Classes 1 to 5 | 596/641/1145/27/363 rows equal to pilot 5 8L, 0 differing | holds |
| Neck-down | independent shapely check of both boards against the board's own area polygons, per layer (below) | holds |
| Classes 6 to 9 | gates recorded per class; link 122 of 182, fan-out 1869 of 2128 | holds |
| Swap pass | rules checked in code and in swaps.json (finding 1 for the gain) | holds, record fix |
| Completion | refilled 293 after class 9, 286 final; drc-s `unconnected_items` 286 agrees | holds (open: a result) |
| −12V and planes | three planes 1 island each; 0 tracks on In1, In4 or In5 on either board (segment layers counted) | holds |
| DRC, new copper | 0 errors; final adds one `track_dangling` with no cause (finding 4) | holds, record fix |
| Parity | 0 and 0 | holds |
| Comparison | refilled basis; vias 3,196 and 3,267 match the boards | holds |
| Reproducibility | hashes recomputed (below) | holds |
| Exit | no STOP, no failed gate row | holds |
| Durable copy | `sha256sum -c SHA256SUMS`: 120 of 120 OK; list equals `durable-files.sha256`; boards after 5, 6, 9 and the swap, every prop/rec, the swap record, the replays and the logs present | holds |

STOPs: no base or lock change, no copper on a plane layer, and no DRC error or parity item after any class or the swap.
Classes 1 to 6 and 8 are unchanged after the swap (8,495 items), the open-edge count did not rise on either basis,
and the oracle was present. None fired.

## Neck-down geometry confirmed independently: 0 violations, Rails/Ground set identical to pilot 5

The 44 areas were parsed from each board file and merged per layer. Each layer has 24 merged polygons on F, In2,
In3 and B, and none on In6.

- After class 9:
  - 0 segments under 0.15 mm;
  - 234 segments under 0.20 mm, all wholly inside an area on their layer;
  - 142.1718 mm at 0.15 mm.
- Final:
  - 0 segments under 0.15 mm;
  - 329 segments under 0.20 mm, all inside an area;
  - 232.6141 mm at 0.15 mm.

Both lengths equal README.md:40–41. Rails/Ground segments under class width number 561 on both boards. As a set
(net, layer, ends, width), they are identical to pilot 5's final 8L board (`jr-pilot5/8l/stage2/board-stage2.kicad_pcb`):
0 added and 0 removed. The widths are 0.3 ×241, 0.25 ×212, 0.2 ×102 and 0.4 ×6, and none is at 0.15 mm. Rails and
Ground are therefore not narrowed beyond pilot 5, and the 817 mm of Rails/Ground copper the swap added is all at class width.

## Reproducibility confirmed: both replays byte-identical; replay after the safety stop is sound

- Class 6 (`.circuit-cache/jr-pilot6-r6`): `prop-6-fanout.json`, `board-after-6.kicad_pcb` and `joins-6.json`
  hashes are equal. The durable `replay-class6/board-after-6` hash equals `8l/stage2/board-after-6`.
- Swap pass: hashes recomputed here.
  - `prop-s-swap.json` is 33cef90e… in both `jr-pilot6-swap` and `jr-pilot6-rswap`.
  - `board-after-swap.kicad_pcb` is 19a13b38… in both.
  - The input `board-after-9` is 685ee0ad… in the 8l, swap and rswap folders.
- `rec-s-swap.json` record against replay: the only differences are `process_sec`, `safety_stop_trial`,
  `replay_max_trial`, the rule text and the last edge's result label (edge 902 of 903: "safety stop" against "replay
  trial count reached").
- The MAX_TRIAL path (s2b_swap.py:234–240) is gated by `max_trial is None`, so the record run's path is unchanged.
- The record run stopped before trial 5087, and the replay ends at `trials >= 5087`, the same point. Replaying the
  clock decision as a recorded trial count is legitimate. The rule change came after the record run and is disclosed
  (s2b_swap.py:21, attempts.json entry 5).

## Interruption record is honest; no partial output was reused

Checked against the logs and folder timestamps.

- First restart:
  - `swap.log` holds only the header;
  - the record swap ran in the fresh folder `jr-pilot6-swap`, rebuilt by `rm -rf` (wrappers/swap.sh:14) after a
    `sha256sum -c` of the class 9 outputs (swap.sh:12);
  - its outputs are dated 12-03 04:55, and `swap-2.log` ends `verdict=PASS`.
- Second stop:
  - `repro-swap-stopped.log` ends at "== stage 2b swap pass" with no outputs;
  - `s3-final-stopped.log` holds only heavy-guard wait lines, so final stage 3 never started;
  - the replay folder is recreated by `rm -rf` (wrappers/repro.sh:11), and the rerun outputs are dated 12-04 13:09.

Outputs kept across a restart were complete steps re-verified by hash, not partial outputs. This is consistent with
brief lines 40–41.

## Findings

1. **BLOCKING (record fix): the Swap pass row reports gains on a basis that counts plane-served edges.**
   - Location: README.md:43–47; result.json `acceptance."Swap pass"` (`open_edges_before` 528, `open_edges_after` 439).
   - Defect: the queue is the MST over the dump's native islands (s2b_swap.py:5, 165–168), which ignores planes.
     The brief's open edges elsewhere are on the refilled basis (brief :77, :119).
   - Measured from swaps.json and the two refilled lists:
     - kept swaps by edge net: AGND 35, −12V 26, +12V 22, signal 6;
     - the refilled after-9 list has 0 +12V edges and 1 −12V edge, and its AGND count fell only 9 → 8;
     - so 82 of the 89 kept swaps closed no refilled open edge, and the refilled gain is 7 (6 signal + 1 AGND);
     - the 82 cost 817 mm and 41 vias of Rails/Ground copper on 83 rails swaps;
     - on the same swaps, the lifted Default connections lengthened by a net +77.5 mm with +10 vias (42 longer);
     - rails edges took 424 of the 903 edges tried, and the safety stop left 64 of pass 2's 439 queued edges untried.
   - The 83 Rails/Ground items are completed edges of those nets, not lifted copper. Every lifted connection is a
     class 7 (26) or class 9 (63) Default-net connection, and no lifted net is AGND, +12V, −12V or +5V.
   - Fix:
     - state "connections gained: 7 on the refilled basis (6 signal, 1 AGND)" in the Swap pass row and the README
       heading;
     - record that 82 swaps added copper on plane-joined edges and the signal cost above;
     - for any rerun, propose to the design authority that the queue use the refilled open edges.
2. **NOT BLOCKING: 439 and 442 are both "after the swap" native counts; the gap is unexplained.**
   - Location: README.md:43 (439); result.json `open_edges_check.after_swap` and `native_open_edges_as_saved` (442).
   - Cause found here:
     - per net, MST edges of `dump-s.json` match dump-9 minus the kept swaps on every net except AGND: 131 − 35 = 96
       expected, 99 on the saved board;
     - so three AGND joins that the script assumed (s2b_swap.py:310 merges `ga + gb + edge_cu` without recomputing)
       do not hold on the applied board.
   - Effect on the refilled count: none.
   - Fix: record both numbers and the AGND cause.
3. **NOT BLOCKING: the 19 unchanged-lift swaps are allowed by the brief's keep rule but gained nothing.**
   - Location: README.md:47; brief :88–91.
   - All 19 are Rails/Ground edges: AGND 10, −12V 6, +12V 3, all `link`.
   - Each lifted connection came back identical, so its copper did not block the edge. All 19 fall in the plane-served
     group of finding 1.
   - Fix: say so in the record.
4. **NOT BLOCKING: the final DRC has one `track_dangling` warning with no cause listed.**
   - Location: `swap/stage2/drc-s/drc-summary.json`; result.json `"DRC new copper".final.per_type`; README.md:163–165.
   - It is a 0.1 mm In6.Cu segment, bdd69443, net X7C2AFD7569FC3F7665B1. That is class 9 copper the swap did not lift,
     left dangling after the net's connection class 9 #121 was lifted and rerouted (README.md:111).
   - The brief (:121) requires other types to be listed with a cause.
   - Fix: list it with this cause.
5. **NOT BLOCKING: "24 each" reads as the area count.**
   - Location: README.md:38.
   - Every one of the 44 areas lies on all four layers; 24 is the number of merged polygons per layer
     (`s2_fanout.py:675`).
   - Fix: say "44 areas on each of four layers (24 merged polygons per layer)".
6. **NOT BLOCKING: the Rails/Ground exception is worded more broadly than the brief, but the result meets the brief.**
   - Location: README.md:40–41; s3_result.py:256–296.
   - The brief (:116) excepts "pilot 5's necked stubs". The check excepts any narrow segment found in pilot 5's 8L
     proposals, including 176 escapes and 124 dist.
   - The independent set comparison shows the 561 equal pilot 5's final board exactly, so nothing new is excused.
   - Fix: state the set equality instead.
7. **NOT BLOCKING: neck-down could not act on In6.Cu.**
   - Location: README.md:38; DS-319 (4) at decisions.md:442.
   - The 44 areas come from the six-layer definition and omit In6.Cu. A router path narrowed on In6.Cu is refused, so
     some class 9 and swap completions may have been lost.
   - This follows the brief (inputs row :22), not an executor error.
   - Fix: carry it to the eight-layer definitions brief, which DS-319 (4) already scopes.

## NOT RUN by this review

- Native KiCad DRC rerun: the durable DRC summaries and hashes were relied on, because the boards are byte-identical
  to the hashed ones.
- Full re-execution of any class.
- Any electrical, fabrication or physical check.
