# JR pilot 6: neck-down and a swap pass on eight layers (DS-317)

Status: Revision 1, no brief review; a result review follows the run. Limits ASSUMED. Nothing adopted; #318
stays HOLD. Every schematic and PCB here is an unvalidated draft. A routed pilot is not order-ready and is never
described as such. The eight-layer copy is still a scratch study board; the board definition changes under a
separate brief.

## Principle

Pilot 5 (`scripts/stack/studies/jr_pilot5/`, 05c390d9) left 304 edges open on eight layers, nearly all on
signal nets: pins with no via site and connections with no channel. Pilot 6 adds the two tools a designer would
reach for next. The board's own neck-down areas at IC pin rows are kept and used. Failed connections get a
swap pass that lifts one later connection and keeps the swap only if both complete. No part moves, no via size
changes, no rule file changes. The two additions are measured apart.

## Base

| Input | Pin |
| --- | --- |
| JR board, mounting pads on AGND | `/mnt/project-files/osc-fh12-variant/mount-agnd/boards/mnta-osc-jack-right/`, by its lines in `mount-agnd-boards.sha256` (board `f739e8ac…`) |
| JR rule and project files, netlist | as pilot 3's `stage0.json`; the rule file carries the rules "neck-down clearance" and "neck-down track width" |
| Neck-down areas | the 44 areas `pcbgen:osc-jack-right:neckdown` of the base board, from `design/partition/neckdown-areas.json`, read only |
| Board definition | `design/boards/osc-jack-right.json`, read only |
| Pilot 5 scripts and records | `scripts/stack/studies/jr_pilot5/` at the commit holding its record fixes; durable `/mnt/project-files/osc-fh12-variant/jr-pilot5/` with its hash list |
| Lock | `design/grid/placements.lock.json`, SHA-256 `297300b0…8dbe8` |

Work copies: `.circuit-cache/jr-pilot6-base/` (seeded, checked, never written), `jr-pilot6-prep/`,
`jr-pilot6-8l/`, `jr-pilot6-r<n>/` (replays). Output: `scripts/stack/studies/jr_pilot6/`.

Pilot 5's scripts are copied into the output folder with paths by argument and the guard prefix
`.circuit-cache/jr-pilot6-`. No pilot 6 script reads another study's cache folder. The diff against pilot 5 is
recorded, and every change beyond paths and the terms of this brief is listed. `scripts/pcbgen/` is not
edited; a changed copy of a router module, if one is needed, lives in the study folder and its diff is recorded.

## Start

- `bash scripts/checks/regen-all.sh`; any tracked regeneration is committed first, and the start commit is
  recorded after it. No other task in this worktree runs it at the same time.
- `pnpm circuit:check` before and after.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip. If the Docker
  daemon is down, it is restarted and the step starts again in fresh folders; no partial output is reused.
- No Freerouting run. Heavy runs go through `$HOME/.claude/scripts/heavy-guard.sh`, with `HEAVY_GUARD_MAX_RUN`
  set to the step's limit plus 3,600 s.
- `git add` by path only, under `scripts/stack/studies/jr_pilot6/`.
- Do not edit `design/`, `boards/`, the variant source, any generator or another study folder.
- No script reads another worktree's cache by path. Pictures are `.svgz`. No package is installed.

## Stage 1, preparation with the neck-down areas kept

Pilot 2's preparation runs as before, except that the 44 neck-down areas are not removed. The stage 1 board
must differ from `aaea92b8…` only by those 44 areas; the difference is shown item by item. The rule file stays
byte-equal to the rule copy. 0 parity and 0 error-severity items.

The 8L starting copy is made by pilot 4's corrected transform from this stage 1 board. Against pilot 5's 8L
starting copy it must differ only by the 44 areas. Before routing: 0 parity, 0 error-severity items, the three
planes one area each.

## Stage 2, classes 1 to 9 with neck-down

Terms are pilot 5's on the 8L branch, with the exact-clearance check on router paths, plus:

- **Neck-down term.** Inside a neck-down area, a Default-class track may be 0.15 mm wide and 0.15 mm from other
  Default-class copper. Rails and Ground nets keep their class width and clearance everywhere. Outside the
  areas nothing changes. A track changes width only at an area's edge or inside it.
- **Classes 1 to 5** do not use the term. Their copper is expected to equal pilot 5's item for item; every
  difference is listed with its cause.
- **Class 6, a signal pin.** After the existing reaches fail, a pin inside a neck-down area may take a 0.15 mm
  stub to the class via under the term, same reaches. The record gives the pins sited this way.
- **Classes 7 and 9.** A connection that fails under the normal terms is tried again under the neck-down term.
  The record marks each connection completed this way, with the length routed at 0.15 mm.
- How the router honours the term is the executor's choice and is described in the README. If the study cannot
  route under two rule sets without editing `scripts/pcbgen/`, the term is recorded as NOT RUN with the reason,
  the run goes on, and stage 2b still runs.

After every class: DRC 0 parity and 0 error-severity items with the rule file's neck-down rules active;
earlier copper unchanged; plane areas recorded. The board after class 9 is hashed and its open edges are
sorted as in pilot 5. This is the neck-down result.

## Stage 2b, swap pass

On the board after class 9.

- **Queue.** The open edges, shortest first, ties by net name. Edges of an inverting node come first.
- **Liftable copper.** Whole connections made in classes 7 and 9 on Default-class nets, as their class records
  list them. Copper of classes 1 to 6 and 8, planes, fills and every Rails or Ground net are never lifted.
- **Candidates.** For an open edge: the liftable connections with copper inside the edge's bounding box grown
  by 5.0 mm (ASSUMED), nearest first, at most 6 (ASSUMED).
- **Trial.** With one candidate's copper absent, route the open edge under the terms of class 9. If it
  completes, route the lifted connection again with the new copper present.
- **Keep.** The swap is kept only if both complete. Otherwise the board is restored exactly and the next
  candidate is tried. A connection is lifted at most twice in the whole pass.
- **Budget.** 200,000 expansions per routing call; one pass over the queue, then a second pass over the edges
  still open if the first pass kept at least one swap; no third pass. A safety stop sits at 14,400 s of process
  time; at the stop the kept swaps stand and the index is recorded.

Every kept swap is recorded: the edge, the lifted connection, and the old and new lengths and vias of both.
After the pass: DRC 0 parity and 0 error-severity items, copper of classes 1 to 6 and 8 unchanged, and the
open-edge count must not exceed the count before the pass.

## Stage 3

Final refill and DRC (`kicad-cli pcb drc --schematic-parity --refill-zones --format json --severity-all` through
`scripts/kicad/run.sh`, with the complete native ratsnest). `finish_routes.py` is not run. Open edges are sorted
"no via site", "no channel" or "other", per region and per 5 mm cell, with copper use per signal layer and one
picture. Unsited pins get their main cause in the relief analysis's table form.

## Acceptance

| Row | Term |
| --- | --- |
| Inputs | every base equal to its pin before and after; lock byte-equal; from the start commit, `git status` shows changes only under `scripts/stack/studies/jr_pilot6/` |
| Scripts | the diff of the copied scripts against pilot 5 is recorded; changes beyond paths and terms are listed; any copied router module is named with its diff |
| Placement | 0 footprints moved, rotated or flipped |
| Preparation | stage 1 board and 8L starting copy differ from pilot 5's only by the 44 areas; rule file byte-equal; 0 parity and 0 error-severity items |
| Classes 1 to 5 | copper compared with pilot 5's 8L records, equality expected, differences listed with cause |
| Neck-down | pins sited and connections completed under the term; total length at 0.15 mm; 0 segments under 0.15 mm; 0 segments under 0.20 mm outside a neck-down area; 0 Rails or Ground segments under class width apart from pilot 5's necked stubs |
| Classes 6 to 9 | per class: given, completed, open by cause, process time; fan-out by rung; M2 nodes of 56; link connections of 182; DRC 0 and 0 and earlier copper unchanged after each class |
| Swap pass | edges tried, trials, swaps kept, connections gained, process time; open edges after not above before; DRC 0 and 0; copper of classes 1 to 6 and 8 unchanged |
| Completion | open edges of the complete native ratsnest after class 9 and after the swap pass. Target 0. Each open edge listed with nets, place, cause and sort |
| −12V and planes | −12V and +12V planes one area each; pins with no tap listed; 0 signal tracks on plane layers |
| DRC, new copper | 0 `clearance`, `shorting_items`, `track_width`, `hole_clearance`, `copper_edge_clearance` and `items_not_allowed` items; other types listed with a cause; capped counts named |
| Parity | 0 |
| Comparison | one table, refilled basis: pilot 5 8L, pilot 6 after class 9, pilot 6 final: open edges and their sort, unsited pins by class, M2 nodes, link connections, vias, track length by layer, peak and mean copper use, process and wall time |
| Reproducibility | a second run of class 6 from the board after class 5, and of the swap pass from the board after class 9, is byte-identical (DS-287 terms for DRC). A full second run is not required |
| Requests | the edges still open with cause and region; the pins still unsited with cause; which shifts of the relief analysis bear on them; node pads over 10 mm |
| Exit | non-zero on a STOP or a failed Inputs, Placement, Preparation, Swap pass or Parity row. Open edges at the end are a result |
| Durable copy | the boards after class 5, class 6, class 9 and the swap pass, per-class proposals and records, the swap record, logs and reports under `/mnt/project-files/osc-fh12-variant/jr-pilot6/` with a hash list |

Output: `scripts/stack/studies/jr_pilot6/` with `stage0.json`, `prep.json`, `route-8l.json`, `fanout-8l.json`,
`swaps.json`, `open-edges-after-9.json`, `open-edges-final.json`, `copper-use.json`, `result.json`, pictures per
copper layer, and a README whose headings state the results. The README ends with "What neck-down gained, what
the swap pass gained, and what is still open", from the comparison table, with no recommendation.

## STOPs

Return to the design authority with figures.

- A base differs from its pin; the stage 1 board or the 8L starting copy differs from pilot 5's by more than
  the 44 areas.
- A class or the swap pass ends with a DRC error-severity item or a parity item. Give the items, the rule and
  the measured values; do not remove them to pass.
- The swap pass changes copper of classes 1 to 6 or 8, or ends with more open edges than it began with.
- FH12 escapes or bypass (M1) cannot be completed.
- A signal would need copper on a plane layer.
- A term of this brief, other than the neck-down term, cannot be applied without changing its meaning.
- Any lock byte change; a tracked file outside the study folder changes; the oracle is missing.

Not a STOP: the neck-down term recorded as NOT RUN with its reason; no swap kept; a pin with no site; open
edges at the end; the safety stop.

## NOT RUN, to be listed in the result

- Any electrical check: current in 0.15 mm tracks, crosstalk at 0.15 mm spacing, return paths, stability.
- The fabricator's review of 0.15 mm track and spacing at 2 oz; the capture's minimum is 0.15 mm, so the margin
  is zero.
- A smaller signal via and the via annular ring at 2 oz; via in the pad for signal pins.
- Part shifts from the relief analysis; any placement change.
- The eight-layer stackup itself: thicknesses, via aspect ratio, cost, supply at 2 oz. No quote is requested.
- The 0.20 mm mask web at the FH12 lands; solder bridging.
- Freerouting; finishing by `finish_routes.py`.
- #59 output-protection geometry; qualified "M1 by via" sites.
- Physical fit and any first article.
- JL, K, P and EL routing.

## Revision log

- Revision 1: first brief, DS-317, after JR pilot 5 and the owner's choice of eight layers (DS-316).
