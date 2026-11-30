# FH12 flat-link variant of the board sources (DS-285, stages 1 and 2)

This study builds the flat-link variant of the board schematics behind an explicit switch and checks it. It follows
the FH12 source brief, Revision 3
(`circuit/orchestration/campaigns/osc-stack-20261114/mc04-fh12-source-brief-20261130.md`).

- Every board is an unvalidated draft. Limits are ASSUMED. Nothing is adopted, and #318 stays HOLD.
- The tracked boards, netlists, reports, partition and `link-gate.json` are not written by the variant.
- Stage 3 (connectors on copies of the placement candidates) has not started.

## Stage 2 reached its checkpoint with no STOP

| Acceptance row (stages 1 and 2) | Result |
| --- | --- |
| Board ERC on the variant | 0 errors on all 8 boards. After the interface relabel, 5 warnings are new: the two open `OCT_SELECTED` ends on K and one `AGND` label on each of O1, O3 and O5 |
| Nets | `verify_variant` passes against the master netlist for 62 links, 26 pass-through nets and 6 joint sites. The only difference is the retired list: SW201, SW401 and 14 board-net pairs, matched exactly |
| Pin order | The independent test agrees with the generator on 62 of 62 links |
| Allocation | 1212 positions, no disagreement with the variant netlists, no position with two nets |
| Counts | 62 links, 124 FH12 parts, 6 joint sites, 12 placeholders, 0 GH headers, 0 GH harnesses; O2 and O4 absent. The verifier counts the same |
| GH disposition | 200 of 200 harnesses listed: 186 named link, 4 K pass-through, 6 P pass-through and joint, 4 retired |
| Reproducibility | Two runs identical, except the native ERC receipts, which carry the run date |
| Switch off | Not met as written: one line differs under `design/`. `regen-all.sh --check` passes, `git status --porcelain` is empty and the `link-gate.json` hash is unchanged. `git diff 66905a32 -- boards schematic design symbols footprints` shows the source hash of `project_boards.py` in `design/reports/instrument-readiness.json`, which the tracked regeneration writes whenever that generator changes. Returned to the design authority |
| Tests | `pnpm circuit:check` passes. `scripts/schgen` unit tests: 75 of 76 pass. `test_rail_options` already fails at the start commit 66905a32 (captured package count changed) |

`result-ds285.json` is the compact record; `gh-disposition.json` and `pin-order-test.json` are the full lists.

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

- Stage 3: FH12 footprints placed on copies of K run 2h, JL, JR, P, EL, O1, O3 and O5, GH header removal, courtyard
  and parity checks.
- Routing, including the pass-through tracks, and zone refill.
- The step 7 link re-check.
- A physical check of contact numbering and cable orientation on a first article. The pin order is on paper only.
- Real parts for the EL-to-P joint: owner bundles, symbols, footprints and the socket-to-stacker numbering.
- The SUB toggle circuit in the schematic source. The two `OCT_SELECTED` ends stay open until then.
- Rail current and voltage drop on the EL-to-P path.
