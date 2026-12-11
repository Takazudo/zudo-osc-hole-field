# FA stage 0 source map: every item has an owner, but FA stage 1 needs rulings on 8 STOP items, and route 2 is the only workable route for K, JL, JR and P

This is the desk map for DS-349, Addendum 6 of `mc04-jr-ways-out-brief-20261207.md`, at base `6c23dd1f` on branch
`local/fh12-adopt-20261207` (worktree wt-b).
- Nothing was regenerated and no KiCad run was made. The only files written are in this folder.
- The machine-readable map is [`fh12-adopt-map.json`](fh12-adopt-map.json).
- Every board is an unvalidated draft, and #318 stays HOLD.
- The lock is `297300b0…8dbe8`.

The figures below come from a plain host-Python read of the board text, not from the oracle.
- `refs.py` compares footprint reference sets.
- `poses.py` compares first `at` and layer.
- `edge.py` compares Edge.Cuts items with UUIDs left out.

Pad nets were not compared.

## The FA1 targets are the ends of the variant chains; P and EL need a named hash

| Board | FA1 target (under `/mnt/project-files/osc-fh12-variant/`) | sha256 | Placement source |
| --- | --- | --- | --- |
| K | `eight-layer/boards/v8-osc-core` | `2d6ddeaa…` | run2h `c12c1616…` |
| JL | `eight-layer/boards/v8r2-osc-jack-left` | `4035ce51…` | run282 `b219e112…` |
| JR | `eight-layer/boards/v8r2-osc-jack-right` | `fb58d7d5…` | run282 `ac724e99…` |
| P | `mount-agnd/boards/mnta-osc-control` (proposed) | `e1a075eb…` | run282 `40c306e1…` |
| EL | `clt-pad-trim/boards/cltptm-osc-stage-optical` (proposed; equal to `cltptcut`) | `d0f450b0…` | tracked `7e0d9a25…` |
| O1, O3, O5 | `mount-agnd/boards/mnta-osc-octave-{1,3,5}` | `22dc0ca7…`, `2fbd9703…`, `38fa9699…` | tracked boards |

Each target keeps the pose and face of its placement source on every common reference: 0 differences on every board.

## The reference sets differ only by the named item kinds

| Board | Tracked refs | Target refs | Only tracked | Only target | Common parts moved (face changed) | Outline |
| --- | --- | --- | --- | --- | --- | --- |
| K | 3,865 | 3,765 | 196 GH | 62 FH12, 34 SUB | 3,624 (1,429) | differs (6 to 8 items) |
| JL | 1,077 | 1,056 | 31 GH | 10 FH12 | 839 (50) | equal |
| JR | 1,023 | 1,000 | 30 GH | 7 FH12 | 782 (29) | equal |
| P | 418 | 341 | 127 GH | 42 FH12, 6 TW-04, 2 SUB toggles | 56 (0) | differs (5 tabs) |
| EL | 144 | 144 | 6 GH | 6 CLT-104 | 0 | equal |
| O1, O3, O5 | 3 | 2 | 2 GH each | 1 FH12 each | 0 | equal |

No common reference changes its footprint.

## Item owners: the tracked owners exist, while every variant step still lives in study scripts

| Item | Tracked owner and generator | Variant source today | Outputs inside `regen-all.sh` | Outputs outside | Hand-kept |
| --- | --- | --- | --- | --- | --- |
| GH headers (400) | `project_boards.interface_family(connector_style=gh_header_style)`; `connector_packing35.py`; `partition35.py`; `pcbgen/sync.py` | `fh12_variant/variant.py --variant` (`run_variant.sh`, `gh-disposition.json`); `place_s3.py` strips the board GH | board schematics and sheets, `connector-packing-candidate.json`, `partition.json`, `floorplan-candidate.json`, `design/boards/*.json`, `board-net-tokens.json`, `board-erc.json`, master netlist, board docs, `instrument-readiness.json` | `boards/*/*.kicad_pcb` (`sync.py`) | `test_connector_packing35.py` (JL 27, JR 30 sites); `test_partition35.py` (GH derating errors P, JL); `test_partition35_loom.py` (GH return bound) |
| K service apertures (196) | `connector_packing35.py` `K_service_apertures`; `partition35.py` K-SERVICE holes and collars | none: only absent from the run2h board copy | `connector-packing-candidate.json`, `design/boards/osc-core.json`, loom/mechanical/drawing | K board | `test_partition35_loom.py` lines 80, 95 |
| FH12 parts and lands (124) | `libgen/gen_fh12_connectors.py` (tracked, no change); `project_boards.py`; `links_gate.py`; `link_net_allocation.py` | `variant.py`, `pin_order.py`, `place_s3.py` (DS-269 record, else `link-resite-run2e.json`, else `link-gate.json`), `rules_s3.py` | schematics, netlists, `board-erc.json` | boards; `.kicad_dru`; `link-gate.json`, `link-net-allocation.json` | 36 TP `Block` fields change with variant pagination |
| Mounting pads on AGND (248) | FH12 symbols MP1/MP2 (tracked); `project_boards.py` net assignment | `variant.py --mount-net AGND`; `fh12_mount_agnd/renet_mount.py` (`run_mount.sh`) | schematics, netlists, `board-erc.json` (3 O-board AGND warnings go) | pad nets in 7 boards | owner bundle tab net field stays UNASSIGNED until adoption |
| Joint parts, P tabs, EL reserve cut, CLT trim | `libgen/gen_samtec_el_joint.py` (tracked, includes DS-308); `stack-candidate.json` EL-P pin maps and `candidate.tabs`; `partition-input.json` + `partition35.py` | `el_joint_parts/variant_joint.py`, `place_joint.py`, `tab_outline.py`, `cut_reserve.py`; `clt_pad_trim/rules_trim.py` | EL and P schematics; `osc-control.json` outline; `osc-stage-optical.json` keep-outs | P and EL boards; new EL `.kicad_dru` | `test_partition35.py` line 109 (UNSELECTED-BULK count); `link_recheck/check.py` pass-through rule |
| SUB toggle (34 K, 2 P) | `design/spec/modules/oscillator.py` `finish()`; `io_partition.py` `refine()`; `instrument.py`; `design/stack/sub-toggle/spec.json` | `sub_toggle_variant/variant_sub.py` (DS-297 option (a)), `place_sub.py`, `run_sub_s3.sh`; `link-net-allocation-candidate-sub.json` | K and P schematics, netlists, `instrument-readiness.json` | K and P boards | 9+ records pin the spec files by sha256 (STOP-1) |
| K cut-out and holes | `partition-input.json` `boards.K`; `partition35.py` K-SUP holes and `COLLAR-<hole>` | run2h outline, carried by board copy; no source switch | `osc-core.json`, partition35 reports, fixings through `partition.json` | K Edge.Cuts | `test_partition35_loom.py` `support_mm` [94, 116] |
| Placements | board files are retained state: `sync.py` keeps existing poses and seats new parts at `FootprintOriginMm` x,y only; `floorplan-candidate.json`; `k_block_poses.py` (73 parts) | `mc04_k_replace` run2c..2h, `front_replace` DS-270..282, `place_s3`, `place_joint`, `place_sub` | `FootprintOriginMm` fields | all boards | `test_io_partition60.py` block-move counts; `test_copper_identity.py` (K `e866406a`) |
| Rules | `boards/<id>/<id>.kicad_dru` are kept files; no tracked generator writes them | `rules_s3.py` (rules 1 and 2, `J7?????`), `rules_trim.py` | none | K, JL, JR and P appended; O1, O3, O5 and EL new | none |

## Route 2 for K, JL, JR and P; route 1 is workable only for EL and the O boards

| Board | Route | Reason |
| --- | --- | --- |
| K | 2 | Run2h ends eight study runs. They involve hand decisions (the H1 face move, U6101, the DS-247 moves) behind `KR_RUN2H`, and read untracked cache boards. 3,624 parts move, 1,429 of them to the other face, and 96 parts are added. |
| JL | 2 | The `front_replace` chain uses the `hand_281` hand rule and `tidy_282`. It is byte-identical only at its recorded path (DS-282 finding 7). |
| JR | 2 | The JL chain plus the R7328 hand pose. |
| P | 2 | The DS-270 candidate, `apply270`, `tidy_p_282`, then joint parts, tabs and toggles. |
| EL | 1 (2 possible) | No existing part moves. The 6 sockets are seated from the tracked `stack-candidate.json` sites. |
| O1, O3, O5 | 1 or 2 | No existing part moves. One FH12 each is seated by the `place_s3` site rule, whose inputs are study files (STOP-4). |

Under route 2, a new import step must set x, y, rotation and face. `sync.py` cannot do this.

## The SUB toggle cannot be left out of FA without a ruling

- The v8 K has 3,773 footprints: run2h's 3,677, plus 62 FH12 and 34 SUB. The P target carries SW201 and SW401, and L08 uses the `-sub` allocation.
- Leaving SUB out breaks FA1 on K and P, on 36 parts and the L08 pad nets. It also leaves `/O2/OCT_SELECTED` and `/O4/OCT_SELECTED` open on K.
- A SUB-free target would need a new mount and v8 chain run on the `fh12s3r` bases. No such run is durable today.

## Board-hash consumers: one inside `regen-all.sh`, 15 generated outside it, one test, and frozen records

- **Inside:** `design/reports/instrument-readiness.json` (`instrument_readiness.py`). It also pins `design/boards/*.json`.
- **Generated outside, to be marked stale:**
  - `stack-candidate.json`;
  - `link-gate.json`, `link-candidate.json`, `link-candidate-p-small.json`, `link-net-allocation.json`, `link-gate-c6-source.json`;
  - `fixing-sites.json` and the fixings README;
  - `stackups.json`;
  - `trimmers/relocation-plan.json`;
  - `power-posts/envelopes.json`;
  - the instrument preview `configuration.json` and `view-data.json`, with `doc/public/assets/osc-hole-field/instrument-3d.html`;
  - `mc02_connector_mapping/manifest.json`;
  - the octave `reports/{ratsnest,routing,source-parity}.json`;
  - EL `reports/ratsnest.json`;
  - `control-copper/{copper,ratsnest,views}.json`;
  - the two `parts439` metadata-successor records.
- **Test:** `scripts/pcbgen/test_copper_identity.py`.
- **Frozen:**
  - `circuit/routing/issue189/*`;
  - the eight-layer definition reviews;
  - 11 to 24 study files per board.
- **Definition-hash consumers:** the control-layout receipt and reference positions, and the stage-optical epoch record. `partition.json` is pinned by 12 files.

The JSON lists each consumer with its generator.

## 8 STOP items for FA stage 1

| Id | Item | Why |
| --- | --- | --- |
| STOP-1 | SUB toggle scope | The K and P targets include SUB. Keeping SUB moves the option (a) transform into `design/spec` files that 9+ records pin by hash. It also brings 3 UNRESOLVED series-line resistors and the UNRESOLVED/SOURCE UNAVAILABLE 2MS3 toggle into the tracked inventory. |
| STOP-2 | FA1 targets for P and EL | The brief's P `40c306e1` is the placement source, with 127 GH and no FH12. The full-chain P is `e1a075eb`. EL has no named hash; the latest is `d0f450b0`. |
| STOP-3 | Two tracked P boards | `osc-control-layout` (`24face0c`) and `osc-control-routed-draft` (`111c5af7`). The target descends from the routed draft. |
| STOP-4 | Link sites and allocation are study files | `place_s3` reads `mc04_k_replace/link-resite-run2e.json` and the DS-269 record. `variant.py` reads `link_net_alloc/link-net-allocation-candidate(-sub).json`. The tracked allocation generator reads an untracked cache K. |
| STOP-5 | Retired O2 and O4 | `boards/osc-octave-{2,4}` and their definitions stay tracked. |
| STOP-6 | Rule files have no generator | The FH12 and CLT rules land in kept `.kicad_dru` files. |
| STOP-7 | Route 2 needs a pose applier | The import must set about 5,500 poses. FA1 then checks the import against its own source. |
| STOP-8 | Toggle rotation against the lock | SW201 and SW401 are at rotation 0, while the lock row is 180 (DS-300 (3)). The lock stays byte-equal, so a recorded exception is needed. |

## NOT RUN

- Oracle load, DRC, ERC, parity and netlist comparison: this is a desk map.
- The pad-net comparison of common parts: it needs the oracle.
- `regen-all.sh`: no source was edited.
