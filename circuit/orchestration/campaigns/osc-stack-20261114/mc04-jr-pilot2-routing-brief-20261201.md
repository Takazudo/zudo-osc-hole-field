# JR pilot 2: which method finishes the board (DS-306, DS-307, DS-309), Revision 3

Status: Revision 3, after the stage 2 STOP of the Revision 2 run (e23b5b52, DS-309). No brief review; a result
review follows the run. Limits ASSUMED. Nothing adopted; #318 stays HOLD. Every schematic and PCB here is an
unvalidated draft. A routed pilot is not order-ready and is never described as such.

## Principle

Pilot 1 (`scripts/stack/studies/jr_pilot/`, DS-299) routed five critical classes deterministically and then lost
both router attempts to Freerouting's fanout pass. Pilot 2 keeps what worked, corrects the inverting-node term,
and compares two ways of routing the remainder on the same base. Its result decides the method for the JL, K, P
and EL briefs. No part moves. Every compromise is reported.

The Revision 2 run stopped with 9 of 56 inverting nodes open, because rail distribution was routed before them.
Revision 3 routes the nodes first and lets the run reach both branches whatever stage 2 leaves open.

## Base

| Input | Pin |
| --- | --- |
| JR board, mounting pads on AGND | `/mnt/project-files/osc-fh12-variant/mount-agnd/boards/mnta-osc-jack-right/`, by its lines in `mount-agnd-boards.sha256` (board `f739e8ac…`). Not `mntb-`, `mntra-` or `mntrb-` |
| JR rule and project files | that copy's `.kicad_dru` and `.kicad_pro`, equal to the rule copy's (`fh12s3r-boards.sha256`, 178 entries) |
| JR netlist | exported from that copy's schematic through the oracle; hashed raw and with its date line removed |
| Allocation | `link-net-allocation-candidate.json`, SHA-256 `8c1bee03…` |
| Board definition | `design/boards/osc-jack-right.json`, read only |
| Pilot 1 scripts and records | `scripts/stack/studies/jr_pilot/` at cf0a3ed1; `critical.json` (4,945 items); `result.json` |
| K counts for the Method row | the K copy recorded in `stage0.json` |
| Lock | `design/grid/placements.lock.json`, SHA-256 `297300b0…8dbe8` |

The base sits in `.circuit-cache/jr-pilot2-base/`, checked against the hash list and never written. Work copies:
`.circuit-cache/jr-pilot2-prep/`, `jr-pilot2-b/` (branch B), `jr-pilot2-a<n>/` (branch A attempts),
`jr-pilot2-r<n>/` (replays), `jr-pilot2-k/` (K count copy, read only). Output: `scripts/stack/studies/jr_pilot2/`.

The pilot's scripts live in `scripts/stack/studies/jr_pilot2/`, with the base, work paths and path guard as
arguments (prefix `.circuit-cache/jr-pilot2-`). No pilot 2 script reads a `jr-pilot-*` or `fh12s3r-*` cache
folder. The diff against cf0a3ed1 is recorded, and every change beyond paths and the changed terms is listed.

## Resume

- The run resumes at stage 2 after the CLT pad trim (DS-308) is merged into this worktree.
- `bash scripts/checks/regen-all.sh`; any tracked regeneration is committed first, and a new start commit is
  recorded after it. The Inputs row counts from the new start commit.
- The base, lock, netlist and allocation hashes are checked again and must equal `stage0.json`.
- `stage0.json` stands, including the coordinator's ruling at `item1_base.coordinator_ruling`: the 14 known
  `items_not_allowed` items (J701701, J701901, J701801 against BCu-31, 19 and 1) are the allowance of stage 0
  item 1, and nothing else.
- `prep.json` stands. The stage 1 board is kept if its hash equals `prep.json`; otherwise stage 1 re-runs.
- The stopped run's `critical.json` and `stop.json` are kept as `critical-rev2.json` and `stop-rev2.json`.
- Stage 2 re-runs from class 1.

## Standing terms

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

## Stage 0, done (3c2654cf)

Recorded in `stage0.json`: base and K copies, router flags `--no-fanout` and `--max-passes`, class vias (Default
0.6/0.3 mm, Rails and Ground 0.7/0.3 mm), 16 regions, 3,526 SMD pins, 118 FH12 link contacts, 2,810 native open
edges. Pilot 1's open edges: 827 of 1,007 have an end within 2 mm of an IC pad, so the DS-299 neck-down trigger
is met.

## Stage 1, done (258a4f6a)

Keep-out trim by native courtyard polygons with the replacement area, the 44 neck-down areas removed, the rule
file byte-equal to the rule copy, the two no-signal areas on In1.Cu and In4.Cu. The DRC shows 0 parity items and
0 error-severity items; the 14 base items are cleared.

## Stage 2, critical classes, in a new order

Exact single-bend and two-bend candidates are tried first in every class; the grid router is the fallback.

| Order | Class | Nets |
| --- | --- | --- |
| 1 | FH12 escapes | as the Revision 2 run |
| 2 | Bypass (M1) | as the Revision 2 run |
| 3 | Rail taps | +12V, −12V and AGND pins not served by M1: stub and via to In4.Cu, the In3.Cu fill or In1.Cu |
| 4 | Inverting nodes (M2) | the 56 nodes |
| 5 | Rail distribution | +5V, the 16 reference nets, the −12V edge, and the deferred taps |
| 6 | Jack and pot nets (M3) | the 5 nets |

Classes 1 and 2 are expected to equal the stopped run's copper; every difference is listed. Against pilot 1,
only class 2 is expected equal apart from the two traced via moves; the other classes differ by their terms.

Terms:

- **FH12 escapes.** Clearances are those the classes and rule 2 give: 0.20 mm against a land. An inward signal
  stub may bend away, by one bend, to let a neighbouring AGND land escape. Each stub end that carries a link net
  gets its own via; adjacent lanes' vias are staggered along the escape axis. The executor's recorded choices
  stand: the stub-end via ladder, the bend direction, the AGND join after 0.5 mm of straight run, the forced
  inward lands, and the M1 corridor at C8331.
- **Rail taps.** A tap is a stub on the pad's face and one class via to the plane or fill. A tap whose pin is
  stacked over an inverting-node pad is deferred to class 5; these pins are listed. A via in the pad is allowed
  for TP990013, TP990015 and TP990017 only. These are `LoadWireTerminal_4x4mm` pads; the board definition's
  `load_terminal_transfer` requires a factory-qualified filled or capped via-in-pad or a documented wire-solder
  process (#38; NOT RUN #65), and the pilot does not close that. The −12V fill islands on In3.Cu are counted
  after this class.
- **Inverting nodes (M2).** Distance is plan distance from pad centre to the inverting-input pin centre. Checks
  add 0.01 mm to every clearance (the executor's margin for buffered circles).
  1. A pad within 5.0 mm on the pin's face joins on that face with no via.
  2. A pad within 5.0 mm on the opposite face takes one via.
  3. A pad beyond 5.0 mm, or a nearer pad with no path under rung 1 or 2, may use one via pair with its inner
     track on In2.Cu or In3.Cu.
  4. A pad with no path under rungs 1 to 3 may use up to 4 vias on F.Cu, In2.Cu, In3.Cu and B.Cu.

  The allowance is per pad. Rung, length, vias and layers are reported per pad, with the reason for rung 3 on a
  near pad and for every rung 4. Every rung 4 pad, and every node with a pad more than 10 mm from its pin, is
  listed as a placement request with the distance. A pad still open after rung 4 gets the any-path diagnostic of
  `s2_m2diag.py`, and the node is listed open. The −12V fill islands are counted again; an island that holds a
  −12V pad is joined to the main In3.Cu fill by a Rails-class track or a via pair, recorded with its bounds.
- **Rail distribution.** A distribution track keeps clear of inverting-node copper in plan view, with two
  exceptions: inside the rail pad's own area grown by 0.25 mm, and a crossing on another layer at 60 to 90
  degrees. Each crossing is listed with the node, the nets and the layers. Each stacked pair is listed as a
  placement request. A net that cannot complete is listed open with its cause. The −12V islands are counted and
  joined again after this class.
- **Jack and pot nets (M3).** As the Revision 2 run.

After each class the DRC shows 0 parity items and 0 error-severity rule items. An incomplete class 3 to 6 is
recorded and fails its row; it does not stop the run. Its open edges stay in the remainder for both branches.

## Stage 2b, pre-fan

A deterministic class on the stage 2 board after refill.

- **Set.** Every SMD pad that is an end of an edge of the complete native ratsnest and touches no track or via.
  Through-hole pads are not in the set.
- **Order.** By reference, then pad number.
- **Stub.** On the pad's face, at class width, at most 1.0 mm (ASSUMED) from the pad edge to the via centre. The
  candidate directions and lengths are tried in a fixed order written in the record.
- **Via.** The class via. It is on its own net, clear of every keep-out, not in a pad, not in an FH12 land row,
  not in a remaining output-protection keep-out.
- **Target.** A +12V pin's via connects to the In4.Cu plane, an AGND pin's to In1.Cu, a −12V pin's to In3.Cu
  fill. A −12V via that would land outside the fill is not placed. Every other net gets a stub-end via.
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

Open edges of an inverting node or a distribution net left by stage 2 are routed in class 3 under no rung limit
and are reported apart.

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
replay from a kept session is prepare and then `route_kicad.py finish`.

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
| Inputs | every base equal to its pin before and after; lock byte-equal; from the new start commit, `git status` shows changes only under `scripts/stack/studies/jr_pilot2/` |
| Scripts | the diff of the copied scripts against cf0a3ed1 is recorded; changes beyond paths and the changed terms are listed |
| Placement | 0 footprints moved, rotated or flipped |
| Preparation | as `prep.json`; 0 parity and 0 error-severity items |
| Critical nets, stage 2 | escapes 280 of 280; link stub-end vias 118; M1 194 of 194; rail taps complete with the deferred pins listed; M2 56 of 56 with the rung per pad; distribution complete with crossings listed; M3 5 of 5; DRC 0 and 0 after each class |
| Against earlier runs | classes 1 and 2 against `critical-rev2.json`, equality expected, differences listed with cause; class 2 against pilot 1's `critical.json` apart from the two traced via moves |
| Pre-fan | every pin of the set has a via or is listed with a reason; set size, vias placed, pins not placed; DRC 0 and 0 |
| Branch B | per class and block: connections completed, open by cause (budget, no channel, no layer, keep-out, rule), time; the index if the safety stop was reached; DRC 0 and 0 and critical copper unchanged after each class |
| Branch A | per attempt: flags, threads, `nproc`, time limit, exit, `router_runtime_sec`, memory, routing-pass lines, session or none; critical copper preserved; which attempt is the branch board |
| Completion | per branch, the open edges of the complete native ratsnest. Target 0. Each open connection is listed with nets, place and cause. Dangling items counted per branch |
| Critical nets, final | on the result board every critical net is complete, or listed with its diagnostic |
| Planes | 0 signal tracks on In1.Cu and In4.Cu; `agnd_plane` and `+12V_plane` one area each; −12V fill islands on In3.Cu listed, none holding an unjoined −12V pad |
| DRC, new copper | on the result board: 0 `clearance`, `shorting_items`, `track_width`, `hole_clearance`, `copper_edge_clearance` and `items_not_allowed` items; other types listed with a cause; capped counts named |
| Parity | 0 |
| Figures | vias, track length by layer, 0 segments under 0.20 mm, inverting-node lengths, vias and rung per pad, crossings per node, M1 via distances |
| Method | per branch. Time is the branch's own run time: `router_runtime_sec` summed over attempts for A, process time for B; queue waits apart. Completed connections are the common base's open edges minus the branch's. Figure: seconds per completed connection; with zero completed it is "not defined". K estimate: that figure times K's native open edges, linear, marked ASSUMED |
| Reproducibility | stages 2, 2b and branch B byte-identical on a second run (DS-287; native DRC by parity items, courtyard items, per-type and unconnected counts; a capped type is a floor). If branch B reached the safety stop, the second run replays to the recorded index and must be byte-identical up to it. If branch B's first run took more than 7,200 s, the second run covers classes 1 and 2 only and the result says so. Branch A: replay from each kept session; a second router run is not required |
| Requests | placement requests with their source: stacked pairs, rung 4 pads and M2 distances over 10 mm from `critical.json`; pins not pre-fanned from `prefan.json` |
| Exit | non-zero on a STOP, on a failed Inputs, Placement, Preparation, Critical nets stage 2 or Parity row. An incomplete class or branch is a result, and the run continues |
| Durable copy | both branch boards, records, DSN and session files, logs and reports under `/mnt/project-files/osc-fh12-variant/jr-pilot2/` with a hash list |

Output: `scripts/stack/studies/jr_pilot2/` with `stage0.json`, `prep.json`, `critical.json`, `prefan.json`,
`branch-b.json`, `branch-a.json`, `result.json`, the two `-rev2` records, pictures per copper layer for each
branch, and a README whose headings state the results. The README ends with "Which method the JL, K, P and EL
briefs should use", from the Method figures, and says what the class order and rung 4 showed.

## STOPs

Return to the design authority with figures.

- A base or the stage 1 board differs from its record after the resume.
- FH12 escapes or bypass (M1) cannot be completed.
- A class ends with a DRC error-severity item or a parity item.
- A signal would need copper on In1.Cu or In4.Cu.
- The DSN carries a keep-out outside the expected set.
- `route.py` refuses a run on a resource bound.
- A stage 2 or 2b item is changed or missing after a branch B class.
- Any lock byte change; a tracked file outside the study directory changes.
- The router image is missing or not digest-pinned; the oracle is missing.

Not a STOP: an inverting node or a distribution net left open after its class; a rail tap that finds no site; a
branch that ends at its safety stop; a connection that exhausts its budget; a router time-out; an attempt with
no session; a pin that cannot be pre-fanned; open non-critical connections.

## NOT RUN, to be listed in the result

- Any electrical check of the routed copper: current, voltage drop, return paths, crosstalk, stability,
  including the effect of vias on inverting nodes and of distribution crossings over them.
- Plane and stitching review beyond the island count.
- The fabricator's review; the 0.20 mm mask web at the FH12 lands; solder bridging.
- Via-in-pad qualification at TP990013, TP990015 and TP990017 (`load_terminal_transfer`, #38, #65).
- Neck-down routing; the DS-299 trigger is met and only recorded.
- Finishing by `finish_routes.py` on either branch.
- Placement changes on JR: requests only.
- #59 output-protection geometry; qualified "M1 by via" sites.
- Physical fit and any first article.
- JL, K, P and EL routing.

## Revision log

- Revision 1: first brief, DS-306.
- Revision 2 (DS-307, review ac040783): base named, scripts copied with paths by argument, pre-fan set defined,
  branch B bounded by a search budget, branch A given `--max-passes` and a named board, M2 as three rungs, Method
  row made computable, finishing dropped.
- Revision 3 (DS-309, STOP at e23b5b52): rails split into taps before the inverting nodes and distribution after
  them; stacked taps deferred; rung 4 added; distribution crossings allowed at 60 to 90 degrees and listed; an
  incomplete critical class fails its row and the run continues; resume at stage 2 on a new start commit after
  the DS-308 merge; the 14 base items ruling and the executor's five implementation choices written in.
