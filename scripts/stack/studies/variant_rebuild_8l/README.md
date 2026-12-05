# FH12 variant copies of JR, JL and K on eight layers: v8r2 gives JR and JL generator plane identities, and the fixed plane step accepts all three copies

This is brief `mc04-variant-rebuild-8l-brief-20261204.md` Revision 2 (DS-325), run in worktree wt-b.

- **Start.** The start commit is `9119b70f`, reached by fast-forward. `regen-all.sh` left nothing to commit, and
  `pnpm circuit:check` passes before and after.
- **Status.** Every board here is an unvalidated draft and #318 stays HOLD. Nothing was routed, pushed or adopted.
- **Revision 1.** `stage0.json` keeps the stage 0 record. That run stopped because the chain does not take the
  tracked boards.
- **DS-328.** Brief `mc04-v8r2-zone-identities-brief-20261205.md`, on `dc485298`, with the review notes of
  `reviews/mc04-variant-8l-plane-fix-review-20261205.md` folded in. See the first section below.
- **Exit code.** At 74e6bfae, `v8_result.py` exited 1 on the K prepare row, which DS-326 recorded as FAILED (13 of
  14). DS-326 accepted JR and JL as draft routing bases and K as a layer-table conversion only. After the plane step
  fix (`a7649204`), the K row passes and all 14 rows pass. The JR and JL scratch check of the fix brief failed on
  plane zone identity (below); the v8r2 copies of DS-328 pass it.

## The tracked JR, JL and K boards are older-placement drafts, not the routing base

The tracked boards `boards/osc-jack-right`, `osc-jack-left` and `osc-core` are eight-layer, but they carry the older
J9-link placement. The routing base is the FH12 variant line. Its final copies are converted here.

## Later briefs pin these eight-layer copies: v8r2 for JR and JL, v8 for K

The copies are in `/mnt/project-files/osc-fh12-variant/eight-layer/boards/`. The full trees are listed in
`eight-layer-boards.sha256` (96 files, the `v8-` copies) and `eight-layer-r2-boards.sha256` (53 files, the `v8r2-`
copies), both also kept beside this README.

| Board | Copy | Board sha256 | Supersedes (stale for routing but kept) |
| --- | --- | --- | --- |
| JR | `v8r2-osc-jack-right/` | `fb58d7d5d05d87c6286114aeb667807220865bb4b60c125a2d45002287c7dcb6` | `v8-osc-jack-right/` (`10239aee…`) |
| JL | `v8r2-osc-jack-left/` | `4035ce51dee7b0137509ad2d0c3f570afffc549dcfdbc552926b2748c3b108c4` | `v8-osc-jack-left/` (`07675863…`) |
| JR | `v8-osc-jack-right/` | `10239aee1a5c4926874050f79570524d8202ad58e886a1579ccd7ee988c18059` | `mount-agnd/boards/mnta-osc-jack-right/` (`f739e8ac…`) |
| JL | `v8-osc-jack-left/` | `07675863f53a4f18faf110ff7986de0e3dba4db1fae34537fd7c4f96cf615935` | `mount-agnd/boards/mnta-osc-jack-left/` (`0e33056e…`) |
| K | `v8-osc-core/` | `2d6ddeaacd1d6c048613113638b78172d5ddea625810867702c25d2828ab87b2` | `mount-agnd/boards/mnta-osc-core/` (`68e34bd5…`) |

The `v8-` JR and JL copies are superseded for routing by v8r2 and kept unchanged. The same list is in
`eight-layer/SUPERSEDES.md`, which gained the two v8r2 lines. The six-layer folders were only read; their hash lists
still check.
The durable copies were re-read after writing: `sha256sum -c` passes on all 96 `v8-` board files, on
`records.sha256` and on all 53 `v8r2-` files. No PNG is part of either output.

## DS-328: v8r2 re-identifies two plane zones per board, and the fixed plane step accepts JR and JL

Brief `mc04-v8r2-zone-identities-brief-20261205.md`. Every board here is an unvalidated draft.

### The v8r2 diff is the two plane UUIDs, two lines per board

`reidentify_planes.py BOARD_IN BOARD_OUT RECORD.json` (host Python, no oracle; it takes any board by argument, for
JR pilot 7) finds the zones named `…:-12V_plane:In4.Cu` and `…:+12V_plane:In5.Cu` and replaces every occurrence of
each UUID with `stable_uuid(board, 'pour', '<name>:<layer>')`. It refuses on a missing or repeated zone, on a new
UUID that already occurs, and on any other difference. Each old UUID occurred once, in the zone's own `(uuid …)`
line, so there are no other references.

| Board | Line | Old UUID | New UUID |
| --- | --- | --- | --- |
| JR | 402924 (−12V In4.Cu) | `bd74cd88-aac2-53fa-8cca-2e327b4c2737` | `066cb0ce-776b-5d11-a42d-8b810a0c21a1` |
| JR | 402945 (+12V In5.Cu) | `b7143357-21bc-5a08-912f-0d11c12aac4c` | `6c9a7c09-482f-581b-8736-d24bbc96e897` |
| JL | 424516 (−12V In4.Cu) | `4b77bdce-8b9a-5c07-bcc8-02bb82fd14f0` | `ff3593c2-4088-5406-9664-c4821b8e5a2a` |
| JL | 424537 (+12V In5.Cu) | `90ebc320-18a8-570c-afa1-82e8c740d84e` | `0e03e870-cae8-5989-bcb9-adf4d270baeb` |

`diff` of the durable `v8-` and `v8r2-` boards: 2 changed lines per board (4 diff lines), nothing else. Every other
file of each tree is byte-equal (`diff -rq`). Records: `reidentify-osc-jack-right.json`, `reidentify-osc-jack-left.json`.

### r2_check.sh: identities, plane step, DRC and transform rows pass

`r2.json` (records in `.circuit-cache/v8-records/r2/`):

| Row | JR | JL |
| --- | --- | --- |
| Identities: AGND, −12V, +12V plane UUIDs equal the generator's | yes | yes |
| Plane step on a scratch copy | accepted | accepted |
| Footprint blocks changed | 0 of 1,004 | 0 of 1,060 |
| Planes after a refill, one area each (AGND In1 / −12V In4 / +12V In5, mm²) | 18,481.591 / 18,028.112 / 18,028.112 | 23,411.64 / 22,844.792 / 22,844.792 |
| DRC of the v8r2 board equal to the v8 report by DS-287 terms; parity | yes; 0 | yes; 0 |
| Transform reproduces the board byte for byte | v8r2 | v8r2 |

The corrected transform also reproduces the `v8-` K board byte for byte (K has no zones, so its output is unchanged).

**Unconnected counts carry no information.** Every board reports 499 unconnected items, here and in `compare.json`
and `psf.json`, while the tracked JR and JL report 358 and 485. 499 looks like a report cap, so "unconnected equal"
says nothing about connectivity; parity and the per-type counts carry the DRC comparison.

### The transform now writes generator UUIDs for the two planes

`v8_make.py` (change e): the moved +12V zone and the added −12V zone get `stable_uuid(board, 'pour', …)` through
`SetUuid`; the +12V zone keeps its file position. The record keeps the old +12V UUID (`moved`: old, new). `v8_run.sh`
names its run-2 trees `v8run2-<board>`, because `v8r2-` now names the durable revision; `v8_result.py` reads the run-2
prefix from the run-2 hash list, so the existing run-2 records (prefix `v8r2-`) still resolve.

### The hardened guard refuses a footprint changed in memory and leaves accepted output byte-identical

Review note 1 (`de807bd9`): before the write-back, `prepare_source_planes.py` now compares each saved footprint with
its source block (matched by reference, else UUID, as `blocks()` keys them) with child order ignored
(`scripts/pcbgen/sexpr_canonical.py`: atoms keep their positions, list children compare as a multiset). A difference,
a repeated or unknown footprint refuses with "owned-plane regeneration changed footprint <ref>". The count check stays.

`guard_check.sh` (`guard.json`, heavy-guard PASS):

- **Regression test.** `test_prepare_zones_only.sh` passes both cases: the swapped-children fixture adds the three
  planes with all 1,027 footprints byte-identical, and a fixture whose C4115 is moved 0.1 mm in memory before the
  save is refused, with no receipt written.
- **Accepted output unchanged.** On v8r2 JR, v8r2 JL and v8 K the hardened step accepts, and each output equals the
  output of the `a7649204` step byte for byte (JR `8c28906c…`, JL `06818276…`, K `70b7fe48…`).
- **Host test.** `scripts/pcbgen/test_sexpr_canonical.py` (5 tests) covers child order, atom order and values, added
  or removed children, quoted parentheses and malformed input.
- **Runner.** CI's "Python and native checks" job (`python-checks` in `.github/workflows/check.yml`), which already
  runs the oracle `.sh` tests (`test_placer.sh`, `test_fixture.sh`, `test_route.sh --dense`), now runs
  `test_prepare_zones_only.sh` too, as its own step with `timeout-minutes: 10` and no `continue-on-error`. Its first
  GitHub run is still pending: the job currently fails earlier, at "Run Python unit tests" (baseline failures), so the
  step is skipped there.

`compare_text.py` (review note 2) now puts only added lines in the save-normalisation class; a removed
`(thickness 0.15)` line is "other". Re-run on the v8 and v8r2 copies against their references: JR 98, JL 140, K 490,
0 "other", as before.

### Every caller of the plane step is classed; no caller with a tracked output is in class C

`callers.py` writes `callers.json`. The changed code is `prepare()` in `scripts/pcbgen/prepare_source_planes.py`
(`a7649204` and the DS-328 guard) and the new `sexpr_canonical.py`, used only there.

**Footprint order.** Before DS-326 the step sorted owned footprints by reference after its save; now it writes every
source footprint block back in source order. A caller's output can therefore differ from an older run in footprint
order only, never inside a footprint block, which both versions require byte-equal to the source.

| Class | Caller | Output | Evidence |
| --- | --- | --- | --- |
| A | `eight_layer_definitions/stage2_boards.sh` (script entry; JR, JL, K) | tracked `boards/osc-jack-right/osc-jack-right.kicad_pcb`, `osc-jack-left`, `osc-core`, and `receipts/<board>-planes.json` | `reproduce.sh 161e7419` (below): all byte-identical, so source order equals the earlier order on all three |
| B | `guard_check.sh` on v8r2 JR, v8r2 JL, v8 K (scratch) | `.circuit-cache/guard-<board>/` | `8c28906c…`, `06818276…`, `70b7fe48…`, each equal to the `a7649204` output |
| B | `prepare_zones_only_check.py` via `test_prepare_zones_only.sh` | test verdict | both cases PASS |
| B | `r2_check.sh`, `psf_check.sh`, `v8_run.sh` (study scratch runs) | `r2.json`, `psf.json`, K prepare row | same inputs rerun in `guard_check.sh`, byte-identical, so the records stand |
| C | `build_control_ground_feasibility.py` | disposable P candidate at an argument path; nothing tracked | NOT RUN: 4 of 7 pinned inputs of `candidate.json` and `candidate-v4.json` (the bare board, DRC, geometry, receipt) are changed or absent, so it refuses before the step |
| C | `build_core_ground_feasibility.py` | disposable K prototype; nothing tracked | NOT RUN: the header-stitch native basis (`.circuit-cache/issue38-recovery/core-feasibility-v5/…`) is absent, so it refuses before the step |
| C | `build_peripheral_ground.py` | disposable O/EL candidates; nothing tracked | NOT RUN: every canonical PCB exists and four pinned dependencies per board changed, so it refuses before the step |
| C | `replay_power_candidate.py` | disposable replay; nothing tracked | NOT RUN: the pinned checkpoint boards (JL `b0d3fc3e…`, JR `7ae97715…`) are neither tracked nor present |
| C | `apply_parallel_feeds.py` | disposable candidate; nothing tracked | NOT RUN: the pinned source boards (JL `6bbef1c7…`, JR `cad58ab0…`) are neither tracked nor present |
| C | `design/partition/model-history/**` (three archived sources) | none | read as bytes for hash identity; never executed |

Why the change cannot alter a class C result: on any input the old step accepted, every footprint block was already
byte-equal to the source, so writing the source block back changes no block; only footprint order can differ, as
above. The new guard refuses only a footprint the save changed beyond child order, which the old byte guard refused
too.

### Reproducibility: boards and records byte-identical; `reports/drc.json` equal by the DS-287 terms; render images differ with equal board hashes

`eight_layer_definitions/reproduce.sh 161e7419` (with the hardened guard) passed heavy-guard in a scratch worktree:
9,151 tracked files and 951 outputs compared (`guard-reproducibility.json`).

- **Boards and records.** All three tracked `.kicad_pcb` files, the `-planes.json` receipts and every record are
  byte-identical; no untracked file appeared.
- **`reports/drc.json`.** JR, JL and K differ in bytes and are equal by the DS-287 terms: parity 0, courtyard items,
  per-type counts and unconnected counts (358, 485, 499; 499 is the cap noted above).
- **Renders.** JL and JR top and bottom PNGs differ while their board hashes are equal.
- **Generators.** Each exited 0, apart from `check.py`'s designed exit 1.

### Checks pass; durable copies and the lock unchanged

- **Tests.** Stack tests 525 run, 0 failures; `test_prepare_restore.py` and `test_sexpr_canonical.py` pass.
- **`pnpm circuit:check`** passes before and after; the lock is byte-equal (`297300b0…8dbe8`).
- **Durable copies.** `eight-layer-boards.sha256` (v8-), `eight-layer-r2-boards.sha256` (v8r2-), `records.sha256` and
  the six-layer lists (`mount-agnd`, `stage3`, `stage3-rules`, `jr-pilot4`) all check after the run.

## The plane step fix lets K's planes in with 0 footprint lines changed; tracked JR, JL and K boards regenerate byte-identical

The fix follows brief `mc04-plane-step-fix-brief-20261205.md` (DS-326).

### Where the old step rewrote footprints, and why the tracked boards passed

`prepare_source_planes.py` saved the board with pcbnew. It then called
`normalize_file(output, board_id, refs, …)`, where `refs` is every footprint whose root UUID equals
`stable_uuid(board, 'footprint:<ref>', 'root')`.

For each such footprint, `uuid_tools.normalize` rewrote every child UUID, in text order, to
`stable_uuid(board, 'footprint:<ref>', 'child:<n>')`. It also sorted those footprint blocks by reference. On K this
touched 3,050 footprints: KiCad's save puts their children in a different order from the order in which their UUIDs
were assigned, so the UUID at position n is not `child:n`. The footprint guard then refused the result.

The tracked boards passed because the same generators wrote them. Their children already carry `child:n` in saved
order, so the normalisation rewrote nothing.

### The fixed step owns only its zones

1. **Zones only.** `normalize_file` now runs with no footprint refs, so it normalises zone identities and order only.
2. **Footprints pass through.** Every footprint block is written back from the source, byte for byte and in source
   order, in the same pass that already restores the source copper.
3. **The guard is unchanged.** It still compares every footprint block with the source. (DS-328 hardened it; see
   above.)

### The regression test fails on the old step and passes on the fix

`scripts/pcbgen/test_prepare_zones_only.sh` runs `prepare_zones_only_check.py` in the oracle. Its fixture is the
tracked JR board, with the first two non-pad child UUIDs of one owned footprint (C4115) swapped and the three plane
zones removed.

- **Old step.** It refuses with "owned-plane regeneration changed footprint".
- **Fixed step.** It adds AGND In1.Cu, −12V In4.Cu and +12V In5.Cu, and all 1,027 footprint blocks are byte-identical.

### Existing tests still pass

- **`test_prepare_restore.py`** passes.
- **The stack tests** pass with 525 tests and 0 failures.
- **No test was weakened.**

### K on a scratch copy now passes

The fixed step was run on a copy of the converted K. The result is in `psf.json`, made by `psf_check.sh`.

- **Footprints.** It accepted the board and changed 0 of 3,773 footprint blocks.
- **Planes.** After a refill each plane is one area: AGND In1.Cu 74,426.41 mm², −12V In4.Cu 74,409.019 mm² and
  +12V In5.Cu 74,409.019 mm².
- **DRC.** Parity 0, 0 errors and 499 unconnected items.
- **Durable copies.** The converted K copy and the other durable copies are unchanged by hash.

### JR and JL on scratch copies: the fixed step refuses on plane zone identity

On copies of the converted JR and JL, the step stops with "unowned zone name conflict" and writes nothing.

- **The −12V In4.Cu plane** carries the pilot 4 namespace UUID (JR `bd74cd88…`, JL `4b77bdce…`) instead of
  `stable_uuid(board, 'pour', '-12V_plane:In4.Cu')` (JR `066cb0ce…`, JL `ff3593c2…`).
- **The +12V In5.Cu plane** kept the UUID of `+12V_plane:In4.Cu` (JR `b7143357…` against `6c9a7c09…`).
- **The AGND plane** matches.

The conversion therefore gave the moved and added planes generator names but not generator identities, and a later
plane step does not recognise them. The step was not changed to accept them. Re-identifying the two plane zones of
each copy, or another route, is for the design authority.

Because nothing was written, the figures in `psf.json` describe the converted copies: 0 footprints changed, the three
planes one area each and parity 0.

### Reproducibility at 360426a1: boards and records byte-identical; `reports/drc.json` equal by the DS-287 terms; render images differ with equal board hashes

`eight_layer_definitions/reproduce.sh 360426a1` passed heavy-guard. It compared 9,139 tracked files and 951 outputs
(`plane-fix-reproducibility.json`).

- **Boards.** All three tracked `.kicad_pcb` files and every record are byte-identical.
- **Generators.** Each exited 0, apart from `check.py`'s designed exit 1.
- **What differs, as in every earlier reproduction:**
  - the three `reports/drc.json` files, in `date` and in KiCad's choice of endpoint for some unconnected items.
    Violations (600, 683 and 687), unconnected items (499, 485 and 358) and parity (0) are equal as multisets.
  - the renders: JL top and bottom, and JR top and bottom.

No tracked file in wt-b changed. The regeneration ran in a scratch worktree.

`pnpm circuit:check` passes before and after, and the lock is byte-equal.

## Before the fix, the K prepare row FAILED: the plane step rewrote child UUIDs in 3,050 of K's footprints and its own guard refused

`scripts/pcbgen/prepare_source_planes.py osc-core` ran on a scratch copy of the converted K and stopped with
"owned-plane regeneration changed footprint". Its `normalize_file` step had rewritten child UUID lines in 3,050 of
K's 3,773 footprints, and only those lines. Its own byte guard then refused the result. The breakdown is in
`kprep-analysis.json`:

| Reference prefix | Footprints rewritten |
| --- | --- |
| R | 1,387 |
| C | 814 |
| U | 340 |
| RB | 185 |
| D | 183 |
| Q | 59 |
| RV | 49 |
| RVO | 24 |
| others | 9 |

- **Likely cause.** The variant chain wrote these footprints with their graphic child UUIDs in a different order
  from the one the generator's normalisation assigns.
- **Planes still form.** The output was written before the guard ran, and after a refill it holds AGND on In1.Cu,
  −12V on In4.Cu and +12V on In5.Cu, one area each (74,426, 74,409 and 74,409 mm²).
- **Why I did not fix it.** Changing the prepare step or K's UUIDs is outside this brief.
- **Effect.** The converted K copy itself has no zones, as specified. Its planes are not in place until the design
  authority decides on this.

## Placement, pads, nets, copper, rules and rule areas match the six-layer references

| Board | Footprints (0 differ) | Pads (0 differ) | FH12 contact pads | Tracks and vias | Zones | Rule areas |
| --- | --- | --- | --- | --- | --- | --- |
| JR | 1,004 | 3,770 | 294 | 0 and 0 | 159 → 159 | 154 |
| JL | 1,060 | 4,283 | 450 | 0 and 0 | 128 → 128 | 123 |
| K | 3,773 | 14,082 | 1,336 | 0 and 0 | 0 | 0 |

- **Footprints** were compared on reference, position, rotation, face, lock, UUID and attributes.
- **Fields.** Every footprint field is equal: text, position, visibility, size, thickness and layer.
- **Nets.** Pad nets are identical to the reference, pad by pad. That covers the FH12 contacts, which DS-304 checked
  against the allocation, and the mounting pads on AGND.
- **Allocation.** The allocation `8c1bee03…` and the lock `297300b0…` are byte-equal before and after both runs.
- **Rules and areas.** `.kicad_dru`, `.kicad_pro`, the schematics and the tables are byte-equal to the references.
  Rule areas and keep-outs are identical item for item, and the neck-down areas stay on their four layers.

## Layers and zones changed exactly as specified

- **Copper layers on all three boards.** F.Cu, In1.Cu to In6.Cu, then B.Cu, equal to `design/boards/<board>.json`.
- **JR and JL.**
  - `pcbgen:<board>:pour:+12V_plane:In4.Cu` moved to In5.Cu and was renamed to `…:In5.Cu`; its outline and settings
    are unchanged.
  - `…:-12V_plane:In3.Cu` was removed.
  - `…:-12V_plane:In4.Cu` was added, using the +12V outline and settings.
  - Every other zone is identical, and no −12V zone remains on In3.Cu.
- **K.** It has 0 zones, as its reference does.
- **Planes after a refill.** Each plane is one area:

| Board | AGND, In1.Cu | −12V, In4.Cu | +12V, In5.Cu |
| --- | --- | --- | --- |
| JR | 18,481.591 mm² | 18,028.112 mm² | 18,028.112 mm² |
| JL | 23,411.64 mm² | 22,844.792 mm² | 22,844.792 mm² |

## The "other" diff class is empty; the save-normalisation class is JR 98, JL 140, K 490 lines (permitted by DS-326)

`compare_text.py` sorts each changed line of the converted board into a class.

| Board | Layer table | Named zones | Property font thickness | Other |
| --- | --- | --- | --- | --- |
| JR | 2 | 10 | 98 | 0 |
| JL | 2 | 10 | 140 | 0 |
| K | 2 | 0 | 490 | 0 |

The property-font-thickness lines come from saving the board, not from the conversion:

- **What they are.** Each is a `(thickness 0.15)` line, added inside the font of a hidden user property.
- **Where they come from.** They are on parts the variant chain added: FH12 parts on JR and JL, SUB parts on K.
  Their saved text carried no thickness.
- **Proof that only the save adds them.** A plain load and save of each reference in KiCad 10.0.6, with no transform,
  adds the same 98, 140 and 490 lines.
- **Proof that nothing changes.** The oracle reads every field's thickness as equal before and after.

DS-326 permits this class by exact pattern and count. The pattern is one added line of exactly five tabs and
`(thickness 0.15)`, directly after `(size …)` in the `(effects (font …))` of a hidden user property of a footprint
(not Reference, Value, Footprint, Datasheet or Description). The counts are JR 98, JL 140 and K 490. Any changed line
outside the pattern stays in "other". The proof is `resave-proof.json`, made by `resave_proof.sh`: a plain load and
save of each reference, classed by `compare_text.py`, gives the same counts and 0 "other" lines.

## DRC and parity are equal to the references, type by type

Native DRC was run with schematic parity and refill, on each copy and on a scratch copy of its reference.

| Board | Parity | Courtyard items | Unconnected |
| --- | --- | --- | --- |
| JR | 0 | 0 | 499 |
| JL | 0 | 0 | 499 |
| K | 0 | 0 | 499 |

- **Equal to the references.** Each of these figures equals its reference, and every per-type count is equal.
- **Floors.** `silk_over_copper` and `silk_overlap` are at the 199 cap, so those counts are floors.
- **JR's existing errors.** JR carries 14 `items_not_allowed` errors, in its reference and in the copy alike.

## The link inputs are unchanged

The FH12 link extract (`link_recheck/extract.py`) of each copy equals the reference's. The DS-304 link re-check passed
on those references and reads only these extracts, so its result holds for the copies. `scripts/stack/geometry/check.py`
reads no board; it reads only tracked records, so its result is the same as before.

## JR equals pilot 4's eight-layer starting copy in layers and planes

The layer table and the three plane zones (AGND In1.Cu, −12V In4.Cu, +12V In5.Cu) are equal field for field,
including UUIDs: the transform keeps the pilot's name rule and namespace. The other differences come from the pilot's
preparation:

- 44 neck-down areas are present here, and the pilot removed them.
- 3 `future-output-protection` keep-outs have outlines the pilot trimmed.
- The pilot added 3 `jr-pilot:no-signal` areas and 1 replacement keep-out.

Footprints and pads are equal.

## A second conversion is byte-identical

Run 2 gives the same 96 files byte for byte. Its item and text comparisons are equal, and its DRC is equal on DS-287
terms. (Its trees were then named `.circuit-cache/v8r2-<board>/`; DS-328 gave that prefix to the durable revision, and
`v8_run.sh` now names run trees `v8run<N>-<board>/`.)

## The transform is pilot 4's, changed only where the mnta- copies need it

`v8_make.py` is a copy of `jr_pilot4/s8_make.py`. `islands.py` and `stack.py` are copied unchanged. These are the
changes, each with its reason:

- **Plane zones found by suffix.** It finds the plane zones by their generator-name suffix, so it works on any board
  id and needs no prepared stage 1 board.
- **K gets the layer table only.** K has no zones, so it takes only the layer-table step. A copy that has zones but
  lacks the two plane zones is a STOP.
- **No-signal step removed.** Pilot step 6 copied the jr-pilot no-signal area onto In5.Cu. The mnta- copies have no
  such area, and the brief writes no rule area.
- **The record names the board.** The record names the board and its source, not the pilot.

Other tools in this folder:

- `v8_run.sh TAG`: runs the conversion and every measurement.
- `compare_oracle.py`: compares the boards item by item.
- `compare_text.py`: sorts the text diff into classes.
- `kprep_analysis.py`: analyses the K prepare refusal.
- `v8_result.py`: computes the rows. It writes `convert.json`, `compare.json` and `result.json`.

The oracle container sees only the repository, so the pilot copy is seeded into `.circuit-cache` and checked there.

## NOT RUN

- **Routing** of any board.
- **Placement relief.** The relief study runs in wt-a and was not touched.
- **In6.Cu neck-down areas** and neck-down source lists.
- **The merge into wt-a.** That is the manager's step.
- **Class C callers of the plane step** (see the callers section): their pinned inputs are absent or changed.
- **The variant chain rerun.** Its stage 3 sources are cache candidates and are not rebuilt.
- **Conversion of the intermediate six-layer copies** (stage 3, rule copies, SUB stage 3).
- **P, EL and O1 to O5.** These are not eight-layer boards and were not touched.
- **Dielectric stackup, fabricator review and cost.** No quote was requested.
- **Electrical checks, physical fit and any first article.**
