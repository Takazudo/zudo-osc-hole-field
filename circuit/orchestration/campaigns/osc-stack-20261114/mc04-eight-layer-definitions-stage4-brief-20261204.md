# Eight-layer definitions, stage 4: class C records and proofs (DS-322)

Status: continuation of DS-318 to DS-320 in wt-b, on b065dbb9. Every board stays an unvalidated draft; #318
stays HOLD; nothing is adopted; no outward action. Standing terms apply: KiCad 10.0.6 through
`scripts/kicad/run.sh` only, `pnpm circuit:check` before and after, regenerate and never hand-edit generated
outputs, `git add` by path, no force push, no amend, lock byte-equal, no footprint moved.

## Steps

1. **Thermal screen.** Commit `thermal-screen.json` and the ST-05 README as generated. Put this caveat in the
   study README, and in the generator's own note field if one exists: "Recomputed for eight copper layers
   under the screen's existing assumption that every copper layer spreads heat. In6.Cu is a signal layer, not
   a sheet, and the eight-layer dielectric stack is not modelled. MET ON PAPER is not a measured or qualified
   result." List every figure and status that changed, before and after.
2. **K candidate.** Name the cache candidate that `link-net-allocation` and `extract.py` expect. Seed it into
   this worktree's cache from `/mnt/project-files/osc-fh12-variant/`, checked against its hash line. Do not
   read the first worktree's cache.
3. **Link-net allocation.** Regenerate with the seeded candidate. Class the diff: hash fields only, or layer
   data of JR, JL and K only, may be committed; any other change is a STOP with the diff. The pinned
   `link-net-allocation-candidate.json` (SHA-256 `8c1bee03…`) must stay byte-equal.
4. **Instrument preview.** Run `extract.py` and its followers with the seeded candidate. Class the diffs as in
   step 3. If the candidate cannot be seeded, leave the files, list them as stale with the reason, and confirm
   no test depends on them.
5. **Joint-design pin.** Update the S-P35 locator to the moved lines. Show the cited lines of
   `partition35.py` before and after, identical in content.
6. **Speed fix proof.** For `prepare_source_planes.py` at 8cc8f7d3: byte-identical output against the earlier
   path on JR, JL and K, by hash, and its tests. Say what the earlier K run's output hash was and where it is
   recorded.
7. **`refresh_pins.py`.** It takes an explicit list of pins. For each pin it rewrites, the record gives the
   source change and why the cited content is unaffected. Remove or disable any mode that refreshes all pins.
   List each pin it rewrote in this change.
8. **Fallback defect.** Report where the allocation generator falls back to the tracked K board. Fix it only if
   it is a one-line guard with a test; otherwise list it as a follow-up.
9. **Checks.** Stack tests at 0 failures; `pnpm circuit:check`; a clean-tree regeneration byte-identical for
   every record touched in this stage. Update the README and `result.json`; headings state the results.

## STOPs

- The seeded regeneration changes the allocation or a preview file beyond hashes and the layer data of JR, JL
  and K.
- `link-net-allocation-candidate.json` changes.
- The speed fix gives a different byte on any board.
- A pin's cited content has changed, not only moved.
- A test would have to be weakened; a footprint moves; any lock byte changes; the oracle is missing.

## NOT RUN, to be listed

- Any thermal measurement or model beyond the paper screen; the dielectric stackup; fabricator review; cost.
- Neck-down areas on In6.Cu; routing; the variant rebuild on eight layers.
- The merge into the first worktree: the manager's, after an independent review.
