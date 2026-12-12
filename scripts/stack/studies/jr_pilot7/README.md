# JR pilot 7: Freerouting as a finisher, and a 0.45/0.20 mm signal via (DS-331, addendum 1 DS-333)

Unvalidated draft study. Brief:
`circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-pilot7-finisher-brief-20261205.md`, Revision 1, with
Addendum 1. Both branches start from pilot 6b's final board, which has 282 open edges. No part moves. Level 2 of the
relief study is not replayed.

## Common start equals pilot 6b: 282 open edges, 0 errors, parity 0

- **Inputs.** The start board was checked against pilot 6b's durable hash line (`1f45802b…`) and 48 files against
  `logs/start.sha256`. `regen-all` exited 0 with no tracked regeneration, and `circuit:check` passed before the run.
- **Re-identification (DS-328).** The diff holds only the two plane UUIDs: −12V `bd74cd88` became `066cb0ce`, and
  +12V `b7143357` became `6c9a7c09`. The record is `reidentify.json`. The common board hash is `909bc917…`.
- **Refill DRC.** 0 errors, parity 0, 282 unconnected items, with every warning type equal to pilot 6b's. The 282
  edges sort as 175 "no via site" and 107 "no channel", and they match pilot 6b edge for edge
  (`open-edges-common.json`).
- **Copper classes.** The board has 32,513 items. Each is classed exactly once: 13,981 kept and 18,532 free
  (`classes.json`). Kept means classes 1–6 and 8 (8,495 items) plus the Rails and Ground copper of classes 7 and 9
  and of the swap pass (5,486 items). Every kept-copper check below has two parts: check 1 covers the 8,495, and
  check 2 covers the 5,486 together with the free copper that was not lifted. Every figure below uses this one
  definition of kept.
- **Via limits.** The project minima are: via 0.5 mm, through-hole 0.3 mm, annular ring 0.1 mm, hole clearance
  0.25 mm. Default vias are 0.6/0.3 mm; Rails and Ground vias are 0.7/0.3 mm. See `stage0.json`.
- **HEAD.** HEAD was `f8343a65`, which is `1cb3d9a4` plus one manager commit to `jr_block_relief/README.md`. The
  DS-333 commit `b33199d8` (docs only) landed during the run.

## Branch A closed 0 of 282: the router timed out at 14,400 s with no session

- **First DS-331 STOP: the DSN carried keep-outs outside the expected set.** It had 290 structure keep-outs. 114
  matched the board's rule areas, and the wire keep-outs on In1, In4 and In5 were present. The other 176 were the 44
  neck-down areas, written as full keep-outs on F.Cu, B.Cu, In2.Cu and In3.Cu.
- **Second DS-331 STOP: the brief's fallback could not be applied without changing its meaning.** The fallback was
  to remove the areas on a copy. Doing so left five pilot 6 class 6 stubs of 0.15 mm at 0.1902 mm from their pads,
  against Default's 0.20 mm. The pads were D1508.1, D1207.1, D1103.2, D1104.1 and D1105.1. `route.py` therefore skips
  the router.
- **DS-333 applied.** The areas stay on the board. `a_dsnfilter.py` removes exactly the 176 matching entries by
  layer and polygon, leaving 114. `a_route.py` runs `scripts/pcbgen/route.py` unchanged and inserts the filter after
  `prepare` by wrapping route.py's `run()` helper from outside. route.py is not copied, so there is no diff to record.
- **Attempt 1.** Flags: `--no-fanout --max-passes 3`, 2 threads (`nproc` is 4), 4096 MB heap, 14,400 s limit.
  - The prepared DRC with the areas present showed 0 errors and parity 0.
  - Freerouting 2.4.1 started one auto-routing stage on 1,427 items of its own count. It wrote no pass line before
    the limit, so there was no session and nothing was imported.
  - The router log has no line about existing wires that break its clearance. It has eight `normalizeTraces`
    oscillation warnings (`branch-a.json`).
  - All 13,981 kept items are present and unchanged. Check 1 covered 8,495 items; check 2 covered 24,018 items
    (5,486 kept and 18,532 free). Nothing was missing or changed.
  - Completion: In1, In4 and In5 each have one island and no signal tracks. Placement: none of the 1,004 footprints
    moved. Copper equals the common start: 3,228 vias. Wall time 14,519 s. Records: `branch-a/a1/stage3-*.json`.
  - Attempt 2 was not run, because its condition (a normal end with a session) was not met.
- **Records.** `branch-a.json`, `branch-a/a1/` (the filter's list of removed entries, both DSN checks, the router log
  and `routing.json`), and `open-edges-a.json`, which is the common sort unchanged.

## Branch B closed 7 of 282 and ended at 275, with 0 errors and parity 0 after every step

- **Scratch-copy minima.** On the scratch copy, `min_via_diameter` was lowered from 0.5 to 0.45 and
  `min_through_hole_diameter` from 0.3 to 0.2 (`minima` in `branch-b.json`). New Default vias are 0.45/0.20 mm, a
  0.125 mm ring.
- **Step 1, fan-out of signal pins only.** Of 142 signal pins, one was sited and 141 had no site. The cause for all
  141 was "via keep-out, pad or clearance", 86 of them inside a neck-down area. No edge closed: 282.
  - The 142 are the 138 unsited Default pins of the common start plus four pins of the +5V net (R4114.1, R5206.1,
    U7307.6, U7308.6).
  - The fan-out script inherited from pilot 6 treats only +12V, −12V and AGND as rail nets, so it counts +5V pins as
    signal pins. The project's net class for +5V is Rails, so the unsited-pin table counts those four under Rails.
  - None of the four was sited, and branch B added no +5V copper.
- **Step 2, class 9 terms on every open edge.** 1 of 282 connections completed, and 281 failed with "no channel".
  The neck-down retry completed 0 of 267. The step took 1,125 s. Open edges: 281.
- **Step 3, swap pass.**
  - Pass 1 kept 6 swaps, and pass 2 kept none before the 14,400 s safety stop.
  - The stop came at trial 3,699, with 90 queue entries untried.
  - The pass lifted 245 free Default items (166 from class 9, 79 from class 7) and added 578 segments and 38 vias of
    0.45/0.20 mm.
  - Open edges: 275.
- **Gates.** After every step: 0 errors, parity 0, and no forbidden DRC type. All 13,981 kept items were unchanged
  after every step: check 1 covered 8,495, and check 2 covered the other 5,486 with the free copper not lifted. All
  245 lifted items were free Default copper.
- **Final board.** 275 edges, sorted 173 "no via site" and 102 "no channel", across 221 nets. 146 pins are unsited:
  136 Default, 5 Rails and 5 Ground, all for "via keep-out, pad or clearance". See `open-edges-b.json` and
  `branch-b.json`.
- **Pin counts.** Unsited Default pins fall from 138 to 136.
  - U8317.14 was sited by the fan-out, and its edge then closed in step 2 (class 9 connection 164).
  - U8403.16 was not sited, but a swap closed its edge to R8417.1 (queue index 147, a 0.15 mm neck-down link with
    one 0.45/0.20 mm via).
  - The 7 closures are 1 in class 9 and 6 swaps (5 "no channel" edges and 1 "no via site" edge): "no via site"
    goes 175 → 173 and "no channel" 107 → 102.
- **Completion, placement and copper.**
  - In1, In4 and In5 each have one island and no signal tracks.
  - The F.Cu AGND surface pour, which is not a plane, has 17 islands, against 16 at the start.
  - None of the 1,004 footprints moved.
  - Vias total 3,254: 3,228 at the start, plus 39 added, less 13 lifted.
  - Default track length rises from 20,443.1 to 20,704.1 mm.
  - Records: `branch-b/stage3-*.json`.
- **Run and guard limit.** The run took 16,499 s under heavy-guard, after about 1,700 s queued.
  - It ran with `HEAVY_GUARD_MAX_RUN` at 36,000 s, not the brief's 18,000 s (step limit plus 3,600 s).
  - The run would have fitted within 18,000 s, but it was not made under that value.
- **Reproducibility.** The process time was over 3,600 s, so only the fan-out step was repeated, in
  `jr-pilot7-r1`. Its proposal and board are byte-identical. The records differ only in timing and the board path.

## Comparison: B closed 7 edges, A none

| Measure | Pilot 6b final (common start) | Branch A (Freerouting) | Branch B (0.45/0.20 via) |
| --- | --- | --- | --- |
| Open edges (start 282) | 282 | 282 | 275 |
| Closed against 282 | – | 0 | 7 (1 class 9, 6 swap) |
| Sort: no via site / no channel | 175 / 107 | 175 / 107 | 173 / 102 |
| Open nets | 226 | 226 | 221 |
| Unsited pins (Default / Rails / Ground) | 148 (138 / 5 / 5) | 148 (138 / 5 / 5) | 146 (136 / 5 / 5) |
| New copper | – | none imported | 612 segments (90 of them 0.15 mm neck-down), 39 vias 0.45/0.20 |
| Process time | – | router 14,400.6 s (time-out) | 33 s + 92 s, 1,125 s, 14,404 s (safety stop) |
| DRC errors / parity | 0 / 0 | 0 / 0 prepared; no import | 0 / 0 after every step |
| Vias (total) | 3,228 | 3,228 | 3,254 |
| Track length by class, mm (Default / Rails / Ground) | 20,443.1 / 3,415.6 / 3,034.4 | same as start | 20,704.1 / 3,415.6 / 3,034.4 |
| Track length by layer, mm (F / In2 / In3 / In6 / B) | 3,503.4 / 6,942.9 / 6,303.7 / 6,457.5 / 3,685.7 | same as start | 3,593.8 / 7,002.0 / 6,339.9 / 6,492.6 / 3,725.7 |
| Wall time | – | 14,519 s | 16,499 s (plus about 1,700 s queued) |
| Planes one island each; signal tracks on In1/In4/In5 | yes; 0 | yes; 0 | yes; 0 |
| Footprints moved | 0 | 0 | 0 |
| Kept copper (13,981 items) | – | unchanged | unchanged |

## Durable copy

The durable copy is `/mnt/project-files/osc-fh12-variant/jr-pilot7/`, with `SHA256SUMS` re-read after writing. The
file list and the verification result are in `durable-files.sha256` and the commit message.

## NOT RUN

- Whether a 0.45/0.20 mm via is acceptable at 2 oz: ring, plating, current, and the fabricator's review.
- Any electrical check.
- Placement relief. Level 2 was not replayed.
- Hand finishing, and via in the pad.
- The stackup itself, and cost. No quote was requested.
- `finish_routes.py`, the neck-down source lists, and the In6 neck-down areas.
- JL, K, P and EL routing.
- Routing by Freerouting under the neck-down term: the router works at 0.20/0.20 mm inside the areas.
- For branch A: the import, the post-import native DRC, the count of new copper inside the neck-down areas, attempt 2,
  and replay. Attempt 1 produced no session.

## What each tool closed and what a person would still have to route

- **Freerouting (branch A)** closed nothing. On this board it did not finish a single routing pass in 14,400 s, so
  all 282 open edges, across 226 nets, remain: 175 with no via site and 107 with no channel.
- **The 0.45/0.20 mm via (branch B)** closed 7. The smaller via sited one fan-out pin. A class 9 term completed one
  connection. The swap pass completed six more, placing 38 of the smaller vias.
- **What a person would still have to route on branch B's board.** 275 edges across 221 nets. 173 of them end at
  146 pins with no legal via site (136 Default, 5 Rails, 5 Ground). The other 102 have no channel on the routing
  layers. The worst regions are M4B with 36 edges, E6 with 25 and M4A with 21.
