# JR pilot 2: which method finishes the board (DS-306, DS-307), Revision 2

Status: Revision 2, after the focused brief review (ac040783, DS-307). No second brief review; stage 0 confirms
the facts marked "stage 0 confirms". Limits ASSUMED. Nothing adopted; #318 stays HOLD. Every schematic and PCB
here is an unvalidated draft. A routed pilot is not order-ready and is never described as such.

## Principle

Pilot 1 (`scripts/stack/studies/jr_pilot/`, Revision 3 brief, DS-299) routed five critical classes
deterministically and then lost both router attempts to Freerouting's fanout pass. Pilot 2 keeps what worked,
corrects the inverting-node term, and compares two ways of routing the remainder on the same base. Its result
decides the method for the JL, K, P and EL briefs. No part moves. Every compromise is reported.

## Base

| Input | Pin |
| --- | --- |
| JR board, mounting pads on AGND | `/mnt/project-files/osc-fh12-variant/mount-agnd/boards/mnta-osc-jack-right/`, by its lines in `mount-agnd-boards.sha256` (board `f739e8ac…`). Not `mntb-`, `mntra-` or `mntrb-` |
| JR rule and project files | that copy's `.kicad_dru` and `.kicad_pro`, equal to the rule copy's (`fh12s3r-boards.sha256`, 178 entries) |
| JR netlist | exported from that copy's schematic through the oracle; hashed raw and with its date line removed |
| Allocation | `link-net-allocation-candidate.json`, SHA-256 `8c1bee03…` |
| Board definition | `design/boards/osc-jack-right.json`, read only |
| Pilot 1 scripts and records | `scripts/stack/studies/jr_pilot/` at cf0a3ed1; `critical.json` (4,945 items); `result.json` |
| K counts for the Method row | the K copy of the mount-AGND list (`mnta-` copy of `osc-core`); if the list has none, the rule copy `fh12s3r-osc-core`; the README says which |
| Lock | `design/grid/placements.lock.json`, SHA-256 `297300b0…8dbe8` |

The base is seeded into `.circuit-cache/jr-pilot2-base/` and checked against the hash list. It is never written
after that. Work copies: `.circuit-cache/jr-pilot2-prep/`, `jr-pilot2-b/` (branch B), `jr-pilot2-a<n>/` (branch A
attempts), `jr-pilot2-r<n>/` (replays), `jr-pilot2-k/` (K count copy, read only). Output:
`scripts/stack/studies/jr_pilot2/`.

Pilot 1's scripts are copied into `scripts/stack/studies/jr_pilot2/`. The base, the work paths and the path guard
are arguments; the guard prefix is `.circuit-cache/jr-pilot2-`. No pilot 2 script reads a `jr-pilot-*` or
`fh12s3r-*` cache folder; stage 0 metrics are pilot 2's own. A diff against cf0a3ed1 is recorded, and every
change beyond paths and the changed terms of this brief is listed in the README.

## Start

- `bash scripts/checks/regen-all.sh`; any tracked regeneration is committed first, and the start commit is
  recorded after it. No other task in this worktree runs it at the same time.
- `pnpm circuit:check` before and after.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip.
- The router is the digest-pinned Freerouting image of `scripts/pcbgen/router.env`, offline.
- Heavy runs go through `$HOME/.claude/scripts/heavy-guard.sh`. `route.sh` calls it at
  `$HOME/.codex/scripts/heavy-guard.sh`, which on this host is a link to the same file. For each run
  `HEAVY_GUARD_MAX_RUN` is set to the run's time limit plus 3,600 s. Queue waits are recorded apart from run time.
- `git add` by path only, under `scripts/stack/studies/jr_pilot2/`.
- Do not edit `design/`, `boards/`, the variant source, any generator or `scripts/stack/studies/jr_pilot/`.
- No script reads another worktree's cache by path.
- Pictures are `.svgz`. No package is installed for this task.

## Stage 0, short, no edits to any base

1. Confirm the base: the hash lines; tracks, arcs and vias (0 expected); the 14 mounting pads on AGND; parity 0 by
   KiCad's DRC against the copy's schematic; DRC error items 0. Record the netlist hashes.
2. Confirm the router entry: `scripts/pcbgen/route.sh` with `--no-fanout` and `--max-passes`. A session is
   imported only inside `route.py` on a normal exit; a time-out imports nothing. If either flag is missing, STOP.
3. Record the net classes of the base's `.kicad_pro`: track width, clearance, via diameter and drill for Default,
   Rails and Ground. These are "the class via" below.
4. Confirm that the board definition has `regions`, and list its instances in file order with their footprint
   counts and the count of nets in no region. If the key is absent, STOP.
5. From pilot 1's `result.json`: the 1,007 open connections by class and by layer need (link nets, M3 remainders,
   the 8 inverting nodes, the −12V edge, all other nets), and the count with an end within 2 mm of an IC pad row.
   The README states whether the DS-299 neck-down trigger ("mainly at IC pin rows") is met.
6. Count the FH12 contacts that carry a link net on JR (118 expected) and the SMD pins and native open edges of
   the base and of the K count copy, with one script.

## Stage 1, preparation, as pilot 1

The copied stage 1 scripts run on the new base: keep-out trim by native courtyard polygons (53.55 mm²) with the
replacement area (57.72 mm²), the 44 neck-down areas removed, the rule file byte-equal to the rule copy, the two
no-signal areas on In1.Cu and In4.Cu. The mounting pads are already on AGND; no step sets them.

The DRC must show 0 parity items and 0 error-severity rule items.

## Stage 2, critical classes, with three changed terms

Same order as pilot 1: FH12 escapes, bypass (M1), rails, inverting nodes (M2), jack and pot nets (M3). Exact
single-bend and two-bend candidates are tried first in every class; the grid router is the fallback. Classes 2
and 5 are expected to equal pilot 1's copper; every difference is listed. Classes 1 and 3 differ on purpose and
their differences are listed by the changed term.

Changed terms:

- **FH12 escapes.** Clearances are those the classes and rule 2 give: 0.20 mm against a land. An inward signal
  stub may bend away, by one bend, to let a neighbouring AGND land escape. Each FH12 stub end that carries a link
  net gets its own via in this class. A class via does not fit beside its neighbour at 0.5 mm pitch, so the vias
  of adjacent lanes are staggered along the escape axis; the stagger step is recorded.
- **Rails.** A rail track may overlap inverting-node copper in plan view only inside the rail pad's own area
  grown by 0.25 mm. Each stacked pair (U8402.11 over D4120.1, U7309.4 over R7326.2, and any other) is listed as a
  placement request. A via in the pad is allowed for TP990013, TP990015 and TP990017 only. These are
  `LoadWireTerminal_4x4mm` pads; the board definition's `load_terminal_transfer` requires a factory-qualified
  filled or capped via-in-pad or a documented wire-solder process (#38; NOT RUN #65), and the pilot does not
  close that. The −12V fill islands on In3.Cu are counted after this class.
- **Inverting nodes (M2).** Distance is plan distance from pad centre to the inverting-input pin centre.
  1. A pad within 5.0 mm on the pin's face joins on that face with no via.
  2. A pad within 5.0 mm on the opposite face takes one via.
  3. A pad beyond 5.0 mm, or a nearer pad with no path under rung 1 or 2 (U4147.13 and U8417.9 in pilot 1), may
     use one via pair with its inner track on In2.Cu or In3.Cu. The allowance is per pad, not per node.

  Rung, length and vias are reported per pad, with the reason for rung 3 on a near pad. Every node with a pad
  more than 10 mm from its pin is listed as a placement request with the distance. All 56 nodes must be complete.
  The −12V fill islands are counted again; an island that holds a −12V pad is joined to the main In3.Cu fill by a
  Rails-class track or a via pair, recorded with the island's bounds.

After each class the DRC shows 0 parity items and 0 error-severity rule items.

## Stage 2b, pre-fan

A new deterministic class on the stage 2 board after refill.

- **Set.** Every SMD pad that is an end of an edge of the complete native ratsnest and touches no track or via.
  Through-hole pads are not in the set.
- **Order.** By reference, then pad number.
- **Stub.** On the pad's face, at class width, at most 1.0 mm (ASSUMED) from the pad edge to the via centre. The
  candidate directions and lengths are tried in a fixed order written in the record.
- **Via.** The class via of stage 0 item 3. It is on its own net, clear of every keep-out, not in a pad, not in
  an FH12 land row, not in a remaining output-protection keep-out.
- **Target.** A +12V pin's via connects to the In4.Cu plane, an AGND pin's to In1.Cu, a −12V pin's to In3.Cu
  fill. A −12V via that would land outside the fill is not placed. +5V and every other net get a stub-end via
  like a signal pin.
- **No force.** A pin that cannot get a via is listed with the reason.

`prefan.json` gives the set size, the vias placed and the pins not placed. The DRC again shows 0 and 0.

The board after stage 2b is the common base of both branches. It is hashed, and its native open edges and SMD
pin count are recorded.

## Stage 3, two branches on the common base, B first

Neither branch runs `finish_routes.py`: it would remove unrouted stage 2 and 2b stubs. Dangling items are counted
on both branch boards instead.

### Branch B: the study's router, class by class

On `.circuit-cache/jr-pilot2-b/`, exact candidates first and the grid router as fallback:

1. link nets, from the stub-end vias to their parts, on In2.Cu and In3.Cu;
2. the remainders of the jack and pot nets;
3. all other nets: blocks are the board definition's `regions` instances in file order, and nets in no region
   come last. Within a block and within classes 1 and 2, connections go shortest first, ties by net name.

Each connection has a fixed search budget counted in grid expansions (200,000, ASSUMED, recorded). A connection
that exhausts it is left open with cause "budget" and the branch goes on. No decision reads a clock, so the
branch is byte-reproducible.

A safety stop sits at 14,400 s of process time. The branch records a completed-connection index. At the stop the
connections completed so far are applied by `grid_apply.py`, the rest are open, and the index is recorded.

After each class: DRC with 0 parity and 0 error-severity items, and every stage 2 and 2b item present and
unchanged. Time and completed connections are recorded per class and per block.

### Branch A: Freerouting with the fanout pass off

On fresh copies of the common base, `route.sh --no-fanout`, 4096 MB heap, threads min(4, half the host CPU
count), recorded with `nproc`.

- Attempt 1: `--max-passes 2` (ASSUMED), time limit 7,200 s, so the router can end and write its session.
- Attempt 2, time limit 14,400 s, runs only in one of two cases:
  - attempt 1 timed out and its log has at least one routing-pass line: `--max-passes 2` again;
  - attempt 1 ended normally with open connections: `--max-passes 8` (ASSUMED).
- No attempt 3.

A routing-pass line is a pass line of the router log that does not contain "Fanout". The matched lines are
quoted in `branch-a.json`, and the pass count counts those lines only.

A time-out or router failure is an attempt result and leaves no session. For each session: the import is the one
`route.py` runs; the critical copper check follows (every stage 2 and 2b track and via present and unchanged). A
replay from a kept session is prepare and then `route_kicad.py finish`, as in pilot 1's `s3_attempt.sh post`.

Branch A's board is the attempt with a session that has the fewest open connections, then the fewest vias. With
no session it is the common base, and branch A is reported as routing nothing.

The DSN of each attempt is checked before the run: wire keep-outs on In1.Cu and In4.Cu; structure keep-outs equal
to the expected rule areas of the preparation record; image keep-outs only from the four NPTH mounting-hole
footprints (6 entries in pilot 1).

### After both branches

Final refill and DRC on each branch's board (`kicad-cli pcb drc --schematic-parity --refill-zones --format json
--severity-all` through `scripts/kicad/run.sh`, with the complete native ratsnest). The pilot's result board is
the branch board with the fewest open connections, then the fewest vias.

## Acceptance

| Row | Term |
| --- | --- |
| Inputs | every base equal to its pin before and after; lock byte-equal; from the start commit, `git status` shows changes only under `scripts/stack/studies/jr_pilot2/` |
| Scripts | the diff of the copied scripts against cf0a3ed1 is recorded; changes beyond paths and the changed terms are listed |
| Placement | 0 footprints moved, rotated or flipped |
| Preparation | keep-outs, rule file and no-signal areas as pilot 1; 0 parity and 0 error-severity items |
| Critical nets, stage 2 | escapes 280 of 280; link stub-end vias equal to the stage 0 count (118 expected); M1 194 of 194; rails complete; M2 56 of 56 with the rung per pad; M3 5 of 5; DRC 0 and 0 after each class |
| Against pilot 1 | classes 2 and 5 compared with pilot 1's `critical.json`, equality expected, every difference listed with its cause; classes 1 and 3 differences listed by changed term |
| Pre-fan | every pin of the set has a via or is listed with a reason; set size, vias placed, pins not placed; DRC 0 and 0 |
| Branch B | per class and block: connections completed, open by cause (budget, no channel, no layer, keep-out, rule), time; the index if the safety stop was reached; DRC 0 and 0 and critical copper unchanged after each class |
| Branch A | per attempt: flags, threads, `nproc`, time limit, exit, `router_runtime_sec`, memory, routing-pass lines, session or none; critical copper preserved; which attempt is the branch board |
| Completion | per branch, the open edges of the complete native ratsnest. Target 0. Each open connection is listed with nets, place and cause. Dangling items counted per branch |
| Critical nets, final | on the result board every critical net is complete, or listed under the first STOP |
| Planes | 0 signal tracks on In1.Cu and In4.Cu; `agnd_plane` and `+12V_plane` one area each; −12V fill islands on In3.Cu listed, none holding an unjoined −12V pad |
| DRC, new copper | on the result board: 0 `clearance`, `shorting_items`, `track_width`, `hole_clearance`, `copper_edge_clearance` and `items_not_allowed` items; other types listed with a cause; capped counts named |
| Parity | 0 |
| Figures | vias, track length by layer, 0 segments under 0.20 mm, inverting-node lengths and vias per pad, M1 via distances |
| Method | per branch. Time is the branch's own run time: `router_runtime_sec` summed over attempts for A, process time for B; queue waits apart. Completed connections are the common base's open edges minus the branch's. Figure: seconds per completed connection; with zero completed it is "not defined". K estimate: that figure times K's native open edges, linear, marked ASSUMED; K's SMD pins and open edges by the stage 0 script |
| Reproducibility | stages 1, 2, 2b and branch B byte-identical on a second run (DS-287; native DRC by parity items, courtyard items, per-type and unconnected counts; a capped type is a floor). If branch B reached the safety stop, the second run replays to the recorded index and must be byte-identical up to it. If branch B's first run took more than 7,200 s, the second run covers classes 1 and 2 only and the result says so. Branch A: replay from each kept session; a second router run is not required |
| Requests | placement requests with their source: stacked rail and inverting-node pairs and M2 distances over 10 mm from `critical.json`; pins not pre-fanned from `prefan.json` |
| Exit | non-zero on a STOP, on a failed Inputs, Placement, Preparation, Critical nets stage 2 or Parity row. An incomplete branch is a result |
| Durable copy | both branch boards, records, DSN and session files, logs and reports under `/mnt/project-files/osc-fh12-variant/jr-pilot2/` with a hash list |

Output: `scripts/stack/studies/jr_pilot2/` with `stage0.json`, `prep.json`, `critical.json`, `prefan.json`,
`branch-b.json`, `branch-a.json`, `result.json`, pictures per copper layer for each branch, and a README whose
headings state the results. The README ends with "Which method the JL, K, P and EL briefs should use", from the
Method figures, and states whether the DS-299 neck-down trigger is met.

## STOPs

Return to the design authority with figures.

- `route.sh` lacks `--no-fanout` or `--max-passes`.
- The board definition has no `regions`.
- The base copy differs from its hash lines, or its schematic gives no netlist through the oracle.
- A critical class cannot be completed without moving a part, entering a remaining keep-out or breaking a class
  clearance. List the part and the move that would clear it; do not move it.
- An inverting node cannot be completed under rungs 1 to 3. List every pad with its distance and face.
- A signal would need copper on In1.Cu or In4.Cu.
- The DSN carries a keep-out outside the expected set.
- `route.py` refuses a run on a resource bound.
- A stage 2 or 2b item is changed or missing after a branch B class.
- Any lock byte change; a tracked file outside the study directory changes.
- The router image is missing or not digest-pinned; the oracle is missing.

Not a STOP: a branch that ends at its safety stop; a connection that exhausts its budget; a router time-out; an
attempt with no session; a pin that cannot be pre-fanned; open non-critical connections.

## NOT RUN, to be listed in the result

- Any electrical check of the routed copper: current, voltage drop, return paths, crosstalk, stability,
  including the effect of vias on inverting nodes.
- Plane and stitching review beyond the island count.
- The fabricator's review; the 0.20 mm mask web at the FH12 lands; solder bridging.
- Via-in-pad qualification at TP990013, TP990015 and TP990017 (`load_terminal_transfer`, #38, #65).
- Neck-down routing; the DS-299 trigger is only measured.
- Finishing by `finish_routes.py` on either branch.
- Placement changes on JR: requests only.
- #59 output-protection geometry; qualified "M1 by via" sites.
- Physical fit and any first article.
- JL, K, P and EL routing.

## Revision log

- Revision 1: first brief, DS-306.
- Revision 2 (DS-307, review ac040783): base named as `mnta-osc-jack-right` with the netlist exported from its
  schematic and scripts copied with paths by argument; pre-fan set computed after stage 2 with stub, via, order
  and targets defined; branch B bounded by a per-connection search budget with a safety stop and block order;
  branch A given `--max-passes`, a routing-pass count and a named branch board; M2 restated as three rungs
  covering opposite-face and near pads; Method row made computable; finishing dropped on both branches; N1 to N8
  taken.
