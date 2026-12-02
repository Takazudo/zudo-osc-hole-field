# JR pilot 5 (brief Revision 1, DS-315): 6L left 435 open edges and 8L left 304 (pilot 4: 446 and 307); neither board is finished

This is an unvalidated draft study of the JR board (`mnta-osc-jack-right`). It follows `circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-pilot5-ground-fanout-brief-20261202.md` Revision 1 (start commit 5439411b). It repeats JR pilot 4 (ac4c326b) with one term changed: class 6 for +12V, −12V and AGND pins is a ladder of four rungs. Nothing here is adopted, validated or ready for fabrication; #318 stays HOLD. Every limit the brief marks ASSUMED stays ASSUMED. The eight-layer board is a scratch study copy, not a proposal. No part moved, no via size changed and no rule file changed; the placement lock is byte-equal. Only the study router was used; Freerouting was not. Three commits by the manager lie between the start commit and this record, all outside the study and none a pilot 5 change: ab730b8c appends DS-316 to decisions.md, 84cc5643 restores decisions.md rows DS-1 to DS-314 lost in 5439411b, and 05c390d9 adds the result review of this study, after which only its record fixes were made (no rerun).

`result.json` holds every acceptance row and the comparison table. `route-<b>.json` gives the figures per class, `fanout-<b>.json` every class 6 pin with its rung, width, length and via (or its cause), `open-edges-<b>.json` sorts every open edge and `copper-use-<b>.json` gives copper use per 5 mm cell. Pictures per copper layer are in `pictures/6l/` and `pictures/8l/`. Large records, boards and logs are in `/mnt/project-files/osc-fh12-variant/jr-pilot5/`, listed by hash in `durable-files.sha256`.

| Row | Status |
| --- | --- |
| Inputs | PASS |
| Scripts | RECORDED |
| Placement | PASS |
| Preparation | PASS |
| Equality through class 5 | PASS |
| Fan-out | RECORDED |
| Neck geometry | PASS |
| Classes, per branch | 6l: GATES PASS; classes incomplete (a result): 3, 5, 6, 7, 8a, 8, 9 / 8l: GATES PASS; classes incomplete (a result): 3, 5, 6, 7, 8, 9 |
| -12V, per branch | 6l: OPEN (a result) / 8l: one area (term met); 1 -12V edges open |
| Completion, per branch | 6l: OPEN (a result) / 8l: OPEN (a result) |
| Planes | PASS |
| DRC, new copper | PASS |
| Parity | PASS |
| Comparison | RECORDED |
| Reproducibility | PASS |
| Requests | RECORDED |
| Exit | PASS |
| Durable copy | RECORDED |

## The ladder sited or served 184 of the analysis's 190 share-1.0 pins on 6L and 184 on 8L

The relief analysis (c01732d1) found 190 AGND pins per branch whose own package blocked the whole 3.0 mm ring under the 0.50 mm Ground stub. Their outcome here ("skipped" means an earlier pin of the same island already took a via):

| Outcome | 6L | 8L |
| --- | ---: | ---: |
| no legal rung; cause own part, share 1.0 | 6 | 6 |
| sited, rung b | 52 | 53 |
| sited, rung c | 127 | 126 |
| sited, rung d | 5 | 5 |
| total | 190 | 190 |

Every pin is listed in `fanout-<b>.json` (`share1_pins_of_the_analysis`), with its rung, width, length and via.

## Rail and ground pins: rung a 603, b 99, c 206, d 7 on 6L; 30 and 30 pins stay unsited

| Fan-out of +12V, −12V and AGND pins | 6L | 8L |
| --- | ---: | ---: |
| pins at open-edge ends | 1072 | 1072 |
| skipped: island already holds a via or plated hole | 127 | 127 |
| handled | 945 | 945 |
| sited by rung a, class stub | 603 | 605 |
| sited by rung b, necked stub | 99 | 98 |
| sited by rung c, same-face join, connected at the end of the class | 206 | 205 |
| sited by rung d, via in the exposed pad | 7 | 7 |
| of rung a: via in the pad of TP990013/15/17 | 2 | 2 |
| rung c join, joined copper not connected (listed) | 2 | 2 |
| no legal rung | 28 | 28 |

| By class | 6L Ground | 6L Rails | 8L Ground | 8L Rails |
| --- | ---: | ---: | ---: | ---: |
| handled | 849 | 96 | 849 | 96 |
| rung a | 513 | 90 | 515 | 90 |
| rung b | 95 | 4 | 94 | 4 |
| rung c | 206 | 0 | 205 | 0 |
| rung d | 7 | 0 | 7 | 0 |
| unsited | 28 | 2 | 28 | 2 |

Signal pins are fanned out as in pilot 4: 6L 953 of 1183 sited (pilot 4: 968 of 1183), 26 pins differ; 8L 949 of 1183 sited (pilot 4: 963 of 1183), 27 pins differ. Each difference is listed in `fanout-<b>.json` (`signal_pins.differences`): a signal pin is searched exactly as in pilot 4; a difference comes from rail and ground copper of rungs b to d placed earlier in the same class (part by part order), or from a rail pin that took a site first; each difference lists the pilot 5 obstacles.

## Neck geometry: PASS

| Term | 6L | 8L |
| --- | --- | --- |
| segments under 0.20 mm | 0 | 0 |
| necks over 1.5 mm | 0 | 0 |
| joins over 1.5 mm | 0 | 0 |
| rung d vias not in an exposed pad | 0 | 0 |
| rung d vias less than 0.25 mm inside | 0 | 0 |
| neck length max mm | 1.35 | 1.35 |
| join length max mm | 1.5 | 1.5 |
| neck widths mm | {"0.3": 84, "0.4": 4, "0.5": 11} | {"0.3": 84, "0.4": 4, "0.5": 10} |
| join targets | {"pad": 85, "surface fill": 101, "track": 1, "via": 21} | {"pad": 83, "surface fill": 102, "track": 1, "via": 21} |

## Causes of the pins still unsited: 260 on 6L and 264 on 8L (pilot 4: 555 and 558)

Main cause by the relief analysis's cause script: the obstacle removing the largest share of pilot 4's 3.0 mm ring, at the time the pin was handled. A rung c pin whose join ended unconnected carries the cause from before its join.

| Main cause | 6L Ground | 6L Rails | 6L Signal | 8L Ground | 8L Rails | 8L Signal |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| own part, share 1.0 | 6 | 0 | 0 | 6 | 0 | 0 |
| own part, share below 1.0 | 0 | 0 | 138 | 0 | 0 | 139 |
| earlier copper | 13 | 0 | 61 | 13 | 0 | 64 |
| another part's pad (opposite face) | 1 | 1 | 20 | 1 | 1 | 20 |
| keep-out | 3 | 1 | 11 | 3 | 1 | 11 |
| inverting-node copper | 5 | 0 | 0 | 5 | 0 | 0 |
| total | 28 | 2 | 230 | 28 | 2 | 234 |

## Every class on both branches passed its DRC gate and left earlier copper unchanged

| Class | 6L | 8L |
| --- | --- | --- |
| 1 FH12 escapes | 280 of 280 | 280 of 280 |
| 2 Bypass (M1) | 194 of 194 (24.623 s) | 194 of 194 (24.652 s) |
| 3 Inverting nodes (M2) | 53 of 56; 3 node left for class 9 (210.1 s) | 53 of 56; 3 node left for class 9 (300.9 s) |
| 4 Jack and pot nets (M3) | 5 of 5 (7.83 s) | 5 of 5 (8.585 s) |
| 5 Local connections | 146 of 153; 7 no path on its face (127.4 s) | 146 of 153; 7 no path on its face (143.9 s) |
| 6 Fan-out | 1,868 of 2,128; 260 no via site (95.509 s) | 1,864 of 2,128; 264 no via site (98.393 s) |
| 7 Link nets | 137 of 182; 23 budget, 22 no channel (266.9 s) | 124 of 182; 37 budget, 21 no channel (313.1 s) |
| 8a -12V as a net (6L, class 8 first part) | 98 of 138; 40 no channel (156.0 s) | — |
| 8 Rail distribution | 28 deferred pins; 24 left open (2,125.7 s) | 30 deferred pins; 23 left open (2,137.2 s) |
| 9 Remainder | 979 of 1,662; 1 exact clearance, 682 no channel (2,559.8 s) | 1,220 of 1,766; 546 no channel (2,848.4 s) |
| Router process time | 5,573.9 s | 5,875.1 s |

Class 6 process time is the fan-out alone; the cause record of the pins with no legal rung took 419.8 s (6L) and 403.0 s (8L) more and is not in the router total.

## Class 7 had 182 link connections on 6L and 182 link connections on 8L against 184 in pilot 4: class 6 already joined two pads of the nets listed

- 6L `X064CAFC6EF9ED70E814C`: 2 connections in pilot 4, 1 here; islands after class 5 [['U8414.6'], ['U8414.7'], ['J701801.29']], after class 6 [['U8414.7', 'U8414.6'], ['J701801.29']].
- 6L `XBED713F0F20C2BEF6433`: 2 connections in pilot 4, 1 here; islands after class 5 [['U4346.8'], ['U4346.9'], ['J701501.13']], after class 6 [['U4346.9', 'U4346.8'], ['J701501.13']].
- 8L `X064CAFC6EF9ED70E814C`: 2 connections in pilot 4, 1 here; islands after class 5 [['U8414.6'], ['U8414.7'], ['J701801.29']], after class 6 [['U8414.7', 'U8414.6'], ['J701801.29']].
- 8L `XBED713F0F20C2BEF6433`: 2 connections in pilot 4, 1 here; islands after class 5 [['U4346.8'], ['U4346.9'], ['J701501.13']], after class 6 [['U4346.9', 'U4346.8'], ['J701501.13']].

a link connection is an edge of the minimum spanning tree over a net's islands after class 6. Where pilot 5 has fewer, class 6 left two pads of the net in one island: a signal stub (pilot 4's rule, unchanged) took another site than in pilot 4, as the class 6 records show, the rail and ground ladder copper of this class being the only change to its obstacles, and the moved stub copper meets the other pin's copper, so the net reaches class 7 with one island fewer.

## Classes 7 to 9 ran with an exact clearance check after the first 6L class 9 stopped on one router clearance error

Defect: the grid router (scripts/pcbgen/grid_router.py, 0.1 mm raster) undercut its 0.26 mm grid clearance (Ground 0.25 mm + 0.01 mm) to 0.2495 mm at the 0.05 mm corner radius of a roundrect pad: AGND track 56836089 (F.Cu, 0.50 mm, 325.0/126.9 to 325.0/126.8 mm) beside U8402 pad 15 (0.60 x 0.30 mm), the one DRC error of the first 6L class 9 (stop-6l-class9.json). Fix: s2_exactclr.py wraps grid_router.route (the router file is unchanged) in classes 7, 8 (dist), 8a and 9 only: each result path becomes its copper rows (grid_router.copper_rows) and is tested exactly against every pad (its true shape on that layer from s2_padshapes.py through the oracle: rectangle or roundrect = core rectangle grown by the corner radius, circle = centre grown by the radius; checked against grid_dump's polygon), track and via of another net on a shared layer at the larger net-class clearance of the two nets with no added margin; a path that fails is not placed and its connection is open with cause "exact clearance". Classes 1 to 5 (s2_escapes, s2_route m1/m2/m3, s2_local) and class 6 (s2_fanout, no router) are untouched, so the equality through class 5 and the 6L class 6 board stand. s2_route.py is shared with classes 2 to 4: the check is gated on its class name dist. Test: the STOP track is refused; pilot 4's class 7 to 9 rows that would fail: {"6l": {"7-link": 0, "8-dist": 0, "8a-m12": 0, "9-rest": 0}, "8l": {"7-link": 0, "8-dist": 0, "9-rest": 0}}. The FH12 custom rules (0.20 mm land to track) are not used: the check holds those tracks at the net-class clearance, which may refuse a path native DRC would accept, never the reverse. Paths refused in this run: {"6l class 7-link": {"paths_rejected": 0, "pads_on_polygon_fallback": 0}, "6l class 8-dist": {"paths_rejected": 0, "pads_on_polygon_fallback": 0}, "6l class 8a-m12": {"paths_rejected": 0, "pads_on_polygon_fallback": 0}, "6l class 9-rest": {"paths_rejected": 1, "pads_on_polygon_fallback": 0}, "8l class 7-link": {"paths_rejected": 0, "pads_on_polygon_fallback": 0}, "8l class 8-dist": {"paths_rejected": 0, "pads_on_polygon_fallback": 0}, "8l class 9-rest": {"paths_rejected": 0, "pads_on_polygon_fallback": 0}}. What the check leaves out (holes, the board edge, keep-out areas and zone fills) stays covered by the native DRC gate after every class: a raster undercut there would end the class with an error-severity item, a STOP, so it cannot pass unseen.

## −12V: OPEN (a result) on 6L without the In3.Cu fill; 8L one area (term met); 1 -12V edges open

6L: 21 −12V edges open on the ratsnest with the In3.Cu fill removed (target 0). 8L: the In4.Cu −12V plane after class 9: {"islands": 1, "largest_mm2": 15108.366}; pins with no tap: D7202.1, D4603.1.

## Final DRC: 0 items of the six forbidden types on both branches; capped counts named

| Type | 6L | 8L |
| --- | ---: | ---: |
| copper_sliver/warning | 1 | 1 |
| silk_edge_clearance/warning | 5 | 5 |
| silk_over_copper/warning | 199 | 199 |
| silk_overlap/warning | 199 | 199 |
| text_height/warning | 59 | 59 |
| track_dangling/warning | 1 | 0 |
| via_dangling/warning | 199 | 199 |

kicad-cli reports at most 199 items per type, so a count of 199 is a floor. Capped on the final boards: 6L silk_over_copper/warning, silk_overlap/warning, via_dangling/warning; 8L silk_over_copper/warning, silk_overlap/warning, via_dangling/warning. The uncapped dangling-via count (native test on the refilled board, `stage3/dangling.json`): 6L 493, 8L 292. `unconnected_items` is capped too; the complete count is the native ratsnest (the Completion row). `silk_over_copper` and `silk_overlap` are footprint artwork, already 199 on the stage 1 board, and are not counted further.

## 7 earlier or superseded attempts are disclosed with their cost

- **Development run 1 of the new class 6 (6L copy, .circuit-cache/jr-pilot5-dev6l/):** the first s2_fanout.py, on a copy of the 6L board after class 5, host python only, while 8L classes 1 to 5 ran. Stopped by hand: rung b never ended on a pad at its part's centre (TMUX7412FRRPR pad 17), whose away direction is zero, so the second segment search stood still. Its log is dev-6l-fanout-1.log (empty: the run was stopped before printing). No record kept. Cost: about 1,805 s of process time (30 min 5 s at the stop).
- **Development run 2 of the same script (6L copy), started before the fix:** the same zero-direction loop; stopped by hand. No record kept. Cost: about 2,400 s of wall time.
- **Four bounded profiles of class 6 (6L copy):** cProfile for 240, 150, 400 and 300 s, to find the cost: rung b repeated every check in each reach band and searched second segments from every neck length; the cause record (the relief analysis's ring) costs about 1.5 s a pin. Changes after them: rung b caches its tests, starts second segments from the first legal neck end and every 0.25 mm beyond, and has no neck for a pad at its part's centre; rung c cuts the surface fill into 5 mm tiles and skips targets by their bounds; the cause is computed only for pins with no legal rung and for rung c joins; class 6 process time excludes the cause record, which is timed apart. Cost: 1,090 s of process time.
- **Development checks 3 and 4 of class 6 on the 6L copy, with apply, native DRC and the join check (wrappers/dev6.sh):** check 3: 0 error and 0 parity items; rung b took a second segment on all 100 necked stubs because second segments were tried before a via at a longer neck end. The order was changed to: a via at the neck end for every neck length first, then second segments. Check 4: the same counts (rung a 603, b 100, c 205, d 7), 0 error and 0 parity items, rung b 33 straight necks and 67 with a second segment. Logs dev-6l-fanout-2.log and dev-6l-fanout-3.log. These copies are not records; the 6L record is the run in .circuit-cache/jr-pilot5-6l/. Cost: 520 s and 518 s of wall time for the fan-out, plus about 150 s each for apply, DRC and the join check.
- **The first 6L record run of classes 6 to 9 (superseded in class 7):** class 6 passed its gate (rung a 603, b 100, c 205, d 7; 0 error and 0 parity items). One rung b stub left an exposed pad (U7403.17) in a direction taken from rounding noise: pilot 4's out_axis normalises the tiny vector from the centre of the part's other pads to a pad that sits at that centre. Away from the part's centre has no direction for such a pad, so applying rung b there changed the term's meaning. Stopped by hand at the start of class 7; class 6 kept in .circuit-cache/jr-pilot5-6l-superseded-class6/ (log s2-6l-from6-superseded.log). s2_fanout.py then treats a pad within 0.01 mm of that centre as having no away direction (no neck; a rung c join from it is never tested without margin). A relaunch was stopped after 2 s when its runner would have ended it at a 2-hour limit (log s2-6l-from6-stopped-2s.log); the record run then ran detached. The rerun gives rung a 603, b 99, c 206, d 7. Cost: 627 s of wall time (heavy-guard), of which class 6 used 100 s of process time and 426 s for its cause record; plus 2 s.
- **The 6L record run of classes 6 to 9 that ended in the class 9 STOP (classes 7 to 9 superseded; class 6 kept):** class 6 passed its gate and is the 6L class 6 record. Classes 7, 8, 8a passed their gates; class 9 ended with one clearance error: AGND track 56836089 (F.Cu, 0.50 mm, 0.1 mm long) at 0.2495 mm from U8402 pad 15 against Ground 0.25 mm, the grid router's raster of the pad's 0.05 mm corner radius (stop-6l-class9.json; committed as 037dac7a). Nothing was widened or removed. After the manager's ruling the exact clearance check (s2_exactclr.py) was added and classes 7 to 9 rerun from the class 6 board; the stopped classes 7 to 9 are kept in .circuit-cache/jr-pilot5-6l-stopped-class9/ and in the durable copy; log s2-6l-from6.log. Cost: 5,824 s of wall time (heavy-guard) for classes 6 to 9; process time class 6 95.5 s plus 419.8 s for its cause record, class 7 275.2 s, class 8 2,082.6 s, class 8a 148.0 s, class 9 2,368.3 s.
- **Development and test of the exact clearance fix:** pilot 4's final boards of both branches dumped through the oracle (grid_dump.py) and the true pad shapes of both branches' boards after class 5 extracted (s2_padshapes.py), in .circuit-cache/jr-pilot5-exactclr-test/; a first test that held every pad at its polygon less 0.005 mm wrongly refused one pilot 4 track per branch beside FH12 land J701401.39 (exact gap 0.250 mm to a straight edge), so the check uses the true shapes; a first test also had the arc allowance with the wrong sign (the STOP track passed). A smoke run of class 9 on the 6L dump after class 8a to connection 60 (no path refused). The recorded test is exactclr-test.json. Cost: about 186 s, 166 s and 170 s of process time for three test runs, 79 s for the smoke run, and four oracle calls of about 30 s each.

## Comparison, refilled basis: pilot 4 and pilot 5 on both branches

| Figure | Pilot 4 6L | Pilot 5 6L | Pilot 4 8L | Pilot 5 8L |
| --- | ---: | ---: | ---: | ---: |
| open edges | 446 | 435 | 307 | 304 |
| — no via site | 183 | 195 | 169 | 184 |
| — no channel | 263 | 240 | 138 | 120 |
| — other | 0 | 0 | 0 | 0 |
| unsited fan-out pins, Ground | 334 | 28 | 332 | 28 |
| unsited fan-out pins, Rails | 6 | 2 | 6 | 2 |
| unsited fan-out pins, Signal | 215 | 230 | 220 | 234 |
| fan-out pins sited | 1,573 | 1,868 | 1,570 | 1,864 |
| M2 nodes after class 3 (of 56) | 53 | 53 | 53 | 53 |
| M2 nodes final (of 56) | 54 | 55 | 55 | 55 |
| link connections completed | 139 | 137 | 127 | 124 |
| link connections given (brief: 184) | 184 | 182 | 184 | 182 |
| vias | 3,378 | 3,342 | 3,267 | 3,167 |
| track length F.Cu (mm) | 4,253.5 | 4,135.1 | 3,517.4 | 3,344.3 |
| track length In2.Cu (mm) | 7,765.9 | 8,237.2 | 6,984.1 | 6,914.9 |
| track length In3.Cu (mm) | 7,321.0 | 7,474.0 | 6,116.1 | 6,203.5 |
| track length In6.Cu (mm) | n/a | n/a | 6,011.3 | 6,243.2 |
| track length B.Cu (mm) | 4,168.0 | 4,240.6 | 3,720.4 | 3,561.1 |
| copper use F.Cu, peak / mean | 0.360 / 0.108 | 0.344 / 0.107 | 0.359 / 0.096 | 0.348 / 0.094 |
| copper use In2.Cu, peak / mean | 0.314 / 0.135 | 0.330 / 0.138 | 0.329 / 0.123 | 0.305 / 0.122 |
| copper use In3.Cu, peak / mean | 0.321 / 0.141 | 0.332 / 0.142 | 0.299 / 0.120 | 0.383 / 0.118 |
| copper use In6.Cu, peak / mean | n/a | n/a | 0.323 / 0.124 | 0.316 / 0.125 |
| copper use B.Cu, peak / mean | 0.390 / 0.105 | 0.379 / 0.106 | 0.391 / 0.096 | 0.379 / 0.093 |
| −12V edges open without the In3.Cu fill (6L) | 15 | 21 | n/a | n/a |
| class 8a, −12V as a net: completed of 138 (6L) | 109 | 98 | n/a | n/a |
| −12V edges open at the end (8L) | n/a | n/a | 2 | 1 |
| router process time (s) | 7,854.6 | 5,573.9 | 8,225.1 | 5,875.1 |
| wall time (s) | 9,469 | 12,970 (two runs combined) | 9,803 | 7,928 |
| wall time, one pass (s) | 9,469 | 7,732 | 9,803 | 7,928 |

Pilot 4's unsited pins by class are the relief analysis's replay of pilot 4 (c01732d1). Wall time: heavy-guard run time of the branch (pilot 5: classes 1 to 5, classes 6 to 9 resumed from the board after class 5, stage 3; 6L also counts the run of classes 6 to 9 that the class 9 STOP ended, whose classes 7 to 9 were rerun with the exact clearance check: {"classes_1_to_5": 1366, "classes_6_to_9_stopped_at_class_9": 5824, "classes_7_to_9_rerun": 5499, "stage3": 281}). The 6L one-pass figure is {"classes_1_to_5": 1366, "class_6_share_of_the_stopped_run": 586, "classes_7_to_9_rerun": 5499, "stage3": 281}: class 6 share = modification time of stage2/joins-6.json (the last file class 6 writes) less the stopped run's start (modification time of s2-6l-from6.log, written last at its end, less its heavy-guard seconds); the rerun of classes 7 to 9 stands for them because its boards after classes 7, 8a and 8 equal the stopped run's byte for byte; one pass on pilot 4's basis, but for the exact check's own cost in the rerun.

## NOT RUN: electrical, thermal, fabricator, placement, stackup and finishing checks

- Any electrical check: current in a necked ground stub, ground impedance at the switches and amplifiers, voltage drop, return paths, crosstalk, stability.
- Thermal effect and solder wicking of a via in an exposed pad; via-in-pad qualification.
- A smaller signal via, and the via annular ring at 2 oz; the capture gives a ring row for PTH only.
- Part shifts from the relief analysis; any placement change.
- The eight-layer stackup itself: thicknesses, via aspect ratio, cost, supply at 2 oz; no quote requested.
- The fabricator's review; the 0.20 mm mask web at the FH12 lands; solder bridging.
- Freerouting; neck-down rule areas (recorded only); finishing by finish_routes.py.
- #59 output-protection geometry; qualified 'M1 by via' sites.
- Physical fit and any first article.
- JL, K, P and EL routing.

## What the corrected fan-out changed and what is still open

- **6L:** open edges 446 → 435; "no via site" 183 → 195; "no channel" 263 → 240; unsited Ground pins 334 → 28, Rails 6 → 2, Signal 215 → 230; link connections 139 of 184 → 137 of 182; vias 3,378 → 3,342.
- **8L:** open edges 307 → 304; "no via site" 169 → 184; "no channel" 138 → 120; unsited Ground pins 332 → 28, Rails 6 → 2, Signal 220 → 234; link connections 127 of 184 → 124 of 182; vias 3,267 → 3,167.
- **Why unsited pins halved while open edges barely moved: rail and ground pins were already joined later in pilot 4.** Its class 8 took 336 (6L) and 338 (8L) deferred pins; here 28 and 30, and class 8 process time fell from 4,974.3 to 2,125.7 s (6L) and from 4,837.8 to 2,137.2 s (8L). "No via site" rail edges were already few: 11 → 6 (6L), 9 → 6 (8L).
- **"No via site" edges are almost all signal:** 189 of 195 on 6L (pilot 4: 172 of 183) and 178 of 184 on 8L (pilot 4: 160 of 169).
- **The ladder copper took signal sites:** 15 signal pins lost their site on 6L and 14 on 8L, none gained one; every lost pin has class 6 fan-out copper among its main obstacles (`signal_pins.differences`). 23 (6L) and 27 (8L) bare pins are new at "no via site" ends, 23 and 27 of them unsited signal pins.
- **"No channel" fell:** 263 → 240 (6L) and 138 → 120 (8L), which roughly offsets the rise in "no via site".
- **−12V lost ground on 6L:** 21 −12V edges open without the In3.Cu fill (pilot 4: 15); class 8a completed 98 of 138 (pilot 4: 109). 8L: 1 −12V edge open at the end (pilot 4: 2), on one In4.Cu plane area.
- Still open on both branches: the open edges listed per region in `open-edges-<b>.json` and the Requests row, the pins with no legal rung by cause above, and every check under NOT RUN.

