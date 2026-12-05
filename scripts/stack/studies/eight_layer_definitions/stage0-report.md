# Eight-layer definitions, stage 0: three STOPs for ruling, no edits made

Brief: `circuit/orchestration/campaigns/osc-stack-20261114/mc04-eight-layer-definitions-brief-20261202.md`
(SHA-256 `dd0e84f3…920966`), DS-318. Worktree wt-b at `39b23683`. Stage 0 only: no specification, generator or
output was edited. Every schematic and PCB stays an unvalidated draft; #318 stays HOLD; nothing is ordered or
quoted.

## Start state is clean at 39b23683

- `bash scripts/checks/regen-all.sh` through heavy-guard: PASS in 423 s, no tracked change, so the start commit
  is `39b23683`.
- `pnpm circuit:check` before: PASS.
- Lock `design/grid/placements.lock.json` SHA-256 `297300b067fd646624b9e501791163fa2d60702862b61568753bf92e5b88dbe8`.
- wt-a and its cache were not read or touched. KiCad was not run (not needed for stage 0).

## Three STOPs or rulings are needed before stage 1

1. **STOP (brief line 127): every tracked board of JR, JL and K holds tracks on In3.Cu, and its through vias
   span In3.Cu and In4.Cu.** JR 8081 In3 segments, JL 4000, K 15979; no In4 track on any board. In3 keeps its
   signal role, so the signal tracks are not stranded by the new roles. The only tracks whose role changes are the
   −12V segments on In3 (JL 2 segments / 4.0 mm, K 4 / 7.7 mm), which lose their In3 fill but still reach the
   In4 −12V plane through the through vias they end on. Listed, not moved. The design authority decides whether
   this literal STOP stands.
   **Correction (DS-320, stage 3):** the JL pair does not end on a via. Its two ends, (202.550,150.650) and
   (206.200,151.500), touch no pad and no via; it was joined only through the In3 −12V fill and floats on the
   eight-layer board (see `README.md`). The K segments are reported in stage 3.
2. **Ruling: the board definitions are generated.** `design/boards/osc-*.json` are written by
   `scripts/checks/partition35.py` (lines 332-337) from `design/partition/partition-input.json`; DS-318 (2)
   names the JSON files as the place of change. Stage 1 must edit `partition-input.json` and `partition35.py`.
   The "not modelled" note cannot be a new top-level key (`scripts/pcbgen/definition.py:36` rejects it); it must
   go inside the stackup rows unless the design authority rules otherwise.
3. **Ruling (brief lines 38-39, 134): two shared records change by digest only.**
   `design/partition/connector-packing-candidate.json` and `design/partition/loom-candidate.json` carry
   `partition_source_digest` of `partition.json`; in the scratch dry run it changes `2247502…` → `7e90c220…`.
   These records also serve P, EL and O1 to O5. No other byte of either changes.

Not a STOP: #318's HOLD (item 1); no eight-layer fabricator stackup (item 11); stale variant copies (item 9).

## Item 1: #318 holds the order package, not board definitions

#318 is the GitHub issue "Prepare reproducible selected-order manufacturing package after readiness gates". The
decision log holds it as an order/readiness gate: `decisions.md:283` (DS-160), `:321` (DS-198, option 4 "leave
the ICs open with the order review held"), and DS-316 to DS-318 (`decisions.md:439-441`) each say "#318 stays
HOLD" while DS-318 itself orders the definition change. No row forbids changing a board definition.

## Item 2: the layer count is hard-coded in partition35, two locality proofs, neck-down areas and the routers

| Reader | Line | Behaviour | Boards | Writes |
| --- | --- | --- | --- | --- |
| `scripts/checks/partition35.py` | 182-186 | roles table has 4 and 6 only; 8 falls to the default | all | `partition.json`, `design/boards/*.json` (332-337) |
| same | 224 | zones only if `b in JACK_BOARDS or (b=='K' and layers==6)`; K at 8 gets no `routing` | JR, JL, K | same |
| same | 229-235 | In3/In4 split-rail zones only when `layers==6`; otherwise In2.Cu polygons | JR, JL, K | same |
| same | 242 | `layer_reason`: 8 falls to "Passive selector adapter; two layers…" | all | `partition.json` |
| `scripts/checks/jack_locality.py` | 258 | sets `board['layers']=6` in `prove_jack_locality_transition` | JR, JL | via `scripts/pcbgen/peripheral_source_epoch.py:213-228` |
| `scripts/checks/core_locality.py` | 16, 34 | copies `layers` from the definition (follows) | K | proof only |
| `scripts/checks/partition35_drawing.py` | 17 | writes "N layers" (follows) | all | `design/partition/board-stack-candidate.svg` |
| `scripts/pcbgen/sync.py` | 70-71 | thickness and copper count from the definition (follows) | all synced | `.kicad_pcb` |
| `scripts/pcbgen/route_kicad.py` | 33-57 | zones named `pcbgen:<board>:pour:<name>:<layer>` from `routing.zones` (follows) | all routed | `.kicad_pcb` |
| `scripts/pcbgen/prepare_source_planes.py` | — | adds/retires generator pours via `source_zones.retire` (follows) | JR, JL, K | `.kicad_pcb` |
| `scripts/pcbgen/neckdown_areas.py` | 22 | `SIGNAL_LAYERS=('F.Cu','In2.Cu','In3.Cu','B.Cu')`; no In6 | JR, JL, K | rule areas in `.kicad_pcb` |
| `scripts/pcbgen/route_jack_grid.py` | 28, 43, 44, 377 | `PLANES={'+12V':'In4.Cu','-12V':'In3.Cu'}`, six-entry `SIGNAL_LAYERS`/`LAYER_COST`, In3 fill guard | JR, JL | `reports/grid-routing` |
| `scripts/pcbgen/local_repair_pilot.py` | 42 | six-layer roles | JR | study output |
| `scripts/pcbgen/grid_router.py` | 29 | default LAYERS, but follows the board dump | any | — |
| `project/osc-hole-field/instrument-preview/viewer.js` | 16 | tint table lacks In5/In6; not in regen-all | display | — |
| `scripts/stack/thermal/extract_inputs.py` / `thermal.py` | 336 / 584 | read `layers`, `copper_oz` (follow); study, not in regen-all | all | study |

Tests asserting the six-layer table: `scripts/pcbgen/test_route_jack_grid.py:354-356`,
`test_local_repair_scope.py:190`, `test_coupled_repair.py:33`, `scripts/pcbgen/test_grid_router.py:113`,
`scripts/checks/test_native_pilot_*`, and `test_peripheral_ground_source` (through `jack_locality.py:258`).
The jr_pilot* studies hard-code six layers in their own pinned code and are history, not readers to change.
`peripheral_source_epoch` output `design/partition/peripheral-source-epoch-20261003-stage-optical-layout.json`
is already stale (records partition `d84b710e…`; current `partition.json` is `09a5ae28…`).

Hand-written docs naming six layers (not generated, not edited by this brief unless ruled):
`doc/src/content/docs/architecture/osc-board-stack.mdx`, `…/project/next-actions.mdx`,
`…/verification/osc-pcb-core.mdx`, `…/verification/osc-pcb-jack.mdx`.

## Item 3: eight tracked files change in partition regeneration, plus the three boards

From a scratch dry run (a `git archive` copy of `39b23683` with prototype edits to `partition-input.json` lines 28,
280, 723 and an eight-layer roles/zones entry in `partition35.py`): changed outputs were the three
`design/boards` JSON files, `partition.json` (three rows: `layers` and `layer_reason`),
`board-stack-candidate.svg` ("6 layers" ×3), and the two digest-only records of STOP 3.
`partition35 --check` passed. Predicted, not run: `design/reports/instrument-readiness.json` (binds the definition
hashes) and the JR, JL, K boards and their reports. Must not change: every output of P, EL, O1 to O5, the
panel and fixtures; the lock; netlists and schematics. `reflow_pins.py` could not run in the scratch copy (needs
git object `6093081c`); its output does not read the layer count.

## Item 4: plane areas enter the board only at the prepare step

The AGND, +12V and −12V areas are the `routing.zones` of each definition (JR lines 175-179, JL 144-148, K
311-315 of `design/boards/osc-*.json`), written by `partition35.py:224-235`. They enter a `.kicad_pcb` at
`prepare_source_planes.py` / `route_kicad.py prepare` (`ensure_zones`, lines 33-57), never at `sync.py`.

## Item 5: K's −12V is an In3 fill today; a full In4 plane reaches every −12V via

K's definition specifies −12V on In3.Cu; the tracked K board fills it at 68179.8 mm² (+12V on In4 77560.5,
AGND on In1 77060.3). K has 424 −12V SMD pads (178 F, 246 B) and 383 −12V through vias; In4 carries no track and
+12V fills it as one polygon, so a full-outline −12V plane on In4 reaches every −12V via. Fill and island count
on eight layers are NOT RUN until stage 2. The mount-AGND K copies (mnta, mntb) and the stage 3 copies have 0
zones, 0 tracks and 0 vias because planes are only added at the prepare step; that is why they show no −12V fill.

## Item 6: In3 carries signals on all three boards; In4 carries none

| Board | Tracks by layer | Through vias | Neck-down rule areas | −12V In3 / +12V In4 / AGND In1 (mm²) |
| --- | --- | --- | --- | --- |
| JR `c235cf4f…` | In1 15 (AGND), In2 16390, In3 8081 | 2578 | 44 | 12495.1 / 15798.4 / 16073.6 |
| JL `35a4b343…` | In2 13914, In3 4000 (−12V 2 seg) | 2476 | 46 | 17374.1 / 20687.7 / 21095.1 |
| K `2c7535d1…` | In2 38483, In3 15979 (−12V 4 seg) | 6918 | 326 | 68179.8 / 77560.5 / 77060.3 |

F/B counts omitted; no arcs; no blind or buried vias. Neck-down rule areas name F, In2, In3, B.

## Item 7: no partition record names In3 or In4

Records naming In1 or In2 only (roles unchanged): core-ground-feasibility, the foil-collar receipts,
`gh-foil-collar-proposal`, jack-white-current, power-candidate (old four-layer In2 model), `rail-plane-proposals`.
`design/architecture-278` stages 40-53 name In3/In4 but are historical JL studies. The neck-down areas on the
boards name In3 and come from `neckdown_areas.py:22` (regenerated, In6 to be added).

## Item 8: no footprint lists explicit inner layers

All pads are SMD on F.Cu/B.Cu or through-hole on `*.Cu`; no `.kicad_mod` names an In layer.

## Item 9: all durable FH12 variant copies are six-layer and stale

Under `/mnt/project-files/osc-fh12-variant/`: `stage3/` (hash list `stage3/boards.sha256`: K `335df7f0`, JL
`e1beffb6`, JR `482024a5`), `stage3-rules/` (`fh12s3r-boards.sha256`, same hashes), `mount-agnd/`
(`mount-agnd-boards.sha256`: mnta K `68e34bd5` JL `0e33056e` JR `f739e8ac`; mntb K `bd2366a5` JL `e1beffb6` JR
`482024a5`; mntra JL `34c27715` JR `7a18f98d`; mntrb JL `cd506b7a` JR `a7e93a83`). jr-pilot 1-3 are six-layer;
jr-pilot4/5 hold both. None rebuilt, none deleted.

## Item 10: pilot 4's 8L copy matches the brief's table

`/mnt/project-files/osc-fh12-variant/jr-pilot4/8l-copy/osc-jack-right.kicad_pcb` (`6fa391a5d29a4b04…`; `s8-make.json`
`9d7233aa…`, `s8-check.json` `a81edc71…`, `islands.json` `7c9d2ebb…`): F, In1…In6, B; In1 AGND (18481.591 mm²,
one island), In3 signals with −12V fill removed, In4 −12V (18028.112, one island) on the former +12V outline,
In5 +12V (18028.112, one island), In6 signals; zone names `pcbgen:osc-jack-right:pour:-12V_plane:In4.Cu` and
`…:+12V_plane:In5.Cu`. No stackup section. It keeps no-signal areas on In1/In4/In5 and drops the neck-down
areas, which the regenerated board will keep (known difference for stage 2). Parity 0, errors 0, 2810 open.

## Item 11: the capture offers 8 layers but no eight-layer dielectric stackup

Capture `circuit-dev-resources:distributor-captures/jlcpcb-web/zudo-osc-hole-field-pcb-capabilities-20261201/`
ZIP SHA-256 `abbf2c1e…3521f55` (main HTML `dd1c1999…8d6242`), retained at commit `17ed358`, cited at
`.claude/skills/component-hirose-fh12-0-5sh/interactions.json:77-85`. Rows: layers 1-32; controlled impedance for
4, 6, 8 … 32; thickness 0.4-4.5 mm, ±10% (1.6 → 1.44-1.76); outer copper multilayer 1/2 oz; inner 0.5/1/2 oz
(0.5 default); 2 oz multilayer min track/space 0.15/0.15 mm; 2 oz PTH ring 0.254 mm; no HASL at ≥6 layers; FAQ
"1-6 layers best for cost", stack-up review above 10. Absent: an eight-layer dielectric stackup, an explicit
8 × 1.6 mm × 2 oz-all-layers offer, a via aspect ratio. Recorded as "not modelled".

## Stage 1 would edit these files

- `design/partition/partition-input.json` lines 28, 280, 723 (`layers` 8)
- `scripts/checks/partition35.py` 182-186, 224, 229-235, 242 (eight-layer roles, zones on In1/In4/In5, K zone
  condition, layer reason, stackup "not modelled" note inside the rows)
- `scripts/pcbgen/neckdown_areas.py:22` (signal layers from the definition, In6 included)
- `scripts/checks/jack_locality.py:258` (follow the definition)
- `scripts/pcbgen/route_jack_grid.py:28,43,44,377` and `scripts/pcbgen/local_repair_pilot.py:42`, if the design
  authority puts the routers in scope
- tests: `test_route_jack_grid.py:354-356`, `test_local_repair_scope.py:190`, `test_coupled_repair.py:33`,
  `test_grid_router.py:113` if needed, and any `test_native_pilot_*` that asserts six layers
- optional: `project/osc-hole-field/instrument-preview/viewer.js:16` (In5/In6 tints)

## Stage 2 would regenerate these outputs

- `design/boards/osc-jack-right.json`, `osc-jack-left.json`, `osc-core.json`
- `design/partition/partition.json`, `design/partition/board-stack-candidate.svg`
- `design/partition/connector-packing-candidate.json`, `design/partition/loom-candidate.json` (digest only; STOP 3)
- `design/reports/instrument-readiness.json`
- `boards/osc-jack-right`, `osc-jack-left`, `osc-core`: `.kicad_pcb` (sync, prepare_source_planes,
  neckdown_areas) and `reports/` (drc.json, routing.json, placement.json, ratsnest.json, grid-routing, images)
- not regenerated, listed: the four hand-written docs above; study records; the stale
  `peripheral-source-epoch-20261003-stage-optical-layout.json`

## NOT RUN

- Plane fill and island count on eight layers; native DRC and parity (stage 2).
- `reflow_pins.py` in the scratch dry run (needs git history); `instrument_readiness.py` in the dry run.
- Dielectric stackup, thickness tolerance, via aspect ratio, fabricator review, cost: no data, no quote.
- Any electrical check, routing, variant rebuild, physical fit.
