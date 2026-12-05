# JR pilot 7: two finishing tools on the routed board (DS-331)

Status: Revision 1, no brief review; a result review follows. Limits ASSUMED. Nothing adopted; #318 stays
HOLD. Every schematic and PCB here is an unvalidated draft. A routed pilot is not order-ready and is never
described as such. The boards here are scratch study boards.

## Purpose

JR pilot 6b left 282 open edges on eight layers, and relief inside the regions gained 7 pins. Two tools have
not been tried on a board that is already mostly routed: Freerouting as a finisher, and a smaller signal via.
This pilot measures each from the same starting board, so the owner can be asked how to close the remainder
with real figures. No part moves. The smaller via is a conditional measurement, not a design change.

## Inputs, pinned

| Input | Pin |
| --- | --- |
| Starting board | JR pilot 6b's final board with its rule and project files, from `/mnt/project-files/osc-fh12-variant/jr-pilot6b/`, by its hash list |
| Records | pilot 6b's `open-edges-final.json` and `swaps.json`; pilot 6's `route-8l.json` and `fanout-8l.json`, for the class of every copper item |
| Scripts | `scripts/stack/studies/jr_pilot6/` and `jr_pilot6b/` (fan-out, class 9, swap pass, sort); `scripts/pcbgen/route.sh` and `route.py`; the DS-328 re-identification script |
| Board definition | `design/boards/osc-jack-right.json`, eight layers, read only |
| Lock | `design/grid/placements.lock.json`, SHA-256 `297300b0…8dbe8` |

Work copies: `.circuit-cache/jr-pilot7-start/` (seeded, checked, never written), `jr-pilot7-a<n>/`,
`jr-pilot7-b/`, `jr-pilot7-r<n>/`. Output: `scripts/stack/studies/jr_pilot7/`. Study scripts are copied with
paths by argument; the diff is recorded and every change beyond paths and these terms is listed.

## Start

- `bash scripts/checks/regen-all.sh`; any tracked regeneration is committed first, and the start commit is
  recorded after it.
- `pnpm circuit:check` before and after.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip.
- The router is the digest-pinned Freerouting image of `scripts/pcbgen/router.env`, offline, run with no
  network. Its attempts to reach an outside host are recorded as blocked.
- Heavy runs go through `$HOME/.claude/scripts/heavy-guard.sh`, with `HEAVY_GUARD_MAX_RUN` set to the step's
  limit plus 3,600 s. The branches do not run at the same time; the slot is shared with wt-b.
- `git add` by path only, under the output folder. No force push, no amend.
- Do not edit `design/`, `boards/`, `scripts/pcbgen/`, the variant source, any generator or another study
  folder. No script reads another worktree's cache by path. No package is installed.

## Stage 0, the common start

1. Seed the starting board and check it against its hash line.
2. Apply the DS-328 re-identification to its −12V and +12V plane zones. The diff shows only those UUIDs and
   their references. This is the common start; it is hashed.
3. On the common start: parity 0, 0 error-severity items, 282 refilled open edges with pilot 6b's sort
   (175 and 107). A difference is explained before any branch runs.
4. Record the board's and project's via limits: minimum via diameter, drill and annular ring, and the Default
   class via.
5. Name the copper classes: "kept" is everything of classes 1 to 6 and 8; "free" is the Default-class copper
   of classes 7 and 9 and of the swap pass.

## Branch A, Freerouting as a finisher

On a copy of the common start, `route.sh --no-fanout`, 4096 MB heap, threads min(4, half the host CPU count),
recorded with `nproc`.

- Before the run, the DSN is checked: eight copper layers; wire keep-outs on the plane layers In1.Cu, In4.Cu
  and In5.Cu; structure keep-outs equal to the board's rule areas; neck-down areas not exported as keep-outs
  (if they are, they are removed on the copy, as the earlier pilots did, and that is said); existing wires
  present.
- Attempt 1: `--max-passes 3` (ASSUMED), time limit 14,400 s.
- Attempt 2, same limit, `--max-passes 8`, only if attempt 1 ended normally with a session and with fewer open
  edges than the start. No attempt 3.
- A time-out leaves no session and is a result.
- After the import that `route.py` runs: every kept item must be present and unchanged. If the router changed
  or removed kept copper, that attempt's board is rejected and the count of changed items is the result. Free
  copper may be changed.
- `finish_routes.py` is not run.

## Branch B, a 0.45/0.20 mm signal via, conditional

On a scratch copy of the common start. New Default-class vias are 0.45 mm with a 0.20 mm hole. Rails and
Ground vias, existing vias and every track rule are unchanged. If the project's via minima forbid this size,
only those minima are lowered on the scratch copy, and the changed values are listed.

1. Fan-out, signal pins only: every signal pin still unsited is tried again with the smaller via, same
   reaches and legality.
2. Class 9 terms on every open edge, including the neck-down retry.
3. The swap pass of pilot 6b, on the refilled basis, one pass plus a second if the first kept a swap, safety
   stop at 14,400 s.

Kept copper is never lifted. After each step: DRC 0 parity and 0 error-severity items.

## Stage 3, per branch

Final refill and DRC (`kicad-cli pcb drc --schematic-parity --refill-zones --format json --severity-all` through
`scripts/kicad/run.sh`, with the complete native ratsnest). Open edges sorted "no via site", "no channel" or
"other", per region, with unsited pins by class and cause.

## Acceptance

| Row | Term |
| --- | --- |
| Inputs | starting board equal to its hash before and after; lock byte-equal; from the start commit, `git status` shows changes only under the output folder |
| Common start | the re-identification diff holds only the two UUIDs and their references; parity 0; 0 errors; 282 open edges with pilot 6b's sort |
| Placement | 0 footprints moved, rotated or flipped on any board |
| Branch A | per attempt: flags, threads, `nproc`, limit, exit, `router_runtime_sec`, memory, routing-pass lines quoted, session or none; kept copper unchanged or the attempt rejected with the count; blocked outside requests listed |
| Branch B | signal pins sited with the smaller via; connections completed in class 9 and by swaps; vias added at 0.45/0.20 mm; the scratch minima changed, if any |
| Completion | per branch: refilled open edges against 282, sorted, per region; unsited pins by class and cause; −12V and +12V planes one area each; 0 signal tracks on plane layers |
| DRC and parity | per branch board: the six forbidden types absent, parity 0; on branch B the DRC is run with the scratch minima and says so |
| Copper | per branch: added and removed length and vias by net class and layer; free copper changed by branch A |
| Comparison | one table: pilot 6b, branch A, branch B: open edges and sort, unsited signal pins, vias, track length by layer, process and wall time |
| Reproducibility | branch B a second time byte-identical if its process time is under 3,600 s, else its fan-out step only. Branch A: replay from each kept session; a second router run is not required |
| Exit | non-zero on a STOP or a failed Inputs, Common start or Placement row. Open edges, a time-out and a rejected attempt are results |
| Durable copy | the common start, both branch boards, DSN and session files, records and logs under `/mnt/project-files/osc-fh12-variant/jr-pilot7/` with a hash list |

Output: `stage0.json`, `branch-a.json`, `branch-b.json`, `open-edges-a.json`, `open-edges-b.json`,
`result.json`, pictures per copper layer and branch, and a README whose headings state the results. It ends
with "What each tool closed and what a person would still have to route", from the comparison table, with no
recommendation and no statement that a smaller via is acceptable.

## STOPs

Return to the design authority with figures.

- The starting board differs from its hash, or the common start does not show 282 open edges and no cause is
  found.
- The DSN lacks a plane-layer keep-out or carries one outside the expected set.
- `route.py` refuses a run on a resource bound, or the router image is missing or not digest-pinned.
- A branch B step ends with a DRC error-severity or parity item, or changes kept copper.
- A term of this brief cannot be applied without changing its meaning. Say which.
- Any lock byte change; a tracked file outside the output folder changes; the oracle is missing.

Not a STOP: a router time-out; an attempt with no session; an attempt rejected for changing kept copper; no
pin freed by the smaller via; open edges at the end; one branch failing while the other can still run.

## NOT RUN, to be listed in the result

- Whether a 0.45/0.20 mm via is acceptable at 2 oz: annular ring, plating, current, the fabricator's review.
  The capture gives a ring row for PTH only. No supplier is contacted.
- Any electrical check of the routed copper, including what Freerouting adds.
- Placement relief, part shifts and any placement change; level 2 of the relief study is not replayed.
- Hand finishing; via in the pad for signal pins.
- The eight-layer stackup itself; cost; no quote is requested.
- Finishing by `finish_routes.py`; neck-down source lists and In6.Cu neck-down areas.
- JL, K, P and EL routing.

## Revision log

- Revision 1: first brief, DS-331, after the JR block relief study.

## Addendum 1: neck-down areas filtered from the DSN only (DS-333)

Applies to branch A of the DS-331 brief. Everything not named here stands.

### Replaced term

The sentence "if they are, they are removed on the copy, as the earlier pilots did" is withdrawn. The
neck-down areas are never removed from the board.

### DSN filter

- After the DSN is exported and before the router starts, remove from the DSN the structure keep-out entries
  that correspond to the board's neck-down areas, and only those. An entry corresponds when its layer and its
  polygon equal a neck-down area's, within the DSN's coordinate rounding.
- Expected: 176 entries removed, 114 kept. The kept entries must equal the board's other rule areas, with the
  wire keep-outs on In1.Cu, In4.Cu and In5.Cu among them. Any other count is a STOP.
- `scripts/pcbgen/` is not edited. If `route.py` offers no way to insert the step, a copy of `route.py` in the
  study folder gets that one step; its diff against the original is recorded and holds nothing else. The
  router image, flags, heap, threads, limits and import are unchanged.
- The filtered and unfiltered DSN are both kept, with their hashes and the list of removed entries.

### Checks

- The prepared DRC on the board, with its areas, shows 0 error-severity items before the run.
- The router's log lines about existing wires that break its own clearance are quoted in `branch-a.json`.
- After the import, the native DRC runs on the board with its areas. Kept copper present and unchanged, or the
  attempt is rejected, as before.
- New router copper inside a neck-down area is counted by width and by clearance to Default-class copper.

### Added STOP

- The filter cannot be applied without editing `scripts/pcbgen/` and a study copy of `route.py` is not
  feasible. Branch A is then recorded as stopped, with the 290, 114 and 176 counts and the five clearance
  items, and the pilot goes on with branch B alone.

### Added NOT RUN

- Routing by Freerouting under the neck-down term: the router works at 0.20/0.20 mm inside the areas.
