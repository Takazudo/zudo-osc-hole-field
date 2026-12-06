# JR fixed-cap relief trial (DS-339 part A)

This is an unvalidated draft study. Every board here is a scratch relief, not a candidate. Nothing is adopted, and #318 stays HOLD.

- Brief: `circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-fixed-cap-relief-and-k-slots-brief-20261206.md`, Revision 1.
- Decision: `decisions.md` row DS-339.
- Start commit: `0b87387d`.
- Scratch folder: `.circuit-cache/jr-relief-cap/`.

## Stopped at A0 for a ruling: the C3 list built from the specification contradicts the assumed classes

C3 can be built from the specification.

- **Source:** `design/reports/master-audit.json` `sensitive_nets`, the families' `sensitive_nets` carried by `scripts/schgen`.
- **What it holds on JR:** 18 nets with members on JR, `CLIP_HALF`, `OUT_INTERNAL` and `RESTORE_NODE` of offset blocks A01 to A06. They give 41 rows; 12 more rows duplicate C2 rows and are listed under C2 only.
- **Contradiction:** the nets hold 35 parts, none of them capacitors. JR carries no timing, hold, OTA bias or reference capacitor. Those nets and parts sit on K, for example `ENV_STORAGE`, `EOC_C` and `HOLD_CAP`.
- **Value:** no owner bundle gives a distance figure. The seven bundles read are listed in `placement-distance-rule.json`. The 5.0 mm cap stays ASSUMED.

DS-339 sends this case back for a ruling. A2 to A7 were not started.

| Class | Rule | Rows | Over cap on the base | Of those, other face |
| --- | --- | --- | --- | --- |
| C1 | bypass capacitor to IC supply pad (M1), 3.0 mm, same face | 194 | 5 | 4 |
| C2 | pads on an op-amp inverting-input net (M2), 5.0 mm, same face | 156 | 85 | 40 |
| C3 | specification sensitive nets on JR, 5.0 mm ASSUMED, same face | 41 | 39 | 23 |

Under DS-339, pairs that are over their cap on the base may not grow. That applies to 129 rows. For C3, 39 of its 41 rows would be frozen, so in practice the class would act as a fixed list.

Unassigned area of JR (board outline minus every instance region of that face):

| Face | Board mm² | Regions mm² | Unassigned mm² | Unassigned, free of courtyards mm² | Pieces |
| --- | --- | --- | --- | --- | --- |
| F.Cu | 19,656.0 | 16,718.6 | 2,937.4 | 770.1 | 2 |
| B.Cu | 19,656.0 | 18,445.2 | 1,210.8 | 1,142.0 | 1 |

Records:

- `placement-distance-rule.json` (rule and rows);
- `a0.json` (counts, over-cap rows, C3 nets and finding, unassigned area);
- `a0_rule.py`.

## A1 passed: with the touch-tolerance fix, R0 still equals level 2 of `1d8e7f4b`

The fix was applied by `apply_changes.py` (source `739e6255`, `scripts-diff.json`). It made 6 edits: 5 are class "defect fix (DS-339)", 1 is class "correctness", and none is "other".

- `touch()` uses one constant, `TOUCH_MM = 1e-4`.
- Every courtyard STRtree query widens its envelope by `TOUCH_MM`: `rb_lib.py` three places, `levels.py` one place.

R0 ran with the old guard (slack 0, other-instance search off, level 1 not run). `a1-compare.json` compares it with the durable `jr-block-relief/` copy:

| Item | Durable | R0 | Equal |
| --- | --- | --- | --- |
| `moves-L2.json` | `40d3a574…` | `40d3a574…` | yes |
| scratch board | `4cd89664…` | `4cd89664…` | yes |
| `levels.json` level 2 section (canonical) | `89b255c4…` | `89b255c4…` | yes |
| `levels.json` board, board SHA-256, grid | equal | equal | yes |
| class 6 proposal | `a7004c88…` | not rerun | NOT RUN |

The class 6 proposal was not rerun because the trial's input board is byte-equal to the durable jr-L2 board (`4cd89664…`), whose trial gave `a7004c88…`. `run_one.sh` uses the same rule: it skips a trial when the board equals an earlier run's board by hash. With that, `compare_r0.py` exits 1, and its first difference is the missing proposal file.

No difference needs tracing to the fix. The fix is meant for gaps of about 2e-14 mm between courtyard envelopes, as seen for R8405/U8402 in R1 and R3 of `jr_relief_guard`, and R0 has none.

The pinned KiCad oracle could not start at R0 step 2 because the Docker daemon was not running. `dockerd` was restarted and only step 2 was rerun; `logs/R0.log` records this. The pinned image is unchanged.

## NOT RUN

| Step | Reason |
| --- | --- |
| A1 class 6 proposal rerun | input board byte-equal to the durable jr-L2 board; see above |
| A2 run C with the new rule | stopped at A0: the C3 contradiction returns for a ruling (DS-339) |
| A3 geometry and native DRC with zones refilled | follows A2 |
| A4 trial classes 1 to 6, unsited pins against 229, QFN pad 15/16 and SOIC pins | follows A2 |
| A5 gate A (at most 150 unsited signal pins) | follows A4 |
| A6 classes 7 to 9 and the swap pass | follows A5 |
| A7 gate B (at most 140 open edges) | follows A6 |
| Loop area, stability, crosstalk, Freerouting, layer changes, hand copper | outside the brief |
| Any order, quote or fabrication file | never |
