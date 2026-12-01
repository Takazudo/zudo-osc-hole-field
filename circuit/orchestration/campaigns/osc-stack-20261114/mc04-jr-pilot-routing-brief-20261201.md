# JR pilot routing brief, with the keep-out trim (DS-248 routing step, DS-291, DS-295), Revision 1

Status: Revision 1, for independent brief review. Limits ASSUMED. Nothing adopted; #318 stays HOLD. Every schematic
and PCB here is an unvalidated draft. A routed pilot is not order-ready and is never described as such.

## Principle

JR (`osc-jack-right`) is routed first, as a pilot, on a copy of its variant candidate. The pilot shows whether the
re-placed board routes on six layers under the project's classes and the two FH12 rules, and what the JL, K, P and
EL briefs must change. Critical nets are routed first and by a stated order, as a designer would. The router then
takes the rest. No part moves. Every compromise is reported.

## Base

| Input | Pin |
| --- | --- |
| JR stage 3 board copy | `boards.sha256` (175 entries), durable `/mnt/project-files/osc-fh12-variant/stage3/` |
| JR rule copy (`.kicad_dru` with rule 1 and rule 2) | `fh12s3r-boards.sha256` (178 entries), durable `/mnt/project-files/osc-fh12-variant/stage3-rules/` |
| Board definition | `design/boards/osc-jack-right.json`, read only |
| Variant netlist of JR and the allocation | the records named in `link-check-stage3.json` |
| Lock | `design/grid/placements.lock.json` (SHA-256 `297300b0…8dbe8`) |

All work is on new copies under `.circuit-cache/jr-pilot/`. The stage 3 copies and the rule copies are not written.

## Start

- `bash scripts/checks/regen-all.sh`, with any tracked regeneration committed before task edits. No other task in
  this worktree runs it at the same time.
- `pnpm circuit:check` before and after.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip.
- The router is the digest-pinned Freerouting image of `scripts/pcbgen/router.env`, offline, through
  `scripts/pcbgen/route.sh --board`. A missing or unpinned image is a failure.
- Heavy runs go through the machine's heavy-run guard.
- Record the start commit. `git add` by path only, under `scripts/stack/studies/jr_pilot/`.
- Do not edit `scripts/stack/studies/fh12_variant/variant.py`, `design/`, `boards/` or any generator.
- A cache export with a time stamp is hashed raw and with its date line removed.

## Stage 0, inventory, no edits

Report all of this. Stage 1 may follow at once unless an item is a STOP.

1. **Copper today.** Tracks, arcs, vias and zones on the JR copy, by layer. The unconnected count from the
   complete native ratsnest, not the capped DRC list.
2. **Layers and classes.** The stackup roles and net classes from the board definition, and what the copy's
   `.kicad_pro` holds. Any difference.
3. **Neck-down areas.** Each neck-down rule area on the copy against today's IC pin rows: which rows it covers,
   which rows have none, which areas cover no row. Say whether `neckdown_areas.py` can write areas for a board
   path and a placement other than the tracked ones.
4. **Zones.** Every zone in the board definition and on the copy: net, layers, clearance, priority.
5. **Keep-outs.** The 43 `future-output-protection` rule areas on B.Cu: area each, what they forbid, and the three
   that meet FH12 courtyards (BCu-19 with J701901, BCu-31 with J701701, BCu-1 with J701801; 21.77, 17.88 and
   14.32 mm²). Free rear area beside the remaining keep-outs, as candidate replacement rectangles with no part
   moved.
6. **FH12 on JR.** The seven connectors: reference, link, circuits, face, the nets per land from the allocation,
   the count of AGND and spare lands, and the mounting pads (14) with their nets. What the owner bundle
   `component-hirose-fh12-0-5sh` says about the mounting tabs.
7. **Critical net lists**, each as a count and a list:
   - link nets: every net on an FH12 land;
   - rails: +12V, −12V, +5V and every local reference net;
   - bypass pairs: each supply pad with its bypass rail pad, same face or opposite face ("M1 by via");
   - inverting nodes: the M2 pad sets;
   - jack and pot nets within 10 mm of their hardware pad (M3).
8. **Fixed hardware.** Every locked or through-hole pad that a critical net must reach, and the layers open to it.

## Stage 1, preparation on the copy

Each step writes a record. Nothing here moves a part.

1. **Clean base.** If stage 0 item 1 finds tracks, arcs or vias, remove them and record the counts. Zones stay.
2. **Keep-out trim.** BCu-19, BCu-31 and BCu-1 are cut back by the FH12 courtyards of J701901, J701701 and
   J701801, with no margin. The debit is 53.97 mm² of 494.28 mm². If stage 0 item 5 found at least 54 mm² of free
   rear area beside remaining keep-outs, add it as keep-out and record the allowance as whole. If not, record the
   debit against #59. The other 40 keep-outs do not change.
3. **Mounting pads.** The 14 FH12 mounting pads on JR take AGND on the board copy, unless the owner bundle says
   otherwise (then STOP). The variant source is not edited. Parity then shows these 14 pad-net items and no other.
4. **Neck-down areas.** If stage 0 item 3 shows stale areas and the generator can write for this copy, regenerate
   them into the copy and its rule file, keeping rule 1 and rule 2 as the last lines. If it cannot, route with no
   neck-down area and say so.
5. **Rules.** The rule file is: the neck-down rules, then rule 1 (two pads of one FH12, 0.20 mm), then rule 2 (FH12
   pad against track or arc, 0.20 mm). Inside a neck-down area an FH12 land against a Default track takes 0.20 mm,
   not 0.15 mm: rule 2 follows the neck-down rule and is the stricter one.

## Stage 2, critical nets, in this order

Routed by a script in the study, deterministic, with each net class checked before the next starts.

1. **FH12 escapes.** Every land leaves at a track width of 0.25 mm or less, straight for at least 0.5 mm, then to
   a via or onward. No via in a land. AGND and spare lands go to the In1 plane by the shortest via. Escapes may lie
   in the trimmed part of a keep-out only. No copper enters the remaining keep-outs.
2. **Mounting pads** to AGND, one via each or by the local fill.
3. **Bypass.** Each bypass rail pad to its supply pad on the outer layer, and each to its plane by its own via.
   For an opposite-face pair, the via sits within 2.0 mm of the supply pad; report every distance.
4. **Rails and references.** Rails by via to In4 (+12V), the In3 fill (−12V) and their tracks at the Rails class
   width. No rail track crosses an inverting node.
5. **Inverting nodes.** Shortest path on the pads' own layer; a via only where the pads are on opposite faces.
   Report each node's track length and via count.
6. **Jack and pot nets** from the hardware pad to their first part.

In1 and In4 carry no signal track. In3 carries inner signals with the −12V fill, as the board definition says.

## Stage 3, the remainder

- `route.sh --board` on the copy with the critical copper kept as fixed wiring. Threads, heap and time limit from
  `router.env`. At most three attempts; `--max-passes` may be raised once. Each attempt keeps its DSN, its session
  file and its log, hashed.
- `finish_routes.py` once on the best attempt.
- `replicate.py` is not used unless stage 0 shows blocks that are still exact translations of one another.
- Zone refill, then `check.sh`-equivalent DRC on the copy with schematic parity and all severities.

"Best attempt" is the one with the fewest unconnected items, then the fewest vias.

## Acceptance

| Row | Term |
| --- | --- |
| Inputs | stage 3 copies and rule copies equal to their hash lists before and after; lock byte-equal; `git status` shows changes only under `scripts/stack/studies/jr_pilot/` |
| Placement | 0 footprints moved, rotated or flipped against the stage 3 JR copy |
| Keep-outs | 3 trimmed by exactly the FH12 courtyards; 40 unchanged; `items_not_allowed` 0 (was 14); replacement area added or the debit recorded |
| Mounting pads | 14 on AGND and connected |
| Critical nets | every net of stage 2 fully connected: link nets, rails, bypass pairs, inverting nodes, jack and pot nets |
| FH12 escapes | every land escaped at 0.25 mm or less; no via in a land; 0 `clearance` items at an FH12 other than none; rule 1 and rule 2 the only relaxations used there |
| Planes | 0 signal tracks on In1 and In4; the AGND and +12V zones each one connected area after refill, or every island listed |
| DRC, new copper | 0 `clearance`, `shorting_items`, `track_width`, `hole_clearance`, `copper_edge_clearance` and `items_not_allowed` items; every other type listed with a cause |
| Parity | exactly the 14 mounting-pad net items; 0 others |
| Completion | the unconnected count from the complete native ratsnest. Target 0. Above 0, every open connection is listed with its nets, its place and a cause: no channel, no layer, keep-out, hardware pad, rule |
| Figures | routed and open nets, vias, track length by layer, segments under 0.20 mm width and where, neck-down use, router time and memory per attempt |
| Reproducibility | from each kept session file: import, finishing, refill and DRC give byte-identical boards and records on a second run, with native DRC compared by parity items, courtyard items, per-type and unconnected counts; a capped type is a floor (DS-287). Stages 1 and 2 byte-identical on a second run. A second router run from the same DSN is compared by counts and reported, not gated |
| Exit | any STOP or failed row other than Completion exits non-zero |
| Durable copy | the pilot board, rule file, records, session files and reports under `/mnt/project-files/osc-fh12-variant/jr-pilot/` with a hash list |

An open connection is a pilot result. It is returned, not hidden and not forced.

Output: `scripts/stack/studies/jr_pilot/` with `stage0.json`, `prep.json`, `critical.json`, `result.json`,
pictures of each face and each inner layer, and a README whose headings state the results. The README ends with
"What the JL, K, P and EL briefs should change", from the pilot's evidence.

## STOPs

Return to the design authority with figures.

- A critical net cannot be completed without moving a part, entering a remaining keep-out or breaking a class
  clearance. List the part and the move that would clear it; do not move it.
- An FH12 land cannot escape under rule 1, rule 2 and a 0.25 mm track.
- The owner bundle forbids AGND on the mounting tabs.
- A fixed hardware pad cannot be reached on any layer.
- A jack, pot or toggle would have to move; any lock byte change.
- A stage 3 copy or rule copy differs from its hash list.
- Copper would be needed on In1 or In4 for a signal.
- The router image is missing or not digest-pinned; the oracle is missing.
- A tracked file outside the study directory changes.

Not a STOP: no 54 mm² of replacement keep-out area (record the debit); stale neck-down areas that cannot be
regenerated (route without, and say so); open non-critical connections after three attempts.

## NOT RUN, to be listed in the result

- Any electrical check of the routed copper: current capacity, voltage drop, return paths, crosstalk, stability.
- Plane and stitching review beyond the island count.
- The fabricator's review; the 0.20 mm mask web at the FH12 lands; solder bridging.
- The mounting-pad assignment in the variant source, for all 248 pads: after tasks C and D merge.
- #59: what the output-protection reserve needs, and its geometry.
- Via sites for "M1 by via" as a qualified decoupling path; distances only are reported.
- Physical fit of anything; a first article.
- JL, K, P and EL routing.
