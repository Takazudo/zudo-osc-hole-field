# Plane step writes zones only: fix for K's prepare check (DS-326)

Status: bounded fix in wt-b, on 74e6bfae. Every board stays an unvalidated draft; #318 stays HOLD; nothing is
adopted; no outward action. Standing terms apply: KiCad 10.0.6 through `scripts/kicad/run.sh` only,
`pnpm circuit:check` before and after, regenerate and never hand-edit generated outputs, `git add` by path, no
force push, no amend, lock byte-equal, no footprint moved.

## Record first

In `scripts/stack/studies/variant_rebuild_8l/`: mark the K prepare row FAILED with its cause, keep the result
at 13 of 14, and add the save-normalisation class to the diff classes: the exact line pattern, where it may
occur (font effects of hidden user properties), the count per board (JR 98, JL 140, K 490), and the proof by a
plain load and save of each reference. Anything outside the pattern stays "other".

## Fix

1. Report, without editing: where `prepare_source_planes.py` normalises the file, what it rewrites inside
   footprints, and why the tracked boards do not trip the guard.
2. Change the plane step so it writes and normalises only what it owns: its zones. Footprints, their children
   and every other item pass through byte for byte. The footprint guard stays and is not loosened.
3. Add a test with a board whose footprint children are in the order the variant chain saves them: the step
   must add the planes and leave every footprint line unchanged.

## Acceptance

| Row | Term |
| --- | --- |
| Tracked boards | JR, JL and K regenerate byte-identical to their committed boards and reports |
| Tests | the new test passes; the existing tests of the step and the stack tests pass with 0 failures; none weakened |
| K scratch check | on a scratch copy of the converted K board: planes added on In1.Cu, In4.Cu and In5.Cu from the definition, one area each after a refill, or each island listed; 0 footprint lines changed; parity 0 |
| K copy | the converted K copy in durable storage unchanged by hash |
| JR and JL scratch check | the fixed step on scratch copies of the converted JR and JL boards changes no footprint line and leaves the three planes one area each |
| Checks | `pnpm circuit:check` passes; a clean-tree regeneration is byte-identical |

Update `result.json` and the README of the study: the K prepare row with its new outcome, headings stating
the results.

## STOPs

- A tracked board or report changes by a byte.
- The fix needs the footprint guard loosened or removed.
- K's planes are not one area each for a cause other than a keep-out or hole.
- A test would have to be weakened; any lock byte changes; the oracle is missing.

## NOT RUN, to be listed

- Routing of K; neck-down areas on In6.Cu; the dielectric stackup; fabricator review; cost.
- The merge into the first worktree: the manager's, after a result check.
