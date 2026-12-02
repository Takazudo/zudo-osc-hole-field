# JR pilot 4: six layers with routed −12V against eight layers (DS-313)

Status: Revision 1, no brief review; a result review follows the run. Limits ASSUMED. Nothing adopted; #318
stays HOLD. Every schematic and PCB here is an unvalidated draft. A routed pilot is not order-ready and is never
described as such. The eight-layer copy is a scratch study board; it is not a proposal and changes no board
definition.

## Principle

Pilot 3 (`scripts/stack/studies/jr_pilot3/`, ab15af28) left 392 edges open and showed that the −12V fill on
In3.Cu does not survive signal routing. Pilot 4 keeps pilot 3's placement, base, classes and router and changes
one thing per branch: how −12V is delivered and how many signal layers exist. Its figures go to the owner with
the stackup question. No part moves. Every compromise is reported.

## Base

| Input | Pin |
| --- | --- |
| JR board, mounting pads on AGND | `/mnt/project-files/osc-fh12-variant/mount-agnd/boards/mnta-osc-jack-right/`, by its lines in `mount-agnd-boards.sha256` (board `f739e8ac…`) |
| JR rule and project files, netlist | as pilot 3's `stage0.json` |
| Board definition | `design/boards/osc-jack-right.json`, read only |
| Pilot 3 scripts and records | `scripts/stack/studies/jr_pilot3/` at ab15af28: `route.json`, `open-edges.json`, `copper-use.json`, `result.json`; durable `/mnt/project-files/osc-fh12-variant/jr-pilot3/` with its hash list |
| Lock | `design/grid/placements.lock.json`, SHA-256 `297300b0…8dbe8` |

Work copies: `.circuit-cache/jr-pilot4-base/` (seeded, checked, never written), `jr-pilot4-prep/`,
`jr-pilot4-6l/`, `jr-pilot4-8l/`, `jr-pilot4-r<n>/` (replays). Output: `scripts/stack/studies/jr_pilot4/`.

Pilot 3's scripts are copied into the output folder with paths by argument and the guard prefix
`.circuit-cache/jr-pilot4-`. No pilot 4 script reads another pilot's cache folder. The diff against ab15af28 is
recorded, and every change beyond paths and the terms of this brief is listed.

## Start

- `bash scripts/checks/regen-all.sh`; any tracked regeneration is committed first, and the start commit is
  recorded after it. No other task in this worktree runs it at the same time.
- `pnpm circuit:check` before and after.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip. If the Docker
  daemon is down, it is restarted and the step starts again in fresh folders; no partial output is reused.
- No Freerouting run. Heavy runs go through `$HOME/.claude/scripts/heavy-guard.sh`, with `HEAVY_GUARD_MAX_RUN`
  set to the step's limit plus 3,600 s. The two branches do not run at the same time.
- `git add` by path only, under `scripts/stack/studies/jr_pilot4/`.
- Do not edit `design/`, `boards/`, the variant source, any generator or another study folder.
- No script reads another worktree's cache by path. Pictures are `.svgz`. No package is installed.

## Stage 0 and stage 1, as pilot 3

The base and netlist checks; the 14 known `items_not_allowed` base items are the allowance. The stage 1 board
must equal `aaea92b8…`, with 0 parity and 0 error-severity items. Both branches start from it.

## Terms common to both branches

The nine classes, their order and their terms are those of pilot 3's brief, Revision 1, with the fixed
`s2_netroute.py` (clearance from the net class plus 0.01 mm). Changes:

- **Link nets (class 7).** The search budget is 1,000,000 expansions (ASSUMED). Other classes keep 200,000.
- **Via-in-pad count (after class 6).** For each pin that found no site, test whether a class via centred in
  its pad would be legal on every layer under the same clearances. Count and list; place nothing. The three
  terminals TP990013, TP990015 and TP990017 keep their placed vias as before.
- **Checks after every class**, as pilot 3: DRC 0 parity and 0 error-severity items; earlier copper unchanged;
  plane and fill areas recorded.

An incomplete class 3 to 9 is a result and the run continues. Each branch has a safety stop at 14,400 s of
router process time.

## Branch 6L: six layers, −12V routed as tracks

On `.circuit-cache/jr-pilot4-6l/`.

- Classes 1 to 6 run unchanged. The board after class 6 must equal pilot 3's board after class 6, by the hash in
  pilot 3's durable list.
- Class 7 runs with the new budget.
- **Class 8.** −12V is routed as a net: every −12V via and pad is joined by Rails-class tracks on F.Cu, In2.Cu,
  In3.Cu or B.Cu into one tree, with the In3.Cu fill ignored as a connection. −12V goes first in the class,
  shortest connection first, then +5V and the references as before.
- The In3.Cu fill stays on the board and is reported, but nothing depends on it. No island join is run.
- −12V completion is counted on a ratsnest with the In3.Cu fill removed.

## Branch 8L: scratch eight-layer copy

On `.circuit-cache/jr-pilot4-8l/`, made from the stage 1 board by a script of this study.

| Layer | Role in the scratch copy |
| --- | --- |
| F.Cu | signals, local AGND fill, as now |
| In1.Cu | AGND plane, as now |
| In2.Cu | signals |
| In3.Cu | signals; the −12V fill is removed |
| In4.Cu | −12V plane, new, on the outline of the +12V plane area |
| In5.Cu | +12V plane, moved from In4.Cu |
| In6.Cu | signals, new |
| B.Cu | signals, local AGND fill, as now |

- The script adds the two copper layers, moves and adds the plane areas, and puts no-signal areas on In1.Cu,
  In4.Cu and In5.Cu. It changes no footprint, pad, net, rule file or outline. Dielectric thicknesses are not
  modelled; the record says so.
- Before any routing: 0 parity items, 0 error-severity items, 0 footprints changed against the stage 1 board,
  and the three planes one area each after a refill.
- Classes 1 to 9 run with these changes only: a −12V pin's via lands in the In4.Cu plane and a +12V pin's in
  In5.Cu; link nets try In2.Cu, then In3.Cu, then In6.Cu, then the outer layers; classes 8 and 9 may use
  In6.Cu; rung 3 of the inverting nodes may use In2.Cu, In3.Cu or In6.Cu.
- No island join is needed; plane areas and island counts are still recorded after every class.

## Stage 3, per branch

Final refill and DRC (`kicad-cli pcb drc --schematic-parity --refill-zones --format json --severity-all` through
`scripts/kicad/run.sh`, with the complete native ratsnest). `finish_routes.py` is not run. Open edges are sorted
"no via site", "no channel" or "other" as in pilot 3, per region and per 5 mm cell, with copper use per signal
layer and one picture.

## Acceptance

| Row | Term |
| --- | --- |
| Inputs | every base equal to its pin before and after; lock byte-equal; from the start commit, `git status` shows changes only under `scripts/stack/studies/jr_pilot4/` |
| Scripts | the diff of the copied scripts against ab15af28 is recorded; changes beyond paths and terms are listed; the 8L transform is described step by step |
| Placement | 0 footprints moved, rotated or flipped on either branch |
| Preparation | stage 1 board equal to `aaea92b8…`; 0 parity and 0 error-severity items |
| 6L equality | board after class 6 equal to pilot 3's |
| 8L copy | layer table as above; planes one area each; 0 parity; 0 error-severity items; no footprint, pad, net or rule change |
| Classes, per branch | per class: connections given, completed, open by cause, process time; escapes 280 of 280; M1 194 of 194; M2 nodes of 56 with rung per pad; fan-out pins sited of the set; link connections of the set; DRC 0 and 0 and earlier copper unchanged after each class |
| −12V, per branch | 6L: −12V edges open on the ratsnest without the In3.Cu fill, target 0, with track length and vias used. 8L: −12V plane one area, pins with no tap listed |
| Completion, per branch | open edges of the complete native ratsnest. Target 0. Each open edge listed with nets, place, cause and sort |
| Via in pad, per branch | pins with no site; of those, pins a pad-centred via would serve; of the "no via site" edges, how many both ends would then reach |
| Planes | 0 signal tracks on plane layers; plane and fill areas after each class |
| DRC, new copper | per branch: 0 `clearance`, `shorting_items`, `track_width`, `hole_clearance`, `copper_edge_clearance` and `items_not_allowed` items; other types listed with a cause; capped counts named |
| Parity | 0 on both branches |
| Comparison | one table: pilot 3, 6L and 8L, on the refilled basis: open edges and their sort, M2 nodes, link connections, fan-out pins, vias, track length by layer, peak and mean copper use by layer, router process time and wall time |
| Reproducibility | a second run of the 8L transform and of classes 1 to 6 on 8L is byte-identical (DS-287 terms for DRC). The 6L equality row stands for 6L. A full second run of either branch is not required |
| Requests | per branch: node pads over 10 mm, pins with no site, regions holding the open edges |
| Exit | non-zero on a STOP or a failed Inputs, Placement, Preparation, 6L equality, 8L copy or Parity row. An incomplete branch is a result |
| Durable copy | both final boards, the 8L starting copy, per-class proposals and records, logs and reports under `/mnt/project-files/osc-fh12-variant/jr-pilot4/` with a hash list |

Output: `scripts/stack/studies/jr_pilot4/` with `stage0.json`, `prep.json`, `route-6l.json`, `route-8l.json`,
`open-edges-6l.json`, `open-edges-8l.json`, `copper-use-6l.json`, `copper-use-8l.json`, `result.json`, pictures
per copper layer and branch, and a README whose headings state the results. The README ends with "What each
stackup left open", from the comparison table, and makes no recommendation and no cost statement.

## STOPs

Return to the design authority with figures.

- A base differs from its pin, or the stage 1 board differs from `aaea92b8…`.
- The 6L board after class 6 differs from pilot 3's.
- The 8L copy cannot be made without changing a footprint, pad, net, rule file or outline, or it shows a parity
  or error-severity item before routing.
- FH12 escapes or bypass (M1) cannot be completed on a branch.
- A class ends with a DRC error-severity item or a parity item, or changes earlier copper.
- A signal would need copper on a plane layer.
- A term of this brief cannot be applied without changing its meaning. Say which.
- Any lock byte change; a tracked file outside the study folder changes; the oracle is missing.

Not a STOP: a node, rail edge or link net left open; a pin with no site; a connection that exhausts its budget;
the safety stop; open edges at the end; one branch failing while the other can still run.

## NOT RUN, to be listed in the result

- Any electrical check of the routed copper: current and voltage drop of −12V on tracks, return paths,
  crosstalk, stability, vias on inverting nodes.
- The eight-layer stackup itself: dielectric thicknesses, board thickness, via aspect ratio, cost, and whether
  the fabricator offers it at 2 oz. No quote is requested.
- Via-in-pad placement and its qualification; the count is geometry only.
- The fabricator's review; the 0.20 mm mask web at the FH12 lands; solder bridging.
- Freerouting; neck-down routing; finishing by `finish_routes.py`.
- Placement changes on JR: requests only.
- #59 output-protection geometry; qualified "M1 by via" sites.
- Physical fit and any first article.
- JL, K, P and EL routing.

## Revision log

- Revision 1: first brief, DS-313, after JR pilot 3.
