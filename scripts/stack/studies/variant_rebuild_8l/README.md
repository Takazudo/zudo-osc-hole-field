# FH12 variant copies of JR, JL and K on eight layers: the K prepare row passes after the plane step fix; JR and JL fail the fixed step on plane zone identity

This is brief `mc04-variant-rebuild-8l-brief-20261204.md` Revision 2 (DS-325), run in worktree wt-b.

- **Start.** The start commit is `9119b70f`, reached by fast-forward. `regen-all.sh` left nothing to commit, and
  `pnpm circuit:check` passes before and after.
- **Status.** Every board here is an unvalidated draft and #318 stays HOLD. Nothing was routed, pushed or adopted.
- **Revision 1.** `stage0.json` keeps the stage 0 record. That run stopped because the chain does not take the
  tracked boards.
- **Exit code.** At 74e6bfae, `v8_result.py` exited 1 on the K prepare row, which DS-326 recorded as FAILED (13 of
  14). DS-326 accepted JR and JL as draft routing bases and K as a layer-table conversion only. After the plane step
  fix (`a7649204`), the K row passes and all 14 rows pass. The JR and JL scratch check of the fix brief fails (below).

## The tracked JR, JL and K boards are older-placement drafts, not the routing base

The tracked boards `boards/osc-jack-right`, `osc-jack-left` and `osc-core` are eight-layer, but they carry the older
J9-link placement. The routing base is the FH12 variant line. Its final copies are converted here.

## Later briefs pin these three eight-layer copies

The copies are in `/mnt/project-files/osc-fh12-variant/eight-layer/boards/`. The full trees are listed in
`eight-layer-boards.sha256` (96 files), which is also kept beside this README.

| Board | Copy | Board sha256 | Supersedes (six-layer, stale but kept) |
| --- | --- | --- | --- |
| JR | `v8-osc-jack-right/` | `10239aee1a5c4926874050f79570524d8202ad58e886a1579ccd7ee988c18059` | `mount-agnd/boards/mnta-osc-jack-right/` (`f739e8ac…`) |
| JL | `v8-osc-jack-left/` | `07675863f53a4f18faf110ff7986de0e3dba4db1fae34537fd7c4f96cf615935` | `mount-agnd/boards/mnta-osc-jack-left/` (`0e33056e…`) |
| K | `v8-osc-core/` | `2d6ddeaacd1d6c048613113638b78172d5ddea625810867702c25d2828ab87b2` | `mount-agnd/boards/mnta-osc-core/` (`68e34bd5…`) |

The same list is in `eight-layer/SUPERSEDES.md`. The six-layer folders were only read; their hash lists still check.
The durable copy was re-read after writing: `sha256sum -c` passes on all 96 board files and on `records.sha256`. No
PNG is part of this output.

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
3. **The guard is unchanged.** It still compares every footprint block with the source.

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

### The clean-tree regeneration reproduces every tracked board; DRC reports and renders differ as before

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

Run 2 (`.circuit-cache/v8r2-<board>/`) gives the same 96 files byte for byte. Its item and text comparisons are equal,
and its DRC is equal on DS-287 terms.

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

- **Routing of K.** Neither the routing nor the In6.Cu neck-down areas were run.
- **The merge into the first worktree.** That is the manager's step, after a result check.

- **The variant chain rerun.** Its stage 3 sources are cache candidates and are not rebuilt.
- **Conversion of the intermediate six-layer copies** (stage 3, rule copies, SUB stage 3).
- **P, EL and O1 to O5.** These are not eight-layer boards and were not touched.
- **K's planes.** The prepare step refused (STOP above).
- **Routing, placement relief, neck-down source lists and In6.Cu neck-down areas.**
- **Dielectric stackup, fabricator review and cost.** No quote was requested.
- **Electrical checks, physical fit and any first article.**
