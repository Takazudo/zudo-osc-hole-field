# Plane-step fix and K prepare check: accepted, no blocking finding; four record notes

Independent review of these wt-b commits on `f9ae426f`, against brief `mc04-plane-step-fix-brief-20261205.md`
(DS-326) and ruling DS-328 (wt-a `7ee8e2da`):

- `0d836e91`;
- `a7649204`;
- `360426a1`;
- `dc485298`.

It also covers the variant conversion `74e6bfae` (DS-325 Revision 2, ruled in DS-326), which no earlier review
covered. The range ends at `dc485298`. The uncommitted v8r2 edits now in wt-b's tree are out of scope.

Study record: `scripts/stack/studies/variant_rebuild_8l/`. Every board is an unvalidated draft, #318 stays HOLD, and
nothing is adopted. The merge into wt-a may proceed under DS-328 (5), once the relief study's run has ended.

## The fix writes only its zones and passes footprints through byte for byte

The change is in `scripts/pcbgen/prepare_source_planes.py`, diff `74e6bfae..a7649204`. It touches no other pcbgen
source, and the lock is not touched.

1. `normalize_file(output, board_id, set(), new_ids, False, managed)` now receives no footprint refs. In
   `uuid_tools.normalize` (`:59–106`), this leaves out footprint UUID rewrites and the sort of owned footprints by
   reference. What remains is the paper line, `new_ids` for non-footprint blocks, and the sort of owned zones.
2. In the same pass that restores source copper, every saved `(footprint` block is replaced by the source block at
   the same slot, in source order. A count mismatch raises "owned-plane regeneration changed footprint". Pads carry
   nets by name (`(net "+12V")`) in KiCad 10, so writing back the source blocks cannot leave a stale net code.
3. `apply_classes` and `ensure_zones` (`route_kicad.py`) set net classes and zone properties only. Neither changes a
   footprint or pad, so writing back the source blocks drops nothing the step meant to write.

## The guard code is unchanged, and the regression test fails on the old step and passes on the new

The guard lines (`expected != candidate['footprint']`, the `non_copper` Counter, keep-out and owner-zone checks)
are byte-unchanged; see note 1 for what they can still catch.

I ran `test_prepare_zones_only.sh` myself through `heavy-guard` and `scripts/kicad/run.sh`, in two scratch
worktrees under `.circuit-cache/rv-psf`, both at `dc485298`. Both worktrees have been removed.

- **Fixed step:** `PASS: planes added (agnd_plane:In1.Cu, -12V_plane:In4.Cu, +12V_plane:In5.Cu); 1027 footprints
  byte-identical; swapped children of C4115`, exit 0.
- **Old step** (`prepare_source_planes.py` from `74e6bfae`): `ValueError: owned-plane regeneration changed
  footprint`, exit 1.

Before running the step, the fixture asserts that the old normalisation would rewrite the swapped footprint. So the
test reproduces K's refusal and does not pass vacuously.

## Existing tests pass at dc485298: stack tests 525 passed, 0 failed (reviewer re-run)

- **Stack tests:** I ran every `scripts/stack/*/` test directory except studies with `/home/user/venv312/bin/python`
  in the scratch worktree: 525 tests, all OK.
- **`test_prepare_restore.py`:** OK. Its `replace_spans` assertion still holds.
- **Weakened tests:** none.

## Tracked JR, JL and K regenerate byte-identical through the fixed step

`plane-fix-reproducibility.json` covers `reproduce.sh 360426a1`, which includes `a7649204`:

- **Scope:** 9,139 tracked files and 951 outputs.
- **Generator exit codes:** all 0, except `check.py`'s designed exit 1. This closes stage 4 finding 1.
- **Differences:** the three `reports/drc.json` files and four JL/JR renders only. No untracked new files.

`stage2_boards.sh` runs `prepare_source_planes.py` on all three tracked boards, so the fixed step was exercised. DS-328
(3) accepts the DRC report and render differences under DS-287. No record pins either hash of
`prepare_source_planes.py`: I searched tracked files at `dc485298` for the old `9e7ec35d…` and the new `72fe0181…`
and found neither.

## K on a scratch copy passes: planes one area each, 0 of 3,773 footprints changed, parity 0

`psf.json` (`psf_check.sh`) records for K:

- **Prepare step:** accepted.
- **Footprints:** 0 of 3,773 changed, by `kprep_analysis.py` against the converted copy.
- **Planes:** AGND In1.Cu 74,426.41 mm², −12V In4.Cu 74,409.019 mm² and +12V In5.Cu 74,409.019 mm², one island each.
- **DRC:** parity 0, errors 0.

`psf_check.sh` checks the durable hash lists before and after the run. I re-ran
`sha256sum -c ../eight-layer-boards.sha256` on `/mnt/project-files/osc-fh12-variant/eight-layer/boards/` and it
passes, with K at `2d6ddeaa…`.

## Save-normalisation class is as narrow as stated; every line is an addition and the counts match

In `compare_text.py` (`0d836e91`), a line is classed as save-normalisation only if all of these hold:

- it is exactly five tabs plus `(thickness 0.15)`;
- the line before it is `(size …`, preceded by `(font` and `(effects` lines at the exact indents;
- it sits inside a footprint `(property` that is not Reference, Value, Footprint, Datasheet or Description;
- that property's body contains `(hide yes)`.

Any other changed line is `other`.

I re-classed the converted copies against the `v8-ref-*` references with the study's own `classify`, counting
added and removed lines separately:

| Board | Thickness lines (all added) | Layer table | Named zones | Other |
| --- | --- | --- | --- | --- |
| JR | 98 | +2 | 5 removed, 5 added | 0 |
| JL | 140 | +2 | 5 removed, 5 added | 0 |
| K | 490 | +2 | 0 | 0 |

The plain load-and-save proof in `resave-proof.json` gives the same 98, 140 and 490, with 0 other. See note 2 on
removed lines.

## The 74e6bfae conversion rows hold: placement, pads, copper and drawings identical; one zone moved and one renamed per JR/JL

`compare.json` shows the following for each board:

- **Identity:** 0 footprint pose or face differences, 0 field differences, 0 pad differences with equal pad nets, 0
  segment, via or arc differences, and equal drawings.
- **Files:** non-board files equal and link extract equal.
- **Layer table:** equal to the definition.
- **DRC:** per-type equal to the reference.

**Zones (JR and JL).** The −12V zone moves In3.Cu→In4.Cu with a new UUID and name. The +12V zone moves In4.Cu→In5.Cu
and is renamed, keeping its UUID. Plane areas equal the reference's, one island each. JR's plane zones and layer
table equal pilot 4's (`JR_against_pilot4`).

**K.** Only the layer table changes. No zones are added by a study script.

## The JR/JL zone-identity finding is correct

The −12V and +12V UUIDs are not what the generator assigns, so the fixed step refuses JR and JL with "unowned zone
name conflict" and writes nothing.

| Plane | JR in the copy | JR stable UUID | JL in the copy | JL stable UUID |
| --- | --- | --- | --- | --- |
| −12V In4.Cu | `bd74cd88…` | `066cb0ce…` | `4b77bdce…` | `ff3593c2…` |
| +12V In5.Cu | `b7143357…` (the stable UUID of `+12V_plane:In4.Cu`) | `6c9a7c09…` | `90ebc320…` (likewise) | `0e03e870…` |

I computed these with `uuid_tools.stable_uuid` and they match `compare.json` and the README.

The step was not loosened to accept the copies' UUIDs. The `psf.json` JR/JL figures therefore describe the
unchanged converted copies, as the README says. DS-328 (2) sends the fix to `v8r2`. Because pilot 4's plane zones
are equal to the copy's, pilot 4 carries the same UUIDs, which supports DS-328's re-identification of pilot 7's
input.

## Notes (all NOT BLOCKING)

1. **The footprint guard can no longer fail on this step's own output.** The source blocks are written back
   (`prepare_source_planes.py:39–44`) before the guard compares them with the source. The guard is byte-unchanged,
   but for footprints it now only catches a count mismatch. If a future step change mutated a footprint in memory,
   the zone fill would use the mutated footprint while the file kept the original, and nothing would refuse it.
   Today no such mutation exists (see the first section). Suggested hardening: before the write-back, compare
   each saved block with its source block, both with child order normalised, and refuse on a difference.
2. **The pattern does not check which side of the diff a line is on.** `compare_text.py` classifies removed lines with
   the same rule, so a removed `(thickness 0.15)` line would also count in the class. Today every one of the 728
   lines is an addition (table above). The brief and DS-326 say "added", so restricting the class to added lines
   would match the ruling exactly.
3. **The new regression test runs under no runner.** `test_prepare_zones_only.sh` needs the oracle. Neither the
   stack runner, `run-python-tests.sh` nor CI calls it, so it runs only by hand.
4. **Unconnected-item counts are uninformative.** `compare.json` (reference and new) and `psf.json` give 499 on all
   three boards. The tracked JR and JL report 358 and 485, so 499 looks like a report cap. "Unconnected equal"
   therefore says nothing about connectivity, and parity and per-type DRC carry the comparison. JR's 14
   `items_not_allowed` errors are present in the six-layer reference as well, so the conversion did not add them.

## Other callers of the step follow DS-328 (4): one behaviour change to list

These callers can see a different footprint order in their output:

- `apply_parallel_feeds.py`;
- `build_control_ground_feasibility.py`;
- `build_core_ground_feasibility.py`;
- `build_peripheral_ground.py`;
- `replay_power_candidate.py`;
- the archived model-history sources.

Before the fix, the step sorted owned footprints by reference. Now it keeps source order. Each caller's listing
under DS-328 (4) should say this.

## NOT RUN by the reviewer, with reasons

- **Clean-tree reproduction, `psf_check.sh` and native DRC:** not repeated. They are heavy, the relief study shares
  heavy-guard, and the committed receipts cover them.
- **`pnpm circuit:check`:** not run in wt-b, which is kept read-only. It runs after the merge.
- **Re-running the 74e6bfae conversion (`v8_run.sh`):** not done; I read its receipts and re-classed the copies'
  text diffs instead.
- **Brief NOT RUN items:** routing of K, neck-down areas on In6.Cu, the dielectric stackup, fabricator review and
  cost were not run by the executor or by me.
