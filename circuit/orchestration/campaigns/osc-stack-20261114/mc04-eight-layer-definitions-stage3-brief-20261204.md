# Eight-layer definitions, stage 3: K identities, digest records, reproducibility (DS-320)

Status: continuation of DS-318 and DS-319 in wt-b, on e61379ab. Every board stays an unvalidated draft; #318
stays HOLD; nothing is adopted; no outward action. Standing terms of the DS-318 brief apply: KiCad 10.0.6
through `scripts/kicad/run.sh` only, `pnpm circuit:check` before and after, regenerate and never hand-edit
generated outputs, `git add` by path, no force push, no amend, lock byte-equal, no footprint moved.

## Rulings to record first

- JR is accepted as a draft result.
- JL keeps its board as regenerated. −12V open edges 24 against 23 is accepted: the two In3.Cu segments
  `ecfc245a…` and `55788bb9…` touch no pad and no via. Add no via and remove no copper. In the README and
  `result.json`, restate the JL rails row as "not higher apart from this listed pair, no pad affected", correct
  stage 0's statement that the segments end on vias, and list the pair under "for JL routing".
- Neck-down source lists are not edited. The row stays NOT RUN with its reason; list the stale entries
  (JR U4347, U4348, U8318; JL U2119, U2218) as a follow-up for the routing work.

## Step 1, K duplicate identities

1. Report, without editing: for each of the six duplicated UUIDs, both items in full (kind, layer, net,
   geometry) and whether they are exact duplicates. Name the script and stage that emitted them.
2. Add a repair script under `scripts/pcbgen/` with a test:
   - an item that shares its UUID, kind, layer, net and geometry with an earlier item is removed;
   - an item that shares only its UUID with an earlier item keeps its copper and gets a UUIDv5 derived from the
     old UUID and its ordinal in file order;
   - it touches no other item and is idempotent.
3. Run it on the K board, before `prepare_source_planes.py`. Commit the script, its test and the repaired board
   as one commit of its own, with a receipt: items before and after by kind and layer, the six cases, and the
   DRC and ratsnest counts before and after, which must be equal.
4. Do not re-run any routing stage. The emitting stage is a listed follow-up.

## Step 2, regenerate K on eight layers

As JR and JL in stage 2, under the same rows: placement 0 changes; tracks and vias identical item for item
apart from step 1's listed repair; AGND, −12V and +12V one area each on In1.Cu, In4.Cu and In5.Cu or each
island listed; rail unconnected counts not higher after refill; every −12V and +12V through via inside its
plane or listed; DRC error and parity items not higher by type.

## Step 3, digest-binding records

After K, regenerate by their own generators, once: `stack-candidate.json`, `link-candidate.json`,
`link-candidate-p-small.json`, `link-gate.json`, `fixing-sites.json` with `design/stack/fixings/README.md`,
`circuit/cad-receipts/footprint-load-wire-terminal-4x4mm.receipt.json`, `stackups.json`, the trimmers
relocation plan, the instrument-preview files and `doc/public/assets/osc-hole-field/instrument-3d.html`, and
any other record `regen-all.sh` rewrites.

For each changed file give a byte diff and class it:
- A: only hash or digest fields changed. Commit.
- B: only layer count, layer table or plane data of JR, JL or K changed. Commit and list.
- C: anything else. Restore the file and STOP with the diff.

`viewer.js` is still out of scope. Nothing is deployed.

## Step 4, checks

- The stack tests return to the base's failures only: the 8 extra failures are gone. List the remaining base
  failures with their cause; none is hidden and no test is weakened.
- A second regeneration from a clean tree gives byte-identical tracked outputs.
- `pnpm circuit:check` passes.
- Update the README, `result.json` and the receipts; headings state the results.

## STOPs

- A K duplicate is neither an exact copy nor safely re-identified, or the repair changes a DRC or ratsnest count.
- K fails a row of step 2. Give the items; do not add or remove copper to pass.
- A record changes in class C.
- A tracked output of P, EL, O1 to O5, the panel or a fixture changes beyond class A.
- A footprint moves; any lock byte changes; a test would have to be weakened; the oracle is missing.

## NOT RUN, to be listed

- Neck-down areas on In6.Cu and the neck-down source lists.
- The dielectric stackup, via aspect ratio, fabricator review and cost; no quote is requested.
- Any electrical check; routing of any board; the FH12 variant rebuild on eight layers.
- The merge into the first worktree: the manager's, after the result check.
