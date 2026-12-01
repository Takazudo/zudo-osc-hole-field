# JR pilot routing brief, with the keep-out trim (DS-248 routing step, DS-291, DS-295, DS-296), Revision 3

Status: Revision 3 after the focused recheck (da14f249) and stage 0 (c5e30435). Stages 1 to 3 may run. Limits
ASSUMED. Nothing adopted; #318 stays HOLD. Every schematic and PCB here is an
unvalidated draft. A routed pilot is not order-ready and is never described as such.

## Principle

JR (`osc-jack-right`) is routed first, as a pilot, on a copy of its variant candidate. The pilot shows whether the
re-placed board routes on six layers under the project's classes and the two FH12 rules, and what the JL, K, P and
EL briefs must change. Critical nets are routed first and by a stated order, as a designer would. The router then
takes the rest. No part moves. Every compromise is reported. The pilot uses no neck-down: every track is at its
class width or wider, 0.20 mm at least.

## Base

| Input | Pin |
| --- | --- |
| JR stage 3 board copy | `boards.sha256` (175 entries), durable `/mnt/project-files/osc-fh12-variant/stage3/` |
| JR rule copy (`.kicad_dru` with the DS-290 comment, rule 1 and rule 2) | `fh12s3r-boards.sha256` (178 entries, `bba71fee…`), durable `/mnt/project-files/osc-fh12-variant/stage3-rules/`; the JR board is byte-equal in both copies (`482024a5…`) |
| Board definition | `design/boards/osc-jack-right.json`, read only |
| JR variant netlist | `.circuit-cache/fh12-variant/run/netlists/osc-jack-right.net`, SHA-256 `045508fa…` |
| Allocation | `scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json`, SHA-256 `8c1bee03…` |
| Lock | `design/grid/placements.lock.json`, SHA-256 `297300b0…8dbe8` |

The stage 3 copies and the rule copies are not written. Work copies sit two folders below the repository root, so
that `${KIPRJMOD}/../../` in the library tables resolves:

| Copy | Path |
| --- | --- |
| Preparation and critical nets | `.circuit-cache/jr-pilot-prep/` |
| Router attempt n (1 to 3) | `.circuit-cache/jr-pilot-a<n>/`, each a fresh copy of the stage 2 board |
| Replay of an attempt | `.circuit-cache/jr-pilot-r<n>/` |
| Scratch for stage 0 probes | `.circuit-cache/jr-pilot-s0/` |

## Start

- `bash scripts/checks/regen-all.sh`. Any tracked regeneration is committed first. The start commit is recorded
  after that commit; the Inputs row and the tracked-file STOP apply from there.
- No other task in this worktree runs `regen-all.sh` at the same time.
- `pnpm circuit:check` before and after.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip.
- The router is the digest-pinned Freerouting image of `scripts/pcbgen/router.env`, offline, through
  `scripts/pcbgen/route.sh`. A missing or unpinned image is a failure.
- Heavy runs go through the machine's heavy-run guard.
- `git add` by path only, under `scripts/stack/studies/jr_pilot/`.
- Do not edit `scripts/stack/studies/fh12_variant/variant.py`, `design/`, `boards/` or any generator.
- A cache export with a time stamp is hashed raw and with its date line removed.

## Commands, as they are meant

| Step | Command |
| --- | --- |
| DRC | `kicad-cli pcb drc --schematic-parity --refill-zones --format json --severity-all`, through `scripts/kicad/run.sh`, with `ratsnest.py` for the complete native ratsnest. `check.sh` is not used: it takes a board id and writes under `boards/` |
| Router attempt | `bash scripts/pcbgen/route.sh osc-jack-right --board <attempt copy> --threads <N> --timeout-sec <T> --heap-mb 4096`, with N = min(4, half the host CPU count) and T = 3600 on attempt 1; T may be 7200 on attempt 2 or 3 if the attempt before timed out. N, T and `nproc` are recorded per attempt |
| Replay from a session file | `route_kicad.py finish osc-jack-right --board … --ses … --stats …`, through `scripts/kicad/run.sh` |
| Finishing | `finish_routes.py` with `--max-rips 0`, through `scripts/kicad/run.sh` |

`route.sh` exits 2 or 3 on an incomplete or timed-out run. The study's wrapper records the exit code and goes on.

## Stage 0, inventory and probes, no edits to any candidate

Report all of this. The brief review already found the figures in brackets; confirm them.

1. **Copper today.** Tracks, arcs and vias on the JR copy (0, 0, 0), the pours (5, with their UUIDs), and the
   unconnected count from the complete native ratsnest, not the capped DRC list.
2. **Layers and classes.** Stackup roles and net classes from the board definition against the copy's
   `.kicad_pro` (Default 0.2/0.2; Rails 0.4/0.25 for +12V, −12V, +5V; Ground 0.5/0.25 for AGND). The layer type of
   each copper layer on the copy.
3. **Neck-down areas.** The 44 areas against today's IC pin rows: rows covered, rows without an area, areas
   covering no row. What the default mode of `neckdown_areas.py --board` would redraw, and the IC list it uses.
   A different IC list is reported, not written.
4. **Zones.** Every zone in the definition and on the copy: name, net, layers, clearance, priority. Name
   `agnd_plane` (In1.Cu), `+12V_plane` (In4.Cu), the −12V fill on In3.Cu and the AGND surface fills.
5. **Keep-outs.** The 43 `future-output-protection-BCu-*` areas (494.28 mm²; BCu-1, BCu-19 and BCu-31 are
   28.49 mm² each) and what they forbid. The three overlaps: BCu-19 with J701901 (21.77 mm²), BCu-31 with J701701
   (17.88 mm²), BCu-1 with J701801 (14.32 mm²). Free rear area: on B.Cu, inside the reserve rectangle
   `[177.5, 143, 310, 161]` (panel frame), clear of every courtyard, pad and remaining keep-out. List candidate
   replacement rectangles.
6. **FH12 on JR.** The seven FH12-40S parts on B.Cu (J701301 to J701901, links L01 to L07): nets per land from the
   allocation, AGND lands per connector (20 to 28), and the 14 mounting pads with their nets. The owner bundle
   `component-hirose-fh12-0-5sh` on the mounting tabs (metal fitting, net UNASSIGNED).
7. **Critical net lists**, each as a count and a list, with the producer named
   (`scripts/stack/studies/front_replace/metrics.py`, or the record that holds the set):
   - link nets: every net on an FH12 land (118 signal lands);
   - rails: +12V, −12V, +5V. Local reference nets are listed apart; they are Default class;
   - bypass pairs (M1): each supply pad with its bypass rail pad, same face or opposite face;
   - inverting nodes (M2): the pad sets;
   - jack and pot nets within 10 mm of their hardware pad (M3).
8. **Fixed hardware.** Every locked or through-hole pad that a critical net must reach, and the layers open to it.
9. **Plane probe, on a scratch copy.** Add the two rule areas of stage 1 step 5, export the DSN as `route.py` does,
   and show that In1.Cu and In4.Cu each carry a wire keep-out over the outline. If they do not, repeat with the
   two layers set to type `power` and show what the DSN then offers the router. Report both results.
10. **Prepared-DRC probe, on a scratch copy.** With the keep-out trim applied, run the DRC that `route.py` runs
    before routing and list every parity item and every error-severity rule item.

## Stage 1, preparation on `.circuit-cache/jr-pilot-prep/`

Each step writes a record in `prep.json`. Nothing here moves a part.

1. **Clean base.** Today's copy has no tracks, arcs or vias, so this step is expected to change nothing. If
   stage 0 item 1 finds any, remove them and record the counts. Zones stay.
2. **Keep-out trim.** BCu-19, BCu-31 and BCu-1 are cut back by the native courtyard polygons of J701901,
   J701701 and J701801, with no margin. The debit is 53.55 mm² of 494.28 mm² (53.97 mm² by courtyard boxes, for
   reference). A replacement keep-out of at least 54 mm² and at most 60 mm² is added inside the first candidate
   rectangle of stage 0, `[202.6, 146.9, 217.4, 153.1]` (panel frame, B.Cu), with the same properties as the
   others, and the allowance is recorded as whole. The other 40 keep-outs do not change. If KiCad still reports an item where a courtyard only touches a trimmed
   area, return the case to the design authority; do not add a margin.
3. **Neck-down areas removed.** The 44 neck-down rule areas are removed from the pilot copy and recorded with
   their UUIDs. They are stale (43 of 97 ICs covered), and the DSN export turns each into a full keep-out on four
   layers. `neckdown_areas.py` is not run. Attempt copies therefore carry none.
4. **Rules.** The rule file is byte-equal to the rule copy's file: the two neck-down rules, the DS-290 comment,
   rule 1 (two pads of one FH12, 0.20 mm) and rule 2 (FH12 pad against track or arc, 0.20 mm). With no neck-down
   area on the board the two neck-down rules match nothing. Rule 2 sets 0.20 mm for a Rails or Ground track
   against an FH12 land; that is the expected relaxation.
5. **No signal on In1 and In4.** Two rule areas over the board outline, on In1.Cu and on In4.Cu, named
   `jr-pilot:no-signal:In1.Cu` and `jr-pilot:no-signal:In4.Cu`, disallowing tracks only. Vias, pads and zone fills
   are allowed. If stage 0 item 9 showed that the DSN carries no keep-out from them, set the two layers to type
   `power` on the copy and say so.
6. **Mounting pads are not touched here.** They keep their `unconnected-(…)` nets until stage 3, because
   `route.py` refuses a board with parity items.

At the end of stage 1 the DRC must show 0 parity items and 0 error-severity rule items.

## Stage 2, critical nets, in this order

Routed by a deterministic script in the study. Each class is checked on its own scope before the next starts.
Every track and via gets a recorded UUID, geometry, layer, width and net.

| Order | Class | Scope that must be complete |
| --- | --- | --- |
| 1 | FH12 escapes | each land leaves at a track width of 0.25 mm or less, straight for at least 0.5 mm, to a via or to a track end clear of the land row. No via in a land. AGND lands reach the In1 plane by the shortest via |
| 2 | Bypass (M1) | each bypass rail pad to its supply pad on the outer layer, pad to pad, and each to its plane by its own via. For an opposite-face pair, the via sits within 2.0 mm of the supply pad; every distance is reported |
| 3 | Rails | each rail pad to its plane (In4 for +12V, the In3 fill for −12V) or to a Rails-class track. Local reference nets are routed at Default width. No rail track crosses an inverting node |
| 4 | Inverting nodes (M2) | pad to pad, on the pads' own layer; a via only where the pads are on opposite faces. Track length and via count per node are reported |
| 5 | Jack and pot nets (M3) | from the hardware pad to their first part |

No track is narrower than 0.20 mm and no clearance relies on a neck-down rule. The 16 local reference nets are
routed at Default width.

Escapes may lie in the trimmed part of a keep-out only. No copper enters the remaining keep-outs. In1 and In4
carry no signal track. In3 carries inner signals with the −12V fill.

At the end of stage 2 the DRC must again show 0 parity items and 0 error-severity rule items. If it does not, the
router attempts are recorded as not run, with the items listed, and the Critical nets row fails.

## Stage 3, the remainder

1. **Attempts.** At most three, each on its own fresh copy of the stage 2 board, with the command in the table
   above. `--max-passes` may be raised once, on the third attempt. Each attempt keeps its DSN, its session file
   if one exists, its log and its exit code, all hashed, with N, T and `nproc`. Before the first attempt, check
   in the DSN that In1.Cu and In4.Cu each carry the full-outline wire keep-out and that no other keep-out comes
   from a rule area that forbids nothing.
2. **Attempt results.** `TIMEOUT DRAFT` and `ROUTER FAILED DRAFT` are attempt results, recorded with the log. If
   no attempt yields a session file, Completion reports the stage 2 board and the Reproducibility row for the
   router part is NOT RUN with that reason.
3. **Best attempt.** The one with the fewest unconnected items, then the fewest vias.
4. **Critical copper check.** After import, every stage 2 track and via is present with unchanged geometry,
   layer, width and net.
5. **Finishing.** `finish_routes.py --max-rips 0` once on the best attempt, then the critical copper check
   again. If the check fails after finishing, the pre-finishing board is the result and finishing is recorded as
   dropped, with the items it removed or changed.
6. **Mounting pads.** Now the 14 FH12 mounting pads take AGND on the board. Each is connected by the AGND surface
   fill or by one via to In1. A pad that cannot be connected without moving copper is listed under Completion.
7. **Final refill and DRC**, with the commands in the table above.
8. `replicate.py` is not used unless stage 0 shows blocks that are still exact translations of one another.

Freerouting and `finish_routes.py` see class rules only. They keep 0.20 or 0.25 mm at FH12 lands. Neck-down use is
0 by construction in this pilot.

## Acceptance

| Row | Term |
| --- | --- |
| Inputs | stage 3 copies and rule copies equal to their hash lists before and after; netlist `045508fa…` and allocation `8c1bee03…` unchanged; lock byte-equal; from the start commit, `git status` shows changes only under `scripts/stack/studies/jr_pilot/` |
| Placement | 0 footprints moved, rotated or flipped against the stage 3 JR copy |
| Keep-outs | 3 trimmed by exactly the native FH12 courtyard polygons (53.55 mm²); 40 unchanged; one replacement area of 54 to 60 mm² added; the two `jr-pilot:no-signal` areas added; the 44 neck-down areas removed; `items_not_allowed` 0 (was 14) |
| Rule file | byte-equal to the rule copy's `.kicad_dru` |
| Prepared board | 0 parity items and 0 error-severity rule items at the end of stage 1 and of stage 2 |
| Critical nets, stage 2 | each class complete on its scope in the stage 2 table |
| Critical nets, final | every critical net complete, or listed under the first STOP with the part and the move that would clear it |
| Critical copper preserved | every stage 2 track and via present and unchanged after import and after finishing; or finishing dropped and recorded |
| FH12 escapes | every land escaped at 0.25 mm or less; no via in a land; 0 `clearance` items with an FH12 pad as either item; rule 1 and rule 2 the only relaxations used there, Rails and Ground tracks at 0.20 mm against a land included |
| Planes | 0 signal tracks on In1.Cu and In4.Cu; `agnd_plane` and `+12V_plane` each one connected area after refill, or every island listed; islands of the −12V fill on In3.Cu counted and listed. The F.Cu and B.Cu AGND surface fills are counted, not required to be one area |
| Mounting pads | 14 on AGND; each connected, or listed under Completion |
| DRC, new copper | 0 `clearance`, `shorting_items`, `track_width`, `hole_clearance`, `copper_edge_clearance` and `items_not_allowed` items; every other type listed with a cause |
| Parity, final | exactly the 14 mounting-pad net items; 0 others |
| Completion | the unconnected count from the complete native ratsnest. Target 0. Above 0, every open connection is listed with its nets, its place and a cause: no channel, no layer, keep-out, hardware pad, rule, time limit, no channel at an IC pin row (counted apart) |
| Figures | routed and open nets, vias, track length by layer, 0 segments under 0.20 mm width, and per attempt: exit code, time, memory, passes |
| Reproducibility | stages 1 and 2 byte-identical on a second run. From each kept session file: replay, finishing, mounting pads, refill and DRC give byte-identical boards and records on a second run, with native DRC compared by parity items, courtyard items, per-type and unconnected counts; a capped type is a floor (DS-287). A second router run from the same DSN is compared by counts and reported, not gated. With no session file, the router part is NOT RUN |
| Exit | any STOP or failed row other than Completion exits non-zero |
| Durable copy | the pilot board, rule file, records, DSN and session files, logs and reports under `/mnt/project-files/osc-fh12-variant/jr-pilot/` with a hash list |

An open non-critical connection is a pilot result. It is returned, not hidden and not forced.

Output: `scripts/stack/studies/jr_pilot/` with `stage0.json`, `prep.json`, `critical.json`, `result.json`,
pictures of each face and each inner layer, and a README whose headings state the results. The README ends with
"What the JL, K, P and EL briefs should change", from the pilot's evidence.

## STOPs

Return to the design authority with figures.

- A critical net cannot be completed without moving a part, entering a remaining keep-out or breaking a class
  clearance. List the part and the move that would clear it; do not move it.
- An FH12 land cannot escape under rule 1, rule 2 and a 0.25 mm track.
- Neither the two rule areas nor the `power` layer type keeps the router off In1 and In4; or copper would be
  needed on In1 or In4 for a signal.
- A trimmed keep-out still reports a footprint or pad item at an edge contact.
- The owner bundle forbids AGND on the mounting tabs.
- A fixed hardware pad cannot be reached on any layer.
- A jack, pot or toggle would have to move; any lock byte change.
- A stage 3 copy, a rule copy, the netlist or the allocation differs from its pin.
- The router image is missing or not digest-pinned; the oracle is missing.
- A tracked file outside the study directory changes after the start commit.
- `route.py` refuses the run on a resource bound (threads, heap or time limit).
- The DSN of an attempt copy carries a keep-out other than the two no-signal areas, the output-protection areas
  (43 plus the replacement, as listed in `prep.json`) and the board's own.
- A critical net cannot be completed at class width without a neck-down. List the IC and the pins.

Not a STOP: a router time-out or failure (an attempt
result); open non-critical connections after three attempts; a mounting pad left unconnected (listed).

## NOT RUN, to be listed in the result

- Any electrical check of the routed copper: current capacity, voltage drop, return paths, crosstalk, stability.
- Plane and stitching review beyond the island count.
- The fabricator's review; the 0.20 mm mask web at the FH12 lands; solder bridging.
- The mounting-pad assignment in the variant source, for all 248 pads: after tasks C and D merge.
- Neck-down routing: areas regenerated for today's placement, and the router driven with the neck-down keep-outs
  filtered from the DSN. Ruled after the pilot, from its "no channel at an IC pin row" count.
- #59: what the output-protection reserve needs, and its geometry.
- Via sites for "M1 by via" as a qualified decoupling path; distances only are reported.
- Physical fit of anything; a first article.
- JL, K, P and EL routing.

## Revision log

- Revision 1: first brief, DS-296.
- Revision 2: applies DS-298 after the brief review at a9fc6131, findings B1 to B5 and N1 to N9.
- Revision 3: applies DS-299 after the focused recheck at da14f249 (R1 threads, R2 option (b): no neck-down) and stage 0 at c5e30435 (native-polygon trim, replacement keep-out).
