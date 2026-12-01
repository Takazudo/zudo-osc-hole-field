# JR pilot 2 (brief Revision 3, DS-309): branch B leaves 458 open edges, branch A routes nothing; exit FAIL

Unvalidated draft study of the JR board (`mnta-osc-jack-right`, mounting pads on AGND) under
`circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-pilot2-routing-brief-20261201.md` Revision 3 (commit
84753730, the start commit of this revision). Nothing here is adopted, validated or ready for fabrication. Every limit
marked ASSUMED in the brief stays ASSUMED. No part was moved; the placement lock is byte-equal.

`result.json` holds every acceptance row. The exit is FAIL because the row "Critical nets, stage 2" fails: classes 3
(rail taps), 4 (M2) and 5 (distribution) are incomplete. Under the brief the run went on through stage 2b and both
branches. No STOP was reached.

| Row | Status |
| --- | --- |
| Inputs, Placement, Preparation, Parity | PASS |
| Critical nets, stage 2 | FAIL: taps, M2 (49 of 56) and distribution incomplete |
| Against earlier runs, Pre-fan, Branch B, Branch A | PASS |
| Completion | FAIL: 458 open edges on the result board (branch B); target 0 |
| Critical nets, final | FAIL: 98 of 182 critical nets open, 94 of them FH12 link nets |
| Planes | FAIL: branch B leaves 5 −12V In3.Cu islands holding unjoined −12V vias; branch A's board passes |
| DRC, new copper; Figures; Reproducibility | PASS |
| Scripts, Method, Requests, Durable copy | RECORDED |

## Resume passed: inputs and the stage 1 board equal their records

`resume.json` (`s2_resume.sh`). The base and K copies match the durable hash list. The netlist, exported again through
the oracle from the stage 0 path, equals `stage0.json` without its date line. The stage 1 board equals `prep.json`
(aaea92b8…). The Revision 2 run's records are kept as `critical-rev2.json` and `stop-rev2.json`.

## Stage 0 passed with the coordinator's ruling on the 14 base DRC items (3c2654cf)

`stage0.json`. Base counts: 3,526 SMD pins, 118 FH12 link contacts, 2,810 native open edges. The 14 base
`items_not_allowed` items (J701701/J701901/J701801 against BCu-31/19/1) are the coordinator's ruling in
`item1_base.coordinator_ruling`. Pilot 1's open edges: 827 of 1,007 (82.1 %) end within 2 mm of an IC pad, so the
DS-299 neck-down trigger is met (recorded only).

## Stage 1 cleared all 14 items: 0 errors, 0 parity, replay byte-identical (258a4f6a)

`prep.json`. 2,810 native open edges, 645 open nets.

## Stage 2: DRC 0 errors and 0 parity after every class; replay byte-identical

`critical.json` holds the 6,573 tracks and vias of the classes with UUID, geometry and class, each class's scope
check and record, the DRC after each class (and after the −12V join), the −12V In3.Cu islands, and the comparisons.
The replay on `.circuit-cache/jr-pilot2-r2/` gave a byte-identical board, `critical.json` and every proposal.

| Class | Result |
| --- | --- |
| 1 FH12 escapes | 280 of 280 lands; 118 of 118 link stub-end vias |
| 2 Bypass M1 | 194 of 194 |
| 3 Rail taps | **incomplete**: 906 taps (+12V 49, −12V 44, AGND 813); 34 pins stacked over node pads deferred to class 5; 5 AGND pins with no site: U7506.10, TP990019.1, U5203.9, TP990023.1, TP990021.1. Via in the pad at TP990013 and TP990015 |
| 4 Inverting nodes M2 | **49 of 56 nodes.** Pads by rung: 65 rung 1, 11 rung 2, 69 rung 3, 0 rung 4. 11 pads reached rung 4 and stayed open |
| 5 Rail distribution | **incomplete**: 31 of 34 deferred taps placed, 3 AGND taps open (islands AGND-134, AGND-206, AGND-251; cause: no path), references X2235AA409133311006A2 and X2D597327EED2D1A7509E open (2 edges each), +5V complete. 3 crossings over node copper on another layer at 67.6, 90 and 90 degrees. Via in the pad at TP990017 |
| 6 Jack and pot M3 | 5 of 5 |

An incomplete class 3 to 6 fails its row and the run continues (brief). Native open edges fell from 2,810 to 2,049
over the six classes (board as saved; 1,006 after a refill).

### Inverting nodes left open: 7, with 11 pads that no path reaches

The any-path diagnostic (`s2_m2diag.py`, F.Cu, In2.Cu, In3.Cu and B.Cu, any number of vias, rail plan keep-outs) finds
no path for any of the 11 pads. These are placement requests, with distance from the pin:

- U4148.6: D4120.1 (10.19 mm);
- U7206.9: R7225.2 (33.09 mm);
- U7306.9: R7325.2 (7.74 mm);
- U7309.9: R7332.1 (7.33 mm), D7314.2 (11.19 mm);
- U7406.13: R7429.2 (4.03 mm), C7406.2 (4.31 mm);
- U7406.9: R7425.2 (25.56 mm);
- U8418.6: R8486.1 (4.07 mm), D8430.1 (20.40 mm), D8428.2 (29.00 mm).

`critical.json` lists 30 placement requests for M2 (rung 4 pads and pads over 10 mm) and 63 stacked pairs.

### −12V In3.Cu islands: 3 appeared after class 5 and all 3 are joined by via pairs

After classes 3 and 4 the fill was one island. After class 5 three islands held −12V vias (121.5, 86.2 and 57.2 mm²).
No In3.Cu track reached the main fill within 8 mm, so each was joined by a via pair: a 0.4 mm track on B.Cu or In2.Cu
(3.5 to 9.6 mm) to a new 0.7 mm −12V via inside the main fill. The island check now uses the native connectivity: an
island is joined when its −12V items share a cluster with the main fill.

### Classes 1 and 2 equal the Revision 2 run; class 2 differs from pilot 1 only by the two traced via moves

- `against_rev2_run`: escapes 596 of 596 common, M1 641 of 641 common, 0 differences.
- `against_pilot1`, M1: 637 common, 4 only here and 4 only in pilot 1, all −12V: the C8331 corridor via and the via
  moved from (394.25, 96.5) to (394.25, 96.9) mm, 2 items each.
- Escapes, M2 and M3 differ by their changed terms and the new class order; `against_pilot1` lists them by net family.

### Implementation choices for the Revision 3 terms

- **Rail taps.** A pin's stub and class via: the nearest legal site within 3 mm, then 6 mm, then a grid plane fanout on
  the pad face. FH12 mounting pads are AGND pins and get taps. Clearance margin +0.01 mm (as M2).
- **Rung 4.** The unchanged grid router on F.Cu, In2.Cu, In3.Cu and B.Cu, window 40 mm, at most 4 vias, 6M expansions.
- **Distribution.** Pass 1 keeps clear of node copper in plan view except inside the rail pad area grown by 0.25 mm
  (+12V, −12V, AGND). Pass 2, up to 3 rounds, admits a crossing only on another layer at 60 to 90 degrees.
- **−12V join.** An In3.Cu track to 0.5 mm inside the main fill within 8 mm, else a via pair within 10 mm.

## Stage 2b pre-fanned 949 of 1,395 pins; DRC 0 and 0; stage 2 copper unchanged; replay byte-identical

`prefan.json` (`s2b_run.sh`, `s2b_prefan.py`, `s2b_publish.py`). The set is every SMD pad at an end of an edge of the
complete native ratsnest (after a refill) that touches no track or via: 1,395 pins. 949 got a stub and class via
within 1.0 mm (ASSUMED) of the pad edge. 446 were not placed: 445 for a via keep-out, pad or clearance, 1 for an FH12
land row. Every clearance carries the M2 margin (+0.01 mm); a first run without it gave two DRC clearance items
(0.1995 and 0.1976 mm against 0.20 mm).

The pre-fan vias cut the −12V In3.Cu fill into six islands. Two held −12V vias without a connection to the main fill
(2,123.8 and 30.9 mm²). Both were joined as after classes 3 to 5, by via pairs on In2.Cu (8.4 and 2.1 mm), and the DRC
again showed 0 and 0.

The common base (`stage2b/board-common.kicad_pcb`, a5ed2ccf…) holds the 6,573 stage 2 items unchanged, 949 pre-fan
vias and stubs and the 5 join items. It has 3,526 SMD pins and 1,003 native open edges after a refill (2,046 with the
zones as saved). The replay on `.circuit-cache/jr-pilot2-r2/` gave the same board, proposals and records byte for byte.

## Branch B completed 545 of the common base's 1,003 open edges in 2,807 s; second run byte-identical

`branch-b.json` (`s3b_run.sh`, `s3b_route.py`). The study's router, class by class, on a copy of the common base; budget
200,000 expansions per connection (ASSUMED); no safety stop (14,400 s) reached.

| Class | Connections | Completed | Open by cause | Process time |
| --- | --- | --- | --- | --- |
| 1 link nets (In2.Cu, In3.Cu) | 177 | 45 | no layer 89, no channel 28, budget 15 | 117.3 s |
| 2 jack and pot remainders | 1 | 1 | none | 1.0 s |
| 3 all other nets, 16 regions then the rest | 1,868 | 1,453 | no channel 373, rule 26, budget 16 | 2,688.7 s |

Stage 2 leftovers, reported apart in class 3: M2 7 of 11 connections, distribution 210 of 284. After every class the
DRC showed 0 error items and 0 parity items and all 8,476 stage 2 and 2b items were present and unchanged. The final
board: 458 native open edges in 351 nets (refilled), 3,245 vias, track length F.Cu 3,492 mm, In2.Cu 7,368 mm,
In3.Cu 5,520 mm, B.Cu 3,574 mm, 0 segments under 0.20 mm, 0 tracks on In1.Cu or In4.Cu. Dangling: 1 track, 199 vias.
Open edges by cause: no channel 329, no layer 94, budget 36, rule 26.

The second run (`.circuit-cache/jr-pilot2-b2/`, all classes because the first took under 7,200 s) gave the same
proposals and boards after every class byte for byte and the same final DRC counts.

The −12V In3.Cu fill on branch B's board breaks into 21 islands; 5 hold −12V vias with no connection to the main
fill (127.4, 41.3, 39.3, 38.7 and 33.1 mm²). The brief joins islands only after classes 3 to 5; these are listed, not
joined.

## Branch A routed nothing: attempt 1 timed out at 7,200 s before its first routing pass

`branch-a.json` (`s3_attempt.sh`). The DSN check passed: 113 structure keep-outs all matched (board definition 67,
no-signal 2, output protection 44), image keep-outs 6 from the four NPTH mounting holes. Attempt 1: `--no-fanout
--max-passes 2`, 2 threads (`nproc` 4), 4,096 MB heap, limit 7,200 s. Result TIMEOUT DRAFT, `router_runtime_sec`
7,201.1, sampled peak 1,572 MB, no queue wait. The log shows the auto-routing stage started for 1,249 unrouted items
and no pass line, so the routing-pass count is 0 and no session was written. Neither condition for attempt 2 holds
(no routing-pass line; not a normal end), so no attempt 2 ran.

Branch A's board is the common base (`.circuit-cache/jr-pilot2-a0/`): 1,003 open edges, DRC 0 and 0, the −12V
islands all joined.

## The result board is branch B's

Fewest open connections: B 458, A 1,003. On it, DRC with `--severity-all`:

- 0 items of the types `clearance`, `shorting_items`, `track_width`, `hole_clearance`, `copper_edge_clearance` and
  `items_not_allowed`; 0 parity items.
- Warnings only: silk over copper 199 and silk overlap 199 (library artwork), text height 59, silk edge clearance 5,
  via dangling 199 (pre-fan and class vias not reached), track dangling 1.

98 of 182 critical nets are open on it: 94 FH12 link nets (2 of them also the references X2235AA409133311006A2 and
X2D597327EED2D1A7509E), 3 M2 nodes and −12V (5 edges; a rail and M1 net). Each open edge is in `result.json` with its ends and cause.

## Method: branch B, 5.15 s per completed connection; branch A not defined

| Branch | Time | Completed connections | Seconds per completed connection | K estimate (× 10,679, ASSUMED) |
| --- | --- | --- | --- | --- |
| B | 2,806.9 s process time | 545 | 5.15 | 54,997 s (15.3 h) |
| A | 7,201.1 s `router_runtime_sec` | 0 | not defined | not defined |

Completed connections are the common base's native open edges (1,003, refilled) minus the branch's.

## Scripts against pilot 1 (cf0a3ed1): the changes beyond paths and terms

`result.json` `Scripts` records the line counts per file. Beyond paths and the changed terms:

- `s0_assemble.py`, new `s0_seed.py`, `s0_counts.py`, `s0_edges.py`, `s0_run.sh`: stage 0 for pilot 2's base and K
  copies, counts and edges with their ends.
- `s2_escapes.py`: stub-end vias in their own lanes, the bend and AGND-join rules, forced-inward re-escapes.
- `s2_route.py`: rail taps, rung 4, distribution with the plan-view keep-out and the crossing rule; `s2_exact.py`: a
  clearance margin parameter.
- `s2_run.sh`, `s2_scope.py`, `s2_publish.py`, `s2_critical.py`: the new class order, gates, joins and comparisons.
- New: `s2_islands.py`, `s2_join12.py`, `s2_m2diag.py`, `s2_resume.sh`, `s2_stop.py`, `s2b_*`, `s3b_*`,
  `s3_branch.py`, `s3_figures.py`; `s3_attempt.sh` and `s3_result.py` rewritten for the two branches.

## NOT RUN, with reasons

Outside the pilot under the brief:

- electrical checks of the routed copper: current, voltage drop, return paths, crosstalk, stability, including the
  effect of vias on inverting nodes and of distribution crossings over them;
- plane and stitching review beyond the island count;
- the fabricator's review; the 0.20 mm mask web at the FH12 lands; solder bridging;
- via-in-pad qualification at TP990013, TP990015 and TP990017 (`load_terminal_transfer`, #38, #65);
- neck-down routing (the DS-299 trigger is met and only recorded);
- finishing by `finish_routes.py` on either branch;
- placement changes on JR (requests only); #59 output-protection geometry; qualified "M1 by via" sites;
- physical fit and any first article;
- JL, K, P and EL routing.

Branch A attempt 2 was not run: neither of the brief's conditions held. No second router run (not required).

## Which method the JL, K, P and EL briefs should use

Branch B, the study's router class by class, is the only method that completed connections here: 545 of 1,003 in
2,807 s, 5.15 s each, byte-reproducible. Freerouting with the fanout pass off did not finish one routing pass in
7,200 s on this board, so its figure is not defined. A linear K estimate from branch B is about 55,000 s (ASSUMED).
Neither method completed JR: 458 edges stay open, and 94 FH12 link nets of 118 are among them. 89 of the 132 open
link connections had no layer: In2.Cu and In3.Cu are taken.

What the class order and rung 4 showed:

- **Class order.** Taps before M2, with full distribution after M2, left more inner-layer room for the nodes: M2
  completed 49 of 56 nodes against 47 in Revision 2. Distribution after M2 then needed 3 crossings and left
  2 reference nets and 3 AGND taps open.
- **Rung 4.** It completed no pad. All 11 pads that reached it have no path at all on this board (any-path diagnostic),
  so they need placement changes. They are placement requests in `critical.json`.
- **Link nets.** On In2.Cu and In3.Cu they are the main open set after branch B. A brief for JL, K, P or EL should
  route them earlier, or give them a layer before the other classes fill the inner layers.

The design authority decides on the placement requests (11 M2 pads, 30 M2 requests, 63 stacked pairs, 446 pins not
pre-fanned) and on the method.

## Durable copy

`/mnt/project-files/osc-fh12-variant/jr-pilot2/`: both branch boards with their final DRC, ratsnest, edges, islands,
figures and poses; branch B's proposals and records; branch A attempt 1's DSN, log, report and DSN check (no session
was written); the stage 2 and common-base boards with the rule and project files; the run logs; the study records.
`SHA256SUMS` there lists every file.

## Files

| File | What it holds |
| --- | --- |
| `stage0.json`, `prep.json`, `resume.json` | Stage 0, stage 1 and resume records |
| `critical.json` | Stage 2 copper and records (Revision 3) |
| `critical-rev2.json`, `stop-rev2.json` | The Revision 2 run's records |
| `s0_*`, `s1_*` | Stage 0 and 1 scripts |
| `s2_*` | Stage 2 scripts. `s2_run.sh` runs the classes; `s2_publish.py` writes `critical.json` |
| `prefan.json`, `s2b_*` | Stage 2b record and scripts |
| `branch-b.json`, `s3b_*` | Branch B record and scripts |
| `branch-a.json`, `s3_attempt.sh`, `s3_dsncheck.py` | Branch A record and scripts |
| `result.json`, `s3_result.py`, `s3_branch.py`, `s3_figures.py`, `s3_poses.py` | Acceptance rows and the branch records |
| `pictures/branch-a/`, `pictures/branch-b/` | One `.svgz` per copper layer (refilled copy; B.Cu mirrored) |
