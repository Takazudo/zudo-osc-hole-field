# JR block relief study: room for vias, designed per block family (DS-327)

Status: Revision 1, bounded study, no brief review. Runs in the first worktree (wt-a). Limits ASSUMED. Nothing
adopted; #318 stays HOLD. Every schematic and PCB here is an unvalidated draft. The study writes scratch
placements only; they are not candidates.

## Purpose

After every routing tool, JR still has 282 open edges on eight layers: 175 end at a signal pin with no place
for a via and 107 have no channel. The cause left is placement: parts packed on both faces around fine-pitch
packages. This study designs relief once per block family, so that every instance on JR and on K can take it,
and proves by geometry and one short trial that it gives the pins their via sites without hurting the bypass
and inverting-node distances. It changes no candidate, no placement source and no tracked design file, and it
runs no long routing.

## Inputs, pinned

| Input | Pin |
| --- | --- |
| JR base | `/mnt/project-files/osc-fh12-variant/eight-layer/boards/` `v8-osc-jack-right` (board `10239aee…`) with rule, project and schematic files, by `eight-layer-boards.sha256` |
| K copy | same folder, `v8-osc-core` (`2d6ddeaa…`), for the carry-over check only |
| Demand | `scripts/stack/studies/jr_pilot6b/` at d23e1bc1 with its durable folder: final board, `open-edges-final.json`, the fan-out record |
| Causes and shifts | `scripts/stack/studies/jr_relief_analysis/` at c01732d1: `analysis.json`, `pins-8l.json`, `shifts.json`, with its per-pin records in durable storage |
| Pilot scripts | `scripts/stack/studies/jr_pilot6/` (classes 1 to 6, fan-out, preparation, 8L handling) and `scripts/stack/studies/via_site_census/`, copied with paths by argument |
| Placement metrics | `scripts/stack/studies/front_replace/metrics.py` (M1 bypass, M2 inverting nodes, M3 jack nets), read only |
| Placement sources | `/mnt/project-files/osc-fh12-variant/stage3-sources/` (`JR-run282`, `K-run2h`) by `SHA256SUMS`, read only |
| Board definitions | `design/boards/osc-jack-right.json`, `osc-core.json`, read only |
| Lock | `design/grid/placements.lock.json`, SHA-256 `297300b0…8dbe8` |

Copies are seeded into `.circuit-cache/jr-relief2-<name>/`, checked against their hash lines and never
written. Scratch boards live under `.circuit-cache/jr-relief2-scratch/`. Output:
`scripts/stack/studies/jr_block_relief/`. Durable copy: `/mnt/project-files/osc-fh12-variant/jr-block-relief/`.

## Start

- `bash scripts/checks/regen-all.sh`; any tracked regeneration is committed first, and the start commit is
  recorded after it.
- `pnpm circuit:check` before and after.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip.
- Heavy runs go through `$HOME/.claude/scripts/heavy-guard.sh`.
- `git add` by path only, under the output folder. No force push, no amend.
- Do not edit `design/`, `boards/`, `scripts/pcbgen/`, the variant source, any generator or another study
  folder. No script reads another worktree's cache by path. No package is installed.

## What may move and what may not

- **Never moves:** every part in the lock (jacks, controls and other panel hardware), FH12 connectors, joint
  parts, mounting holes, wire terminals and test terminals, and any part outside the five block families.
- **May move, on scratch copies only:** generator-owned free footprints of the envelope, offset, mix4_vca,
  wavefolder and noise instances, inside their own region instance and on the grid the placer uses.
- A change of face is allowed only at level 2 and is counted apart.
- No net, pad, footprint identity, rule, keep-out or area changes.

## Stage 0, how the placement is made and whether a family rule is possible

1. How JR's variant placement was produced: the steps and scripts from `JR-run282` to the base board, and
   which of them a relief rule would have to enter.
2. **Congruence.** For each family, compare its instances part by part in the instance's own frame (allowing
   the rotations and mirrors the regions use): how many parts sit at the same relative pose in every instance,
   and which differ. A family is "congruent" when at least 90 % of its parts match (ASSUMED).
3. **ST-11.** Which netlist fields identify a part's family, instance and role today, which of them are
   unstable, and whether the role key of the relief analysis is stable across JR and K.
4. The baseline measures of stage 2 on the unchanged base.

## Stage 1, demand per family

From pilot 6b and the relief analysis, per family and per pin role:

- unsited signal, rail and ground pins by main cause (own part, opposite-face pad, earlier copper, keep-out,
  node copper), and the instances in which each role is unsited;
- open edges ending there, by sort;
- "no channel" edges by region with the copper use of their cells;
- for each fine-pitch part (pitch 0.65 mm or less), the vias its pins need against the sites its ring offers.

Result: a ranked list of roles and parts whose relief would free the most edges.

## Stage 2, relief levels, each built for a whole family and applied to every instance

- **Level 1, shifts.** The single-part shifts of `shifts.json`, combined per instance into the largest set
  that is mutually compatible, then generalised: a shift is kept for the family only if it is legal in every
  instance where the role is unsited. Steps of 0.25 mm, at most 2.0 mm.
- **Level 2, fan-out reserve.** Each fine-pitch part of the family gets a reserve: no pad of another part on
  its face within the ring its pins need for stubs and vias, and no pad on the opposite face under that ring.
  The ring is the smallest that gives every pin of the part a legal site by the fan-out's own legality,
  searched from 1.0 to 3.0 mm in 0.25 mm steps. The instance's other free parts are re-seated inside the
  region, nearest legal seat first, in a fixed order. Face changes are tried only for parts that find no seat.
- **Level 3, measurement only.** For a family that fits neither level, the extra region area in mm² that
  level 2 would need, per instance and summed per board. No placement is written for level 3.

Each level's scratch board is written for JR. Level 2 starts from the base, not from level 1.

## Stage 3, proof, per level

On each scratch board, with the unchanged base as the reference:

1. **Geometry.** 0 courtyard overlaps; every moved part inside its region; fixed parts untouched; FH12 terms
   T1 to T3 and `scripts/stack/geometry/check.py` as on the base; native DRC with parity 0 and no new
   error-severity item.
2. **Circuit guards**, by `metrics.py`, per instance: no bypass pair (M1) farther from its pin than on the
   base; no inverting-node pad (M2) farther from its pin than on the base; the count of node pads over 10 mm
   not higher; M3 unchanged. A relief that breaks a guard on an instance is rejected for the family.
3. **Via sites.** The census's free and greedy counts at 1.0, 2.0 and 3.0 mm, and the count of pins with no
   site alone; stacked different-net pairs.
4. **Free area.** Per 5 mm cell and face, the share not covered by courtyards or pads, for the regions that
   hold "no channel" edges.
5. **Fan-out trial.** Pilot 6's preparation and classes 1 to 6 on the scratch board, on eight layers, with the
   corrected rail and ground rungs and the neck-down term: escapes 280 of 280, M1 194 of 194, M2 nodes of 56,
   and the pins left unsited by class and cause. Baseline from pilot 6: 234 unsited signal pins. No class 7 to
   9 is run.

## Stage 4, carry-over to K and what the source would need

- Apply each accepted family relief to K's instances of the same family on a scratch copy of `v8-osc-core`:
  geometry and guard checks of stage 3 items 1 and 2, and the census of item 3. No trial is run on K.
- State what the placement source would need to produce the relief by itself: where the rule enters, which
  role key it uses, and whether ST-11 must be fixed first. No source is edited.

## Acceptance

| Row | Term |
| --- | --- |
| Inputs | every pin equal before and after; lock byte-equal; from the start commit, `git status` shows changes only under the output folder |
| Fixed parts | on every scratch board, 0 fixed parts moved; nets, pads, rules and areas identical to the base |
| Congruence | per family: parts matched across instances, and the verdict |
| Demand | every unsited pin and open edge of pilot 6b assigned to a family, role and cause, or to "outside the families" with a count |
| Levels | per level and family: parts moved, largest move, face changes; accepted or rejected with the reason; level 3 areas where needed |
| Geometry and guards | stage 3 items 1 and 2 pass on every accepted relief; each rejection lists the instance and the figure |
| Via sites | census and trial figures for the base and each level, in one table: unsited signal pins, pins with no site alone, stacked pairs |
| K carry-over | per family: legal on every K instance or the instances where it is not, with the cause |
| Reproducibility | a second run of stages 2 and 3 is byte-identical (DS-287 terms for DRC) |
| Exit | non-zero on a STOP or a failed Inputs, Fixed parts or Reproducibility row. A level that fails is a result |
| Durable copy | the scratch boards of each level, marked "scratch, not a candidate", records and logs under `/mnt/project-files/osc-fh12-variant/jr-block-relief/` with a hash list |

Output: `stage0.json`, `demand.json`, `levels.json`, `proof.json`, `k-carry.json`, `result.json`, one picture
per family showing base and relieved instance, one per board marking unsited pins before and after, and a
README whose headings state the results. The README ends with "Which scratch board pilot 7 should route" and
"What does not fit inside the regions", from the figures. It makes no statement on board area beyond the
measured shortfall.

## STOPs

Return to the design authority with figures.

- A pinned input differs from its hash line.
- The base's own stage 3 measures do not reproduce pilot 6's class 1 to 6 figures. Give both.
- Family and role cannot be derived for the parts of the five families. Say what is missing.
- A scratch board changes a fixed part, a net, a pad, a rule or an area.
- The fan-out trial ends a class with a DRC error-severity or parity item on the base.
- Any lock byte change; a tracked file outside the output folder changes; the oracle is missing.

Not a STOP: a family that is not congruent (its relief is then reported per instance, and the README says a
family rule is not possible for it); a level that fits no family; a relief rejected by a guard; a carry-over
that fails on K.

## NOT RUN, to be listed in the result

- Classes 7 to 9 and any estimate of channels gained; pilot 7 measures them.
- Changing the placement source, rerunning the variant chain, the link re-check on a new placement.
- Any electrical check beyond the M1, M2 and M3 distance guards: loop areas, stability, crosstalk.
- A smaller signal via; via in the pad for signal pins; hand finishing.
- Board outline or region changes; level 3 is a measurement only.
- Assembly effects of a face change; the fabricator's review; physical fit and any first article.
- JL, P and EL.

## Revision log

- Revision 1: first brief, DS-327, step 4 of DS-321.
