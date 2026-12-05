# Eight-layer definitions, stages 1 to 4: JR and K pass every row, JL is accepted with one listed pair; only the instrument preview holds at class C

DS-318, DS-319, DS-320 and DS-322, worktree wt-b, base `39b23683`. Every schematic and PCB here stays an unvalidated draft;
#318 stays HOLD; nothing was ordered, quoted, pushed or merged. The lock `design/grid/placements.lock.json` is
byte-equal (`297300b0…8dbe8`); no footprint moved.

| Commit | Content |
| --- | --- |
| `5158b789` | stage 1: definitions source and readers on eight layers |
| `eec546cf` | neck-down rerun fix |
| `a835f16f` | stage 2: definitions, partition records, JR and JL boards |
| `e61379ab` | stage 2 receipts and record |
| `bc604c46` | DS-320 step 1: K duplicate UUID repair, script, test, receipt |
| `8cc8f7d3` | `prepare_source_planes.py` restores owner copper in one pass (same bytes, hours to seconds on K) |
| `4d546859` | DS-320 step 2: K board on eight layers |
| `ebd006a5` | stage 0 correction on the JL pair |
| `4bbc4ba8` | DS-320 step 3: stack records, class A |
| `9742a4df` | DS-320 step 3: cad-receipt, class A; reproducibility driver |
| `7404c161`, `b065dbb9` | stage 3 record and reproducibility result |

## The not-modelled note sits in each stackup row's `material` field

For an eight-layer board, `partition35.py` writes `material: "not modelled; no fabricator 8-layer stackup is
retained"` on every stackup row; `definition.py` was not edited.

## JR is accepted as a draft result: all rows pass

| Row | Result |
| --- | --- |
| Placement | 0 footprints moved, rotated, flipped, added or removed |
| Copper | identical item for item, 37949 items (F 5676, In1 15, In2 16390, In3 8081, B 5209 segments; 2578 vias) |
| Layer table | F, In1–In6, B; no −12V fill on In3 |
| Planes | one area each: AGND In1 16074.01 mm², −12V In4 15782.413 mm², +12V In5 15798.807 mm² |
| Rails | open edges AGND 8→8, +12V 17→17, −12V 16→16; all 431 rail vias inside their plane |
| DRC | errors 0→0, parity 0→0, unconnected 358→358, warnings 886→687 (199 of the 886 are `lib_footprint_issues` from the git-archive basis of the before run, where the project footprint library is not enabled; every other type is equal, `receipts/drc-warnings-by-type.json`) |

## JL is accepted: rails not higher apart from one listed pair, no pad affected

Ruling DS-320. −12V open edges 24 against 23; the extra island is exactly the two −12V In3.Cu segments
`ecfc245a…` (202.550,150.650)–(205.350,150.650) and `55788bb9…` (205.350,150.650)–(206.200,151.500). They touch no
pad and no via; they were joined only through the old In3 −12V fill. No via was added and no copper removed. AGND
4→4, +12V 26→26; all 441 rail vias inside their plane; placement 0 changes; copper identical (28778 items); planes
one area each (AGND In1 21096.075 mm², −12V In4 20695.949 mm², +12V In5 20688.686 mm²); DRC errors 0, parity
0→0, unconnected 484→485 (the same pair). Receipts: `receipts/osc-jack-left-minus12V-islands-{before,after}.json`.

**Correction of stage 0.** Stage 0 said the In3 −12V segments reach In4 through the vias they end on. That holds
for K (both of its chains run via–segment–segment–via) but not for JL: the JL pair ends on no via. Corrected in
`stage0-report.md`.

**For JL routing:** the floating pair above, to be joined or removed by the routing work.

## K's six duplicate UUIDs were UUID-only shares and are re-identified with DRC and ratsnest equal

All six groups share only the UUID: same net (AGND), same layer (F.Cu, or F/B for the via), different geometry.
Emitted by the CI routing stage `agnd-stitch-1` of `scripts/pcbgen/route_jack_grid.py` at `9a44e8bc`
(2026-10-08), when `grid_router.py` keyed identities by stage, net and index rather than geometry.

| UUID | Kind | Occurrence 0 (kept) | Occurrence 1 | New UUID of occurrence 1 |
| --- | --- | --- | --- | --- |
| `5d905700…` | via | (310.5,266.25) | (291.6,153.15) | `4675ae8c…` |
| `6ad7a8ef…` | segment | (309.9,265.8)–(310,265.9) | (291.45,153.4)–(291.55,153.3) | `aa574d9d…` |
| `7a9f1a78…` | segment | (310,265.9)–(310.15,265.9) | (291.55,153.3)–(291.55,153.2) | `3843f215…` |
| `7bc22643…` | segment | (310.15,265.9)–(310.5,266.25) | (291.55,153.2)–(291.6,153.15) | `c2e08065…` |
| `8ed29fa2…` | segment | (156.1,174.8)–(156.1,174.95) | (287.35,105.65)–(287.35,106) | `a5d56bab…` |
| `9dd204e2…` | segment | (309.75,265.8)–(309.9,265.8) | (291.45,153.55)–(291.45,153.4) | `aa145bc1…` |

`scripts/pcbgen/repair_copper_duplicates.py` (test `test_repair_copper_duplicates.py`) removes a later occurrence
equal to an earlier one in kind, layers, net and geometry, and gives any other later occurrence
`uuid5(NORMALIZATION_NAMESPACE, old_uuid\0ordinal)`; it touches nothing else and is idempotent. On K: 0 removed,
6 re-identified, six UUID tokens changed. Counts by kind and layer equal before and after (F 15405, In2 38483,
In3 15979, B 16442 segments; 6918 vias). Native DRC equal (0 errors, 600 warnings, 499 unconnected, parity 0) and
ratsnest equal (77 open edges; AGND 22, +12V 27, −12V 28). The legacy allowlist is now empty; the two
`test_copper_identity` tests on the canonical K board now require zero duplicate groups and each of the twelve
UUIDs to name one AGND F.Cu object (the stale K sha256 pin, failing since the K block move, is gone). Receipt:
`receipts/osc-core-uuid-repair.json`. No routing stage was re-run; the emitting stage is a follow-up.

## K passes every row on eight layers

| Row | Result |
| --- | --- |
| Placement | 0 footprints moved, rotated, flipped, added or removed |
| Copper | identical item for item to the step 1 board, 93227 items (F 15405, In2 38483, In3 15979, B 16442 segments; 6918 vias); only zones change |
| Layer table | F, In1–In6, B; no −12V fill on In3 |
| Planes | one area each: AGND In1 77063.675 mm², −12V In4 77336.633 mm², +12V In5 77563.806 mm² |
| Rails | open edges AGND 22→22, +12V 27→27, −12V 28→28; all 966 rail vias inside their plane; the four −12V In3 segments form two via-to-via chains |
| DRC | errors 0→0, parity 0→0, unconnected 499→499, warnings 600→600 |

Neck-down areas NOT RUN on K (run with `NECKDOWN=0`), as on JR and JL.

## Stage 4 (DS-322): thermal, allocation, S-P35 and pins committed; the instrument preview holds at class C (STOP)

| Commit | Step | Result |
| --- | --- | --- |
| `b560b768` | 1 | thermal screen and README on eight layers; `receipts/thermal-changes.json` |
| `c14d2c5b` | 5, 7 | S-P35 hash and locator; `refresh_pins.py` takes an explicit pin list (`pins.json`) |
| `1488da0d` | 4 | instrument preview regenerated, class C, restored: `receipts/preview-class-c.json` |
| `8148e4db` | 6 | speed fix byte proof: `scripts/pcbgen/test_prepare_restore.py`, `receipts/speed-fix-proof.json` |
| `08f72d65` | 8 | `link_net_allocation.py` refuses instead of falling back to the tracked K; test |
| `786a6833` | 2, 3 | K candidates seeded; `link-net-allocation.json` class A |
| `bfda57ee` | review 3 | `test_copper_identity` re-pinned to the eight-layer K |
| `151ffe65` | review 4 | `receipts/drc-warnings-by-type.json` |
| `82b15985` | review 1 | `reproduce.sh` compares hashes itself |
| this commit | 9 | stage 4 record, `receipts/reproducibility.json` |

### Thermal is recomputed on paper for eight layers; two 120 mm rows move to MET ON PAPER

Caveat: recomputed for eight copper layers under the screen's existing assumption that every copper layer spreads
heat. In6.Cu is a signal layer, not a sheet, and the eight-layer dielectric stack is not modelled. MET ON PAPER is
not a measured or qualified result.

The screen counts every copper layer (`layers × oz × coverage` in the spreading length), so the caveat's second
sentence stands as written. The generator has no note field, so the caveat is recorded here and in
`receipts/thermal-changes.json`, not in the screen. Changes (79 README lines, each pair in the receipt):

- `thermal-screen.json`: JR, JL and K `layers` 6 → 8; the partition-boards pin `7005df7c…` → `3e1b0f71…`.
- CL10A105KB8NNNC at 120 mm and SN74HC74DR at 120 mm: NOT SHOWN → MET ON PAPER (first column; the other two stay NOT SHOWN).
- K's warm region above K's mean: 6.4–8.9 K → 5.6–7.7 K.
- K's part sensor: U4538 → U4530.

### K candidates are seeded by hash; both now have a durable copy under /mnt/project-files

`receipts/k-candidate-seeds.json`. The run2h candidate (`c12c1616…`, hash at
`/mnt/project-files/osc-fh12-variant/stage3/run/fixed-inputs.sha256` line 7) was copied from
`/mnt/project-files/osc-k-replace/run2h/candidate-board/`, because osc-fh12-variant holds only the hash line. The
run2c candidate (`91d26cc7…`) was in neither project-files folder (manifest line only). Its wt-b seed was a
manager-authorised one-time manual seed (manager instruction 2026-12-04): a read-only copy of
`/home/user/wt-a/.circuit-cache/mc04-k-replace/run2c/fixed/board/k-candidate.kicad_pcb`, made after its sha256
matched the pin. That seed is superseded by a durable copy, written on 2026-12-05 to
`/mnt/project-files/osc-k-replace/run2c/candidate-board/k-candidate.kicad_pcb` (28,129,024 bytes, as in the run2c
manifest) with `k-candidate.sha256` beside it and re-read with `sha256sum -c` after the write, so a fresh
environment can seed both candidates from project-files. No script names a wt-a path.

### Link-net allocation is class A; the pinned candidate is byte-equal

Regenerated from the seeded run2c K: only hash fields change (the link-gate pin and the JR and JL board hashes),
`receipts/link-net-allocation-class-a.patch`. `link-net-allocation-candidate.json` stays byte-equal at `8c1bee03`.

### The fallback to the tracked K is fixed with a one-line guard and a test

The defect was at `link_net_allocation.py` line 44, `k_path = K_FILE if (ROOT / K_FILE).exists() else K_ALT`: with
the candidate absent, the allocation silently read the tracked K and recorded a different source. `main()` now
starts with `if not (ROOT / K_FILE).exists(): raise SystemExit(...)`; `K_ALT` is removed.
`scripts/stack/geometry/test_link_net_allocation.py` checks the refusal.

### Instrument preview: STOP at class C, restored

`extract.py` with the seeded run2h candidate changes, beyond hashes and the JR and JL layer rasters and lists,
`extracted_utc` (2026-11-30 → 2026-12-04), `base_commit` (`8a44e899` → `c14d2c5baf`) and the order of the JL and JR
parts and npth lists (same entries). The JL order follows its board file, which lists footprints in another order
on eight layers; the JR reorder is unconfirmed, because JR's footprint order is unchanged, and is left to the 3D
preview rebuild. JR's F and B rasters change from zone fills (class B). All preview files and
the configuration's board pins were restored; `pins.json` lists those pins under `held_not_applied`.
`project/osc-hole-field/instrument-preview/test_extract.py` fails on the old JR and JL pins; it has been stale since
stage 2 and is outside `run-python-tests.sh` (which covers `scripts/` and `design/`).

### S-P35 moved with identical cited text

`joint-design.json` S-P35: sha256 `ddd50c69…` → `4a7347e6…`; locator "build(), lines 247 and 252-260" →
"build(), lines 252 and 257-265". The cited lines at `39b23683` and in the working tree are the same text
(`receipts/s-p35-cited-lines.json`, both sides listed, `identical_text: true`).

### `refresh_pins.py` rewrites only listed pins, five in all

Usage `refresh_pins.py <pin-list.json> [--check]`; no all-pins mode; every entry needs a reason that names the source change (not a placeholder, at least 40
characters, naming the source file or a commit; `test_refresh_pins.py`); the stored value
must equal the listed old pin or the current hash; a `cited_lines` entry must show identical text at the old commit
and the working tree; each replaced string must be unique in the record. Pins in `pins.json`:
`stackups.json` S-GEOM and S-PART, `joint-design.json` S-GEOM and S-PART (refreshed in stage 3, now current), and
`joint-design.json` S-P35 (rewritten in `c14d2c5b`, hash and locator). The two preview configuration pins are held.

### The speed fix is byte-identical on JR, JL and K

Old-path plane outputs (per-block restore): JR `1dc55099…` and JL `94d79e3d…` in
`receipts/osc-jack-{right,left}-planes.json` (committed `e61379ab`), K `e866406a…` in `receipts/osc-core-planes.json`
(committed `4d546859`). The one-pass restore reproduced each byte for byte in the clean worktree
(`receipts/speed-fix-proof.json`); `scripts/pcbgen/test_prepare_restore.py` checks one pass against the loop on
200 random cases.

### `test_copper_identity` is re-pinned to the eight-layer K

`K_SHA = e866406a…`; a K regeneration must refresh it in the same commit.

### DRC warnings are equal by type; the JR and JL drops are library resolution only

`receipts/drc-warnings-by-type.json`. JR 886 → 687 and JL 882 → 683 are entirely `lib_footprint_issues` 199 → 0:
the before reports ran on a git-archive copy where KiCad says the footprint library 'zudo-osc-hole-field' is not
enabled. Every other type is equal. K 600 → 600, equal by type.

## Stage 3 digest-binding records: class A committed; its class C holds are resolved in stage 4

| Record | Generator | Class |
| --- | --- | --- |
| `design/stack/geometry/stack-candidate.json` | `geometry/generate.py` | A |
| `design/stack/geometry/check-report.json` | `geometry/check.py` | A |
| `link-candidate.json`, `link-candidate-p-small.json` | `geometry/links.py` | A |
| `link-gate.json` | `geometry/links_gate.py` | A |
| `fixing-sites.json`, `design/stack/fixings/README.md` | `fixings/fixings.py` | A |
| `threading-procedure.json`, `threading-procedure.md` | `fixings/procedure.py` | A |
| `design/stack/trimmers/relocation-plan.json` | `trimmers/generate.py` | A |
| `design/stack/mechanics/stackups.json` | `stack_mechanics.py --refresh-geometry`; top-level S-GEOM, S-PART by `refresh_pins.py` | A |
| `design/stack/power-posts/joint-design.json` S-GEOM, S-PART | `refresh_pins.py` (hand record, no generator) | A |
| `circuit/cad-receipts/footprint-load-wire-terminal-4x4mm.receipt.json` | `regen-all.sh` (`project_boards.py`) | A |
| `design/reports/instrument-readiness.json` K entries | `instrument_readiness.py` | A |
| `design/stack/thermal/thermal-screen.json` | `thermal/extract_inputs.py` | B; committed in stage 4 (`b560b768`) |
| `design/stack/thermal/README.md` | `thermal/thermal_readme.py` | C in stage 3; committed with the caveat in stage 4 (`b560b768`) |
| `design/stack/geometry/links/link-net-allocation.json` | `geometry/link_net_allocation.py` | C in stage 3 (K fallback); A in stage 4 (`786a6833`) |
| `joint-design.json` S-P35 | none | C in stage 3; hash and locator moved in stage 4 (`c14d2c5b`) |
| instrument-preview files, `instrument-3d.html` | `instrument-preview/extract.py` | **C in stage 4: restored, STOP** |

Byte diffs: `receipts/step3-class-a-stack.patch`, `receipts/step3-class-a-cad-receipt.patch` (A);
`receipts/thermal-class-c.patch`, `receipts/link-net-allocation-class-c.patch` (C). `regen-all.sh` rewrote no
other tracked file.

- **Thermal (C).** K's layer count enters the copper spreading length (`thermal.py` `spreading_length_mm`), so
  eight layers change the derived figures of the ST-05 README: K's warm region 6.4–8.9 K becomes 5.6–7.7 K above
  K's mean, and CL10A105KB8NNNC and SN74HC74DR at 120 mm move from NOT SHOWN to MET ON PAPER. The screen and its
  README were restored together, so the thermal record stays self-consistent on six layers; its pin test fails.
- **Link net allocation (C).** Its K netlist source is `.circuit-cache/mc04-k-replace/run2c/…/k-candidate.kicad_pcb`,
  absent in wt-b; the generator falls back to the tracked K and records a different source.
- **S-P35 (C).** `scripts/checks/partition35.py` changed in stage 1; the cited lines 247 and 252–260 are unchanged
  in content but now sit at 252 and 257–265. Refreshing the hash alone would leave a wrong locator, and the
  locator is not a hash field, so the pin is left stale.
- **Instrument preview.** In stage 3 its K candidate was absent from wt-b (present in wt-a's cache, not
  unavailable); stage 4 seeded it and ran `extract.py`, which is class C (above). `viewer.js` stays out of scope.

## Stack tests: 525 tests, 0 failures, 0 errors

Runner: every `scripts/stack/*/` test directory (studies excluded), `unittest discover`, venv Python 3.12. Base
`39b23683`: 524 tests, 0 failures. Stage 3 ended at 2 failures (S-P35, thermal pins); `c14d2c5b` and `b560b768`
resolve both. Now 525 tests (one new allocation guard test), 0 failures, 0 errors. No test was weakened;
`test_copper_identity` was re-pinned to the new K bytes, not relaxed. `scripts/pcbgen/test_prepare_restore.py`
passes (2 tests). `pnpm circuit:check` passes after the stage 4 changes.

## Reproducibility: every record and board is byte-identical at `82b15985`; only DRC reports and three renders differ

`reproduce.sh 82b15985` (heavy-guard PASS, 47 min) regenerated JR, JL and K in a clean worktree from the same
inputs, ran `regen-all.sh`, the full stack chain including `link_net_allocation.py` and the thermal screen and
README, `refresh_pins.py --check` and `instrument_readiness.py`, then compared the sha256 of all 8,977 tracked files
with `git cat-file blob 82b15985:<path>`. `receipts/reproducibility.json` lists the regenerated and committed sha256
of 951 outputs. Every stage 4 record (thermal screen and README, link-net allocation, joint-design, stackups,
link-gate) and all three `.kicad_pcb` files are equal; no untracked file appeared. Differing, as in stage 3: each
board's `reports/drc.json` (`date`, and KiCad's choice of endpoint pair for some unconnected items; violations
600/683/687 and unconnected 499/485/358 equal as multisets, parity 0) and the renders `osc-jack-left` top and
bottom and `osc-jack-right` top. The neck-down step stops on the stale source lists, as recorded under NOT RUN.

That receipt was made with the earlier line `$P $s >/dev/null 2>&1 || true`, which discarded each stack
generator's exit code and stderr, so its log cannot show whether a generator crashed. `reproduce.sh` now records
each generator's exit code and traceback flag in `generator_exit_codes` and fails on any non-zero exit or traceback,
except `geometry/check.py`'s designed exit 1 after it writes a report listing errors (112 at the base and now). Run
again in wt-b on 2026-12-05 with the same inputs, the eleven generators exited 0, apart from that check exit 1. The
47-minute reproduction was not repeated.

## Earlier stages

Stage 2 restart record: runs 1 and 2 killed by heavy-guard max-run; run 3 stopped on the KiCad 10 SWIG defect
(fixed in `eec546cf`) and the stale neck-down lists; run 4 lost to a container restart; run 5 completed JR and JL.
After each interruption dockerd was restarted and partial outputs were discarded. Stage 3 ran without restarts;
its K plane step took about 3 h 45 min under the old quadratic copper restore, fixed afterwards in `8cc8f7d3`.

## Stale until the 3D preview rebuild (DS-324): the instrument preview files, its configuration pins and `test_extract.py`

DS-324 rules that these stay stale and uncommitted until the 3D preview rebuild task. They are left as restored:

- `project/osc-hole-field/instrument-preview/` data files (`view-data.json`, `data/`), and the JL and JR board pins in
  `configuration.json` (`pins.json` `held_not_applied`);
- `doc/public/assets/osc-hole-field/instrument-3d.html` and its screenshots;
- `project/osc-hole-field/instrument-preview/test_extract.py`, which has pinned the old JR and JL hashes since stage 2
  and is outside both test runners (the stack runner and `scripts/checks/run-python-tests.sh`).

Receipt: `receipts/preview-class-c.json`. Observed differences beyond hashes and JR/JL layer data: `extracted_utc`
(2026-11-30 → 2026-12-04), `base_commit` (`8a44e899` → `c14d2c5baf`), and the order of the JL and JR parts and npth
lists (same entries). JL's reorder follows its eight-layer board file, whose footprint order changed; JR's footprint
order is unchanged, so its reorder is unconfirmed and left to the preview rebuild, which first shows whether JR
reordered at all and, if so, which input caused it.
`build.py --check` reports `view-data.json` stale for six inputs; only `rebuild.sh` runs it.

The site build does not read these files and would not fail on them (checked by inspection, not run): `pnpm build`
(`zudo-circuit-doc models`, `generate`, `zfb build`) and `pnpm check:site` (asset size, host, built-page scan, links)
serve the committed `instrument-3d.html` (6.7 MB, under the 25 MiB asset limit) as a static asset; neither runs
`extract.py`, `build.py --check` or `test_extract.py`, and no CI step in `.github/workflows/check.yml` does.

## NOT RUN

- Thermal measurement or a thermal model of the eight-layer boards; the screen stays a paper screen (caveat above).
- The dielectric stackup, via aspect ratio, fabricator review and cost; no quote requested.
- Neck-down areas on In6.Cu and the neck-down source lists. Follow-up for the routing work: the stale entries
  JR U4347, U4348, U8318 and JL U2119, U2218.
- Any electrical check; routing of any board (including the JL pair and the `agnd-stitch` emitting stage); the FH12
  variant rebuild on eight layers.
- The instrument preview commit (class C STOP, stale by DS-324 until the 3D preview rebuild) and `test_extract.py`; `viewer.js`.
- The merge into the first worktree: the manager's, after the result check.
