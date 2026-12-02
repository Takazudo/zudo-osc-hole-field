# JR pilot 4 (brief Revision 1, DS-313): 6L left 446 open edges and 8L left 307 (pilot 3: 392); neither board is finished

This is an unvalidated draft study of the JR board (`mnta-osc-jack-right`). It follows
`circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-pilot4-stackup-brief-20261202.md` Revision 1 (start commit
5efa19c6). Nothing here is adopted, validated or ready for fabrication. Every limit the brief marks ASSUMED stays
ASSUMED. The eight-layer board is a scratch study copy, not a proposal, and changes no board definition. No part was
moved, and the placement lock is byte-equal. Only the study router was used; Freerouting was not.

`result.json` holds every acceptance row, including the comparison table. `route-6l.json` and `route-8l.json` give the
figures per class. `open-edges-<b>.json` sorts every open edge, and `copper-use-<b>.json` gives copper use per 5 mm
cell. The pictures per copper layer are in `pictures/6l/` and `pictures/8l/`. Large per-class records, boards and logs
are in `/mnt/project-files/osc-fh12-variant/jr-pilot4/`, listed by hash in `durable-files.sha256`.

| Row | Status |
| --- | --- |
| Inputs, Placement, Preparation, 6L equality, 8L copy, Planes, DRC new copper, Parity | PASS |
| Classes, per branch | gates PASS on both branches; escapes 280/280 and M1 194/194 on both; classes 3 and 5 to 9 incomplete (a result) |
| −12V, per branch | 6L: 15 −12V edges open on the ratsnest without the In3.Cu fill (target 0). 8L: the In4.Cu −12V plane is one area |
| Completion, per branch | 6L: 446 open edges after a refill. 8L: 307. Target 0 (a result) |
| Via in pad, per branch | 6L: 56 of 555 pins without a site could take a pad-centred via; 16 of 183 "no via site" edges would then reach. 8L: 55 of 558; 13 of 169 |
| Reproducibility | PASS: the 8L transform and classes 1 to 6 on 8L are byte-identical on a second run |
| Scripts, Comparison, Requests, Durable copy | RECORDED |
| Exit | PASS (no failed gate row; incomplete classes and open edges are a result) |

## 6L reproduced pilot 3's board after class 6 byte for byte

The board after class 6 has SHA-256 `d7a59897…`, the hash in pilot 3's durable list at ab15af28. Classes 1 to 6 use
pilot 3's scripts with every layer value equal to pilot 3's and the UUID tags kept, so this was expected.

## The first 8L copy saved a zone fill and was superseded; the corrected copy passes every pre-routing check

The first `s8_make.py` refilled every zone and saved the fill. The stage 1 board is saved without fill, so the router
started 8L from 1,711 native open edges instead of 2,810, and fan-out took 1,282 pins instead of 2,128. That was a
difference of fill state, not of stackup, so the run was stopped in class 7. It is kept as
`.circuit-cache/jr-pilot4-8l-superseded-filled/` and in the durable folder under `superseded-8l-filled-copy/`.

The copy was then remade unfilled, with a gate that its saved native open edges equal the stage 1 board's (2,810 = 2,810).
8L stage 2 then ran again in fresh folders. Three earlier attempts stopped at once on script errors and wrote no board.

The corrected 8L copy (`6fa391a5…`), made by `s8_make.py` step by step:

1. Load the stage 1 board (`aaea92b8…`) and record its footprints, pads, nets, Edge.Cuts shapes and zones.
2. Set the copper layer count to 8. In5.Cu and In6.Cu are new signal layers. The board has no stackup section and
   none is added, so dielectric thicknesses are not modelled.
3. Move the +12V plane area from In4.Cu to In5.Cu, renamed `…:+12V_plane:In5.Cu`.
4. Remove the −12V fill area on In3.Cu.
5. Add a −12V plane area on In4.Cu. It copies the +12V area's outline and settings, and its UUID is fixed from its name.
6. Copy the In4.Cu no-signal rule area onto In5.Cu. The In1.Cu and In4.Cu areas stay as they are.
7. Save every zone unfilled, as the stage 1 board is.
8. Reload and compare. Footprints, pads, nets, Edge.Cuts, tracks and the other zones are unchanged.

Before routing, the copy showed 0 parity items, 0 error-severity items and 0 footprints moved. In1.Cu AGND, In4.Cu
−12V and In5.Cu +12V were each one area after a refill. The 199 `lib_footprint_issues` warnings in that check come from
its folder depth: `${KIPRJMOD}/../../footprints` does not resolve one level deeper. They are absent in the route
folders.

## Every class on both branches passed its DRC gate and left earlier copper unchanged

| Class | 6L | 8L |
| --- | --- | --- |
| 1 Escapes | 280 of 280 | 280 of 280 |
| 2 M1 | 194 of 194 (23 s) | 194 of 194 (25 s) |
| 3 M2 | 53 of 56 nodes; pads by rung 67, 11, 74 (191 s) | 53 of 56; 67, 11, 74 (274 s) |
| 4 M3 | 5 of 5 (7 s) | 5 of 5 (7 s) |
| 5 Local | 146 of 153 (99 s) | 146 of 153 (131 s) |
| 6 Fan-out | 1,573 of 2,128 pins sited; 555 no site (53 s) | 1,570 of 2,128; 558 no site (57 s) |
| 7 Link, budget 1,000,000 | 139 of 184; 24 budget, 21 no channel (242 s) | 127 of 184; 39 budget, 18 no channel (296 s) |
| 8a −12V as a net (6L only) | 109 of 138; 29 no channel (141 s) | — |
| 8 Distribution | 336 deferred pins; 112 left open (4,974 s) | 338 deferred pins; 93 left open (4,838 s) |
| 9 Remainder | 939 of 1,609; 670 no channel; retry 1 of 10 (2,124 s) | 1,170 of 1,702; 532 no channel; retry 10 of 49 (2,597 s) |
| Router process time | 7,855 s | 8,225 s |

Neither branch reached the 14,400 s safety stop. After every class each branch showed 0 error-severity and 0 parity
items, and every earlier item was present and unchanged. Final DRC on both: 0 items of `clearance`,
`shorting_items`, `track_width`, `hole_clearance`, `copper_edge_clearance` or `items_not_allowed`. The other items are
warnings: 199 `via_dangling`, 1 `copper_sliver` and the footprint artwork.

## On 6L, −12V on tracks left 15 edges open without the In3.Cu fill

- **Class 8a:** joined 109 of 138 −12V connections on F.Cu, In2.Cu, In3.Cu and B.Cu. The other 29 found no channel.
- **Final board, In3.Cu fill removed (`s3_m12.py`):** 15 −12V edges open. The −12V copper is 1,691 mm of track
  (In3.Cu 861, F.Cu 378, B.Cu 281, In2.Cu 171) with 191 vias.
- **The In3.Cu fill as routed:** it fell from 18,028 mm² to 57 islands, 8,282 mm² in all, the largest 2,685 mm². It is
  reported only; nothing depends on it.

## On 8L, the −12V and +12V planes each stayed one area

After class 9, In4.Cu −12V is one area of 15,049 mm² and In5.Cu +12V one area of 15,071 mm². In1.Cu AGND is
16,218 mm², also one area. Four −12V pins found no via site at fan-out (D7202.1, D4603.1, D8312.1, D8409.1).
Distribution left two −12V islands untapped (−12V-53, −12V-85), and 2 −12V edges stay open on the final board.

## A pad-centred via would serve about one in ten pins without a site

This is geometry only: a class via centred on the pad, on the board after class 6, under the same clearances. No via
was placed.

| | 6L | 8L |
| --- | --- | --- |
| Pins without a site | 555 | 558 |
| Pad-centred via legal | 56 (30 with the disk wholly inside the pad) | 55 (31) |
| Blocked by pad clearance / another SMD pad / track or via / keep-out / hole | 302 / 137 / 42 / 15 / 3 | 301 / 138 / 46 / 15 / 3 |
| "No via site" edges at the end | 183 | 169 |
| Of those, every bare end would be served | 16 | 13 |

## The 8L transform and classes 1 to 6 on 8L replay byte for byte

- **The transform:** a second run in `.circuit-cache/jr-pilot4-r2/s8/` gives the same board, `6fa391a5…`.
- **Classes 1 to 6 on 8L:** a second run in `.circuit-cache/jr-pilot4-r1/` gives byte-identical boards after
  classes 1 to 6, and byte-identical proposals for classes 1 to 6. The DRC after class 6 is equal on DS-287 terms.
- **6L:** the 6L equality row stands for 6L, as the brief says. A full second run of either branch was not required.

The replay log (`repro.log`) and the replayed copy are in the durable folder.

## Nine checks were NOT RUN, as the brief lists them

- Electrical checks of the routed copper: current and voltage drop of −12V on tracks, return paths, crosstalk,
  stability, vias on inverting nodes.
- The eight-layer stackup itself: dielectric thicknesses, board thickness, via aspect ratio, cost, 2 oz availability.
  No quote was requested.
- Via-in-pad placement and qualification. The count above is geometry only.
- The fabricator's review, the 0.20 mm mask web at the FH12 lands, and solder bridging.
- Freerouting, neck-down routing, and finishing by `finish_routes.py`.
- Placement changes on JR. The requests are in `result.json`.
- #59 output-protection geometry and qualified "M1 by via" sites.
- Physical fit and any first article.
- JL, K, P and EL routing.

## What each stackup left open

Every figure is on the refilled basis: the complete native ratsnest after an in-memory refill.

| | Pilot 3 | 6L | 8L |
| --- | --- | --- | --- |
| Open edges | 392 | 446 | 307 |
| No via site / no channel / other | 181 / 211 / 0 | 183 / 263 / 0 | 169 / 138 / 0 |
| Open nets | 308 | 324 | 243 |
| M2 nodes complete, class 3 / final (of 56) | 53 / 55 | 53 / 54 | 53 / 55 |
| Link connections, class 7 (of 184) | 83 | 139 | 127 |
| Fan-out pins sited (of 2,128) | 1,573 | 1,573 | 1,570 |
| Vias | 3,241 | 3,378 | 3,267 |
| Track length F / In2 / In3 / In6 / B (mm) | 3,716 / 7,600 / 6,173 / — / 3,948 | 4,253 / 7,766 / 7,321 / — / 4,168 | 3,517 / 6,984 / 6,116 / 6,011 / 3,720 |
| Copper use peak F / In2 / In3 / In6 / B | 0.34 / 0.30 / 0.31 / — / 0.39 | 0.36 / 0.31 / 0.32 / — / 0.39 | 0.36 / 0.33 / 0.30 / 0.32 / 0.39 |
| Copper use mean F / In2 / In3 / In6 / B | 0.098 / 0.133 / 0.131 / — / 0.099 | 0.108 / 0.135 / 0.141 / — / 0.105 | 0.096 / 0.123 / 0.120 / 0.124 / 0.096 |
| −12V | In3.Cu fill in 35 islands, 16 unjoined | 15 edges open without the fill | plane one area; 2 edges open |
| Router process time (s) | 7,176 | 7,855 | 8,225 |
| Wall time (s) | 7,870 | 9,469 | 9,803 |

Wall time: pilot 3 is its second run, stages 1 to 3. 6L and 8L are heavy-guard stage 2 and stage 3, plus the copy for
8L. Stage 1 (36 s, shared) is not included, nor is the superseded 8L attempt.

- **Pilot 3:** 392 edges, 211 of them with no channel; the −12V fill broke into islands.
- **6L:** 446 edges, 263 of them with no channel. Ten −12V edges with no channel are among them. Link nets gained
  under the larger budget, from 83 to 139.
- **8L:** 307 edges, 138 of them with no channel. The no-via-site count is close to the other two, 169 against 181
  and 183. M4B, E6 and W1 hold the most open edges.
- **On every branch:** the "no via site" pins were blocked by via keep-outs, pads or clearance at the fan-out. A
  pad-centred via would serve at most 16 of those edges.
