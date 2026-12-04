# Eight-layer definitions, stages 1 to 3: JR and K pass every row, JL is accepted with one listed pair, two records hold at class C

DS-318, DS-319 and DS-320, worktree wt-b, base `39b23683`. Every schematic and PCB here stays an unvalidated draft;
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
| this commit | stage 3 record |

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
| DRC | errors 0→0, parity 0→0, unconnected 358→358, warnings 886→687 |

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

## Digest-binding records: class A committed, two class C held (STOP)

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
| `design/stack/thermal/thermal-screen.json` | `thermal/extract_inputs.py` | B (JR, JL, K `layers` 6→8, pin), held with its README |
| `design/stack/thermal/README.md` | `thermal/thermal_readme.py` | **C: restored, STOP** |
| `design/stack/geometry/links/link-net-allocation.json` | `geometry/link_net_allocation.py` | **C: restored, STOP** |
| `joint-design.json` S-P35 | none | **C: not changed, STOP** |
| instrument-preview files, `instrument-3d.html` | `instrument-preview/rebuild.sh` | NOT RUN |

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
- **Instrument preview (NOT RUN).** `extract.py` reads `.circuit-cache/mc04-k-replace/run2h/fixed/board/k-candidate.kicad_pcb`
  (the DS-266 K placement candidate), which is absent in wt-b; the configuration pins that file and a snapshot
  commit. `viewer.js` stays out of scope.

## Stack tests return to the base apart from the two held records

Runner: every `scripts/stack/*/` test directory (studies excluded), `unittest discover`, venv Python 3.12. Base
`39b23683`: 524 tests, 0 failures, 0 errors. Now: 524 tests, 2 failures, both from the class C holds above:
`test_power_posts.AttemptA2.test_repository_sources_are_current` (S-P35) and
`test_thermal.Screen.test_inputs_and_pins_match_the_repository`. No test was weakened. (The stage 2 figure of
"21 environment errors" came from another runner; with this one the base has none.)

## Reproducibility: boards and records byte-identical; KiCad reports and renders are not

`reproduce.sh` regenerated JR, JL and K in a clean worktree at `7404c161` (JR and JL from `5158b789`, K from
`bc604c46`), then ran `regen-all.sh`, the stack chain and `instrument_readiness.py` (47 min, heavy-guard PASS).
All three `.kicad_pcb` files and every record under `design/`, `circuit/`, `doc/` and `project/` are
byte-identical to the commit. Not byte-identical: each board's `reports/drc.json` (the `date` field, and the
endpoint pair KiCad names for 16 of K's, 55 of JL's and 25 of JR's unconnected items; violation lists identical
as multisets, unconnected counts 499, 485, 358 equal) and three renders (`osc-jack-left` top and bottom,
`osc-jack-right` top), whose pixels differ run to run. Receipt: `receipts/reproducibility.json`.

## Earlier stages

Stage 2 restart record: runs 1 and 2 killed by heavy-guard max-run; run 3 stopped on the KiCad 10 SWIG defect
(fixed in `eec546cf`) and the stale neck-down lists; run 4 lost to a container restart; run 5 completed JR and JL.
After each interruption dockerd was restarted and partial outputs were discarded. Stage 3 ran without restarts;
its K plane step took about 3 h 45 min under the old quadratic copper restore, fixed afterwards in `8cc8f7d3`.

## NOT RUN

- Neck-down areas on In6.Cu and the neck-down source lists. Follow-up for the routing work: the stale entries
  JR U4347, U4348, U8318 and JL U2119, U2218.
- The dielectric stackup, via aspect ratio, fabricator review and cost; no quote requested.
- Any electrical check; routing of any board (including the JL pair and the `agnd-stitch` emitting stage); the FH12
  variant rebuild on eight layers.
- The instrument preview rebuild (input absent, above); `viewer.js`.
- The merge into the first worktree: the manager's, after the result check.
