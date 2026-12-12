# JR pilot 5: rail and ground fan-out corrected, on both stackups (DS-315)

Status: Revision 1, no brief review; a result review follows the run. Limits ASSUMED. Nothing adopted; #318
stays HOLD. Every schematic and PCB here is an unvalidated draft. A routed pilot is not order-ready and is never
described as such. The eight-layer copy is a scratch study board, not a proposal.

## Principle

The relief analysis (`scripts/stack/studies/jr_relief_analysis/`, c01732d1) showed that 190 pins per branch
could not be fanned out because the stub of a rail or ground pin was held at full class width on fine-pitch
packages. Pilot 5 repeats pilot 4 with that one term changed, on both stackups, so the effect can be read.
No part moves, no via size changes, no rule file changes.

## Base

| Input | Pin |
| --- | --- |
| JR board, mounting pads on AGND | `/mnt/project-files/osc-fh12-variant/mount-agnd/boards/mnta-osc-jack-right/`, by its lines in `mount-agnd-boards.sha256` (board `f739e8ac…`) |
| JR rule and project files, netlist | as pilot 3's `stage0.json` |
| Board definition | `design/boards/osc-jack-right.json`, read only |
| Pilot 4 scripts and records | `scripts/stack/studies/jr_pilot4/` at the commit holding its record fixes; durable `/mnt/project-files/osc-fh12-variant/jr-pilot4/` with its hash list |
| Relief analysis | `scripts/stack/studies/jr_relief_analysis/` at c01732d1: `analysis.json`, `pins-6l.json`, `pins-8l.json` |
| Lock | `design/grid/placements.lock.json`, SHA-256 `297300b0…8dbe8` |

Work copies: `.circuit-cache/jr-pilot5-base/` (seeded, checked, never written), `jr-pilot5-prep/`,
`jr-pilot5-6l/`, `jr-pilot5-8l/`, `jr-pilot5-r<n>/` (replays). Output: `scripts/stack/studies/jr_pilot5/`.

Pilot 4's scripts and the analysis's cause script are copied into the output folder with paths by argument and
the guard prefix `.circuit-cache/jr-pilot5-`. No pilot 5 script reads another study's cache folder. The diff
against pilot 4 is recorded, and every change beyond paths and the terms of this brief is listed.

## Start

- `bash scripts/checks/regen-all.sh`; any tracked regeneration is committed first, and the start commit is
  recorded after it. No other task in this worktree runs it at the same time.
- `pnpm circuit:check` before and after.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip. If the Docker
  daemon is down, it is restarted and the step starts again in fresh folders; no partial output is reused.
- No Freerouting run. Heavy runs go through `$HOME/.claude/scripts/heavy-guard.sh`, with `HEAVY_GUARD_MAX_RUN`
  set to the step's limit plus 3,600 s. The two branches do not run at the same time.
- `git add` by path only, under `scripts/stack/studies/jr_pilot5/`.
- Do not edit `design/`, `boards/`, the variant source, any generator or another study folder.
- No script reads another worktree's cache by path. Pictures are `.svgz`. No package is installed.

## Stage 0 and stage 1

- The base and netlist checks; the 14 known `items_not_allowed` base items are the allowance.
- The stage 1 board must equal `aaea92b8…`, with 0 parity and 0 error-severity items.
- The 8L starting copy is made by pilot 4's corrected transform and must equal pilot 4's, by the hash in its
  durable list.
- Stage 0 also records, without using them: what the 44 neck-down rule areas removed in stage 1 would allow
  (width and clearance), and how many of the 190 pins lie inside one.

## Terms

Everything is as pilot 4's brief, Revision 1, on both branches (6L with −12V routed as tracks; 8L with the
−12V plane on In4.Cu, +12V on In5.Cu and signals on In6.Cu), except class 6 for rail and ground pins.

**Classes 1 to 5** run unchanged. On each branch the board after class 5 must equal pilot 4's, by hash.

**Class 6, a +12V, −12V or AGND pin.** The rungs are tried in order; the first that is legal is kept. Pins are
taken part by part as before.

- **a. Class stub.** As pilot 4: a stub at class width to a class via, reach 1.0, then 2.0, then 3.0 mm.
- **b. Necked stub.** The stub is as wide as the pad measured across the stub's direction, capped at class
  width and never under 0.20 mm. It leaves the pad along the pad's long axis, away from the part's centre,
  straight, for at most 1.5 mm (ASSUMED), and ends in the class via; a second segment at class width may
  follow the neck to reach a site within the 3.0 mm reach. The via and every segment keep the net class's
  clearance to other nets.
- **c. Same-face join.** A track at the rung a or b width, at most 1.5 mm long, to copper of the same net on
  the pin's face: a track, a via, the local fill, or another pad of that net. No via is added. On 6L, −12V
  may join −12V copper but the In3.Cu fill does not count. The pin counts as sited only if the copper it joins
  is itself connected to its plane or tree at the end of the class; otherwise it is listed.
- **d. Exposed pad.** A pad that is the exposed pad of its package (TMUX7412FRRPR pad 17 and any other the
  footprint marks so) may take one Ground-class via inside the pad, at least 0.25 mm inside its edge. No other
  pad gets a via in the pad, apart from TP990013, TP990015 and TP990017 as before.

Clearance checks in rungs b to d use the net class's clearance with no added margin where the geometry is
exact (a straight stub collinear with its pad); elsewhere the 0.01 mm margin stays. The native DRC after the
class is the gate. A signal pin is fanned out exactly as in pilot 4.

Per pin the record gives the rung, width, length and via. A pin with no legal rung is listed with its cause,
by the analysis's cause script.

**Classes 7 to 9** run unchanged, with the link budget of 1,000,000 expansions.

After every class: DRC 0 parity and 0 error-severity items; earlier copper unchanged; plane and fill areas
recorded. An incomplete class 3 to 9 is a result and the run continues. Each branch has a safety stop at
14,400 s of router process time.

## Stage 3, per branch

Final refill and DRC (`kicad-cli pcb drc --schematic-parity --refill-zones --format json --severity-all` through
`scripts/kicad/run.sh`, with the complete native ratsnest). `finish_routes.py` is not run. Open edges are sorted
"no via site", "no channel" or "other", per region and per 5 mm cell, with copper use per signal layer and one
picture. The unsited pins are given their main cause in the analysis's table form: own part at share 1.0, own
part below 1.0, earlier copper, opposite-face pad, keep-out, node copper; by Ground, Rails and Signal.

## Acceptance

| Row | Term |
| --- | --- |
| Inputs | every base equal to its pin before and after; lock byte-equal; from the start commit, `git status` shows changes only under `scripts/stack/studies/jr_pilot5/` |
| Scripts | the diff of the copied scripts against pilot 4 is recorded; changes beyond paths and terms are listed |
| Placement | 0 footprints moved, rotated or flipped on either branch |
| Preparation | stage 1 board equal to `aaea92b8…`; 8L starting copy equal to pilot 4's; 0 parity and 0 error-severity items |
| Equality through class 5 | each branch's board after class 5 equal to pilot 4's |
| Fan-out | per branch: rail and ground pins sited by rung a, b, c and d, and unsited by cause; the 190 pins of the analysis listed with their outcome; signal pins sited, expected equal to pilot 4 or each difference explained |
| Neck geometry | 0 segments under 0.20 mm; every necked stub at most 1.5 mm; every rung c join at most 1.5 mm; every rung d via inside an exposed pad |
| Classes, per branch | per class: connections given, completed, open by cause, process time; M2 nodes of 56; link connections of 184; DRC 0 and 0 and earlier copper unchanged after each class |
| −12V, per branch | 6L: −12V edges open on the ratsnest without the In3.Cu fill. 8L: −12V plane one area, pins with no tap listed |
| Completion, per branch | open edges of the complete native ratsnest. Target 0. Each open edge listed with nets, place, cause and sort |
| Planes | 0 signal tracks on plane layers; plane and fill areas after each class |
| DRC, new copper | per branch: 0 `clearance`, `shorting_items`, `track_width`, `hole_clearance`, `copper_edge_clearance` and `items_not_allowed` items; other types listed with a cause; capped counts named |
| Parity | 0 on both branches |
| Comparison | one table, refilled basis: pilot 4 and pilot 5 for 6L and 8L: open edges and their sort, unsited pins by class, M2 nodes, link connections, vias, track length by layer, peak and mean copper use, router process time and wall time |
| Reproducibility | a second run of class 6 on each branch from its board after class 5 is byte-identical (DS-287 terms for DRC). A full second run is not required |
| Requests | per branch: the pins still unsited with cause, the node pads over 10 mm, the regions holding the open edges; and which of the analysis's shifts still bear on an unsited pin |
| Exit | non-zero on a STOP or a failed Inputs, Placement, Preparation, Equality through class 5, Neck geometry or Parity row. An incomplete branch is a result |
| Durable copy | both final boards, the boards after classes 5 and 6, per-class proposals and records, logs and reports under `/mnt/project-files/osc-fh12-variant/jr-pilot5/` with a hash list |

Output: `scripts/stack/studies/jr_pilot5/` with `stage0.json`, `prep.json`, `route-6l.json`, `route-8l.json`,
`fanout-6l.json`, `fanout-8l.json`, `open-edges-6l.json`, `open-edges-8l.json`, `copper-use-6l.json`,
`copper-use-8l.json`, `result.json`, pictures per copper layer and branch, and a README whose headings state
the results. The README ends with "What the corrected fan-out changed and what is still open", from the
comparison table, and makes no recommendation and no cost statement.

## STOPs

Return to the design authority with figures.

- A base differs from its pin; the stage 1 board or the 8L starting copy differs from its hash.
- A branch's board after class 5 differs from pilot 4's.
- Class 6 ends with a DRC error-severity item that comes from a rung b, c or d item. Give the items, the rule
  and the measured values; do not widen or remove them to pass.
- FH12 escapes or bypass (M1) cannot be completed on a branch.
- Any other class ends with a DRC error-severity item or a parity item, or changes earlier copper.
- A signal would need copper on a plane layer.
- A term of this brief cannot be applied without changing its meaning. Say which.
- Any lock byte change; a tracked file outside the study folder changes; the oracle is missing.

Not a STOP: a pin with no legal rung; a rung c join whose copper ends unconnected (listed); open edges at the
end; the safety stop; one branch failing while the other can still run.

## NOT RUN, to be listed in the result

- Any electrical check: current in a necked ground stub, ground impedance at the switches and amplifiers,
  voltage drop, return paths, crosstalk, stability.
- Thermal effect and solder wicking of a via in an exposed pad; via-in-pad qualification.
- A smaller signal via, and the via annular ring at 2 oz; the capture gives a ring row for PTH only.
- Part shifts from the relief analysis; any placement change.
- The eight-layer stackup itself: thicknesses, via aspect ratio, cost, supply at 2 oz. No quote is requested.
- The fabricator's review; the 0.20 mm mask web at the FH12 lands; solder bridging.
- Freerouting; neck-down rule areas (recorded only); finishing by `finish_routes.py`.
- #59 output-protection geometry; qualified "M1 by via" sites.
- Physical fit and any first article.
- JL, K, P and EL routing.

## Revision log

- Revision 1: first brief, DS-315, after the JR relief analysis.
