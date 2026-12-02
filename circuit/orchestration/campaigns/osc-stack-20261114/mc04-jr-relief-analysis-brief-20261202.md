# JR relief analysis: why pins have no via site, and what would free them (DS-314)

Status: Revision 1, bounded task, no brief review. Limits ASSUMED. Nothing adopted; #318 stays HOLD. Every
schematic and PCB here is an unvalidated draft.

## Purpose

Four routing runs on JR left 169 to 183 edges open because a pin had no place for a via. This task finds the
cause of each such pin, whether the same pins repeat in every instance of a block, how small a shift would free
them, and how many a smaller signal via would free. It moves no part on any candidate, changes no rule, adds no
copper to any candidate and routes nothing. Its lists are the input of the placement relief brief.

## Inputs

| Input | Pin |
| --- | --- |
| JR pilot 4 records | `scripts/stack/studies/jr_pilot4/` at the commit that holds the review's record fixes; durable `/mnt/project-files/osc-fh12-variant/jr-pilot4/` with its hash list: both final boards, the boards after class 5 and class 6, `open-edges-6l.json`, `open-edges-8l.json` |
| Census | `scripts/stack/studies/via_site_census/` at 26ceffbe, with its per-pin records in the durable folder |
| Bare boards | the `mnta-` copies of JR, JL and K named in the census `stage0.json`, by their hash lines |
| Board definitions | `design/boards/osc-jack-right.json`, `osc-jack-left.json`, `osc-core.json`, read only |
| Fixed hardware | `design/grid/placements.lock.json`, SHA-256 `297300b0…8dbe8` |

Copies are seeded into `.circuit-cache/jr-relief-<name>/`, checked against their hash lines and never written.
Scratch geometry lives in memory or under `.circuit-cache/jr-relief-scratch/`. Output:
`scripts/stack/studies/jr_relief_analysis/`.

## Start

- `bash scripts/checks/regen-all.sh`; any tracked regeneration is committed first, and the start commit is
  recorded after it.
- `pnpm circuit:check` before and after.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip.
- No router runs. Any step over 600 s goes through `$HOME/.claude/scripts/heavy-guard.sh`.
- `git add` by path only, under `scripts/stack/studies/jr_relief_analysis/`.
- Do not edit `design/`, `boards/`, the variant source, any generator or another study folder.
- No script reads another worktree's cache by path. Pictures are `.svgz`. No package is installed.

## Measures

The legality of a via site is the fan-out's of JR pilot 4 (class 6), copied with paths by argument. "Unsited
pin" means a pin of the fan-out set with no site at 3.0 mm on the board after class 5.

1. **Cause per pin.** For each unsited pin on 6L and on 8L: every obstacle that removes its candidate sites,
   by kind and identity: a pad on the same face, a pad on the opposite face (with reference and net), a
   keep-out by id, an FH12 land row, a hole, the board edge, earlier copper by class. One main cause per pin,
   by the largest share of the 3.0 mm ring removed.
2. **Repeats by block.** Group the unsited pins by block type and by the pin's role inside the block (the
   part's position in its region instance, taken from the board definition and the netlist's sheet path). A
   pin role is "repeating" when it is unsited in at least half of the instances of its block type. Report
   repeating and single cases apart.
3. **Edges at stake.** For each unsited pin, the open edges of pilot 4 that it ends, per branch. Totals per
   cause and per block type.
4. **Smallest shift.** For each unsited pin whose main cause is a pad of another part: the smallest
   translation of one non-fixed part (the pin's own part or the blocking part), in steps of 0.25 mm up to
   2.0 mm in eight directions (ASSUMED), that gives the pin a legal site while keeping every courtyard clear,
   every other pin of the moved part's sited state unchanged, and the part inside its region. Parts in the lock,
   FH12 connectors, jacks, controls and mounting holes never move. Result per pin: shift found with part,
   direction and distance, or none. Geometry only; no board is written.
5. **Room.** Per region and face: courtyard area over region area, and the largest free rectangle.
6. **Smaller signal via.** The census's free and greedy counts at 1.0, 2.0 and 3.0 mm on the bare JR, JL and K
   boards, and the class 6 fan-out count on JR's board after class 5, with the Default via at 0.6/0.3 mm (as
   now), 0.5/0.25 mm and 0.45/0.20 mm (ASSUMED trial sizes). Rails and Ground vias stay as they are. The
   fabricator rows that bear on each size are quoted from the retained capture with path and SHA-256; a row
   that is absent, such as an annular-ring minimum, is stated as absent.
7. **Shared blocks.** The block types of JR that JL and K also use, by their board definitions, with instance
   counts.

## Acceptance

| Row | Term |
| --- | --- |
| Inputs | every copy equal to its hash line before and after; lock byte-equal; from the start commit, `git status` shows changes only under the study folder |
| Placement | 0 footprints moved, rotated or flipped on any stored board; no candidate copy written |
| Coverage | measures 1 to 7 complete; every unsited pin of both branches has a cause row |
| Consistency | unsited pin counts equal pilot 4's fan-out records per branch; edges at stake equal the "no via site" counts of `open-edges-6l.json` and `open-edges-8l.json`, or each difference is explained; the 0.6/0.3 mm column of measure 6 equals the census and pilot 4 |
| Reproducibility | a second run gives byte-identical records |
| Exit | non-zero on a STOP or a failed row |

Output: `analysis.json`, `pins-6l.json`, `pins-8l.json`, `shifts.json`, `via-sizes.json`, one picture per
branch marking unsited pins by cause, and a README whose headings state the results: causes first, then
repeats, shifts, room, via sizes, shared blocks. The README makes no placement proposal beyond the list of
shifts found, and no stackup or cost statement.

## STOPs

Return to the design authority with figures.

- A copy differs from its hash line, or pilot 4's durable folder lacks the board after class 5.
- The block type or pin role cannot be derived from the board definition and the netlist. Say what is missing.
- The fan-out legality cannot be applied with another via size without changing its meaning. Say which term.
- Any lock byte change; a tracked file outside the study folder changes; the oracle is missing.

Not a STOP: a pin with no shift found; a block type with no repeating pin; a via size that frees few pins.

## NOT RUN, to be listed in the result

- Routing of any kind, and any estimate of channels gained.
- Applying a shift, changing a net class or changing a board definition.
- Whether a smaller via is acceptable at 2 oz: current, annular ring, plating, the fabricator's review.
- Electrical effect of moving a part: loop areas at bypass capacitors, inverting-node lengths.
- Physical fit, link geometry after a shift, and any first article.

## Revision log

- Revision 1: first brief, DS-314, after JR pilot 4.
