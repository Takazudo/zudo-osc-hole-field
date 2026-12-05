# JR pilot 3 result review (DS-312), 2026-12-02

Target: `scripts/stack/studies/jr_pilot3/` at `ff2ec821` (start `2cbe4b01`; commits 75e4f3d1, 6950c886, 808c95d0,
e54045a8, 1488ee81, a014812a, ff2ec821) against `mc04-jr-pilot3-routing-brief-20261201.md` Revision 1.
Independent reviewer; read only except this file. The routed board is an unvalidated draft.

## Verdict: accept after one record fix

The run, the fix and the resume hold, and the counts reproduce. One blocking record defect remains: the refilled-basis
K estimate rests on a K count that was never refilled. The other findings are wording fixes.

## BLOCKING: the refilled K count comes from a K copy with no zones

- Location: `result.json` → `acceptance.Method.evidence.k_counts` and `by_counting_basis.refilled.k_native_open_edges`;
  README Method table, line 128.
- Defect: the refilled basis uses 10,679 edges, copied from pilot 2. That count came from
  `.circuit-cache/jr-pilot2-k/osc-core.kicad_pcb`, which holds 0 `(zone` blocks; `design/boards/osc-core.json`
  defines four (AGND In1, AGND F/B, −12V In3, +12V In4). The refill therefore had nothing to fill, so both bases
  read 10,679. The record gives the wrong reason ("the K copy has no routed copper"). The refilled figures,
  58,094 s process and 92,630 s wall, apply a refilled per-connection rate to a count with no planes. On the pilot
  board, the refilled count is 61 % of the as-saved count (1,711 / 2,810), so these figures are likely overstated.
  The brief's Method row asks for "the K estimate on each basis".
- Fix: create K's zones as `route_kicad.py prepare` would (`ensure_zones`), recount with `s0_edges.py … refill`, and
  restate the refilled K estimate. Otherwise mark it NOT AVAILABLE and give the reason. Correct the stated reason in
  both result.json and the README. Pilot 2's Method K note carries the same reasoning and should be marked the same way.

## NOT BLOCKING: the Planes text lists 9 of the 16 unjoined islands

- Location: README Planes section ("The unjoined islands under 50 mm² fail the Planes row") and
  `result.json` Planes key `unjoined_islands_under_50_mm2`.
- Defect: `final_islands_record.needing_join` has 16 islands. The 7 islands of 50 mm² or more are left out of the
  table (310.6, 293.2, 197.8, 121.0, 120.3, 108.9 and 74.8 mm²), and the brief has no 50 mm² term. The FAIL status
  is correct; the wording understates it.
- Fix: tabulate all 16 islands with their bounds, and rename the key to `unjoined_islands`.

## NOT BLOCKING: the join limits are the executor's own and should be labelled ASSUMED

- Location: `s2_join12.py`; `route.json` `join12` records ("no legal In3.Cu path within 8 mm and no via pair within 10 mm").
- Defect: the 8 mm and 10 mm search limits are not in the brief. A failed join is correctly a Planes FAIL, not a STOP:
  the Planes row anticipates unjoined islands. The joins were applied after classes 8 and 9 (`8j`, `9j`, with DRC
  `drc-8j`/`drc-9j`). Classes 1 to 7 had a single island. The join behaviour is therefore consistent with the brief.
- Fix: label the two limits ASSUMED in the README Planes section.

## NOT BLOCKING: the wall-time basis includes the superseded class 9

- Location: `result.json` Method `wall_sec` (8,550 + 2,715 + 176 = 11,441 s); README Method table.
- Defect: `time_bases.wall` discloses this, but the 8.67 and 5.15 s per connection figures include the discarded
  class 9 of the STOP run. Process time (7,175.7 s) correctly uses the resumed class 9 only.
- Fix: add the second run's wall time (7,870 s, which covers all stages without the superseded class) as the primary
  wall basis, or state beside the figures that they include the superseded class.

## NOT BLOCKING: 5 "no channel" edges carry two causes

- Location: `open-edges.json` `causes_by_sort` (205 no channel + 11 rule = 216 against 211 edges).
- Defect: the cause totals exceed the sort count without saying why.
- Fix: one line saying that 5 edges carry both causes.

## NOT BLOCKING: "no channel" is judged per net, not per edge

- Location: `s3_sort.py` docstring, `failures()`.
- Defect: an edge is sorted "no channel" when the latest class that attempted the net (9, 8, 7, 3) had any failed
  connection with a channel cause. A failure on a different edge of the same net would count. Every one of the 211
  has `latest_class` 9 and no bare pin, so the brief's two end conditions are met; only the "router found no path"
  attribution is per net.
- Fix: state the per-net attribution in the README sort section.

## The script fix is a correctness fix within the brief, and the resume at class 9 was valid

- `1488ee81` changes only the grid clearance in `s2_netroute.py`: from a flat 0.21 mm to each net's net-class
  clearance plus 0.01 mm (Default 0.21, Rails and Ground 0.26). This applies the brief's "every clearance adds
  0.01 mm"; the STOP record (`stop.json`) shows the old value gave 0.20 mm against Rails 0.25 mm.
- Class 7 routed the 118 link nets, and all of them are Default (checked against the run's `.kicad_pro` patterns).
  The fix therefore leaves class 7 unchanged.
- `board-after-1` to `board-after-8` equal the STOP-run hashes kept at `808c95d0`. The second run, from scratch with
  the fixed script, reproduced them byte for byte. Resuming from `board-after-8` therefore gave the same board as a
  full fixed run.
- The brief has no resume rule; it returns a STOP to the design authority. The resume rests on the manager's
  authorisation, which `1488ee81` records.

## Reproducibility holds: 21 files byte-identical, DRC and open edges equal

- I recomputed the hashes of `stage2/board-after-1…9` and `board-stage2` in `.circuit-cache/jr-pilot3-route` and
  `jr-pilot3-r2`; they match one another and result.json.
- Process time of 7,175.7 s is under 7,200 s, so the brief required a full second run, which was done (scope:
  stages 1 to 3, all classes).
- The container restart and the dockerd restart are taken from the executor's record; logs are retained
  (`logs/repro-stopped-at-stop.log` in the durable list). I did not observe them.

## Exit PASS is correct under the brief's Exit row

The Exit row is non-zero only on a STOP or a failed Inputs, Placement, Preparation, Classes 1 and 2 or Parity row,
and all of those passed. Completion, Critical nets and Planes FAIL are results, not exit conditions. Exit PASS means
exit 0, not a finished board: 392 open edges remain (refilled basis).

## Claimed counts match the records

- Sort: 181 "no via site" + 211 "no channel" + 0 other = 392. Each "no via site" edge has an unfanned SMD pin; the
  187 pins all failed on "via keep-out, pad or clearance".
- M2: 53 of 56 after class 3, and 55 of 56 on the final board (Critical nets: M2 open 1).
- Link: 83 of 184 connections in class 7.
- −12V main fill: 18,028 → 3,436 mm², 35 islands after class 9, 16 still needing a join after `9j`.
- Method: 7,175.736 / 1,319 = 5.44 s and / 2,221 = 3.23 s per completed connection, each from the stage 1 open
  edges (1,711 refilled, 2,810 as saved).

## The durable copy verifies, and the STOP-run hashes are kept

- `sha256sum -c SHA256SUMS` in `/mnt/project-files/osc-fh12-variant/jr-pilot3/` reports OK for all 89 lines.
  Sorted, the list is identical to `durable-files.sha256`.
- The STOP-run class 9 board (`stage2/board-at-stop-after-9.kicad_pcb`, `49a4ef1a…`) and the class 9 DRC summary
  are hashed at `808c95d0`; the board is still listed.

## Scope holds: no tracked file outside the study folder, none over 1 MB

`git diff 2cbe4b01..ff2ec821` outside `scripts/stack/studies/jr_pilot3/` is empty; no tracked file in the range
exceeds 1 MB.

## NOT RUN by this review

- KiCad DRC or refill reruns: the recorded DRC summaries and the byte-identical second run were judged sufficient.
  Heavy oracle runs need the guard queue.
- A K recount with zones: this is the fix the executor owns.
- Every NOT RUN item that the brief lists (electrical, plane and stitching review, fabricator review) remains NOT RUN.
