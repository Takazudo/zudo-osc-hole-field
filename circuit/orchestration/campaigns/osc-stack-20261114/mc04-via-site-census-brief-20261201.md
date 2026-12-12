# Via-site census on JR, JL, K, P and EL (DS-311)

Status: Revision 1, bounded task, no brief review. Limits ASSUMED. Nothing adopted; #318 stays HOLD. Every
schematic and PCB here is an unvalidated draft.

## Purpose

JR pilot 2 left 458 edges open, most with no channel, and 446 pins with no via site within 1.0 mm. Before any
other board is routed, this task measures on each board how many SMD pins have a place for a via. It adds no
copper to any candidate, moves no part and decides nothing. Its figures feed the placement relief briefs.

## Boards

One copy per board: the newest variant candidate with its mounting pads on AGND. Stage 0 names each copy, its
durable folder under `/mnt/project-files/osc-fh12-variant/` and its hash line. For JR it is the pilot's base,
`mount-agnd/boards/mnta-osc-jack-right/`. Where two copies of a board could qualify, stage 0 lists both, takes
the later one and says so.

Copies are seeded into `.circuit-cache/via-census-<board>/`, checked against their hash lines and never
written. Output: `scripts/stack/studies/via_site_census/`.

## Start

- `bash scripts/checks/regen-all.sh`; any tracked regeneration is committed first, and the start commit is
  recorded after it.
- `pnpm circuit:check` before and after.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip.
- No router runs. No heavy run is expected; any step over 600 s goes through
  `$HOME/.claude/scripts/heavy-guard.sh`.
- `git add` by path only, under `scripts/stack/studies/via_site_census/`.
- Do not edit `design/`, `boards/`, the variant source, any generator or another study folder.
- No script reads another worktree's cache by path. Pictures are `.svgz`. No package is installed.

## Measures, per board

The legality of a via site is the one of JR pilot 2's stage 2b (`scripts/stack/studies/jr_pilot2/s2b_prefan.py`,
copied with paths by argument): the class via of the pin's net class, clear of every keep-out, pad, hole, FH12
land row and board edge at class clearance plus 0.01 mm, joined to the pad by a stub at class width on the
pad's face. The set is every SMD pad that is an end of an edge of the complete native ratsnest.

1. **Free sites.** For each pin alone, on the bare board: is there a legal site within 1.0, 2.0 and 3.0 mm of
   the pad edge. This is the upper bound.
2. **Greedy sites.** Pins by reference, then pad number, each placed via kept: the same three reaches, run
   separately. Vias are placed on a scratch copy only.
3. **Stacked pairs.** Pads on opposite faces that overlap in plan view, with nets and references.
4. **By place.** Measures 1 to 3 per `regions` instance of the board definition and per 5 mm cell, with one
   picture per board marking pins with no site at 2.0 mm.
5. **Counts.** SMD pins, native open edges, footprints per face, board area, pins per cm² by region.
6. **Far node pads.** Where the pilot's scope script derives inverting nodes for the board, the pads more than
   10 mm from their pin. Where it cannot, NOT RUN with the reason.

For JR, measure 2 at 1.0 mm is compared with the pilot's 949 of 1,395, which was counted after stage 2 copper;
the difference is explained, not required to be zero.

## Acceptance

| Row | Term |
| --- | --- |
| Inputs | every copy equal to its hash line before and after; lock `design/grid/placements.lock.json` byte-equal (`297300b0…8dbe8`); from the start commit, `git status` shows changes only under the study folder |
| Placement | 0 footprints moved, rotated or flipped; no candidate copy written |
| Coverage | five boards, measures 1 to 5 complete; measure 6 complete or NOT RUN with a reason |
| Consistency | per board, greedy sites do not exceed free sites at any reach; sites at 1.0 mm do not exceed 2.0 mm, nor 2.0 mm 3.0 mm; every pin of the set is in exactly one region or in "no region" |
| JR cross-check | the comparison with `prefan.json` is stated with its cause |
| Reproducibility | a second run gives byte-identical records |
| Exit | non-zero on a STOP or a failed row |

Output: `census.json` (all boards), one `<board>.json` with the per-pin rows, the pictures, and a README whose
headings state the results per board, worst regions first. The README makes no placement proposal.

## STOPs

Return to the design authority with figures.

- A copy differs from its hash line, or no candidate copy of a board can be named.
- The stage 2b legality cannot be applied to a board without changing its meaning. Say which term.
- Any lock byte change; a tracked file outside the study folder changes; the oracle is missing.

Not a STOP: a board or region with few sites; a board with no `regions` (reported as one region).

## NOT RUN, to be listed in the result

- Routing of any kind, and any channel or layer capacity estimate.
- Placement changes and placement proposals.
- Electrical checks, the fabricator's review, physical fit.

## Revision log

- Revision 1: first brief, DS-311.
