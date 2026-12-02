# JR pilot 3 (brief Revision 1, DS-312): 392 open edges remain (pilot 2: 458), so the board is not finished

This is an unvalidated draft study of the JR board (`mnta-osc-jack-right`). It follows
`circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-pilot3-routing-brief-20261201.md` Revision 1 (start commit
2cbe4b01). Nothing here is adopted, validated or ready for fabrication. Every limit the brief marks ASSUMED stays
ASSUMED. No part was moved, and the placement lock is byte-equal. Only the study router was used; Freerouting was not.

`result.json` holds every acceptance row and `route.json` the figures per class. `open-edges.json` sorts every open
edge, and `copper-use.json` gives copper use per 5 mm cell. Large per-class records are in
`/mnt/project-files/osc-fh12-variant/jr-pilot3/`, listed by hash in `durable-files.sha256`.

| Row | Status |
| --- | --- |
| Inputs, Placement, Preparation, Classes 1 and 2, Parity, DRC new copper | PASS |
| Classes 3 to 9 | INCOMPLETE (a result): every class had a clean DRC and left earlier copper unchanged, but only M3 completed |
| Completion | FAIL: 392 open edges after a refill (589 as saved); target 0 |
| Critical nets | FAIL: 83 of 182 critical nets open, 79 of them FH12 link nets |
| Planes | FAIL: the −12V In3.Cu fill is in 35 islands; 16 of them hold unjoined −12V copper |
| Reproducibility | PASS: the second run of stages 1 to 3, all nine classes, is byte-identical |
| Scripts, Against pilot 2, Method, Requests, Durable copy | RECORDED |
| Exit | PASS (no failed gate row; incomplete classes are a result) |

## Stage 2 stopped once, at class 9, on a script defect; it was fixed and class 9 rerun

The first run ended with a STOP after class 9. The DRC showed 1 `clearance` error: a new −12V track on In2.Cu at
0.20 mm from a class 8 reference track, where the Rails clearance is 0.25 mm. The cause was in `s2_netroute.py`: it
routed every net at 0.21 mm. The coordinator authorised a fix as a script correctness fix, not a change of terms.
Each net is now routed at its net-class clearance plus 0.01 mm: Default 0.21 mm, Rails and Ground 0.26 mm.

Only class 9 had routed rail nets through this script. Class 7 routed only Default link nets, whose clearance did not
change. So stage 2 was resumed from class 9 on `board-after-8`. The STOP run's board is kept in the durable folder as
`stage2/board-at-stop-after-9.kicad_pcb`, and its error is in `stop.json`. Its class 9 proposal, record and DRC
summary were replaced there by the resumed ones; the hashes of the originals are in `durable-files.sha256` at 808c95d0.

## Classes 1 and 2 match pilot 2 exactly

- **Escapes:** 280 of 280 lands, with 118 link stub-end vias.
- **M1:** 194 of 194 pairs.
- **Against pilot 2's `critical.json`:** both classes match item for item, in geometry and UUID (596 and 641 items).

## Classes 3 to 9 left nodes, pins and connections open; every class passed its DRC gate

| Class | Result | Process time (s) |
| --- | --- | --- |
| 3 M2 | 53 of 56 nodes. Pads by rung: 67 rung 1, 11 rung 2, 78 rung 3. Open: U7306.9 (R7326.2, R7325.2), U7406.9 (R7425.2), U8418.6 (D8428.2) | 231 |
| 4 M3 | 5 of 5 | 8 |
| 5 Local | 146 of 153; 7 had no path on their face | 128 |
| 6 Fan-out | 1,573 of 2,128 pins sited (1,387 by 1 mm, 1,521 by 2 mm, 1,570 by 3 mm, plus 3 vias in the pad); 555 found no site (via keep-out, pad or clearance) | 64 |
| 7 Link | 83 of 184; 84 ran out of budget, 17 found no channel | 264 |
| 8 Distribution | 340 rail pins came from class 6. Left open: 62 AGND taps, 7 +5V islands and 4 reference nets (2 edges each). 10 crossings over node copper on another layer, at 60 to 90 degrees | 3,889 |
| 9 Remainder | 1,145 of 1,737; 580 found no channel, 12 failed on a rule. The 1,000,000-expansion retry completed 5 of 31. Leftovers completed: M2 2 of 4, distribution 751 of 976, link 3 of 87, M3 0 of 1 | 2,565 |

After every class the DRC showed 0 error-severity items and 0 parity items, and every earlier item was present and
unchanged. This includes the −12V joins after classes 8 and 9.

## −12V fill: main area fell from 18,028 mm² to 3,436 mm², with 16 islands left unjoined

The main fill area after each class was:

| After | Main fill (mm²) |
| --- | --- |
| Stage 1 board | 18,028 |
| Class 4 | 17,385 |
| Class 6 | 15,873 |
| Class 7 | 15,629 |
| Class 8 | 9,282 |
| Class 9 | 3,436 |

After class 9, 35 islands remain and 16 hold −12V copper that is not joined. The joins (`s2_join12.py`) connected
6 of 10 islands after class 8 and 2 of 19 after class 9.

All 16 unjoined islands fail the Planes row; that is a result, not a STOP. The join searches an In3.Cu path within
8 mm and a via pair within 10 mm. Both limits are ASSUMED; they are not terms of the brief. Areas and bounds in mm:

| Area (mm²) | Bounds (x0, y0, x1, y1) |
| --- | --- |
| 310.6 | 389.6, 112.8, 411.6, 165.2 |
| 293.2 | 310.2, 165.8, 338.1, 200.2 |
| 197.8 | 382.8, 149.3, 406.8, 175.1 |
| 121.0 | 302.3, 135.5, 315.7, 154.9 |
| 120.3 | 369.6, 102.6, 384.8, 126.7 |
| 108.9 | 378.1, 123.8, 388.6, 143.2 |
| 74.8 | 385.7, 105.4, 399.4, 124.3 |
| 40.6 | 325.2, 176.5, 339.3, 188.6 |
| 35.4 | 317.9, 141.7, 331.2, 157.9 |
| 27.4 | 378.4, 112.6, 386.3, 124.2 |
| 19.3 | 386.9, 134.2, 390.6, 148.1 |
| 10.9 | 410.5, 154.1, 413.5, 160.5 |
| 10.7 | 322.5, 148.7, 327.1, 155.1 |
| 9.2 | 397.4, 134.1, 400.3, 140.4 |
| 7.4 | 329.5, 167.4, 335.3, 171.4 |
| 0.9 | 292.4, 92.6, 293.5, 93.8 |

The other planes:
- `agnd_plane` (In1.Cu) and `+12V_plane` (In4.Cu) are one area each.
- There are 0 signal tracks on In1.Cu or In4.Cu.

## Final DRC: 0 errors, 0 parity

All six forbidden types are absent: `clearance`, `shorting_items`, `track_width`, `hole_clearance`,
`copper_edge_clearance` and `items_not_allowed`. The warnings are:
- 199 `via_dangling`;
- 1 `track_dangling` (a 0.10 mm −12V track on In2.Cu at (358.3, 148.5) mm);
- 1 `copper_sliver` on In2.Cu, which kicad-cli reports with no position;
- footprint artwork warnings (silk and text).

`finish_routes.py` was not run.

## Against pilot 2: fewer open edges, but a much smaller −12V fill

All figures are on the refilled basis.

| Figure | Pilot 3 | Pilot 2 |
| --- | --- | --- |
| M2 nodes complete (of 56) | 53 after class 3; 55 on the final board | 49 (stage 2); 53 (after branch B) |
| Fan-out pins sited | 1,573 of 2,128 | 949 of 1,395 (pre-fan; a different set) |
| Link connections | 83 of 184 | 45 of 177 |
| Open edges | 392 | 458 |
| −12V main fill | 3,436 mm² | 6,778 mm² |
| Vias | 3,241 | 3,245 |
| Track length F / In2 / In3 / B (mm) | 3,716 / 7,600 / 6,173 / 3,948 | 3,492 / 7,368 / 5,520 / 3,574 |

## Method: 5.44 s per completed connection refilled, 3.23 s as saved; K estimates 43,047 s and 34,504 s

Both bases count from the stage 1 board's open edges.
- **Router process time:** 7,176 s for classes 2 to 9 after the resume. `s2_escapes.py`, pilot 2's script, records
  none.
- **Wall time:** 7,870 s, the second run of stages 1 to 3 with all nine classes. It includes no superseded class and
  had no queue wait. The first run's 11,441 s (stage 2 to the STOP, plus the class 9 resume, plus stage 3) includes
  the superseded class 9 and is kept in `result.json` as `wall_first_run`.

| Basis | Stage 1 edges → final | Completed | K edges | Process s per connection | K estimate (process) | Wall s per connection | K estimate (wall) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Refilled | 1,711 → 392 | 1,319 | 7,913 | 5.44 | 43,047 s | 5.97 | 47,217 s |
| As saved | 2,810 → 589 | 2,221 | 10,679 | 3.23 | 34,504 s | 3.54 | 37,836 s |

The K estimate takes the figure times K's native open edges on the same basis and is linear (ASSUMED).

The K counts were corrected after the result review (2717f72b):
- The refilled K count is now 7,913. It comes from a scratch copy of the durable `mnta-osc-core` folder in
  `.circuit-cache/jr-pilot3-k/`, checked against its hash list. `s3_kzones.py` added the four zone specifications of
  `design/boards/osc-core.json` to that copy, as `route_kicad.py prepare` does, then `s0_edges.py … refill` counted
  the edges.
- The earlier refilled count, 10,679, was taken from pilot 2. Pilot 2's K copy holds no zones, so a refill closed
  nothing, and the stated reason, "no routed copper", was wrong.
- Pilot 2's Method row has the same limit. It is not changed here.
- No candidate board was written and no tracked design file changed.

## Reproducibility passed: the second run of stages 1 to 3 is byte-identical

The second run is `.circuit-cache/jr-pilot3-r2-prep/` and `.circuit-cache/jr-pilot3-r2/`, with all nine classes.
Router process time was 7,176 s, under the brief's 7,200 s limit, so every class was rerun. Compared with the first
run:
- the stage 1 board is equal;
- all 21 compared files are byte-identical: every proposal, including both −12V joins, the board after each class and
  the stage 2 board;
- the final DRC is equal on the DS-287 terms (parity, per-type counts, unconnected and error counts);
- the final open-edge list is equal.

The second run also routes class 7 under the fixed `s2_netroute.py`, and its class 7 copper is byte-identical to the
first run's. Its wall time was 7,870 s. An earlier attempt was interrupted at class 8 by a container restart. A
relaunch then failed in 3 s because the restart had stopped the Docker daemon, so the KiCad oracle could not start.
The daemon was restarted, and the run went again from the start into fresh folders. No partial output was reused.

## Scripts: the changes beyond paths and terms are listed in result.json

`result.json` Scripts has, for each copied script against `jr_pilot2` at 605351c0:
- line counts before and after mapping the path terms;
- the list of changes beyond paths and terms;
- how each term of the brief was applied.

The UUID tags of pilot 2's M2, taps and branch B were kept, so equal copper has equal UUIDs.

## Requests (placement, from the records)

- 30 M2 nodes have a pad over 10 mm from their pin.
- 3 M2 nodes were left for class 9.
- 64 stacked rail and node pad pairs.
- 555 pins have no via site within 3.0 mm.
- 181 open edges are sorted "no via site".

`result.json` Requests holds each list.

## What kept the board from finishing

The 392 open edges sort into:
- **"no via site": 181.** One end is an SMD pin with no track and no via. Fan-out found no site for every such pin
  (via keep-out, pad or clearance).
- **"no channel": 211.** Both ends were fanned or routed, and the router found no path. Causes: 205 no channel,
  11 rule (the −12V fill guard). 5 edges carry both causes, so the causes add up to 216. The cause is assigned per
  net, not per edge: an edge carries the failed causes of the last router class that attempted its net (class 9 for
  all 211), so a failure on another edge of the same net counts.
- **"other": 0.**

Worst regions by open edges:

| Region | Open edges | No via site | No channel |
| --- | --- | --- | --- |
| M4B | 50 | 21 | 29 |
| E6 | 34 | 12 | 22 |
| W1 | 31 | 10 | 21 |
| M4A | 30 | 14 | 16 |
| A04 | 26 | 18 | 8 |

25 edges, all "no channel", are on nets in no region.

Worst 5 mm cells, with 4 or 5 open edges each:
- (377.5, 100.0)
- (407.5, 105.0)
- (312.5, 105.0)
- (312.5, 115.0)
- (312.5, 120.0)
- (337.5, 105.0)
- (342.5, 100.0)
- (342.5, 165.0)

Copper use peaks at 0.39 of a cell on B.Cu, 0.34 on F.Cu, 0.31 on In3.Cu and 0.30 on In2.Cu. 28 cells across the
four layers are above 0.30.

FH12 link nets make up 79 of the 83 open critical nets. The picture is `pictures/jr-pilot3-open-edges.svgz`. The
per-layer pictures are `pictures/jr-pilot3-<layer>.svgz`; B.Cu is drawn mirrored.

## NOT RUN

- Any electrical check of the routed copper: current, voltage drop, return paths, crosstalk and stability. This
  includes vias on inverting nodes, crossings over them, and link nets on the outer layers.
- Plane and stitching review beyond the island and area figures.
- The fabricator's review; the 0.20 mm mask web at the FH12 lands; solder bridging.
- Via-in-pad qualification at TP990013, TP990015 and TP990017.
- Freerouting; neck-down routing; finishing by `finish_routes.py`.
- Placement changes on JR (requests only).
- #59 output-protection geometry; qualified "M1 by via" sites.
- Physical fit and any first article.
- JL, K, P and EL routing.
