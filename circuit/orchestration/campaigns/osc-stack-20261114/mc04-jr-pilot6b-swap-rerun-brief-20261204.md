# JR pilot 6b: swap pass rerun on the refilled basis (DS-321)

Status: Revision 1, bounded task, no brief review. Limits ASSUMED. Nothing adopted; #318 stays HOLD. Every
schematic and PCB here is an unvalidated draft. A routed pilot is not order-ready and is never described as
such. The eight-layer copy is a scratch study board.

## Purpose

Pilot 6's swap pass queued the open edges of the ratsnest as saved, so most of its swaps rerouted rail and
ground edges that the planes already join, and it reached its safety stop with few signal edges tried. This
task reruns the pass from the same starting board with the queue taken after a refill. It adds no other
change. No part moves.

## Inputs

| Input | Pin |
| --- | --- |
| Starting board | pilot 6's board after class 9, from `/mnt/project-files/osc-fh12-variant/jr-pilot6/`, by its hash list |
| Class records | pilot 6's `route-8l.json` and per-class proposals, for the list of liftable connections |
| Rule and project files, netlist | as pilot 6 |
| Pilot 6 scripts and records | `scripts/stack/studies/jr_pilot6/` at the commit holding its record fixes |
| Lock | `design/grid/placements.lock.json`, SHA-256 `297300b0…8dbe8` |

Work copies: `.circuit-cache/jr-pilot6b-start/` (seeded, checked, never written), `jr-pilot6b-swap/`,
`jr-pilot6b-r<n>/`. Output: `scripts/stack/studies/jr_pilot6b/`. The swap scripts are copied from pilot 6 with
paths by argument; the diff is recorded and every change beyond paths and these terms is listed.

## Start

- `bash scripts/checks/regen-all.sh`; any tracked regeneration is committed first, and the start commit is
  recorded after it.
- `pnpm circuit:check` before and after.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip.
- Heavy runs go through `$HOME/.claude/scripts/heavy-guard.sh`, with `HEAVY_GUARD_MAX_RUN` set to the step's
  limit plus 3,600 s.
- `git add` by path only, under `scripts/stack/studies/jr_pilot6b/`.
- Do not edit `design/`, `boards/`, `scripts/pcbgen/`, the variant source, any generator or another study
  folder. No script reads another worktree's cache by path. No package is installed.

## Terms

- **Queue.** The open edges of the complete native ratsnest after an in-memory refill, with planes and fills
  counted as joined (293 expected). Edges of an inverting node first; then edges sorted "no channel", shortest
  first; then edges sorted "no via site", shortest first; ties by net name.
- **Liftable copper.** Whole connections made in classes 7 and 9 on Default-class nets. Copper of classes 1 to
  6 and 8, planes, fills and every Rails or Ground net are never lifted.
- **Candidates.** The liftable connections with copper inside the edge's bounding box grown by 5.0 mm, nearest
  first, at most 8.
- **Trial.** With one candidate absent, route the open edge under class 9's terms, including its neck-down
  retry and the exact-clearance check. If it completes, route the lifted connection again.
- **Keep.** Only if both complete. Otherwise the board is restored exactly and the next candidate is tried. A
  connection is lifted at most twice in the pass.
- **Budget.** 200,000 expansions per routing call. One pass over the queue; a second pass over the edges still
  open if the first kept at least one swap; no third. Safety stop at 14,400 s of process time; kept swaps
  stand and the index is recorded.

For each queued edge the record gives: its sort, trials made, the outcome, and for a failure whether no
candidate existed, the edge never completed, or the lifted connection could not be rerouted.

## Acceptance

| Row | Term |
| --- | --- |
| Inputs | starting board equal to its hash before and after; lock byte-equal; `git status` from the start commit shows changes only under the study folder |
| Queue | the queue equals the open edges of pilot 6's `open-edges-after-9.json`; 0 queued edges on a net the planes join |
| Swap pass | edges tried, trials, swaps kept by net class, process time; refilled open edges after the pass not above before; every kept swap closes one refilled open edge |
| Copper | classes 1 to 6 and 8 unchanged item for item; added and removed length and vias by net class |
| DRC and parity | 0 error-severity items, 0 parity items; the six forbidden types absent |
| Completion | refilled open edges after the pass, sorted "no via site" and "no channel", per region; compared with pilot 6's 293 and 286 |
| Untried | the count of edges not reached before the safety stop, if it was reached |
| Reproducibility | a second run is byte-identical. If the first run took more than 3,600 s of process time, the second run covers the first 50 queued edges and the result says so |
| Exit | non-zero on a STOP or a failed Inputs, Queue, Swap pass, Copper or DRC row. Open edges at the end are a result |
| Durable copy | the final board, the swap record, logs and reports under `/mnt/project-files/osc-fh12-variant/jr-pilot6b/` with a hash list |

Output: `swaps.json`, `open-edges-final.json`, `result.json` and a README whose headings state the results. It
ends with "What the swap pass can and cannot close", from the per-edge outcomes, with no recommendation.

## STOPs

- The starting board differs from its hash, or the queue differs from pilot 6's record without a cause.
- The pass changes copper of classes 1 to 6 or 8, ends with more refilled open edges than it began with, or
  ends with a DRC error-severity or parity item.
- Any lock byte change; a tracked file outside the study folder changes; the oracle is missing.

Not a STOP: no swap kept; the safety stop; open edges at the end.

## NOT RUN, to be listed

- Any electrical check; the fabricator's review of 0.15 mm track and spacing at 2 oz.
- Part shifts and any placement change; a smaller signal via; via in the pad for signal pins.
- The eight-layer stackup itself; cost; no quote is requested.
- Finishing by `finish_routes.py`; JL, K, P and EL routing.

## Revision log

- Revision 1: first brief, DS-321, correcting the queue basis of pilot 6's swap pass.
