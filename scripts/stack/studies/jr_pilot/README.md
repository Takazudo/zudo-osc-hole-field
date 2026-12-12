# JR pilot: critical nets first, then the router (unvalidated draft)

Study for brief `mc04-jr-pilot-routing-brief-20261201.md` Revision 3 (DS-299) on the JR board (`osc-jack-right`,
6 layers, 1,004 footprints). Every board here is an unvalidated draft on a cache copy. Nothing is validated,
qualified or released. No part moved; `design/`, `boards/` and the generators are unchanged.

| Record | Content |
| --- | --- |
| `stage0.json`, `stage0-report.md` | stage 0, items 1 to 10 (accepted as DS-299) |
| `prep.json` | stage 1: clean base, keep-out trim and replacement, neck-down removal, rules, no-signal areas, expected keep-outs, DRC, replay |
| `critical.json` | stage 2: scope per class, DRC after each class, class records, replay, and all 4,945 tracks and vias (UUID, geometry, layer, width, net, class) |
| `result.json` | every acceptance row as PASS / FAIL / NOT RUN with its evidence, attempt figures, NOT RUN list |
| `pictures/jr-pilot-*.svgz` | the result board, one gzip SVG per copper layer with the outline (B.Cu mirrored) |

Scripts: `s1_*` (stage 1), `s2_run.sh` drives stage 2 (`s2_escapes.py`, `s2_route.py` with `s2_exact.py`,
`s2_apply.sh`, `s2_drc.sh`, `s2_scope.py`, `s2_critical.py`, `s2_publish.py`), `s3_attempt.sh` drives stage 3
(`dsn`, `run`, `post` modes; `s3_dsncheck.py`, `s3_mp.py`, `s3_poses.py`, `s3_pictures.sh`, `s3_result.py`).

## Stage 1 passes: preparation copy at 0 errors, 0 parity items, byte-identical on replay

- Keep-outs BCu-19, BCu-31 and BCu-1 trimmed by the native B.CrtYd polygons of J701901, J701701 and J701801:
  debit 53.55 mm². Replacement `jr-pilot:future-output-protection-BCu-replacement:B.Cu`, 57.72 mm², inside
  the stage 0 candidate (panel frame), all five disallow flags as the others.
- 44 neck-down areas removed as text (`pcbnew` `Remove` segfaults here), UUIDs in `prep.json`. Rule file and
  project file byte-equal to the rule copy.
- `jr-pilot:no-signal:In1.Cu` and `:In4.Cu` added over the outline, tracks only.
- DRC: 0 parity, 0 errors, 464 warnings; complete native ratsnest 2,796 edges in 645 nets.

## Stage 2 fails on one class: inverting nodes M2 48 of 56; the other four classes are complete

Order 1 to 5 ran on the preparation copy by deterministic study scripts. Each class was applied by
`grid_apply.py` through the oracle, then the native DRC and a scope check. DRC after every class: 0 errors,
0 parity items, 0 clearance items with an FH12 pad. A full second run from the stage 1 board is byte-identical
(board, every proposal, `critical.json`).

| Order | Class | Scope result |
| --- | --- | --- |
| 1 | FH12 escapes | 280 of 280 lands: 113 straight outward stubs, 141 inward to a via, 19 outward to a via, 7 with one bend. All at 0.25 or 0.20 mm, at least 0.5 mm straight, 0 vias in a land |
| 2 | Bypass M1 | 194 of 194 pairs linked pad to pad (193 at 0.4 mm, 1 at 0.3 mm) with their own plane via. The 4 opposite-face vias sit 0.82 to 1.94 mm from the supply pad |
| 3 | Rails | 96 +12V/−12V islands given a plane via, 191 already had one; +5V one island; the 16 reference nets joined at 0.20 mm |
| 4 | Inverting nodes M2 | **48 of 56 joined on their own face; 8 open** (below) |
| 5 | Jack nets M3 | 5 of 5 jack pads joined to their first part |

The grid router alone could not reach the supply pins of the fine-pitch ICs: 94 of 194 M1 links failed at
first. Its raster margins exceed the gap at 0.3 and 0.45 mm wide pins. `s2_exact.py` therefore tries short
exact-clearance paths first, and the grid router is the fallback. No track is under 0.20 mm and no neck-down
rule exists on the board.

No rail track crosses inverting-node copper in plan view on any layer, except inside the rail pad's own area
grown by 0.25 mm. That exception exists because two supply pins sit directly over an inverting-node pad on the
other face (U8402.11 over D4120.1, U7309.4 over R7326.2), where no route can avoid the overlap. 38 overlaps lie
only inside that area.

The 8 open M2 nodes, all routed on one face as the brief requires, with the gap left:

| Amp pin | Net islands | Pads apart |
| --- | --- | --- |
| U4147.13 | 2 | D4108/D4110 about 4 mm from the pin |
| U7209.2 | 2 | D7206 11.8 mm |
| U7306.9 | 2 | R7325 7.7 mm (F.Cu) |
| U8417.9 | 2 | R8483 4.9 mm |
| U8418.2, .6, .9, .13 | 2 or 3 | D8424 to D8438, 9 to 36 mm away |

None of them borders a keep-out. They stay open because one face is full after M1, rails and escapes. Without
the plan-view rule, 5 of the 8 still fail. This is not shown to need a part move, so it is not reported as a
STOP.

## Stage 3: no attempt produced a session file; both runs timed out in Freerouting's fanout stage

The DSN was checked before attempt 1 (`s3_dsncheck.py`). It has 113 structure keep-outs: 2 no-signal wire
keep-outs, 44 output-protection keep-outs and 67 board-definition keep-outs. Each one matches an expected rule area
in `prep.json`, so no STOP. 6 image-level keep-outs are the 4 NPTH mounting holes. Each attempt's DSN body equals
the checked one (only the path line differs).

| Attempt | N | T (s) | nproc | Exit | Wall (s) | Peak memory (MB) | Passes | Result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| a1 | 2 | 3600 | 4 | 3 | 3651 | 1437.7 | 0 | TIMEOUT DRAFT, fanout pass 1 not finished |
| a2 | 2 | 7200 | 4 | 3 | 7250 | 1156.1 | 1 | TIMEOUT DRAFT; fanout pass 1 took 3618 s (440 of 2212 SMD pins fanned out, 1267 not routed); no routing pass reached |

Heap 4096 MB both times; no SES, so the hashes are DSN and log only (in `result.json`). Attempt 3 was not run.
The limit is spent in fanout, `--max-passes` (the one change allowed for attempt 3) does not act there, and T
cannot exceed 7200 s. A third run would repeat attempt 2.

`route.sh` calls the guard at `$HOME/.codex/scripts/heavy-guard.sh`, which did not exist on this host. It was
linked to `$HOME/.claude/scripts/heavy-guard.sh` (the same machine-wide guard). The guard's default 1,800 s run
cap was raised to T + 3600 s for each attempt.

## Steps 6 and 7 pass on the stage 2 board: 14 mounting pads on AGND, DRC clean, parity only the 14 pads

No session means steps 4 and 5 (import, finishing) are NOT RUN. The board is the stage 2 board as `route_kicad.py
prepare` leaves it. On it:

- All 4,945 stage 2 tracks and vias are present and unchanged.
- The 14 FH12 mounting pads take AGND; each is joined by the B.Cu AGND surface fill, so no via was needed.
- DRC after refill: 0 errors, 0 `clearance`, `shorting_items`, `track_width`, `hole_clearance`,
  `copper_edge_clearance` and `items_not_allowed` items. Warnings, with their causes:
  - 199 silk over copper and 199 silk overlap (footprint artwork);
  - 59 text height and 5 silk edge;
  - 97 dangling tracks, the FH12 outward stubs and other stage 2 ends waiting for the router;
  - 6 dangling vias.
- Parity: exactly the 14 mounting-pad net items.
- Planes: 0 tracks on In1/In4. `agnd_plane` and `+12V_plane` each 1 area. The −12V fill on In3 has 2 islands:
  16,579 mm² and 14.1 mm², the latter at [317.25, 146.29, 319.65, 153.11] (board mm). The AGND surface fills
  have 4 areas each.
- No footprint moved, rotated or flipped against the stage 3 JR copy.
- A second run of these steps gives a byte-identical board and identical records.

## Completion: 1,007 open connections in 575 nets; 112 of 182 critical nets still open

Every open connection has one cause: the time limit, because no routed session exists. The list by net is in
`result.json`. 112 of the 182 critical nets are open on the final board. Most are link (FH12) nets and M3 nets
whose stage 2 scope ended at the first part. They also include the 8 M2 nodes and one −12V edge.

The routed figures are those of stage 2 only:
- 619 vias;
- track length 1,035 mm on F.Cu, 965 mm on In2.Cu, 1,232 mm on In3.Cu and 1,604 mm on B.Cu;
- 0 segments under 0.20 mm.

## Acceptance: 11 rows pass, 4 fail, 1 passes with its router part not run, 2 not run

| Row | Status | Basis |
| --- | --- | --- |
| Inputs | PASS | netlist `045508fa…`, allocation `8c1bee03…`, lock `297300b0…5b88dbe8` unchanged; 178 rule-copy hashes match; no change outside the study folder |
| Placement | PASS | 0 of 1,004 moved, rotated or flipped |
| Keep-outs | PASS | 53.55 mm² trim, 57.72 mm² replacement, 44 neck-down areas removed, `items_not_allowed` 0 |
| Rule file | PASS | byte-equal in every copy |
| Prepared board | PASS | 0/0 at the end of stage 1 and of stage 2 |
| Critical nets, stage 2 | FAIL | M2 48 of 56 |
| Critical nets, final | FAIL | 112 of 182 open (no session) |
| Critical copper preserved | NOT RUN | no import or finishing; 4,945 of 4,945 unchanged on the prepared board |
| FH12 escapes | PASS | 280 of 280; 0 FH12 clearance items |
| Planes | PASS | AGND and +12V one area each; −12V fill 2 islands listed |
| Mounting pads | PASS | 14 of 14 on AGND and connected |
| DRC, new copper | PASS | 0 forbidden-type items |
| Parity, final | PASS | exactly 14 mounting-pad items |
| Completion | FAIL | 1,007 open edges, cause: time limit |
| Figures | PASS | 0 segments under 0.20 mm; attempt figures above |
| Reproducibility | PASS, router part NOT RUN | stages 1 and 2 and steps 6 and 7 byte-identical on a second run; no session file to replay |
| Exit | FAIL | failed rows other than Completion: both critical-net rows |
| Durable copy | written after this README; hash list `SHA256SUMS` in the durable folder |

NOT RUN, as the brief lists, with the reason that applies here:
- Electrical checks of the routed copper (current, voltage drop, returns, crosstalk, stability).
- Plane and stitching review beyond the island count.
- The fabricator's review, the 0.20 mm mask web and solder bridging at the FH12 lands.
- The variant-source mounting-pad assignment (248 pads) and neck-down routing.
- #59 output-protection geometry and qualified "M1 by via" sites.
- Physical fit and any first article; JL, K, P and EL routing.
- Additionally: SES import, finishing and their replay, because no session file exists.

## What the JL, K, P and EL briefs should change

1. **Budget the router for fanout, or pre-fan.** On JR, Freerouting spent 3,618 s on fanout pass 1 alone, for
   2,212 SMD pins at 2 threads. It never reached a routing pass in 3,600 or 7,200 s. Each brief should either:
   - allow `--no-fanout`, with study-made fanout vias for every SMD pin as a stage 2 class; or
   - allow T above 7,200 s.

   It should also allow attempt 3 to change something that acts on fanout, not only `--max-passes`.
2. **Use exact-geometry short paths for pad-level classes.** The grid router's raster margins failed 94 of 194
   bypass links at 0.3 and 0.45 mm supply pins. Exact candidates (single bend, then two-bend detours) linked
   193 of 194 at 0.4 mm. Name this order in the brief, with the grid router as fallback.
3. **Clear FH12 escapes at the class clearance, not a uniform 0.25 mm.** One AGND land (J701301 land 2) escaped
   only once the Default clearance of 0.20 mm was used against signal pads. Two AGND lands needed an inward
   signal neighbour to bend away. State the bend-away rule.
4. **Reserve a via at each FH12 stub end before inner routing of long link nets.** The 16 reference nets run
   from an FH12 land to an IC about 90 mm away. One failed until every stub end got its own via, kept in its own
   0.5 mm lane, before any grid route.
5. **Limit the M2 single-face rule, or allow a via pair.** 8 of 56 nodes have pads up to 36 mm apart (U8418's
   nodes reach D8424 to D8438). After escapes, M1 and rails, one face cannot hold them. Either limit M2 to pads
   within a stated distance or allow two vias.
6. **Define "crossing" for stacked parts.** U8402.11 sits over D4120.1 and U7309.4 over R7326.2 on the other
   face, so a rail track cannot avoid an inverting-node pad in plan view. Either:
   - state the exemption (the rail pad's own area); or
   - keep rail pins and inverting-node pads from stacking.
7. **Allow a via in a fenced power test-point pad.** TP990013 (+12V), TP990015 (−12V) and TP990017 (+5V) are
   4 × 4 mm pads inside closed keep-out rings on F.Cu and B.Cu. The only way to a plane or a track is a via in
   the pad.
8. **Add NPTH image keep-outs to the allowed DSN set.** The DSN carries the four NPTH mounting holes as
   footprint-image keep-outs. Name them in the allowed set so the keep-out check does not need an exception.
9. **Count the −12V In3 fill islands after the rails and M2 classes.** Inner signal routing on In3 left a
   14 mm² −12V island at JR [317.25, 146.29, 319.65, 153.11] and one −12V open edge.
10. **Fix the router guard and run cap.** `route.sh` expects `$HOME/.codex/scripts/heavy-guard.sh`, and the
    guard's default run cap (1,800 s) is below T. Name the guard path, and pass `HEAVY_GUARD_MAX_RUN` above T.
