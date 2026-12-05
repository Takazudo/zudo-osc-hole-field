# Eight-layer definitions result review (DS-319 stages 1–2, DS-320 stage 3): ACCEPT WITH RECORD FIXES

Reviewer: independent result review, read-only apart from this file.

Scope:
- wt-b `local/osc-el-joint-sub-toggle`, commits 5158b789..b065dbb9 on 32fdb242;
- briefs `mc04-eight-layer-definitions-brief-20261202.md` and `mc04-eight-layer-definitions-stage3-brief-20261204.md`;
- rulings DS-318 to DS-320;
- record `scripts/stack/studies/eight_layer_definitions/` at b065dbb9.

The later wt-b commits (b560b768 for DS-322 thermal, and 08f72d65) are outside this review. All three boards remain
unvalidated drafts. #318 stays HOLD.

## Verdict: ACCEPT WITH RECORD FIXES; the boards and the class A records hold, nothing blocks

Every claim checked independently holds:

- placement and lock;
- copper item for item;
- the six K re-identifications and the repair script;
- planes and rail vias from the saved fills;
- DRC rows;
- class A records are hash-only;
- no P, EL, O1–O5, panel or fixture output changed;
- the stack-test base and the current failures;
- the speed fix.

The three record fixes below concern evidence and wording, not the boards. Two class C STOPs and one NOT RUN cite
missing inputs, but the inputs exist in wt-a with exactly the pinned hashes (finding 2), so the manager can resolve
those STOPs rather than carry them.

## Every check the coordinator listed holds

| Check | Reviewer method | Result |
| --- | --- | --- |
| Placement, lock | Top-level block comparison of each board at 32fdb242 against b065dbb9 (K also against bc604c46). `git diff 39b23683 b065dbb9 -- design/grid/placements.lock.json` is empty; sha256 297300b0…8dbe8 | Footprint blocks byte-identical: JR 1027, JL 1081, K 4069. Lock byte-equal |
| Copper item for item | Same comparison, segment and via blocks as multisets | JR 35371 segments, 2578 vias; JL 26302, 2476; K step 1 → final 86309, 6918: all identical. Only `layers` and plane/pour zones differ (JR 4 zones, JL 2, K 2) |
| K six re-identifications | 32fdb242 → bc604c46 block diff | Exactly 5 segments and 1 via change, and only in their UUID. Each pair shares net AGND and layer, but its geometry differs (README.md:63–70), so none was an exact duplicate. The second occurrence takes the new UUID. 0 duplicate UUID groups after |
| `repair_copper_duplicates.py` | Run here on the 32fdb242 K bytes (scratch copy) | Output byte-equal to bc604c46. A second run changes nothing, so it is idempotent. Its verify() refuses any copper change beyond planned removals. The test suite and test_copper_identity pass (24 tests, OK) |
| Planes one area each | Saved fills parsed from each final board | One filled polygon each for AGND In1, −12V In4 and +12V In5 on all three boards. Areas agree with the receipts to within 1 mm² |
| Rail vias inside planes | Every rail via against its net's saved plane fill | JR 223 + 208 = 431, JL 217 + 224 = 441, K 583 + 383 = 966 +12V/−12V vias, all inside. Counts equal README.md:34, :42 and :85 |
| JL listed pair | Board geometry around (202.55, 150.65), (205.35, 150.65), (206.2, 151.5) | No via at any end. The only other copper there is −12V on B.Cu, a different layer with no via between. The nearest −12V pad, C5141.1, is SMD, so it cannot touch In3. "Touches no pad and no via" holds |
| Rail open edges not higher | Receipts read: JR and K equal; JL −12V 23 → 24 with `pass: false`, accepted by DS-320 (2) | Holds as ruled. The independent native recount is NOT RUN (below) |
| DRC rows | Committed `reports/drc.json` at bc604c46/b065dbb9, and the acceptance receipts | 0 errors and 0 parity on all three boards. Unconnected counts 358, 485 and 499 match. Warning types changed only in track/via dangling. The brief requires errors and parity by type, and those are 0 |
| Class A records are hash-only | Each changed line of 4bbc4ba8 and 9742a4df normalised for hex runs of 12+ characters | All 13 records (fixings ×4, check-report, link ×3, stack-candidate, stackups, joint-design, relocation-plan, cad-receipt) are HASH-ONLY. `instrument-readiness.json` over the whole range is HASH-ONLY too, as DS-319 (3) allows |
| No P, EL, O1–O5, panel or fixture change | `git diff --name-only 32fdb242 b065dbb9` | Outside the study, files change only under `boards/{osc-core,osc-jack-left,osc-jack-right}`, the three definitions, `design/partition`, `design/stack`, `design/reports`, one cad-receipt, four docs, `scripts/checks` and `scripts/pcbgen`. No osc-control, osc-stage-optical, osc-octave-*, panel or fixture path |
| Class B in stage 2 | partition/definition diffs | `layers` 6 → 8, the stackup table with the not-modelled `material` field, plane layers In3/In4 → In4/In5, the SVG labels. The docs change only the layer count or table |
| Speed fix 8cc8f7d3 | Code read | The old code applied the edits in reverse file order; `replace_spans` applies the same non-overlapping edits sorted, in one pass, and refuses any overlap. The spans come from `top_level_spans`, so they cannot overlap and the output is the same. K was committed (4d546859) from the old-code run, and reproduce.sh regenerated it with the new code. Byte identity rests on that run (finding 1) |
| `refresh_pins.py` | Code and diff | It replaces one `"sha256": "<old>"` string per named source and refuses a non-unique pin. The joint-design diff is 2 hash lines (S-GEOM, S-PART) |
| Stack-test base | Detached scratch worktrees at 39b23683 and b065dbb9 under wt-a `.circuit-cache` (since removed). Every `scripts/stack/*/` directory, studies excluded, run with `unittest discover`, venv Python 3.12 | Base: 524 tests, 0 failures. b065dbb9: 524 tests, 2 failures, exactly `test_power_posts.AttemptA2.test_repository_sources_are_current` (S-P35) and `test_thermal.Screen.test_inputs_and_pins_match_the_repository`, as README.md:131–133 says |
| No test weakened | Diff of `test_copper_identity.py` and `legacy-copper-duplicates.json` | The six-group allowlist became zero groups, and the test now asserts 0 duplicate groups plus one AGND object per old and new UUID with differing geometry, which is stricter. The K sha pin and the metadata-successor branch were removed. That pin already failed at 32fdb242 (2c7535d1… against pinned 680da674…, reproduced here), so its removal hides no passing check. See finding 3 |

## Findings

1. **NOT BLOCKING: the reproducibility record's byte-identity has no retained evidence.**
   - Location: README.md:136–143; `receipts/reproducibility.json`; reproduce.sh:26.
   - reproduce.sh ends with `git status --short`. Because stage2_boards.sh checks the boards out from 5158b789 and
     bc604c46, that status shows all 12 board files as `MM` against the index (`.circuit-cache/el8-repro-status.txt`).
     It does not compare against 7404c161.
   - The receipt's `boards_byte_identical: true` and its list of 6 differing files came from a comparison that is not
     in the script and is not recorded. No regenerated hashes are kept, and the `el8-repro` tree is gone.
   - The claim is plausible: the committed K bytes came from the old code, and the speed fix is provably
     output-equal. But the reviewer cannot re-check it.
   - Fix:
     - record the sha256 of every regenerated tracked output against the commit's hashes, with the command that
       compared them;
     - make reproduce.sh do that comparison itself.
2. **NOT BLOCKING (resolvable STOP): the "absent" inputs behind the link-net-allocation class C and the instrument
   preview NOT RUN exist in wt-a with the pinned hashes.**
   - Location: README.md:119–126.
   - `/home/user/wt-a/.circuit-cache/mc04-k-replace/run2c/fixed/board/k-candidate.kicad_pcb` has sha256 91d26cc7…,
     equal to the pin in `link-net-allocation.json`:8.
   - `/home/user/wt-a/.circuit-cache/mc04-k-replace/run2h/fixed/board/k-candidate.kicad_pcb` has sha256 c12c1616…,
     equal to the pin in `project/osc-hole-field/instrument-preview/configuration.json`:20.
   - That configuration also still pins the old JL/JR board hashes (35a4b343…, c235cf4f…), so it is stale now.
   - Fix: the manager may copy those two cache files read-only into wt-b's `.circuit-cache` and have the generators
     rerun. The link allocation would then likely fall to class A, and the preview could be rebuilt (or stay NOT RUN
     for `viewer.js` only). The README should say the input exists in the first worktree, not that it is
     unavailable.
3. **NOT BLOCKING: the K board byte pin was dropped, not replaced.**
   - Location: `scripts/pcbgen/test_copper_identity.py`, old lines 105–129.
   - The pin had been failing since the K block move, and the new structural assertions are stricter for
     identities. However, K's bytes are now pinned nowhere in that test.
   - Fix: record in the README that the byte pin is retired deliberately, or pin e866406a… with a note that a
     regeneration must refresh it.
4. **NOT BLOCKING: the DRC warning comparison is by total only.**
   - Location: README.md:35 and :86; `receipts/*-acceptance.json` `drc`.
   - The brief needs only errors and parity by type, and both are 0.
   - The committed reports show the warning mix moving: on JR, track_dangling goes 3 → 196 and via_dangling 0 → 16
     between the stale committed 32fdb242 report and the new one. The study's own before-run (886 warnings) is not
     broken down by type.
   - Fix: add per-type warning counts before and after, so that the 886 → 687 and 882 → 683 drops are explained.

## STOPs: the executor reported the three class C STOPs; no other STOP fired

- Fired and reported:
  - thermal README;
  - link-net-allocation;
  - S-P35 locator.
- Did not fire:
  - lock or footprint;
  - copper beyond step 1;
  - a K duplicate that was neither exact nor safely re-identified;
  - a DRC or ratsnest change from the repair (receipt: 0 errors, 499 unconnected, 77 open edges, before and after);
  - a P, EL, O, panel or fixture output;
  - a weakened test;
  - a missing oracle.
- The class B thermal screen was held together with its class C README. That is reasonable, because committing it
  alone would leave the record inconsistent.

## NOT RUN items are honest, with one exception noted in finding 2

These NOT RUN items match the brief and the code:

- In6.Cu neck-down areas and the stale source lists: stage2_boards.sh ran with `NECKDOWN=0` on K, and the JR/JL
  generator refused;
- the stackup, aspect ratio and cost;
- electrical checks and routing;
- `viewer.js`;
- the merge.

The exception is the instrument preview NOT RUN, whose cited reason (input absent) holds only for wt-b.

## NOT RUN by this review

- **Independent native recount of rail open edges after refill (JR/JL before and after):** it was queued through
  heavy-guard behind wt-a's jr_pilot6b swap run, and then cancelled to finish this review. The receipts were read
  instead.
- **Native DRC rerun.**
- **`pnpm circuit:check`:** recorded as PASS by the executor and not rerun.
- **Second regeneration:** too heavy to repeat.
- **Rendering checks.**
