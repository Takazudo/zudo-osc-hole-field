# FA stage 1b: sources (in progress)

This is DS-350, Addendum 7, stage 1b, with DS-353 (FA approved), DS-354 (SUB in scope, open parts stay open) and DS-355 (SW201/SW401 rotation exception).
- Branch `local/fh12-adopt-20261207`, worktree wt-b.
- Every board is an unvalidated draft, and #318 stays HOLD.
- The lock stays byte-equal (`297300b0…8dbe8`).

## Records

- `records/board-remove-callers.txt`: pcbgen and panel tools that still call `BOARD.Remove()`. These are a known risk of the KiCad 10.0.6 binding quirk fixed in `sync.py` by `discard()` (19ce68f2). Any of them that stage 1b or 1c runs moves to `discard()`, with a test.

## Done (3b367d4f)

- **Rotation exception.** `design/grid/lock-exceptions.json` lists SW201 and SW401 at rotation 0 against the lock's 180, citing DS-355, for `osc-control` only.
  - `scripts/pcbgen/lock_exceptions.py` validates the list. `selected_hardware()` carries the exception, and the retained-placement extractor records it on fixed rows.
  - The lock is not edited.
- **P routed draft.** `111c5af7` is labelled superseded in `boards/osc-control/README.md`. No generator writes it.
- **O2 and O4** are listed as retired in `design/partition/retired-boards.json` and in their READMEs. Their files are left as they are.

## Not yet done: the source port for SUB in the spec, the FH12 family, the joint, tabs and EL cut, and the K apertures

**A SUB spec probe fails at the first consumer.** Record: `records/sub-spec-probe-regen.txt`.
- The probe was a scratch worktree at 3b367d4f, since removed. Its `instrument.specification()` returned `sub_core.transform()` of the finished spec.
- Running `regen-all.sh` there stops in `build_rail_ledger.py`: `package count mismatch O2 SN74HC14DR: 2 != 1`.
- The SUB parts (SN74HC74DR, SN74HC00DR, a second SN74HC14DR, and 34 K parts per pair of oscillators) are not in the power worksheets. The worksheet budget has to be extended from the owner bundles before the master can change.

**The cascade after that.** Changing the master moves every output that `regen-all.sh` owns:
- `io_partition60`, `connector_packing35`, the floorplan and `partition35` must place 34 more K parts and move SW201 and SW401 from O2 and O4 to P;
- `partition.json` (12 pinning records), the definitions, `board-erc.json`, `instrument-readiness.json`, and the hand-kept tests listed in the stage 0 map.

**Port order:**
1. SUB power worksheet rows, with figures from the bundles.
2. SUB in `oscillator.py`, `io_partition.py` and `instrument.py`, with `spec.json`. UNRESOLVED resistor values stay UNRESOLVED (DS-354).
3. Partition and floorplan placement of the SUB parts, with SW201 and SW401 on P carrying the DS-355 exception.
4. The link-family source value, read by `project_boards.interface_family` (the FH12 style and pin order), `connector_packing35.py` and `partition35.py`. That removes the GH headers and harnesses and puts the FH12 mounting pads on AGND.
5. Joint parts, P tabs and the EL reserve cut through `gen_samtec_el_joint.py`, `stack-candidate.json` and `partition-input.json`.
6. K service apertures, the cut-out and the hole set, through `partition-input.json` `boards.K`, with `COLLAR-K-SUP-1` removed.

Between steps, `regen-all.sh` regenerates and the variant chain trees in `.circuit-cache` (`fh12v-`, `eljv-`, `subv-`) are the reference for each step.
