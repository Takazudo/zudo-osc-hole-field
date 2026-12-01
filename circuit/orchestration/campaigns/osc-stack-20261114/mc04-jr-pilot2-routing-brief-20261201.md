# JR pilot 2: which method finishes the board (DS-306), Revision 1

Status: Revision 1, for a focused brief review of the pre-fan class, the two branches and the M2 term. Limits
ASSUMED. Nothing adopted; #318 stays HOLD. Every schematic and PCB here is an unvalidated draft. A routed pilot is
not order-ready and is never described as such.

## Principle

Pilot 1 (`scripts/stack/studies/jr_pilot/`, Revision 3 brief, DS-299) routed five critical classes
deterministically and then lost both router attempts to Freerouting's fanout pass. Pilot 2 keeps what worked,
corrects the inverting-node term, and compares two ways of routing the remainder on the same base. Its result
decides the method for the JL, K, P and EL briefs. No part moves. Every compromise is reported.

## Base

| Input | Pin |
| --- | --- |
| JR board with mounting pads on AGND | the JR copy of the mount-AGND task, durable `/mnt/project-files/osc-fh12-variant/mount-agnd/`, by its hash list |
| JR rule file | the rule copy's `.kicad_dru` (`fh12s3r-boards.sha256`, 178 entries) |
| JR variant netlist | the mount-AGND run's `osc-jack-right.net`; its hash is recorded at the start |
| Allocation | `link-net-allocation-candidate.json`, SHA-256 `8c1bee03…` |
| Board definition | `design/boards/osc-jack-right.json`, read only |
| Pilot 1 scripts and records | `scripts/stack/studies/jr_pilot/` at cf0a3ed1; `critical.json` (4,945 items) |
| Lock | `design/grid/placements.lock.json`, SHA-256 `297300b0…8dbe8` |

Work copies sit two folders below the repository root: `.circuit-cache/jr-p2-prep/`, `.circuit-cache/jr-p2-b/`
(branch B), `.circuit-cache/jr-p2-a<n>/` (branch A attempts), `.circuit-cache/jr-p2-r<n>/` (replays). No base
copy is written. Output: `scripts/stack/studies/jr_pilot2/`.

## Start

- `bash scripts/checks/regen-all.sh`; any tracked regeneration is committed first, and the start commit is
  recorded after it. No other task in this worktree runs it at the same time.
- `pnpm circuit:check` before and after.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip.
- The router is the digest-pinned Freerouting image of `scripts/pcbgen/router.env`, offline.
- Heavy runs go through `$HOME/.claude/scripts/heavy-guard.sh`. `route.sh` calls it at
  `$HOME/.codex/scripts/heavy-guard.sh`, which on this host is a link to the same file. For each run
  `HEAVY_GUARD_MAX_RUN` is set to the run's time limit plus 3,600 s.
- `git add` by path only, under `scripts/stack/studies/jr_pilot2/`.
- Do not edit `design/`, `boards/`, the variant source or any generator.
- No script reads another worktree's cache by path.
- Pictures are `.svgz`. No package is installed for this task.

## Stage 0, short, no edits to any base

1. Confirm the base: tracks, arcs and vias on the JR board (0 expected), the 14 mounting pads on AGND, parity 0
   against the netlist, DRC error items 0.
2. Name the tracked entry that runs Freerouting with the fanout pass off (`--no-fanout`), and how its session
   file is imported. If no tracked entry offers it, STOP.
3. From pilot 1's `result.json`, the 1,007 open connections by class and by layer need: link nets, M3 remainders,
   the 8 inverting nodes, the −12V edge, all other nets.
4. Count the SMD pins that have an open connection and no track or via yet. This is the pre-fan set.

## Stage 1, preparation, as pilot 1

Pilot 1's stage 1 scripts run unchanged on the new base: keep-out trim by native courtyard polygons (53.55 mm²)
with the replacement area (57.72 mm²), the 44 neck-down areas removed, the rule file byte-equal to the rule copy,
the two no-signal areas on In1.Cu and In4.Cu. The mounting pads are already on AGND; no later step sets them.

The DRC must show 0 parity items and 0 error-severity rule items.

## Stage 2, critical classes, with three changed terms

Pilot 1's stage 2 scripts run in the same order: FH12 escapes, bypass (M1), rails, inverting nodes (M2), jack and
pot nets (M3). Exact single-bend and two-bend candidates are tried first in every class; the grid router is the
fallback. The copper of classes 1 to 3 and 5 is expected to equal pilot 1's; every difference is listed.

Changed terms:

- **FH12 escapes.** Clearances are those the classes and rule 2 give: 0.20 mm against a land. An inward signal
  stub may bend away, by one bend, to let a neighbouring AGND land escape. Each FH12 stub end that will carry a
  link net gets its own via in its own 0.5 mm lane in this class.
- **Rails.** A rail track may overlap inverting-node copper in plan view only inside the rail pad's own area
  grown by 0.25 mm. Each stacked pair (U8402.11 over D4120.1, U7309.4 over R7326.2, and any other) is listed as a
  placement request. A via in the pad is allowed for TP990013, TP990015 and TP990017 only. The −12V fill islands on
  In3.Cu are counted after this class.
- **Inverting nodes (M2).** Pads within 5.0 mm of the amplifier pin are joined on their own face, with no via.
  Beyond 5.0 mm, one via pair is allowed, on In2.Cu or In3.Cu, and the track length is reported. Every node with a
  pad more than 10 mm from its amplifier pin is listed as a placement request with the distance. All 56 nodes must
  be complete. The −12V fill islands are counted again after this class, and an island that holds a −12V pad is
  joined.

After each class the DRC shows 0 parity items and 0 error-severity rule items.

## Stage 2b, pre-fan

A new deterministic class. Every SMD pin of the pre-fan set gets a short stub, at class width, to a via: on its
own net, clear of every keep-out, not in a pad, not in an FH12 land row, not in a remaining output-protection
keep-out. Rails and AGND pins go to their plane. A pin that cannot get a via is listed with the reason; it is not
forced. The DRC again shows 0 and 0.

The board after stage 2b is the common base of both branches. It is hashed.

## Stage 3, two branches on the common base, B first

### Branch B: the study's router, class by class

On `.circuit-cache/jr-p2-b/`, in this order, exact candidates first and the grid router as fallback:

1. link nets, from the stub-end vias to their parts, on In2.Cu and In3.Cu;
2. the remainders of the jack and pot nets;
3. all other nets, block by block, shortest connection first.

Wall-clock cap for the branch: 14,400 s. At the cap the branch stops where it is and its board is kept. Time and
completed connections are recorded per class.

### Branch A: Freerouting with the fanout pass off

On fresh copies of the common base, with the entry named in stage 0, 4096 MB heap, threads
min(4, half the host CPU count), recorded with `nproc`.

- Attempt 1: time limit 7,200 s.
- Attempt 2: time limit 14,400 s, only if attempt 1 reached at least one routing pass and ended on the time limit.
- No attempt 3.

A time-out or router failure is an attempt result. For each kept session file: import, the critical copper check
(every stage 2 and 2b track and via present and unchanged), `finish_routes.py --max-rips 0`, the check again. If
finishing breaks the check, the pre-finishing board is that attempt's result.

The DSN of each attempt is checked before the run: wire keep-outs on In1.Cu and In4.Cu; structure keep-outs equal
to the expected rule areas of the preparation record; image keep-outs only the four NPTH mounting holes.

### After both branches

Final refill and DRC on each branch's board (`kicad-cli pcb drc --schematic-parity --refill-zones --format json
--severity-all` through `scripts/kicad/run.sh`, with the complete native ratsnest). The pilot's result board is
the branch board with the fewest open connections, then the fewest vias.

## Acceptance

| Row | Term |
| --- | --- |
| Inputs | every base equal to its pin before and after; lock byte-equal; from the start commit, `git status` shows changes only under `scripts/stack/studies/jr_pilot2/` |
| Placement | 0 footprints moved, rotated or flipped |
| Preparation | keep-outs, rule file and no-signal areas as pilot 1; 0 parity and 0 error-severity items |
| Critical nets, stage 2 | escapes 280 of 280; M1 194 of 194; rails complete; M2 56 of 56 under the changed term; M3 5 of 5; DRC 0 and 0 after each class |
| Against pilot 1 | stage 2 copper of classes 1 to 3 and 5 compared with pilot 1's `critical.json`; every difference listed with its cause |
| Pre-fan | every pin of the pre-fan set has a via or is listed with a reason; DRC 0 and 0 |
| Branch B | per class: connections completed and open, time; the board at the cap or at completion |
| Branch A | per attempt: threads, `nproc`, time limit, exit, wall time, memory, passes, session file or none; critical copper preserved, or finishing dropped and recorded |
| Completion | per branch, the open connections from the complete native ratsnest. Target 0. Each open connection is listed with nets, place and cause: no channel, no layer, keep-out, hardware pad, rule, time limit |
| Critical nets, final | on the result board every critical net is complete, or listed under the first STOP |
| Planes | 0 signal tracks on In1.Cu and In4.Cu; `agnd_plane` and `+12V_plane` one area each; −12V fill islands on In3.Cu listed, none holding an unjoined −12V pad |
| DRC, new copper | on the result board: 0 `clearance`, `shorting_items`, `track_width`, `hole_clearance`, `copper_edge_clearance` and `items_not_allowed` items; other types listed with a cause; capped counts named |
| Parity | 0 |
| Figures | vias, track length by layer, 0 segments under 0.20 mm, inverting-node lengths, M1 via distances |
| Method | for each branch: seconds per completed connection, and the same figure scaled to K's pin and connection counts, stated as an estimate |
| Reproducibility | stages 1, 2, 2b and branch B byte-identical on a second run (DS-287; native DRC by parity items, courtyard items, per-type and unconnected counts; a capped type is a floor). Branch A from each kept session file onward; a second router run is not required. If branch B's second run would exceed the cap, it is run on classes 1 and 2 only and the result says so |
| Requests | the placement requests: stacked rail and inverting-node pairs, inverting-node pads over 10 mm away, pins that could not be pre-fanned |
| Exit | non-zero on a STOP, on a failed Inputs, Placement, Preparation, Critical nets stage 2 or Parity row. An incomplete branch is a result |
| Durable copy | both branch boards, records, DSN and session files, logs and reports under `/mnt/project-files/osc-fh12-variant/jr-pilot2/` with a hash list |

Output: `scripts/stack/studies/jr_pilot2/` with `stage0.json`, `prep.json`, `critical.json`, `prefan.json`,
`branch-b.json`, `branch-a.json`, `result.json`, pictures per copper layer for each branch, and a README whose
headings state the results. The README ends with "Which method the JL, K, P and EL briefs should use", from the
figures.

## STOPs

Return to the design authority with figures.

- No tracked entry runs the router with the fanout pass off.
- A critical class cannot be completed without moving a part, entering a remaining keep-out or breaking a class
  clearance. List the part and the move that would clear it; do not move it.
- An inverting node cannot be completed even with one via pair.
- A signal would need copper on In1.Cu or In4.Cu.
- The DSN carries a keep-out outside the expected set.
- `route.py` refuses a run on a resource bound.
- A base differs from its pin; any lock byte change; a tracked file outside the study directory changes.
- The router image is missing or not digest-pinned; the oracle is missing.

Not a STOP: a branch that ends at its cap; a router time-out; a pin that cannot be pre-fanned; open non-critical
connections.

## NOT RUN, to be listed in the result

- Any electrical check of the routed copper: current, voltage drop, return paths, crosstalk, stability.
- Plane and stitching review beyond the island count.
- The fabricator's review; the 0.20 mm mask web at the FH12 lands; solder bridging.
- Neck-down routing.
- Placement changes on JR: requests only.
- #59 output-protection geometry; qualified "M1 by via" sites.
- Physical fit and any first article.
- JL, K, P and EL routing.

## Revision log

- Revision 1: first brief, DS-306.
