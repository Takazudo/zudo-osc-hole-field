# FA stage 1a: four tools are in place and no tracked output changed, but the `links_gate.py` input check is held because it would change link-gate.json

This is DS-350, Addendum 7 of `mc04-jr-ways-out-brief-20261207.md`, stage 1a. It ran on branch `local/fh12-adopt-20261207` in wt-b,
which holds `local/cloud-engineering-20261127` (`86b8e72b`) by a regular merge (`1c2c0073`).
- Every board is an unvalidated draft, and #318 stays HOLD.
- No pose file is tracked, and no rule is assigned to a board.
- The lock is `297300b0…8dbe8`.

## Gate met: `regen-all.sh --check` passes, and every board file syncs identically before and after the change

- **Start.** `regen-all.sh` (heavy slot, PASS, 473 s) changed no tracked file. `pnpm circuit:check` passes before and after.
- **`regen-all.sh --check`** exits 0 with the stage 1a tools in the tree (`records/regen-check.txt`).
- **Sync A/B** (`sync_ab.sh`, `records/sync-ab.txt`). The base sync (`1c2c0073`) and the new sync ran on copies of every board file. All 13 outputs are byte-identical.
  - K, JL, JR, EL, O1 to O5 and the fixture exit 0. O1 to O5 sync onto their own tracked bytes.
  - Three files exit non-zero with both versions:
    - `osc-jack` has no definition (`design/boards/osc-jack.json`);
    - both `osc-control` files end in a segmentation fault (exit 139) and are left unchanged.
  - The P sync crash predates this change. It is a stage 1c item, because route 2 needs a P sync.
- **Applier under the oracle** (`apply_run.sh`, `records/apply.txt`). sync.py ran on copies of the tracked JR and K boards with the extracted pose files, restricted to references on today's netlist:

| Board | Poses applied | Applied poses that moved | Applied poses unequal to the file / to the target | Other footprints moved |
| --- | --- | --- | --- | --- |
| JR | 854 | 774 | 0 / 0 | 0 |
| K | 3,669 | 3,620, face changes included | 0 / 0 | 0 |

- **Mutation.** Ten altered poses per board change exactly those ten footprints: x +0.5 mm, angle +90°, or face flipped. That gives 10 unequal to the file and 10 unequal to the target, with no other footprint moved, on JR and on K.
- **Unit tests.** 31 new tests pass. `test_link_net_allocation`, `test_links_gate_fixes`, `test_links` (101), `test_slot_cutouts` and `test_pose` pass.
- **Extractor reproduction.** A second run writes byte-equal pose files (`records/pose-files.sha256`).

## The tools

| Tool | Files | With no input |
| --- | --- | --- |
| Pose applier | `scripts/pcbgen/retained_placement.py`; a hook in `scripts/pcbgen/sync.py` after the component loop | No `design/partition/retained-placement/<board>.json`, so nothing is done |
| Pose extractor | `scripts/pcbgen/extract_retained_placement.py`; source list `design/partition/retained-placement-sources.json` | Writes to `.circuit-cache/retained-placement/` by default; nothing is tracked |
| Rule generator | `scripts/pcbgen/board_rules.py`; rule list `design/rules/board-dru-rules.json` | `assignments` is `{}`, so every `.kicad_dru` stays byte-identical (`--check` exits 0) |
| Link inputs | `design/stack/geometry/links/fh12-*.json` with `fh12-inputs.json`; `k-allocation-nets.json`; `scripts/stack/geometry/link_inputs.py`; `link_net_allocation.py` | `link_net_allocation.py --check` passes with the cache K removed; a missing input exits 1 |

Tests:
- `scripts/pcbgen/test_retained_placement.py` (15), including the applier mutation test;
- `scripts/pcbgen/test_board_rules.py` (10);
- `scripts/stack/geometry/test_link_inputs.py` (6).

The scratch scripts in this folder are:
- `sync_ab.sh`: base sync against new sync on every board file;
- `apply_check.py` and `apply_run.sh`: the hook on JR and K copies, plus the ten-pose mutation;
- `compare_poses.py`.

## The applier follows the 5a pose source, differing only where retained placement needs it

The 5a branch (`local/s3-step5a-20261207`, read only) adds `scripts/pcbgen/pose_file.py` and a `--poses` option to `sync.py`.

**What the retained file shares with 5a:**
- the schema (`schema_version` 1, `board_id`, `poses` keyed by reference);
- the four field names `x_mm`, `y_mm`, `side` and `kicad_orientation_deg`;
- the panel frame;
- the refusal of a reference that is not netlisted;
- the refusal of fixed panel hardware.

**Where it differs, and why:**
- **Face and angle are taken from the file.** 5a refuses a pose whose side or angle differs from the source `BoardSide` and `KiCadOrientationDeg`. Route 2 imports exactly such poses: 1,429 K parts change face, and the sources still carry the old fields. Those fields are a stage 1b item.
- **A pose also seats a footprint created in the same run.** 5a skips one. Under route 2, the FH12, SUB, joint and toggle parts are created and posed in one sync.
- **Every field is required, and the file records its source path and SHA-256.** This is the Addendum 6 route 2 term.
- **One pose source per board.** `load()` refuses a board that has both a retained file and a `design/poses/` file.

**Merge note.** The hook is a separate block after the component loop; it does not touch the lines 5a edits. It uses no new `sync()` argument and no new CLI option, so the 5a merge should not conflict in `sync.py` beyond the `sync()` signature line. That line already differs: wt-b has `definition_path` and 5a has `poses`. After the merge, the loader can call `pose_file._number` and share one validator module.

## Extractor: pose files for K, JL, JR and P, with 0 differences from the placement sources

Run with `python3 scripts/pcbgen/extract_retained_placement.py --out-dir .circuit-cache/fa1a/poses`. Records are in `extract-record.json`.

| Board | Target (durable) | Poses | Fixed hardware left out (all equal to the lock) | `MH_*` left out | Common poses differing from the placement source |
| --- | --- | --- | --- | --- | --- |
| K | `v8-osc-core` `2d6ddeaa…` | 3,765 | 0 | 8 | 0 of 3,669 (run2h `c12c1616…`) |
| JL | `v8r2-osc-jack-left` `4035ce51…` | 913 | 143 | 4 | 0 (run282 `b219e112…`) |
| JR | `v8r2-osc-jack-right` `fb58d7d5…` | 861 | 139 | 4 | 0 (run282 `ac724e99…`) |
| P | `mnta-osc-control` `e1a075eb…` | 202 | 139 | 36 | 0 (`40c306e1…`) |

- Poses come from the target board, which keeps the named placement source's pose on every common reference. Each file carries `source` (target path, SHA-256) and `placement_source`.
- SW201 and SW401 are not lock hardware of the tracked P definition: their lock rows are domain `O`. They enter the P file as free parts at rotation 0. Once stage 1b lists them as lock exceptions, the extractor leaves them out like other fixed hardware.

## Rule generator: the FA assignment reproduces all 8 target rule files, line for line apart from the two markers

`design/rules/board-dru-rules.json` holds two rule sets:
- `fh12-lands`: FH12 rules 1 and 2, as in `rules_s3.py`;
- `clt-socket-npth`: as in `rules_trim.py`.

Their texts are the study texts byte for byte.

A scratch run assigned `fh12-lands` to K, JL, JR, P, O1, O3 and O5, and `clt-socket-npth` to EL, on copies of the tracked rule files; P used the routed draft's file. Each result equals its target's `.kicad_dru` once the `BEGIN` and `END` marker lines are left out (`.circuit-cache/fa1a/rules-scratch/result.json`).

## Link inputs: the allocation reads only tracked files, and `links_gate.py` already does

**Copies** in `design/stack/geometry/links/`. Hashes are in `fh12-inputs.json`, each equal to its origin:

| File | Origin |
| --- | --- |
| `fh12-site-run2e.json` | `mc04_k_replace/link-resite-run2e.json` |
| `fh12-site-ds269.json` | durable `link-resite-ds269.json` `0c9f5e50…` |
| `fh12-allocation-candidate.json` | `link_net_alloc/link-net-allocation-candidate.json` |
| `fh12-allocation-candidate-sub.json` | `link_net_alloc/link-net-allocation-candidate-sub.json` |

No tracked generator reads them before stage 1b.

**`link_net_allocation.py`.** It read K from the untracked `.circuit-cache/mc04-k-replace/run2c/…/k-candidate.kicad_pcb`.
- It now reads `k-allocation-nets.json`: the 2,958 net names of that board, with its SHA-256, which equals the hash pinned in `link-net-allocation.json`.
- `--check` reproduces `link-net-allocation.json` byte for byte with the cache board renamed away.
- A missing input, `link_inputs.LINKS_GATE_INPUTS` included, exits 1 before any read.
- 5a changes the same generator to read the tracked K board and refreshes its output. At that merge 5a's `K_FILE` line wins, and `k-allocation-nets.json` and `k_nets()` go.

**`links_gate.py` (unchanged).** A traced `--stdout` run read 36 non-code files, all tracked, and reproduced `link-gate.json` byte for byte. They are listed in `link_inputs.LINKS_GATE_INPUTS`.

**The input check is held: `links_gate-input-check.patch` here, not applied.**
- `links_gate.py` hashes its own source into `link-gate.json` (`PROGRAM`). `test_links.Gate.test_gate_file_equals_a_fresh_generation` requires the file to equal a fresh generation.
- Any edit to `links_gate.py` therefore changes `link-gate.json` and the four files that pin its hash: `link-net-allocation.json`, `relocation-plan.json`, `view-data.json` and `instrument-3d.html`. That breaks the "every tracked output unchanged" term.
- 5a already refreshes the same five files (`856d3f6a`), so the patch belongs with the 5a merge's regeneration.
- Until then, a missing input stops `links_gate.py` with an exception (non-zero), except two optional files that it skips silently: `link-gate-a7-comparisons.json` and `link-cluster-baseline.json`.

## Records that pin a changed file

`scripts/pcbgen/sync.py` is pinned by:
- `design/partition/control-ground-feasibility/main-via-plan.json` and `main-via-plan-v4.json`;
- `design/partition/model-history/pre-two-layer/manifest.json`;
- `circuit/orchestration/campaigns/osc-stack-20261114/mc04-s7-partb/stripped-copper-20261122.json`;
- `scripts/pcbgen/core_fields_native_regression.py` (hashes it at run time).

These were already stale from earlier `sync.py` changes on this line. They are not refreshed.

## After the cloud-engineering merge (82e7827e)

**Merge.** `link_net_allocation.py` takes 5a's tracked-K read; `k-allocation-nets.json` and `link_inputs.py` are removed. `sync.py` keeps both pose sources, guarded so a board takes poses from one source only.

**Patch applied (0708d021).** `links_gate-input-check.patch` adds `REQUIRED_INPUTS` and exit 2 on a missing input. Regenerating `link-gate.json` and its four pinned files changed only the generator hash, the pin and `view-data.json` `base_commit`.

**A/B, `sync_ab.sh ad315524`.** Record: `records/sync-ab-merged.txt`.
- 11 files are byte-identical, with the same hashes as the first run. `osc-jack` exits 1 on both sides because it has no definition.
- Both `osc-control` files went from exit 139 to exit 0.

**P sync exit 139: a KiCad 10.0.6 binding quirk, worked around in pcbgen.**
- `BOARD.Remove()` sets `thisown=1`. Freeing that wrapper breaks later item wrapping: `Zones()` and `GetFootprints()` yield bare `SwigPyObject`, and the process segfaults at exit.
- It happens for zones, footprints and tracks on any project board: `records/kicad_remove_repro.py <copy.kicad_pcb> zone|fp|track [delete]`. `BOARD.Delete()` does not trigger it.
- P was the only board to hit it, because its synced outline drops from 10 managed edges to 6, so `draw_edges` removed 4 stale ones.
- `sync.py` now frees removed items through `discard()` (`BOARD.Delete`). Test: `test_sync_discard`.
- Other pcbgen tools that call `BOARD.Remove()` are unchanged.
- The P sync output differs from the committed P files: about 52.6k diff lines on `routed-draft`, mostly uuid, net and track lines, and 847 lines on `layout`. It is not reviewed here; that is stage 1c.

## NOT RUN

- DRC, ERC and parity: no board changed.
- Pose files and rule assignments on tracked boards: stage 1c.
- Stage 1b sources and the owner's answers on FA, SUB scope and the toggle rotation.
