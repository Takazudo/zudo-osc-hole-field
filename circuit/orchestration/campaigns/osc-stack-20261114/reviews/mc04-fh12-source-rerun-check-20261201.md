# MC-04 FH12 source task, stage 3 re-run (DS-287): focused check

- Checked at OSC `51527c93`, on top of `d8dbf49d`. Reference: the stage 3 boards of `19530e4d`.
- Scope: the five items of DS-287, the P `shorting_items` count, and the edit to `verify_cross_board.py`.
- Method: my own scripts on the saved boards and run outputs, a fresh oracle extract of the eight board copies
  (KiCad 10.0.6 through `scripts/kicad/run.sh`), and forced runs in a scratch directory. No tracked file was
  edited except this check. Every board is an unvalidated draft.

## Verdict: all five items pass; the count change is explained by the UUID fix; no full re-review is needed

| Item | Verdict |
| --- | --- |
| 1. No repeated UUID; board row equal to `19530e4d` | pass |
| 2. Three exit paths fail non-zero when forced | pass |
| 3. Removed pass-through fails; unmutated run passes with 26 derived | pass |
| 4. Board-level order check, 62 of 62, without the generator's assumptions | pass |
| 5. Reproducibility term met; default tree byte-identical | pass |
| P `shorting_items` 76 to 77 | explained by the UUID fix; within scope |
| `verify_cross_board.py` defaults | unchanged |

## 1. Pass: no repeated UUID, and the boards equal the reference less UUIDs

| Board | UUID objects | Repeated values | Footprints | FH12 | UUIDs changed |
| --- | --- | --- | --- | --- | --- |
| K | 136,013 | 0 | 3739 | 62 | the 62 FH12 only |
| JL | 37,218 | 0 | 1060 | 10 | the 10 FH12 only |
| JR | 35,215 | 0 | 1004 | 7 | the 7 FH12 only |
| P | 15,900 | 0 | 369 | 42 | the 42 FH12 only |
| EL | 7,841 | 0 | 215 | 0 | none |
| O1, O3, O5 | 121 each | 0 | 2 each | 1 each | the FH12 only |

- **File level.** With the UUID values stripped and the lines sorted, each of the eight board files equals its
  reference copy: 0 differing lines, and the same line count.
- **Extract level.** Every footprint's reference, value, footprint name, pose, face, fields, pads and pad nets
  equal my extract of the `19530e4d` boards. Only the FH12 footprint UUIDs differ.
- **Board row.** Removed sets equal the GH lists (JL 31, JR 30, P 127, EL 6, O1, O3 and O5 2 each; K none
  present). No footprint moved against the unmodified copies. Parity is 0 and `courtyards_overlap` is 0 on all
  eight native reports.

## 2. Pass: the three exit paths return 1

| Forced case | Exit | Recorded stop |
| --- | --- | --- |
| A STOP raised in `variant.py` | 1 | the forced text |
| One board with an ERC error (other steps stubbed) | 1 | "ERC errors on the variant: osc-core: 1" |
| `pin_order_test.py` on a gate copy with two pins swapped | 1 | 61 of 62 |
| `pin_order_test.py` on the recorded gate | 0 | 62 of 62 |

`run_variant.sh` runs under `set -euo pipefail` and no longer has `|| true`, so each case stops the script.
`s3_check.py` returns 1 on a stop or a failed row.

## 3. Pass: the verifier derives the pass-through set

| Case | Result |
| --- | --- |
| Unmutated | passes; declared 26, derived from the netlists 26, expected from the allocation 26 |
| One pass-through removed | fails: undeclared `('P', '/E1/NOT_RISE')` |
| The same, with no expected set given | fails the same way |
| One extra pass-through declared | fails |
| Straight order on one link | fails |

## 4. Pass: the board-level order check is independent of the generator's two assumptions

- `s3_check.py` does not import `pin_order.py`. It takes each cable entry from the connector box to the tail box
  in the link record, and requires the placed pads to show that entry.
- It pairs pads by lateral coordinate on the saved boards and compares their nets.
- My own check on a fresh extract of the re-run boards gives the same: 62 of 62 links, the same net on every
  facing pad pair, pairing n + 1 − p, every entry toward its tail box, 0.000 mm lateral offset.
- The order stays DERIVED on UNSOURCED figures with an ASSUMED cable path.

## 5. Pass: the amended reproducibility term is met

- `run-repro.txt` lists only native DRC reports: seven boards with connectors and the unmodified P copy. No
  board, record, pose or pad file differs, and the two tree hash lists are equal.
- On all 16 reports the two runs agree in parity items, per-type counts and unconnected counts.
- **Switch off.** A default run of `project_boards.main` into a scratch root gives 0 differing generated files
  for the 10 boards, and an equal token report. `git status` is clean. The lock (`297300b0…`) and `link-gate.json`
  (`793b7f19…`) are unchanged. The diff against `66905a32` on the path set is still the one hash line.

## P `shorting_items` 76 to 77 is caused by the UUID values alone

- The P board file equals the reference file line for line once UUID values are stripped. Copper, pads, nets and
  poses are the same. Nothing but the UUID values can cause a different DRC result.
- The old reports show the confusion directly. Many markers name a pad of the wrong FH12, for example a pad of
  `J706201` for a track that lies at `J703201`. The new reports name the pad at the track.
- The change is not one marker. Against the old report, the new one has two markers on pad 1 of `J702801` where
  the old had one, and it lacks one old marker between a track and `U3403` pad 14. KiCad also picks a different
  partner for one +5V track. The net effect is +1.
- Both old runs give the same 76 markers, and both new runs the same 77.
- The executor's "two markers folded into one" is consistent with the `J702801` case. I did not confirm the
  mechanism inside KiCad. The cause is established without it.
- The count is from void copper on a placement candidate. It carries no acceptance term.
- Ruling asked for: this is within the scope of the UUID fix. No pose, net or tracked file outside the study
  changed, apart from the verifier edit below.

## `verify_cross_board.py`: defaults unchanged

- `51527c93` changes only the body of `verify_variant` and adds one optional argument, `expected_pass_throughs`,
  which defaults to `None`.
- `verify`, `export_netlist` and `main`, which the tracked regeneration uses, are untouched by this commit.
- No other tracked file outside the study folder changed between `19530e4d` and `51527c93`.

## NOT RUN

| Check | Reason |
| --- | --- |
| `regen-all.sh --check` | Not to be run in this worktree. The default projection was regenerated to scratch instead. |
| A third stage 3 run | The recorded pair of runs was compared. |
| A clean end-to-end `variant.py` run by me | It rewrites the candidate tree. The recorded run has `stop: null`. |
| The mechanism of the marker count inside KiCad | Not needed for the ruling. |
