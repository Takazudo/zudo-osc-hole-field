# Eight-layer definitions, stages 1 and 2: JR passes, JL fails the rails row, K is not regenerated

DS-318 / DS-319, worktree wt-b, base `39b23683`. Every schematic and PCB here stays an unvalidated draft; #318 stays
HOLD; nothing was ordered, quoted or pushed. The lock `design/grid/placements.lock.json` is byte-equal
(`297300b0…8dbe8`). Commits: `5158b789` (stage 1), `eec546cf` (neck-down rerun fix), `a835f16f` (stage 2 outputs),
plus the commit that adds this study record.

## The not-modelled note sits in each stackup row's `material` field

For an eight-layer board, `partition35.py` writes `material: "not modelled; no fabricator 8-layer stackup is
retained"` on every stackup row. `material` is a field the stackup rows already accept (fixture dielectric rows and
the feasibility generators use it); `definition.py` was not edited.

## JR passes all five acceptance rows

| Row | Result |
| --- | --- |
| Placement | 0 footprints moved, rotated, flipped, added or removed |
| Copper | identical item for item, 37949 items (F 5676, In1 15, In2 16390, In3 8081, B 5209 segments; 2578 vias); only zones and rule areas change |
| Layer table | F, In1–In6, B; no −12V fill on In3 |
| Planes | one zone, one island each: AGND In1 16074.01 mm², −12V In4 15782.413 mm², +12V In5 15798.807 mm² |
| Rails | open edges AGND 8→8, +12V 17→17, −12V 16→16; all 431 rail vias inside their plane |
| DRC | errors 0→0, parity 0→0, unconnected 358→358, warnings 886→687 |

## JL fails the rails row: −12V rises 23→24 (STOP)

The new island is exactly the two −12V In3.Cu segments listed in stage 0: (202.550,150.650)–(205.350,150.650) and
(205.350,150.650)–(206.200,151.500), UUIDs `ecfc245a…` and `55788bb9…`. They were joined only through the old In3
−12V fill and now float; no pad lost its connection (main island 878→876 items). Receipts:
`receipts/osc-jack-left-minus12V-islands-{before,after}.json`. Stage 0 expected these to reach In4 through a via; they
do not. Everything else passes: placement 0 changes; copper identical, 28778 items (In2 13914, In3 4000, F 3905,
B 4483; 2476 vias); planes one island each (AGND In1 21096.075 mm², −12V In4 20695.949 mm², +12V In5 20688.686 mm²);
AGND 4→4, +12V 26→26; all 441 rail vias inside their plane; DRC errors 0, parity 0→0, unconnected 484→485 (the
same pair), warnings 882→683.

## K is not regenerated: its board holds duplicate track UUIDs (STOP)

The six-layer K board carries 6 duplicated track identities (5 AGND F.Cu segments and 1 via, from CI stage
`agnd-stitch-1`; e.g. `6ad7a8ef…`, `5d905700…`). `prepare_source_planes.py` refuses with "segment: missing/duplicate
identity". K was restored to HEAD, so the eight-layer K definition is out of step with the six-layer K board until
the design authority rules. `receipts/osc-core-before-rails.json` is the only K receipt.

## Neck-down areas on JR and JL are NOT RUN: stale source lists

The neck-down source lists name ICs no longer on the boards (JR U4347, U4348, U8318; JL U2119, U2218, left from
the K block move). `neckdown_areas.py` refuses before saving, so the existing areas stay on F/In2/In3/B and no In6
area is added. Not hand-edited.

## Stack chain and cad-receipt change by digest only and are not committed (STOP class)

- Stack chain (`stack-candidate.json` via generate.py; `link-candidate.json`, `link-candidate-p-small.json` via
  links.py; `link-gate.json` via links_gate.py; `fixing-sites.json` and `design/stack/fixings/README.md` via
  fixings.py) changes only in JR/JL board hashes, the partition hash and the stack-candidate hash. These outputs
  serve all boards, so they were regenerated, saved as `receipts/stack-chain-digest-only.patch` and restored. Left
  stale, the stack tests show 8 failures over the base's 21 environment errors (fixings ×3, test_links ×2,
  test_stack_geometry ×1, power_posts `test_repository_sources_are_current` ×2 via `joint-design.json`).
- `circuit/cad-receipts/footprint-load-wire-terminal-4x4mm.receipt.json` (written by
  `scripts/schgen/project_boards.py:192`) records the `partition-input.json` sha256 twice (1370eda3… → 2ab8bdbf…);
  its `output_sha256` is unchanged. It serves P, so it was restored to HEAD; patch in
  `receipts/cad-receipt-digest-only.patch`.
- Not regenerated, also binding these hashes: `stackups.json`, the trimmers relocation plan, the instrument-preview
  files and `doc/public/assets/osc-hole-field/instrument-3d.html`.

## Shared records change only where DS-319 allows

- `connector-packing-candidate.json`, `loom-candidate.json`: `partition_source_digest` only (2247502… → 7e90c220…).
- `instrument-readiness.json`: lines 342 and 1179 (JL board hash), 369 and 2565 (JR board hash), 448–450 (K, JL, JR
  definition hashes), 462–463 (partition-input and partition hashes). `instrument_readiness.py` rerun after K was
  restored: exit 0, 0 discrepancies.

## Changed files and their generators

| File | Generator / author |
| --- | --- |
| `design/partition/partition-input.json`, `scripts/checks/partition35.py` | hand-edited source (stage 1) |
| `design/boards/osc-{core,jack-left,jack-right}.json`, `partition.json`, `board-stack-candidate.svg`, connector-packing and loom candidates | `partition35.py` via `scripts/partition/regen.sh` (regen-all) |
| `instrument-readiness.json` | `instrument_readiness.py` |
| JR, JL `.kicad_pcb` | `sync.py`, `prepare_source_planes.py` (`stage2_boards.sh`); `reflow_pins.py` ran in regen-all |
| JR, JL `reports/drc.json`, `top.png`, `bottom.png` | `check.sh` (KiCad 10.0.6 via `scripts/kicad/run.sh`) |
| `neckdown_areas.py`, `jack_locality.py`, `route_jack_grid.py`, `local_repair_pilot.py`, `test_route_jack_grid.py` | hand-edited readers and tests |
| `osc-board-stack.mdx`, `next-actions.mdx`, `osc-pcb-core.mdx`, `osc-pcb-jack.mdx` | hand-written docs |
| this folder | study tooling and receipts |

## Regeneration completed on the fifth run after two restarts and a usage stop

Run 1 and run 2 were killed by heavy-guard max-run (1800 s); run 3 stopped on the KiCad 10 SWIG defect in
`neckdown_areas.py` (fixed in `eec546cf`) and the stale source lists; run 4 was lost to a container restart while
queued; run 5 (2026-12-04) completed JR and JL and stopped on K's duplicate UUIDs. After each restart dockerd was
restarted, partial boards and receipts were discarded and the steps rerun; no partial output was reused. regen-all
PASSed on runs 2 and 5. The before DRC was rerun on whole base project folders (`before_drc.sh`), because the
tracked HEAD reports predate the boards and a bare board copy gives spurious parity.

## Tests pass except pre-existing failures

Router, local-repair, coupled-repair and grid-router tests: 83 OK (venv with scipy/shapely). `test_jack_locality`
OK. `test_peripheral_ground_source`: 1 failure and 4 errors at base and after (stale epoch). `pnpm circuit:check`
PASS before and after stage 1.

## NOT RUN

- Neck-down areas on JR and JL: stale source lists (above).
- K board regeneration: duplicate track UUIDs (above).
- Stack chain, cad-receipt and other hash-binding records: STOP class, held for the design authority.
- Second regeneration from a clean tree (reproducibility): not run for time.
- Electrical, signal-integrity, impedance, fabrication and cost review: out of scope; no fabricator 8-layer
  stackup is retained.
- `viewer.js` layer handling: out of scope, follow-up.
