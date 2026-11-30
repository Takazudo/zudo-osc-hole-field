# Front-board re-placement, step 0 and the first area plan (DS-271, brief Revision 3)

The brief is `circuit/orchestration/campaigns/osc-stack-20261114/mc04-front-replace-brief-20261130.md`, Revision 3
(DS-273). This study works on copies under `.circuit-cache/front-replace/` and stops before placer round 1.

- Every board here is an unvalidated draft. Nothing is placed or adopted, and #318 stays HOLD.
- No file under `design/`, `boards/` or `footprints/` is written.
- The study is behind a switch that is off by default: `FR_RUN=1 bash run_all.sh [OUT]` (default
  `.circuit-cache/front-replace/run`). Without the switch the script prints that it is off and exits 0.

The record is `result-ds271.json`, made by `result.py`. The pictures are under `pictures/`.

## Step 0 screen passes on both boards; no STOP

Fills are need divided by usable area, for the best split by part. The split is a lower bound, because bypass parts
follow their IC's face; the split by IC block (io-partition `decouples_ref`) is shown beside it.

| Board | Need mm² | Usable rear / front mm² | Best split rear / front | By IC block | Unknown heights to rear | GH headers released | Future-output-protection released |
| --- | --- | --- | --- | --- | --- | --- | --- |
| JL | 12,142.6 | 14,818.2 / 7,128.0 | 0.5532 / 0.5535 | 0.5532 / 0.5535 | 0.5532 / 0.5534 | 0.5096 / 0.5090 | 0.5427 / 0.5420 |
| JR | 11,409.3 | 10,481.8 / 5,346.6 | 0.7207 / 0.7210 | 0.7207 / 0.7210 | 0.7211 / 0.7202 | 0.6502 / 0.6507 | 0.6890 / 0.6886 |

- GH headers released raises usable rear area to 16,707.8 mm² on JL and 12,196.9 mm² on JR. Future-output-protection
  released raises it to 15,254.8 mm² and 11,216.1 mm².
- Board keep-out rule areas are removed from the usable area as a stated addition (KiCad DRC enforces them). Without
  them, usable rear area is 14,827.1 mm² on JL and 10,490.4 mm² on JR; the front is unchanged.

## Usable front area is within 4 % of the re-check's figure

JL front is 7,128.0 mm² against the re-check's 6,877 (+3.6 %), and JR is 5,346.6 against 5,149 (+3.8 %). The re-check
used coarser through-hole pad boxes; this screen grows each pad box by 0.20 mm.

## Height classes are assigned to every movable SMD part; no part is class E

| Class | JL | JR |
| --- | --- | --- |
| A, owner bundle maximum | 55 | 43 |
| B, owner bundle nominal plus tolerance | 75 | 55 |
| C, latch-height evidence, registered | 317 | 333 |
| C, evidence `registered: false` (flagged) | 208 | 194 |
| D, package class, ASSUMED under 3.0 mm | 242 | 223 |
| Total movable SMD parts | 897 | 848 |

- Parts with no MPN are class D and are flagged "identity unbound": 94 on JL and 95 on JR.
- Class D heights are an assumption by package class, with no figure recorded.
- The per-part records are `heights.json` in each board's run folder.

## First area plan is drafted for both boards; one JR function needs a narrowed channel

The plan keeps every part on its face of today. Each function (Block field) and face gets a rectangle that starts at
the function's IC courtyard centroid on that face. It is sized to need plus 5 % and placed by the K `plan_rect` method
with a 2.0 mm channel.

- JL: 34 rectangles, none unplanned. Rear fill today is 0.5823, and front fill is 0.4929.
- JR: 32 rectangles, none unplanned. Rear fill today is 0.7253, and front fill is 0.7121. E3 (rear) fits only with
  a 1.0 mm channel, below the 2 mm minimum. It is marked `narrowed_channel`.
- Rectangle centres land far from some start points:
  - Median offset: 20.9 mm on JL and 35.3 mm on JR.
  - Largest: 113.6 mm on JL (B2 rear) and 120.2 mm on JR (N1 rear).
  - Cause: largest-need-first taking fills the space near many start points. The K method also accepts the first
    growth step that fits anywhere.

  This is for the design authority's check before round 1.

## Today's baselines: M1 met in full, M2 and M3 far below their goals

| Board | M1 | M2 | M3, movable parts | Ratsnest, signals |
| --- | --- | --- | --- | --- |
| JL | 208 / 208 | 1 / 131 | 13 / 55 = 23.6 % | 24,762.9 mm |
| JR | 194 / 194 | 4 / 156 | 4 / 43 = 9.3 % | 24,068.2 mm |

- M3 excludes AGND and each jack's unconnected Tip-normal net; every excluded net is named in `metrics.json`.
- No fixed part qualifies for M3 on either board.

## Two runs are byte-identical

All 21 run files match between `run` and `run-b` (`mc04_k_replace/repro_compare.py`).

## NOT RUN

- Placer rounds: the brief stops before round 1 for the design authority's check of the first area plan.
- DRC and link checks on a candidate: no candidate exists yet.
- Physical part heights: class D and flagged class C heights are not measured.
