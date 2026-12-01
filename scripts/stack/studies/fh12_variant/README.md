# FH12 flat-link variant of the board sources (DS-285, stages 1 to 3)

This study builds the flat-link variant of the board schematics behind an explicit switch and checks it. It follows
the FH12 source brief, Revision 3
(`circuit/orchestration/campaigns/osc-stack-20261114/mc04-fh12-source-brief-20261130.md`).

- Every board is an unvalidated draft. Limits are ASSUMED. Nothing is adopted, and #318 stays HOLD.
- The tracked boards, netlists, reports, partition and `link-gate.json` are not written by the variant.
- Stage 3 places the connectors on copies of the placement candidates in ignored directories. The tracked boards
  and the candidate boards are only read.

## Stage 2 reached its checkpoint with no STOP

| Acceptance row (stages 1 and 2) | Result |
| --- | --- |
| Board ERC on the variant | 0 errors on all 8 boards. After the interface relabel, 5 warnings are new: the two open `OCT_SELECTED` ends on K and one `AGND` label on each of O1, O3 and O5 |
| Nets | `verify_variant` passes against the master netlist for 62 links, 26 pass-through nets and 6 joint sites. The only difference is the retired list: SW201, SW401 and 14 board-net pairs, matched exactly. The 26 pass-throughs are derived from the netlists (every non-rail net that sits on a board on connector pins only) and equal the declared set in both directions; they also equal the set from the allocation candidate (8 K, 18 P). `verifier_mutation_test.py`: 56 of 56 cases as expected; removing any one of the 26 from the declaration fails |
| Site alignment | The site-alignment test (`pin_order_test.py`, called the independent pin-order test before DS-287) agrees with the generator on 62 of 62 links. It shares the generator's two assumptions, so it can fail only on misaligned sites. The pin-order item is the board-level check of stage 3 |
| Allocation | 1212 positions, no disagreement with the variant netlists, no position with two nets |
| Counts | 62 links, 124 FH12 parts, 6 joint sites, 12 placeholders, 0 GH headers, 0 GH harnesses; O2 and O4 absent. The verifier counts the same |
| GH disposition | 200 of 200 harnesses listed: 186 named link, 4 K pass-through, 6 P pass-through and joint, 4 retired |
| Reproducibility | Two runs identical, except the native ERC receipts, which carry the run date |
| Exit paths | A STOP, an ERC error (now a STOP), a site-alignment failure and a verifier mutation failure each end the run with a non-zero exit. No `|| true` remains in the run scripts |
| Switch off | Not met as written: one line differs under `design/`. `regen-all.sh --check` passes, `git status --porcelain` is empty and the `link-gate.json` hash is unchanged. `git diff 66905a32 -- boards schematic design symbols footprints` shows the source hash of `project_boards.py` in `design/reports/instrument-readiness.json`, which the tracked regeneration writes whenever that generator changes. Returned to the design authority |
| Tests | `pnpm circuit:check` passes. `scripts/schgen` unit tests: 75 of 76 pass. `test_rail_options` already fails at the start commit 66905a32 (captured package count changed) |

`result-ds285.json` is the compact record; `gh-disposition.json`, `pin-order-test.json` and
`verifier-mutation-test.json` are the full lists.

The bundle work (3d818ec6, with the publication count in 83d2d50d) also changed three tracked files outside the
switch-off path set: `circuit/generated/preflight.json`, `circuit/publication/selection.json` and
`doc/src/content/docs/components/index.mdx`. Sources go from 211 to 213 and facts from 932 to 938; `selected` stays
178, so the FH12 records stay unpublished.

## Stage 3 met every acceptance item with no STOP, after the DS-287 UUID fix

| Acceptance row (stage 3) | Result |
| --- | --- |
| Boards with connectors | Schematic parity 0 on all 8 boards, EL included, with the joint placeholders excluded. 0 courtyard overlaps. 0 existing footprints moved. The removed set equals the GH header list on every board: JL 31, JR 30, P 127, EL 6, O1, O3 and O5 2 each (200). K run 2h carries none of its 196 listed headers, and none are removed. Lock byte-equal (`297300b0…dbe8`) |
| UUIDs | 0 repeated UUID values in every board file, over all objects (K 136,013, JL 37,218, JR 35,215, P 15,900, EL 7,841, O1, O3 and O5 121 each). The 19530e4d copies repeated 120 values on K, 48 on JL and JR and 120 on P, because each FH12 copy kept the library's UUIDs |
| Block fields | Exactly the 36 listed `Block` fields on TP99 test points change (`block-sync-expected.json`: K 18, JL 6, JR 6, P 6); any other changed field is a STOP |
| Pin order (board level) | 62 of 62 links. Entries come from each connector box to its tail box in the link record (49 `link-gate.json`, 13 DS-269); the lateral offset is 0.000 mm on every link; every pad pair at the same lateral coordinate carries the same net with the pairing n + 1 − p. The check reads the saved boards and does not use `pin_order.py` or the opposite-entry assumption |
| Placement | 124 FH12 parts on B.Cu, 62 links, each at its site box with its cable entry; none missing |
| Reproducibility (DS-287) | Met. Boards, placement records, poses and tree hashes are byte-identical across the two runs. Native DRC: parity items, `courtyards_overlap` items, per-type counts and unconnected counts equal on all 16 reports; a type at the 499 cap is recorded as "at least 499" (K and P `clearance`; unconnected on K, JL and JR). The raw reports of both runs are kept |
| Against 19530e4d | Poses, placement records and board content less UUIDs equal on all 8 copies. DRC counts equal except P `shorting_items`, 76 to 77 (both new runs give 77, both old runs 76): with shared UUIDs, KiCad likely folded two markers on different FH12 pads into one |

`result-ds285-s3.json` is the compact record. A durable copy of the eight board trees and the records and raw DRC
reports of both runs is in `/mnt/project-files/osc-fh12-variant/stage3/`.

- **Boards copied.** K is run 2h (`.circuit-cache/mc04-k-replace/run2h/fixed/board/k-candidate.kicad_pcb`).
  JL, JR and P are front-replace run 282 (`.circuit-cache/front-replace/run282/{JL,JR,P}/board/`). EL has no
  placement study of its own: its copy is the tracked `boards/osc-stage-optical/osc-stage-optical.kicad_pcb` at
  HEAD (SHA-256 `7e0d9a25…2d61`), the routed draft of #42 (2378239a) with the metadata successor e820e3ae. O1, O3
  and O5 are the tracked boards.
- **Placement** (`place_s3.py`, in the oracle). Each `J7nnn01` / `J7nnn02` of the variant netlist is placed on
  B.Cu, with its courtyard centre at the site box (DS-269 record, else run 2e, else `link-gate.json`) and its cable
  entry from `link-gate-variant.json`. Pad nets come from the variant netlist. The joint placeholders are not in the
  board netlist and get nothing. The footprint and each of its fields, pads and graphics get a name-based UUID from
  board, link, end and child index.
- **Symbol fields.** The variant paginates the interface sheets differently, so the `Block` field of 36 rail test
  points changes: K 18 (`INTERFACES_K-P10` to `-P4`), JL 6, JR 6, P 6. This was the only parity difference before
  sync (36 `footprint_symbol_field_mismatch`). The script sets those fields from the variant netlist, as an update
  from the schematic does, and lists each change. Nothing else about those parts changes. `s3_check.py` stops on any
  change outside `block-sync-expected.json`.
- **Baseline.** The unmodified copy beside today's schematic has parity 0 on every board except K. There it is 196
  `missing_footprint`, because run 2h already carries no GH headers.
- **Determinism.** New KIIDs come from a seeded generator, and GH headers are removed after placement, because a
  removal in this oracle leaves later pcbnew proxies untyped.
- `run_s3.sh --stage3 [OUT] [VARIANT_RUN] [REF]` runs everything twice, compares the runs and calls `s3_check.py`,
  which exits non-zero on a STOP or a failed item. It hashes the fixed inputs and the source boards before and after
  each run; they do not change.

### DRC beyond the acceptance terms (variant copy against the unmodified copy)

KiCad lists at most 499 items of one type, so a figure of 499 is a floor. Several types stop at exactly 199 on many
boards; those may be capped as well.

| Board | New in the copy with connectors |
| --- | --- |
| K | `clearance` 0 to 499 (capped), all between pads of one FH12: 0.20 mm land gap against the 0.25 mm `Ground` class clearance |
| JL, JR | `clearance` 0 to 222 and 229; JR also has `items_not_allowed` 0 to 14 |
| P | Routed draft: `clearance` 187 to 499, `shorting_items` 27 to 77, `track_dangling` 45 to 199, unconnected 140 to 409. FH12 pads land on the existing tracks and the tracks of the removed headers are left open |
| EL | `track_dangling` 0 to 31: tracks of the removed headers |
| O1, O3, O5 | `clearance` 10 to 14, `shorting_items` 1 to 5, `solder_mask_bridge` 11 to 13, unconnected 0 to 7: the FH12 sits on the old header tracks and zone |

## The switch is the explicit `--variant` argument

- `variant.py --variant OUT_DIR` builds the variant partition in memory. Its inputs are `partition.json`, the
  allocation candidate (`../link_net_alloc/link-net-allocation-candidate.json`), the `EL-P-E1`..`E6` pin maps in
  `stack-candidate.json` and the GH disposition.
- It passes the variant to `project_boards.main`, `verify_cross_board.export_netlist` / `verify_variant` and
  `check_board_erc.inspect` through their arguments. With no argument they regenerate today's boards.
- The board tree is `.circuit-cache/fh12v-<board id>/`, at the depth of `boards/<id>/`, so `${KIPRJMOD}/../../` still
  reaches the repository libraries. The joint placeholder symbol lives only in `.circuit-cache/fh12v-lib/`.
- `run_variant.sh --variant` runs everything twice, compares the runs and writes the record here. The fixed inputs
  (link-gate, partition, stack candidate, lock, `board-erc.json`, allocation, run 2e and DS-269 re-site records,
  master netlist) are hashed before and after each run and are unchanged.

## Contents of the variant

- **Links.** One FH12 part at each end of the 62 links: `J7nnn01` on the front board, `J7nnn02` on K, both on B.Cu.
  Signal positions carry their allocation net. Ground, unused and spare positions go to AGND at both ends (DS-77).
  The 4 `SUB_SEL` spares on P-K-P-L08 are AGND.
- **Pin order** (`pin_order.py`). Front contact p meets K contact n + 1 − p. The allocation position number is the
  front contact number. Both connectors sit on a rear face, and the K connector's cable entry faces back toward the
  slot, so the K connector is the front one turned 180° on the same face. A same-side cable keeps each conductor's
  place across the width. The order is DERIVED on UNSOURCED figures with an ASSUMED cable path; none is SOURCED.
- **Pin-order test** (`pin_order_test.py`). It does not use `pin_order.py`. It reads the pad coordinates from the four
  footprint files and places them, mirrored, at the link's two connector sites (DS-269, run 2e or link-gate). It
  turns each to its cable entry and pairs the pads that share a lateral panel coordinate. All 62 agree, and on
  every link front contact 1 meets K contact n.
- **Pass-throughs.** On K, the 8 JL-to-P nets join the K connectors of JL-P-K-JL-L01 and the P links L01.01.01.01
  and .02. On P, the 18 EL nets join their P link positions to the P half of the joint.
- **EL-to-P joint.** There are six 2×4 sites with the `EL-P-E1`..`E6` pin maps: 18 signal, 12 AGND and 18 rail
  contacts. Each site has a placeholder on EL (`J6ss01`) and on P (`J6ss02`), labelled "joint placeholder; parts
  per DS-14 and DS-28; no footprint". The placeholders have no footprint and are excluded from the board.
  - KiCad leaves symbols that are excluded from the board out of the board netlist. The verifier therefore reads
    a joint view of EL and P, a copy in the run directory with the placeholders' flag set.
  - The verifier checks that the board netlists equal that view less the 12 placeholders.
  - EL takes +12V, −12V and +5V only through the joint.
- **Retired.** O2 and O4 are left out (DS-02, DS-40): SW201, SW401 and the harnesses K-O2-1, K-O2-2, K-O4-1 and
  K-O4-2, with 7 nets each. `OSC_OCT0` to `OSC_OCT5` keep their O1, O3 and O5 branches. `/O2/OCT_SELECTED` and
  `/O4/OCT_SELECTED` stay on K with an open end, waiting for the SUB toggle source task.
- **Gate.** The run writes `link-gate-variant.json` (the allocation plus each link's pin order and cable entries) to
  its ignored run directory. The tracked `link-gate.json` is untouched.

## Board ERC against `design/reports/board-erc.json`

| Board | Errors | Warnings, variant / tracked | New after the interface relabel |
| --- | --- | --- | --- |
| JL | 0 | 104 / 125 | none |
| JR | 0 | 133 / 156 | none |
| P | 0 | 58 / 137 | none |
| K | 0 | 91 / 223 | `isolated_pin_label` on `/O2/OCT_SELECTED` and `/O4/OCT_SELECTED` |
| EL | 0 | 32 / 32 | none |
| O1, O3, O5 | 0 | 2 / 2 each | `isolated_pin_label` on `AGND`: the 8-circuit adapter link has one ground position, and AGND has no other pin on the adapter |

- The interface relabel treats a warning that names a GH header pin in the tracked report, and an FH12 or
  placeholder pin in the variant, as the same warning.
- JL and JR keep their 86 and 118 `pin_to_pin` warnings, relabelled from GH to FH12 pins.
- The other differences are fewer `endpoint_off_grid` warnings on the interface sheets.

## NOT RUN

- A clearance rule for the FH12 land gap (0.20 mm) against the `Ground` class (0.25 mm).
- Rip-up of the tracks left by the removed GH headers on P, EL, O1, O3 and O5.
- Routing, including the pass-through tracks, and zone refill.
- The step 7 link re-check.
- A physical check of contact numbering and cable orientation on a first article. The pin order is on paper only.
- Real parts for the EL-to-P joint: owner bundles, symbols, footprints and the socket-to-stacker numbering.
- The SUB toggle circuit in the schematic source. The two `OCT_SELECTED` ends stay open until then.
- Rail current and voltage drop on the EL-to-P path.
