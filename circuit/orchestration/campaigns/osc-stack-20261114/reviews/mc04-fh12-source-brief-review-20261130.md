# MC-04 FH12 source task brief (DS-283): independent brief review

- Reviewed at OSC `ebca2f1a`, read only. No source was edited and no generator was run.
- Brief: `mc04-fh12-source-brief-20261130.md`, sha256 `1e23e068cb9697de1b9463f9ada89aa61070ca7ffec3a08ed8c402e625a6f8cb`.
- Evidence is from the repository files named in each finding, not from the brief.

## Verdict: ACCEPT WITH CHANGES, one blocking finding

The switch can be isolated, and the task is feasible. Finding 1 must be fixed before the run, because a STOP
condition fires by construction. Findings 2 to 8 should be fixed in the brief. Findings 9 to 11 are notes.

## Findings

| No. | Verdict | Finding |
| --- | --- | --- |
| 1 | blocking | The GH STOP fires on parts that must be kept. |
| 2 | should-fix | The parts fact is wrong: all four symbols exist. Nothing is to be added. |
| 3 | should-fix | The switch point is not named, and three producers write to fixed tracked paths. |
| 4 | should-fix | The cross-board verifier assumes pin n meets pin n and two-board harnesses. |
| 5 | should-fix | Pin order can be DERIVED, not SOURCED; the bundle holds no No. 1 contact fact. |
| 6 | should-fix | The ERC baseline named is the master's, not the boards'. |
| 7 | should-fix | "Switch off" as worded does not cover `link-gate.json` or untracked files. |
| 8 | should-fix | Four STOP conditions are missing, and two acceptance terms can pass while hiding a failure. |
| 9 | note | The 12 `NOT_FALL` / `NOT_RISE` nets cross EL to K today, not P to K. |
| 10 | note | O2 and O4 have GH harnesses and no link; the brief does not name them. |
| 11 | note | No conflict with the eight project rules, given three conditions. |

## 1. Blocking: the GH STOP fires on parts that must be kept

- Brief, stage 1 step 5: "A GH part carrying a net that no link carries is a STOP."
- `design/partition/partition.json` has 400 connectors and 200 harnesses. Fourteen harness signal nets are on no link
  in `link-net-allocation-candidate.json`:
  - `/E1…E6/NOT_RISE` and `/E1…E6/NOT_FALL` (12 nets) on the six EL-to-K harnesses, which also carry every rail
    contact (+12V, −12V and +5V, 6 each per end);
  - `/O2/OCT_SELECTED` and `/O4/OCT_SELECTED` on the K-to-O2 and K-to-O4 harnesses.
- These parts can only be "kept". Read literally, the STOP fires on each of them.
- `/E1…E6/ENV_BUFFER` ride those kept EL-to-K harnesses and also three JR links. That is a net on three boards,
  not a duplicate path.
- Change: STOP when a GH part marked "replaced" carries a net that no link carries, or when one net between the
  same two boards rides both a kept GH part and a link.

## 2. Should-fix: all four FH12 symbols already exist

- `symbols/src/Hirose_FH12-{8,14,26,40}S-0.5SH.kicad_sym` exist, with 10, 16, 28 and 42 pins (contacts plus MP1, MP2).
- `symbols/zudo-osc-hole-field.kicad_sym` holds all four (lines 3097, 3126, 3167, 3222).
- All came in commit `4d5fe9c6` from `scripts/libgen/gen_fh12_connectors.py` (`SIZES = (8, 14, 26, 40)`).
- The bundle's `pin-map.json` and `design/connectors/hirose-fh12.json` cover all four; four receipts are under
  `circuit/cad-receipts/fh12-*`.
- The footprint and bundle facts in the brief are right. The DS-283 basis "symbols for 14 and 26 only" is wrong.
- Change: delete the instruction to add symbols. Adding them is feasible but not needed; doing it would change
  tracked library files and break the switch-off term.

## 3. Should-fix: the switch can be isolated at the board projection; name it

Producers, as read:

| Output | Producer | In `regen-all.sh` |
| --- | --- | --- |
| `partition.json` connectors and harnesses | `scripts/checks/connector_packing35.py`, then `scripts/checks/partition35.py`, via `scripts/partition/regen.sh` | yes |
| Board schematics `boards/<id>/` | `scripts/schgen/project_boards.py` (`interface_family`) | yes, `regen-boards.sh` |
| Board netlists `schematic/boards/<id>.net`, `design/reports/board-projection.json` | `scripts/schgen/verify_cross_board.py --export` | yes |
| `design/reports/board-erc.json` | `scripts/schgen/check_board_erc.py` | yes |
| `design/stack/geometry/links/link-gate.json` | `scripts/stack/geometry/links_gate.py` | no |

- **Switch point seen.** `project_boards.project(partition=None)` already takes a partition. A variant partition
  built in memory from `partition.json`, the allocation and the GH disposition can be passed there. The partition
  producers then need no switch at all, which is the safest isolation.
- **What stops this being free.** Each of these is hard-coded and must take a parameter that defaults to today's value:
  - `interface_family` writes only `JST_GH{n}_BM` symbols and footprints, and `main` loads only the GH symbols.
  - `main` writes to `ROOT/'boards'/board_id`, and its library tables use `${KIPRJMOD}/../../`.
  - `verify_cross_board.export_netlist` writes to `schematic/boards/`; its header check reads only `jst-gh.json`.
  - `check_board_erc.py` writes `design/reports/board-erc.json` and matches headers by `^J9\d{5}$`.
- **Candidate tree.** The brief does not say where it lives. It must be an ignored directory at the same depth as
  `boards/<id>/`, or the relative library path breaks and ERC reports library errors.
- Change: name `project(partition)` as the switch point, require the switch to be an explicit argument and not an
  environment variable, and name the ignored candidate tree.

## 4. Should-fix: the verifier's harness model does not fit a link

- `verify_cross_board.assert_partition` raises on any harness where pin n at one end is not the same net as pin n at
  the other, and on any contact-count mismatch. It models a harness as two headers on two boards.
- The allocation gives one cable position per net, not a pin number per end.
- The 8 JL-to-P pass-throughs need a net on K that touches only two connectors. The verifier's edge model and its
  master-netlist comparison were not written for that.
- Change: the brief should say that the variant verifier takes the per-link pin order from step 3 and a
  pass-through class, and that today's rule stays for GH harnesses.

## 5. Should-fix: pin order is DERIVED at best

- Geometry is available: each link in `link-gate.json` has `K`, `r_K`, `front`, `r_front`; DS-61 rules a same-side
  cable on a Z path between two bottom-contact connectors.
- The footprint puts pad 1 at −x with cable entry at +y (`gen_fh12_connectors.py`, footprint description).
- The catalogue (circuit-dev-resources, sha256 `9f056f58…`) shows a polarizing mark on p. 4 and "No.1 contact" on
  the p. 11 land figure. The bundle's `facts.json` has no contact-numbering fact.
- The retained LX drawing (sha256 `1866c1e6…`) is cited only on the 26 and 40 circuit records. The extract gives
  stiffener face and tolerances, and no conductor numbering. No drawing is cited for C29534, C81339 or C68390,
  which serve 40 of the 61 links.
- All of these are LCSC-hosted copies, so the bundle marks their facts UNSOURCED under the contract.
- Answer to the question: the step is derivable from retained material, but it will be DERIVED on UNSOURCED figures
  with an ASSUMED cable path for all 61 links. None can be marked SOURCED.
- Change: add the No. 1 contact fact to the bundle first, cite the generic LX drawing for 8 and 14 circuits, and
  require the test script to derive the order independently of the generator's mapping.

## 6. Should-fix: the ERC baseline is the wrong file for boards

- `design/reports/master-erc-warning-baseline.json` exists. It is the master schematic's baseline.
- Board ERC is recorded in `design/reports/board-erc.json` by `check_board_erc.py`, which projects only the
  `pin_to_pin` identities from the master baseline and treats a GH header pin as the off-board marker.
- Change: compare the variant's warnings per board with `board-erc.json`, and say how the projection treats an
  FH12 pin.

## 7. Should-fix: the switch-off term has gaps

- `regen-all.sh` does not run `links_gate.py`, so it cannot show that `link-gate.json` is unchanged. Only the hash does.
- `regen-all.sh --check` compares the diff against HEAD before and after. It passes with uncommitted edits present.
- Change: after the generator edits are committed, require `regen-all.sh --check` to pass, `git status --porcelain`
  to be empty including untracked files, and `git diff ebca2f1a -- boards schematic design symbols footprints` to
  show only the named new files.

## 8. Should-fix: missing STOPs and terms that can hide a failure

Missing STOP conditions:

- the pin-order test fails on any link;
- the cross-board check of the variant against the master netlist fails;
- a link's two connector orientations cannot take a same-side cable on the ruled path;
- a net in the allocation disagrees with the regenerated variant netlist.

Terms that can pass while hiding a failure:

- **"ERC 0 errors."** FH12 pins are passive, and ERC sees one board at a time. A wrong or reversed pin map gives
  no error. The Nets row needs a named tool that compares both ends against the master netlist.
- **"No existing footprint moved."** It should also say that the removed set equals the "replaced" list exactly.
- **Counts.** `partition.json` `counts` (headers 400, harnesses 200, header contacts 1910) feed the verifier. The
  variant's counts should be stated and checked.

The parity check, the courtyard overlap check and two-run comparison exist as study tools and are measurable.
The 12 `scripts/schgen/test_*.py` files and `pnpm circuit:check` exist.

## 9. Note: the envelope gate nets cross EL to K today

In `partition.json` the `NOT_RISE` and `NOT_FALL` nets are on EL-to-K harnesses (EL is `osc-stage-optical`). The
reason for the unpopulated P link can start from that record.

## 10. Note: O2 and O4

`partition.json` has two K-to-O2 and two K-to-O4 harnesses. The allocation has links for O1, O3 and O5 only. The
disposition list should name O2, O4 and EL as kept, with the reason.

## 11. Note: no conflict with the project rules, given three conditions

- Rule 1: the lock is not touched; "lock byte-equal" is an acceptance term.
- Rule 2: the brief keeps "unvalidated draft" and lists NOT RUN items; it asks for no fabrication output.
- Rules 3 and 4: `regen-all.sh` first, and KiCad only through `scripts/kicad/run.sh`.
- Conditions: the candidate tree stays in an ignored directory; the FH12 records stay unpublished while the switch
  is off (`check_catalogue_publication.py` runs first in `regen-all.sh`); generator edits are committed after a
  tracked regeneration, as rule 3 requires.

## NOT RUN

| Check | Reason |
| --- | --- |
| Any generator, ERC or regeneration | The request was read only. |
| Reading the LX drawing's graphics | Text extraction fails on this file; the bundle's extract was used. |
| Whether the verifier accepts a K pass-through as written | Needs a run. |
