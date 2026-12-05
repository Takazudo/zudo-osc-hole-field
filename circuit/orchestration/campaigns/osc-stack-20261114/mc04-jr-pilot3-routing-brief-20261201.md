# JR pilot 3: does the corrected method finish the board (DS-312)

Status: Revision 1, no brief review; a result review follows the run. Limits ASSUMED. Nothing adopted; #318
stays HOLD. Every schematic and PCB here is an unvalidated draft. A routed pilot is not order-ready and is never
described as such.

## Principle

Pilot 2 (`scripts/stack/studies/jr_pilot2/`, 605351c0) left 458 edges open with the study router. The via-site
census (26ceffbe) showed that bare JR has a via site for most pins, so much of that loss came from the order of
the classes. Pilot 3 keeps pilot 2's base and terms and changes the order: sensitive nodes first, local
connections on their face, fan-out part by part, link nets on four layers. One branch, no Freerouting. No part
moves. Every compromise is reported. The run must end by saying, for each open edge, whether a via site or a
channel was missing.

## Base

| Input | Pin |
| --- | --- |
| JR board, mounting pads on AGND | `/mnt/project-files/osc-fh12-variant/mount-agnd/boards/mnta-osc-jack-right/`, by its lines in `mount-agnd-boards.sha256` (board `f739e8ac…`) |
| JR rule and project files | that copy's `.kicad_dru` and `.kicad_pro` |
| JR netlist | exported from that copy's schematic through the oracle; without its date line it must equal pilot 2's `stage0.json` |
| Allocation | `link-net-allocation-candidate.json`, SHA-256 `8c1bee03…` |
| Board definition | `design/boards/osc-jack-right.json`, read only |
| Pilot 2 scripts and records | `scripts/stack/studies/jr_pilot2/` at 605351c0: `stage0.json`, `prep.json`, `critical.json`, `prefan.json`, `branch-b.json`, `result.json` |
| Census record | `scripts/stack/studies/via_site_census/census.json` at 26ceffbe |
| Lock | `design/grid/placements.lock.json`, SHA-256 `297300b0…8dbe8` |

Work copies: `.circuit-cache/jr-pilot3-base/` (seeded, checked, never written), `jr-pilot3-prep/`,
`jr-pilot3-route/`, `jr-pilot3-r<n>/` (replays). Output: `scripts/stack/studies/jr_pilot3/`.

Pilot 2's scripts are copied into the output folder with paths by argument and the guard prefix
`.circuit-cache/jr-pilot3-`. No pilot 3 script reads a `jr-pilot-*`, `jr-pilot2-*` or `fh12s3r-*` cache folder.
The diff against 605351c0 is recorded, and every change beyond paths and the terms of this brief is listed.

## Start

- `bash scripts/checks/regen-all.sh`; any tracked regeneration is committed first, and the start commit is
  recorded after it. No other task in this worktree runs it at the same time.
- `pnpm circuit:check` before and after.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip.
- No Freerouting run. Heavy runs go through `$HOME/.claude/scripts/heavy-guard.sh`, with `HEAVY_GUARD_MAX_RUN`
  set to the step's limit plus 3,600 s. Queue waits are recorded apart from run time.
- `git add` by path only, under `scripts/stack/studies/jr_pilot3/`.
- Do not edit `design/`, `boards/`, the variant source, any generator or another study folder.
- No script reads another worktree's cache by path. Pictures are `.svgz`. No package is installed.

## Stage 0 and stage 1, as pilot 2

- Stage 0: the base and netlist checks of the table. The 14 known `items_not_allowed` items of the base
  (J701701, J701901, J701801 against BCu-31, 19 and 1) are the allowance, and nothing else.
- Stage 1: pilot 2's preparation, unchanged. The stage 1 board must equal the hash in pilot 2's `prep.json`
  (`aaea92b8…`), with 0 parity and 0 error-severity items.

## Stage 2, nine classes

Exact single-bend and two-bend candidates are tried first; the grid router is the fallback. Every clearance check
adds 0.01 mm. The search budget is 200,000 grid expansions per connection (ASSUMED); no decision reads a clock.

| Order | Class | Terms |
| --- | --- | --- |
| 1 | FH12 escapes | as pilot 2, with its recorded choices; expected equal to pilot 2's copper |
| 2 | Bypass (M1) | as pilot 2; expected equal |
| 3 | Inverting nodes (M2) | rungs 1 to 3 below; no rung 4 |
| 4 | Jack and pot nets (M3) | as pilot 2 |
| 5 | Local connections | below |
| 6 | Fan-out | below |
| 7 | Link nets | below |
| 8 | Rail distribution | below |
| 9 | Remainder | below |

- **Inverting nodes.** Distance is plan distance from pad centre to the inverting-input pin centre. Rung 1: a
  pad within 5.0 mm on the pin's face joins on that face with no via. Rung 2: a pad within 5.0 mm on the
  opposite face takes one via. Rung 3: a pad beyond 5.0 mm, or a nearer pad with no path under rung 1 or 2, may
  use one via pair with its inner track on In2.Cu or In3.Cu. Per pad: rung, length, vias, layers. A node left
  open goes to class 9. Every node with a pad over 10 mm from its pin is listed as a placement request.
- **Local connections.** Every open edge whose two ends are SMD pads on the same face, at most 5.0 mm apart
  (ASSUMED), on a net outside classes 1 to 4 and outside +12V, −12V and AGND: joined on that face with no via.
  Shortest first, ties by net name. An edge with no path on its face stays for class 6.
- **Fan-out.** Parts in `regions` file order, then by reference; nets in no region last. For each part, every
  SMD pin that still ends an open edge is handled before the next part: a +12V, −12V or AGND pin gets a stub
  and class via to In4.Cu, the In3.Cu fill or In1.Cu; any other pin gets a stub-end via. The reach is tried at
  1.0, then 2.0, then 3.0 mm from the pad edge (ASSUMED). A −12V via that would land outside the fill is not
  placed. A one-pad part tries eight directions at 45 degree steps, in a fixed order. The via is clear of every
  keep-out, pad, FH12 land row and remaining output-protection keep-out. A via in the pad is allowed for
  TP990013, TP990015 and TP990017 only (`load_terminal_transfer`, #38; NOT RUN #65). Rail stubs keep clear of
  inverting-node copper in plan view outside the rail pad's own area grown by 0.25 mm. A pin with no site is
  listed with the reason and its reach; it is not forced.
- **Link nets.** From the stub-end vias to their parts on F.Cu, In2.Cu, In3.Cu and B.Cu, with In2.Cu tried
  first. Shortest first, ties by net name.
- **Rail distribution.** +5V, the 16 reference nets, the −12V edge and any rail edge left by class 6. A track
  keeps clear of inverting-node copper in plan view, except inside the rail pad's own area grown by 0.25 mm and
  at a crossing on another layer at 60 to 90 degrees. Each crossing is listed.
- **Remainder.** All other open edges, by `regions` instance in file order and then the rest, shortest first.
  Nodes and rail edges left open by their classes are routed here with no rung limit and no plan keep-out, and
  reported apart with the rail tracks they cross. After the class, one retry of every connection that ended on
  "budget", at 1,000,000 expansions.

After every class:
- the DRC shows 0 parity items and 0 error-severity rule items;
- every item of the earlier classes is present and unchanged;
- the −12V islands on In3.Cu are counted, and an island that holds a −12V item is joined to the main fill by a
  Rails-class track or a via pair, recorded with its bounds;
- the main −12V fill area is recorded.

An incomplete class 3 to 9 is a result and the run continues. A safety stop sits at 14,400 s of router process
time; at the stop the completed connections are applied, the index is recorded and the rest are open.

## Stage 3, final checks and the sort of open edges

Final refill and DRC (`kicad-cli pcb drc --schematic-parity --refill-zones --format json --severity-all` through
`scripts/kicad/run.sh`, with the complete native ratsnest). `finish_routes.py` is not run; dangling items are
counted.

Each open edge is sorted by its ends:
- **no via site**: at least one end is an SMD pin with no track and no via;
- **no channel**: both ends are fanned or routed, and the router found no path (cause no channel, no layer,
  rule or budget);
- **other**, with the cause.

The sort is given per region and per 5 mm cell, with one picture. Copper use per signal layer is given per
5 mm cell as track and via area over cell area.

## Acceptance

| Row | Term |
| --- | --- |
| Inputs | every base equal to its pin before and after; lock byte-equal; from the start commit, `git status` shows changes only under `scripts/stack/studies/jr_pilot3/` |
| Scripts | the diff of the copied scripts against 605351c0 is recorded; changes beyond paths and terms are listed |
| Placement | 0 footprints moved, rotated or flipped |
| Preparation | stage 1 board equal to `aaea92b8…`; 0 parity and 0 error-severity items |
| Classes 1 and 2 | escapes 280 of 280; link stub-end vias 118; M1 194 of 194; compared with pilot 2's `critical.json`, equality expected, differences listed with cause |
| Classes 3 to 9 | per class: connections given, completed, open by cause, process time; M2 nodes complete of 56 with the rung per pad; M3 of 5; fan-out pins sited of the set, per reach; crossings listed; DRC 0 and 0 and earlier copper unchanged after each class |
| Completion | open edges of the complete native ratsnest on the final board. Target 0. Each open edge listed with nets, place, cause and its sort |
| Critical nets | each critical net complete or listed, by class |
| Planes | 0 signal tracks on In1.Cu and In4.Cu; `agnd_plane` and `+12V_plane` one area each; −12V fill area after each class; no island holding an unjoined −12V item at the end |
| DRC, new copper | 0 `clearance`, `shorting_items`, `track_width`, `hole_clearance`, `copper_edge_clearance` and `items_not_allowed` items; other types listed with a cause; capped counts named |
| Parity | 0 |
| Against pilot 2 | M2 nodes against 49 and 53 of 56; fan-out against 949 of 1,395; link connections against 45 of 177; open edges against 458; −12V fill against 6,778 mm²; vias and track length by layer. Stated on the refilled basis |
| Method | router process time and wall time; seconds per completed connection on the refilled and the as-saved basis, each from the stage 1 board's open edges; the K estimate on each basis, linear, ASSUMED |
| Reproducibility | a second run of stages 1 to 3 is byte-identical (DS-287 terms for DRC). If the first run's router process time exceeds 7,200 s, the second run covers classes 1 to 7 and the result says so |
| Requests | placement requests with their source: node pads over 10 mm, nodes left for class 9, stacked pairs at pins with no site, pins with no site at 3.0 mm, open edges sorted "no via site" |
| Exit | non-zero on a STOP or a failed Inputs, Placement, Preparation, Classes 1 and 2 or Parity row. An incomplete class is a result |
| Durable copy | final board, per-class proposals and records, logs and reports under `/mnt/project-files/osc-fh12-variant/jr-pilot3/` with a hash list |

Output: `scripts/stack/studies/jr_pilot3/` with `stage0.json`, `prep.json`, `route.json` (per class),
`open-edges.json`, `result.json`, pictures per copper layer and the open-edge picture, and a README whose
headings state the results. The README ends with "What kept the board from finishing": the counts of the sort,
the worst regions and cells, and no proposal.

## STOPs

Return to the design authority with figures.

- A base differs from its pin, or the stage 1 board differs from `aaea92b8…`.
- FH12 escapes or bypass (M1) cannot be completed.
- A class ends with a DRC error-severity item or a parity item, or changes earlier copper.
- A signal would need copper on In1.Cu or In4.Cu.
- A term of this brief cannot be applied without changing its meaning. Say which.
- Any lock byte change; a tracked file outside the study folder changes; the oracle is missing.

Not a STOP: a node, rail edge or link net left open; a pin with no site; a connection that exhausts its budget;
the safety stop; open edges at the end.

## NOT RUN, to be listed in the result

- Any electrical check of the routed copper: current, voltage drop, return paths, crosstalk, stability,
  including vias on inverting nodes, crossings over them and link nets on the outer layers.
- Plane and stitching review beyond the island and area figures.
- The fabricator's review; the 0.20 mm mask web at the FH12 lands; solder bridging.
- Via-in-pad qualification at TP990013, TP990015 and TP990017.
- Freerouting; neck-down routing; finishing by `finish_routes.py`.
- Placement changes on JR: requests only.
- #59 output-protection geometry; qualified "M1 by via" sites.
- Physical fit and any first article.
- JL, K, P and EL routing.

## Revision log

- Revision 1: first brief, DS-312, after JR pilot 2 (DS-311) and the via-site census.
