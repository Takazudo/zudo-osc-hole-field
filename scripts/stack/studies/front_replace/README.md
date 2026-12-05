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

## DS-274 re-plan fails the round-1 gate on both boards; placer rounds not started

`run_274.sh` (same `FR_RUN` switch) re-plans the area plan under DS-274 with `area_plan_274.py`. The record is
`result-ds274.json` (`result274.py`), and the pictures are `pictures/{JL,JR}-area-plan-ds274.png`. In each picture, a
line joins every start point to its rectangle's centre.

| Gate item | JL | JR |
| --- | --- | --- |
| Pairing (centres 15 mm or overlap) | holds for every function | holds for every planned function |
| Free over need >= 1.05; short side | all | all |
| Every function planned | yes | no: A05 (rear and front) finds no paired fit |
| 1.0 mm channels (at most 2) | 0 | 2: E3 rear and E3 front |
| Median offset <= 15 mm | 35.2 mm, fail | 29.3 mm, fail |
| No offset over 40 mm | 107.9 mm, fail (13 over) | 123.8 mm, fail (9 over) |

- Over 40 mm on JL:
  - X1 rear and front: 104.7 and 107.9 mm
  - X2 rear and front: 61.1 and 42.0 mm
  - O4 rear and front: 50.3 and 59.0 mm
  - O5 rear and front: 42.1 and 58.2 mm
  - F1 rear and front: 41.0 and 48.9 mm
  - H1 front: 42.3 mm
  - M5A front: 44.7 mm
  - M5B front: 41.5 mm
- Over 40 mm on JR:
  - W1 rear and front: 116.8 and 123.8 mm
  - A03 rear and front: 64.3 and 63.8 mm
  - N1 rear and front: 60.0 and 62.3 mm
  - E6 rear: 50.0 mm
  - A06 front: 42.7 mm
  - A02 front: 41.3 mm
- The repair pass kept three swaps on JL (X2/H1 front, B2/B1 rear, B2/B1 front) and none on JR.
- JR E3 was re-planned first and still needs the 1.0 mm channel; it is within the two allowed.

## The rectangles cannot all stand near their start points: alone, they overlap by 2,000 to 4,100 mm² per face

`diag_274.py` sites each rectangle alone, under the same fit rules. Alone, every rectangle lands within 3.4 mm of its
start. Together they cover much more than the usable area, and they overlap:

| Face | Sum of rectangles mm² | Usable mm² | Area under two or more mm² |
| --- | --- | --- | --- |
| JL rear | 16,736.7 | 14,818.2 | 3,912.5 |
| JL front | 9,772.4 | 7,128.0 | 1,995.1 |
| JR rear | 15,647.8 | 10,481.8 | 4,146.9 |
| JR front | 10,277.2 | 5,346.6 | 1,815.8 |

A rectangle has to hold 1.05 x need of usable cells, so it also takes in the unusable cells between them. Separating
the rectangles with 2.0 mm channels then pushes the later ones far from their start points.

## A growth penalty does not rescue the gate

These exploratory runs are not part of the record. They add a cost in mm per unit of growth (the
`FR274_LAMBDA` knob, default 0):

| Penalty | JL median / max mm | JR median / max mm |
| --- | --- | --- |
| 0 (the rule) | 35.2 / 107.9 | 29.3 / 123.8, A05 unplanned |
| 5 | 16.1 / 76.2 | 26.5 / 114.9, A05 and W1 unplanned |
| 15 | 23.0 / 92.4 | 27.2 / 102.3, A03 and A05 unplanned |
| 30 | 25.4 / 120.9 | 35.6 / 115.5, A05 unplanned |

## DS-274 runs are byte-identical, and the DS-271 run still reproduces

- The two DS-274 runs match on all 17 files (`run274` and `run274-b`).
- A DS-271 re-run matches `run` on all 21 files.

## DS-275 territories STOP on both boards: front SOIC-14 ICs have no seat anywhere, and rear ICs cannot all be seated

`run_275.sh` (same `FR_RUN` switch) grows territories with `terr_275.py` under the DS-275 row (brief Revision 4
Method). The record is `result-ds275.json` (`result275.py`), and the pictures are
`pictures/{JL,JR}-territories-ds275.png`. Round 1 is not started.

| Gate item | JL | JR |
| --- | --- | --- |
| Quota (1.05 x need; 1.00 named) | fails: M5A rear 0.84 | fails: M4A rear 0.99 |
| Named at 1.00 x need | F1 rear, O4 rear | A01, A05, E3, M4B rear |
| Every IC seated | fails, see below | fails, see below |
| Pairing (centroids within 15 mm, or overlap) | holds for every function | holds for every function |
| Offsets, reported: median / max | 13.7 / 73.5 mm (4 over 40 mm) | 8.7 / 26.7 mm |

### Front face: no seat anywhere for the SOIC-14 ICs

The front clear area (locked front courtyards grown by 1.0 mm) holds no free 5.75 x 7.5 mm box on either board, checked
on a 0.05 mm grid by `strip_275.py` (`front-strip-{JL,JR}-ds275.json`). These front ICs have 5.86 x 7.4 mm or
5.99 x 7.7 mm courtyards.

- JL, 7 ICs:
  - H2: U204
  - M5A: U8113, U8114
  - M5B: U8213
  - O4: U1418
  - O5: U1518
  - X2: U3405
- JR, 12 ICs:
  - A01: U7106
  - A02: U7206
  - A03: U7306, U7308
  - A04: U7406, U7408
  - A05: U7506, U7507
  - M4A: U8315, U8316
  - M4B: U8415, U8416

### Rear face: ICs not seated in their territories

- JL: F3, H1, M5A, X1, X2. JR: E4, E5, E6, M4A, N1.
- Each of these ICs has seats alone in its territory, but the function's ICs cannot all be seated together. A search
  with 40 candidates per IC and 5,000 nodes fails the same way.
- Each of these territories ran out of unclaimed cells. Under the rule a territory that cannot seat its ICs keeps
  growing, so these functions took cells until none were left. That is why M5A (JL) and M4A (JR) end below 1.00 x need.

### Seat terms are this study's reading of DS-275, stated for review

- A seat is the IC's courtyard box plus a bypass box on its supply-pin side, both inside the territory and on cells
  wholly free of fixed obstacles. Courtyards are rounded outward to whole 0.25 mm cells.
- An IC is legal today when its courtyard and its bypass parts' courtyards of today are inside the territory and
  clear; it then keeps its seat.

## DS-275 runs are byte-identical

The two DS-275 runs match on all 19 files (`run275` and `run275-b`). `strip_275.py` was run once, after the two runs.

## DS-276 seats first: every IC is seated within 40 mm, but 8 bypass parts and JL F2 rear STOP before round 1

`run_276.sh` (same `FR_RUN` switch) runs steps 1 to 10 of the brief's Revision 5 method with `seats_276.py`. The record
is `result-ds276.json` (`result276.py`), and the pictures are `pictures/{JL,JR}-seats-ds276.png`. In each picture, IC
seats are black, bypass poses blue and STOP items red. Round 1 is not started.

**Owner condition not triggered.** Every IC has a legal seat within 40 mm on its own face, so no face change was needed.

| | JL | JR |
| --- | --- | --- |
| ICs kept where they stand | 86 of 104 | 73 of 97 |
| ICs moved: median / max | 18, 15.9 / 25.3 mm | 24, 12.9 / 38.8 mm |
| Kept ICs moved again for bypass room (step 5) | U110, U3304 | U4603, U5204, U7203, U7302, U7303, U7309, U7407 |
| Bypass parts posed | 200 of 208 (M1 at most 2.96 mm) | 186 of 194 (M1 at most 2.90 mm) |
| Functions at 1.00 x need or more | all but F2 rear (0.73) | all |
| Named at 1.00 x need (below 1.05) | 11 | 15 |
| Pairing, reported | 16 of 17 (B2 not) | 15 of 16 (N1 not) |

**Bypass parts with no pose after five seats (step 9).** The bracket lists, for each seat tried, how many poses
within M1 reach are clear of the fixed obstacles and that IC alone.

- JL:
  - U5112 / C5140 [0, 0, 0, 0, 0]
  - U5113 / C5142 [0, 0, 113, 0, 0]
  - U2219 / C2252 [0, 0, 113, 0, 0]
  - U2217 / C2247 [112, 113]: no further seat
- JR:
  - U4647 / C4674 [0, 0, 0, 0, 0]
  - U5203 / C5222 [0, 267, 261, 188, 266]
  - U7302 / C7309 [243, 267, 183, 201, 267]: kept today, then moved
  - U6105 / C6118 [113, 113, 113]: no further seat

A 0 means the seat's supply side faces a fixed obstacle. A non-zero count means other seats and bypass poses took the
room.

**Fills** are need over usable area, Revision 5 obstacles, rear / front:

| Board | Today's faces | After face changes | Patches |
| --- | --- | --- | --- |
| JL | 0.574 / 0.334 | the same | 0.617 / 0.355 |
| JR | 0.718 / 0.483 | the same | 0.788 / 0.511 |

### Terms are this study's reading of Revision 5, stated for review

- A seat must not overlap a seat already taken.
- In step 5, a next seat stands at least 2.0 mm from every seat already tried for that IC. An IC kept today may also
  move.
- Bypass parts follow their IC's face.
- Patch areas are counted as in Revision 4: a 0.5 mm band to other functions and pieces of at least 4 mm².

## DS-276 runs are byte-identical

The two DS-276 runs match on all 23 files (`run276` and `run276-b`).

## DS-277 rounds: JL and JR place every part with no overlap, but both miss the spill limit (JL 77, JR 47; limit 10)

`run_277.sh` (same `FR_RUN` switch) runs `plan_277.py` (seats, bypass, JL F2 remedies, patches), `place_277.py`
(Revision 4 order inside the patches), `boost_277.py` (quota factors for the next plan round), `select_277.py`,
`apply_277.py` (oracle; routing removed), native DRC with parity, `measure_277.py` (acceptance table) and the link
checks. The record is `result-ds277.json` (`result277.py`). Pictures: `pictures/{JL,JR}-plan-ds277.png` (best round's
patches) and `pictures/{JL,JR}-{rear,front}-ds277.png` (the candidate copies). Unvalidated drafts; routing NOT RUN.

**Neither board is a candidate.** Each board's best round is recorded with the miss, for the design authority.

| Item | JL (best: round 3) | JR (best: round 2) |
| --- | --- | --- |
| Placement: unplaced, overlaps (box / DRC), parity, count | 0, 0 / 0, 0, 1,081 unchanged | 0, 0 / 0, 0, 1,027 unchanged |
| Fixed inputs: hashes, fixed parts moved, reserve or zone hits | unchanged, 0, 0 | unchanged, 0, 0 |
| Links on the board | 10 of 10 clear | 7 of 7 clear |
| M1 same face / by via / missed (limit 4) | 204 / 3 / 1 | 189 / 4 / 1 |
| M2 (today) | 38 / 131 = 29.0 % (1): compromise, under 40 % | 58 / 156 = 37.2 % (4): compromise, under 40 % |
| M3, movable (today) | 13 / 55 = 23.6 % (23.6 %) | 8 / 43 = 18.6 % (9.3 %) |
| Fill rear / front (limit 0.95) | 0.556 / 0.361 | 0.715 / 0.486 |
| Same-face spills (limit 10) | **77** (rear 51, front 26): miss | **47** (rear 31, front 16): miss |
| Ratsnest, signals | 24,596.5 mm (-0.7 %) | 24,166.1 mm (+0.4 %) |
| STOP list | none | none |

**All 62 links: 7 fail, all net-only**, within the limit of 7. They are P-K-P-L01.01.02, P-K-P-L01.02.01,
P-K-P-L03.01, P-K-P-L08, JL-P-K-JL-L01, JL-P-K-P-L01.01.01.01 and JL-P-K-P-L01.01.01.02. Inputs are K run 2h, P from DS-270 and the DS-270 re-site record.

**M1 by via.** These are opposite-face poses under the IC, with the rail pad centre within 2.0 mm in plan:

- JL: U2217 / C2247 (0.92 mm), U2217 / C2248 (0.73 mm), U5113 / C5142 (0.03 mm).
- JR: U4647 / C4675 (0.78 mm), U6105 / C6117 and C6118 (0.03 mm), U7302 / C7309 (0.09 mm).
- All of them go to the front, and each has a front-allowed height class.

**M1 carried misses.** Each has no clear pose on either face:

- JL: U2219 / C2251.
- JR: U5203 / C5223.

**Kept ICs moved for their own bypass check.**

- JL: U110, U3304.
- JR: U4603, U5204, U7203, U7308, U7309, U7407.

**JL F2 rear.**

- Round 1: F2 rear was 0.723 after step 7.
  - (i): H1, M5A, O5 and X1 released 15 mm² in total, down to 1.05.
  - (ii): unclaimed cells within 40 mm added 216 mm², bringing F2 to 1.052.
  - (iii) was not needed.
- Round 3 (best round): the boosted quota is 1.54. (ii) reached 0.860, so (iii) moved 23 loose parts to the F2 front area: RB2206, RB2207, RB2210, RB2212, D2201 to D2204, D2227, D2230, D2232, D2235, D2237, D2240, D2242, R2205 to R2208, R2211, R2212, R2215 and R2216.
  - Their height classes are B, C or D. All are front-allowed, and the D and unregistered-C parts carry the adoption gate.
  - F2 rear then reached 1.628, and F2 front 1.775.

**Named compromises below 1.00 × need.**

- JR round 1: A06 front at 0.997. DS-277 (2) names only JL F2.
- JL round 3: F3 rear at 0.894, O5 rear at 0.886, X2 rear at 0.808 and F3 front at 0.989.
- JR round 2: none below 1.00.

**Why spills remain.** Round 1 patches stop at 1.05 × need, and need is already courtyard × 1.05, so a patch has about
10 % slack. The greedy placer fills only about 60 % of the parts inside their patches, which leaves JL with 211 spills and JR with 186.

Rounds 2 and 3 raise the quota of each function that spilled. Patch fill grows from 0.63 to 0.79 (JL rear) and from 0.78 to 0.97 (JR rear). Spills fall to 77 and 47, but round 3 gains almost nothing, because the patches meet their neighbours and the link-zone bars.

### Terms are this study's reading of DS-277 and the brief, stated for review

- A **plan round** is a full re-plan and placement. Rounds 2 and 3 raise a function's stop quota by 2.0 × (spilled or unplaced courtyard area × 1.05) / need. The best round has the fewest unplaced parts, then the fewest spills, then is the earlier round.
- Within a round, the placer makes three passes:
  1. inside the patch;
  2. own, unclaimed or unusable cells within 10 mm of the patch;
  3. anywhere on the face.
- A part placed in pass 2 or 3 outside its patch is a spill.
- Revision 4 order ties go to the larger courtyard, then to the reference.
- The remedies apply to JL F2 rear only. (iii) moves loose parts until the rear reaches its quota.
- Placed courtyards keep 0.02 mm from each other, and 0.005 mm from plan obstacles, because the link check reads the board file's rounding.

## DS-277 runs are byte-identical

- The two DS-277 runs match on all 160 files (`run277` and `run277-b`, both run at the same path).
- Once at the end, runs 2e, 2g and 2h, DS-269 and DS-270 were re-run. They match their earlier folders on 90, 97, 97, 73 and 165 files.

## DS-278 spill distances: 113 of 124 spills are strays, more than 10 mm from their owner

`spill_dist_278.py` post-processes the DS-277 best rounds; no placement was run again. The record is
`result-ds278.json`. For each spill it gives the distance, in plan, from the part's pad to the nearest pad of its owner
on a shared net, measured on the applied candidate. The owner is found by the first of these rules that applies:

1. the IC of a bypass part;
2. an IC of the part's function that shares a signal net;
3. another part of the function that shares a signal net;
4. an IC of the function that shares a supply net.

Every spill has an owner. Two runs of the post-process are byte-identical, and so is a run on `run277-b`.

| Board, face | Spills | Near (≤ 10 mm): count, median / max | Stray (> 10 mm): count, median / max |
| --- | --- | --- | --- |
| JL rear | 51 | 3, 3.6 / 8.9 mm | 48, 30.8 / 112.2 mm |
| JL front | 26 | 6, 3.5 / 7.3 mm | 20, 26.0 / 94.9 mm |
| JR rear | 31 | 1, 0.9 / 0.9 mm | 30, 30.7 / 71.9 mm |
| JR front | 16 | 1, 4.0 / 4.0 mm | 15, 28.1 / 89.7 mm |

Every stray is named in `result-ds278.json` (`faces.*.stray.named`). The farthest are:

- JL: RB1509 (112.2 mm), RB2213 (94.9 mm), RB2113 (92.3 mm), RB2313 (86.5 mm).
- JR: RB4612 (89.7 mm), RB4310 (71.9 mm), D7202 (65.3 mm), RB4510 (65.3 mm).

These distances show real displacement, which is one of DS-278's named review triggers.

**The third pass takes the pose nearest the part's target, not the first free pose, but the target is not always an
owner pad.**

- Candidate poses are sorted by distance to the target. Among the legal poses up to 2.0 mm farther than the nearest
  legal one, the lowest distance + 2.0 × (1 − contact share) wins.
- For bypass and inverting-node parts the target is the owner's pad. For jack-wired parts it is the jack pin. For
  net-sharing parts it is the centroid of the pads already placed on the shared nets, and for the rest it is the
  centroid of the function's ICs.
- So DS-278's condition, "the pose nearest the owner", holds only for the first two groups, and within a 2.0 mm
  allowance. The full statement is in the record's `third_pass` field.

## Named compromises (DS-278)

JL and JR are accepted as candidates with these compromises named. Limits are ASSUMED; nothing is adopted; #318 stays
HOLD; unvalidated draft.

- **Same-face spills:** JL 77, JR 47. The limit of 10 is withdrawn for the patch method; spills are reported by
  distance instead (above).
- **M2:** JL 29 %, JR 37 %, both under 40 %.
- **M3:** JL 23.6 %, JR 18.6 %, both under the 50 % goal.
- **Under 1.00 × need:**
  - JL: F3 rear 0.894, O5 rear 0.886, X2 rear 0.808 and F3 front 0.989.
  - JR: A06 front 0.997.
- **23 F2 parts moved to the front** by DS-277 (2)(iii); they are named in the DS-277 section above.
- **M1 by via:** JL 3, JR 4.

## DS-279 stray repair misses on strays: JL 41 (5 over 40 mm), JR 15 (2 over 40 mm); every other item passes

`run_279.sh` (same `FR_RUN` switch) runs `repair_279.py` on copies of the DS-277 best rounds. There is no re-plan and
no IC moves, and owners come from `result-ds278.json`. The repaired copies are then applied, checked and measured.

- Record: `result-ds279.json` (`result279.py`).
- Pictures:
  - `pictures/{JL,JR}-strays-ds279.png`: moved parts in green; remaining strays in red, each with a line to its owner pad.
  - `pictures/{JL,JR}-{rear,front}-ds279.png`: KiCad renders.

**Neither board passes.** The placement goes on record, and the remaining strays return for hand placement under
DS-279.

| Item | JL | JR |
| --- | --- | --- |
| Strays (limit 15, none over 40 mm) | **41**, max 80.1 mm; **5 over 40 mm**: miss | 15, max 46.1 mm; **2 over 40 mm**: miss |
| Steps used: 1 / 2 / 3 / 4 / left in place | 15 / 10 / 10 / 26 / 50 | 19 / 12 / 2 / 8 / 20 |
| Parts moved | 86 | 48 |
| Placement: unplaced, overlaps (box / DRC), parity, count | 0, 0 / 0, 0, unchanged | 0, 0 / 0, 0, unchanged |
| Fixed inputs; links on the board | unchanged, 0 hits; 10 of 10 clear | unchanged, 0 hits; 7 of 7 clear |
| M1 missed / by via | 1 / 3 | 1 / 4 |
| M2 (DS-277) | 39 / 131 = 29.8 % (38) | 58 / 156 = 37.2 % (58) |
| Ratsnest, signals (DS-277) | 23,492.0 mm (24,596.5) | 23,549.1 mm (24,166.1) |

**All 62 links: 7 fail, all net-only**, the same links as in DS-277.

**Strays over 40 mm:**

- JL: RB2313 at 80.1 mm, RB1509 at 50.5 mm, D3401 at 49.7 mm, D3415 at 45.7 mm and D8131 at 42.3 mm.
- JR: R7328 at 46.1 mm and D5203 at 40.7 mm.

Every remaining stray is named with its distance and owner in the record (`strays_named`).

**Checks on the result:**

- Stray distances re-measured on the oracle extract of each repaired copy agree with the model within 0.0005 mm.
- Parts moved to the opposite face (step 2) have a front-allowed class B, C or D, and each is listed in the record's `log`.

### Terms are this study's reading of DS-279, stated for review

- **Swaps.** A swap must also shorten the stray's own distance, not only the sum of the two distances. Among partners
  that qualify, one that would not end as a stray comes first.
- **Shoves.** A shove is tried on the stray's own face first, then on the opposite face where step 2 allows it.
- **Sweeps.** Sweep 2 covers every part, other than an IC, that is a stray at that point, so swap partners that
  became strays are included.
- **What counts as a stray.** A part is a stray when it lies outside its own patch and more than 10 mm from its
  owner, as in DS-278.

## DS-279 runs are byte-identical

- The two DS-279 runs match on all 88 files (`run279` and `run279-b`, both run at the same path). A second drawing
  of each stray picture is byte-identical.
- Once at the end, these runs were re-run and match their earlier folders:

  | Run | Files matched |
  | --- | --- |
  | 2e | 90 |
  | 2g | 97 |
  | 2h | 97 |
  | DS-269 | 73 |
  | DS-270 | 165 |
  | DS-277 | 160 |

## DS-280 widened repair: JR is a candidate with one hand pose (R7328); JL misses with 29 unanchored strays, 4 over 40 mm

`run_280.sh` (same `FR_RUN` switch) runs `repair_280.py` on copies of the DS-279 repaired placements. No IC moves.
Owners come from `result-ds278.json`. The copies are then applied, checked and measured as in DS-279.

- Record: `result-ds280.json` (`result280.py`).
- Pictures:
  - `pictures/{JL,JR}-strays-ds280.png`: moved parts in green, jack-side parts in blue, and unanchored strays in red,
    each with a line to its owner pad.
  - `pictures/{JL,JR}-{rear,front}-ds280.png`: KiCad renders.

| Item | JL | JR |
| --- | --- | --- |
| Jack-side strays (step 1, left in place) | none | 2 (named below) |
| Strays entering step 2 | 41 | 13 |
| Rules used, both sweeps: 1 / 2 / 3 / 4 / 5 | 6 / 0 / 12 / 8 / 54 | 6 / 0 / 4 / 5 / 12 |
| Parts moved | 49 | 24 |
| Unanchored (limit 10, none over 40 mm) | **29**, max 74.0 mm; **4 over 40 mm**: miss | 6, max 46.1 mm; **1 over 40 mm** |
| Placement: unplaced, overlaps (box / DRC), parity, count | 0, 0 / 0, 0, unchanged | 0, 0 / 0, 0, unchanged |
| Fixed inputs; links on the board | unchanged, 0 hits; 10 of 10 clear | unchanged, 0 hits; 7 of 7 clear |
| M1 missed (limit 4) / by via | 1 (U2219/C2251) / 3 | 1 (U5203/C5223) / 4 |
| M2 (floor) | 39 / 131 = 29.8 % (29 %) | 59 / 156 = 37.8 % (37 %) |
| Ratsnest, signals (DS-277) | 23,252.1 mm (24,596.5) | 23,394.4 mm (24,166.1) |
| Verdict | not a candidate: unanchored count and over 40 mm | candidate; R7328 named for a hand pose |

**All 62 links: 7 fail, all net-only**, the same links as in DS-277 and DS-279.

**Rule 2 (owner moves toward the stray) never succeeded** on either board.

**Jack-side parts (JR only):**

- RB4408 (E4, front): 5.663 mm to a jack pin; 28.055 mm to RB4407.
- R7528 (A05, front): 7.261 mm to a jack pin; 15.142 mm to R7529.

**Unanchored strays:**

- JL, over 40 mm: RB2313 74.0 mm (to RB2312), D3401 49.7 mm (U3405), D3415 45.7 mm (U3404), D8131 42.3 mm (U8116).
- JL, 10 to 40 mm: RB2113 32.6, D2327 32.1, D8117 30.4, RB2308 28.9, D2332 26.4, D8127 25.5, RB2310 23.9, D3408 23.1,
  D8133 21.3, D2340 21.2, D2304 21.0, D8129 20.8, D2233 20.7, D2303 20.1, D2325 19.9, D3302 18.5, D8226 17.1,
  D8225 16.6, D3410 16.4, D3402 16.0, D2342 15.3, D2335 15.1, D8123 13.5, D8236 11.2, DO1503 10.2 mm.
- JR: R7328 46.1 mm (to R7329), D7401 34.1, D5201 30.6, RB4412 24.0, R7428 21.4, R7527 13.9 mm.

JL misses on count as well as on the 40 mm item, so the 3-over-40 mm candidate exception does not apply to it.

**Census (step 3, recorded, not gated):** movable parts over 10 mm from their owner pad and not jack-side, inside
their patch or not.

| Board | Total | ICs | Rear | Front |
| --- | --- | --- | --- | --- |
| JL | 283 | 35 | 169 | 114 |
| JR | 293 | 45 | 182 | 111 |

Each part is listed with its owner and distance in the record (`census_over_10mm_not_jack_side`).

**Checks on the result:** unanchored distances re-measured on the oracle extract agree with the model within
0.0005 mm. Every move is in the record's `log`, with its rule, face and distances before and after.

### Terms are this study's reading of DS-280, stated for review

- **Unanchored.** A DS-279 stray that is still over 10 mm from its owner and is not jack-side. A part moved by rules
  2 to 4 also counts if it ends unanchored and either started anchored or ended farther than it started.
- **Owner move (rule 2).** The owner's own anchor is its owner pad, or a jack pin on its net. Where the owner's owner
  is the stray itself, that counts only when the owner has no jack pin.
- **Shoves and chains.** A shoved or chain part that started over 10 mm from its anchor may end over 10 mm, but no
  farther than it started.
- **Shove faces.** A shove is tried on the stray's own face first, then on the other face where the height class
  allows it.
- **Chain swaps.** A chain covers pair swaps and both directions of a 3-cycle.
- **Passive.** Rule 2 judges a passive owner by its package (0603/0402/0201 or a named R/C/L package), not by its
  reference prefix.

## DS-280 runs are byte-identical

- The two DS-280 runs match on all 90 files (`run280` and `run280-b`, both run at the same path).
- Once at the end, these runs were re-run and match their earlier folders:

  | Run | Files matched |
  | --- | --- |
  | 2e | 90 |
  | 2g | 97 |
  | 2h | 97 |
  | DS-269 | 73 |
  | DS-270 | 165 |
  | DS-277 | 160 |
  | DS-279 | 88 |

## DS-281 hand rule: JL and JR are both candidates; 35 strays remain over 10 mm, none over 40 mm

`run_281.sh` (same `FR_RUN` switch) runs `hand_281.py` on copies of the DS-280 placements. The hand rule is applied
once to each of the 35 DS-280 unanchored parts, farthest first. Each part takes the free pose nearest its owner pad, at
any distance, on either face its height class allows, and moves only when that pose is at least 2.0 mm nearer. Nothing
else moves, and no IC moves. The copies are then applied, checked and measured as in DS-280. `census_281.py` measures
the census without a placement run.

- Record: `result-ds281.json` (`result281.py`).
- Pictures:
  - `pictures/{JL,JR}-strays-ds281.png`: moved parts in green; remaining strays in red, each with a line to its owner pad.
  - `pictures/{JL,JR}-{rear,front}-ds281.png`: KiCad renders.

| Item | JL | JR |
| --- | --- | --- |
| Hand-rule parts / moved | 29 / 8 | 6 / 5 |
| Remaining strays over 10 mm (no limit) / over 40 mm | 29 / 0 (max 32.1 mm) | 6 / 0 (max 31.8 mm) |
| Placement: unplaced, overlaps (box / DRC), parity, count | 0, 0 / 0, 0, unchanged | 0, 0 / 0, 0, unchanged |
| Fixed inputs; links on the board | unchanged, 0 hits; 10 of 10 clear | unchanged, 0 hits; 7 of 7 clear |
| M1 missed (limit 4) / by via | 1 (U2219/C2251) / 3 | 1 (U5203/C5223) / 4 |
| M2 (DS-280) | 39 / 131 = 29.8 % (39) | 59 / 156 = 37.8 % (59) |
| Ratsnest, signals (DS-280) | 23,053.3 mm (23,252.1) | 23,367.2 mm (23,394.4) |
| Verdict | candidate | candidate |

**All 62 links: 7 fail, all net-only**, the same links as in DS-277 to DS-280.

**Moves (distance before to after, face):**

- JL: RB2313 74.0 to 11.0 (rear to front), D3401 49.7 to 15.2 (rear to front), D3415 45.7 to 15.3 (front to rear),
  D8131 42.3 to 24.5 (rear to front), RB2113 32.6 to 16.1 (rear to front), D3408 23.1 to 20.2 (rear to front),
  D3302 18.5 to 13.3 (rear), D8225 16.6 to 13.0 mm (front).
- JR: R7328 46.1 to 27.0 (rear), D7401 34.1 to 31.8 (rear to front), D5201 30.6 to 10.8 (rear to front),
  RB4412 24.0 to 14.7 (front), R7527 13.9 to 10.6 mm (rear).
- RB2313 and RB2113 are class D (RC1210, height ASSUMED) and now sit on the front, so each carries the front adoption
  gate recorded in `heights.json`.
- No part reached 10 mm. The other 21 JL parts and R7428 on JR had no free pose at least 2.0 mm nearer.

**Remaining strays, farthest first.** None is over 40 mm.

- JL: D2327 32.1, D8117 30.4, RB2308 28.9, D2332 26.4, D8127 25.5, D8131 24.5, RB2310 23.9, D8133 21.3, D2340 21.2,
  D2304 21.0, D8129 20.8, D2233 20.7, D3408 20.2, D2303 20.1, D2325 19.9, D8226 17.1, D3410 16.4, RB2113 16.1, D3402 16.0,
  D3415 15.3, D2342 15.3, D3401 15.2, D2335 15.1, D8123 13.5, D3302 13.3, D8225 13.0, D8236 11.2, RB2313 11.0,
  DO1503 10.2 mm.
- JR: D7401 31.8, R7328 27.0, R7428 21.4, RB4412 14.7, D5201 10.8, R7527 10.6 mm.

Each is named with its owner in the record (`remaining_named`). Distances re-measured on the oracle extract agree
with the model within 0.0005 mm.

### By the owner measure the candidates are not looser than today; by an owner-free measure they are about as loose

DS-282 correction (review finding 3): this heading formerly said that today's boards are looser. That holds for the
owner measure below only. The review's owner-free measure takes, for each movable non-IC part, the distance to the
nearest other pad on a shared signal net of four pads or fewer. By that measure the candidates are about as loose as
today's boards: about 25 % (JL) and 24 % (JR) of parts lie over 10 mm, against 19 % on K run 2h.


The census lists parts over 10 mm from their owner pad and not within 10 mm of a jack pin on their net. Today's boards
are the DS-270 baseline extracts; their pads are identical to the DS-277 `extract.json`. The owners are the DS-280
owners on both boards. Counts are given as total (rear / front), with the median and maximum distance in mm.

| Board, class | Today | Candidate |
| --- | --- | --- |
| JL, all | 551 (365 / 186) | 283 (165 / 118) |
| JL, ICs | 81 (49 / 32), median 20.6, max 62.0 | 35 (27 / 8), median 17.0, max 40.3 |
| JL, owner net over 4 pads | 18 (8 / 10), median 21.9, max 50.5 | 18 (7 / 11), median 20.5, max 54.5 |
| JL, other parts | 452 (308 / 144), median 24.2, max 74.2 | 230 (131 / 99), median 19.2, max 74.2 |
| JR, all | 501 (308 / 193) | 293 (180 / 113) |
| JR, ICs | 71 (43 / 28), median 18.8, max 63.1 | 45 (34 / 11), median 14.4, max 57.7 |
| JR, owner net over 4 pads | 7 (3 / 4), median 50.4, max 65.3 | 0 |
| JR, other parts | 423 (262 / 161), median 23.5, max 66.4 | 248 (146 / 102), median 19.4, max 68.4 |

Medians and maxima by face for each class are in the record (`census`).

The DS-280 owners were picked as the nearest part on the DS-277 placement, which favours the candidates. The census was
therefore run again with owners chosen by the same rules on each placement. The pattern does not change:

| Board | Today: total (ICs / net over 4 pads / other) | Candidate: total (ICs / net over 4 pads / other) |
| --- | --- | --- |
| JL | 513 (56 / 14 / 443), other median 23.8 | 278 (30 / 18 / 230), other median 19.2 |
| JR | 472 (58 / 7 / 407), other median 23.1 | 292 (44 / 0 / 248), other median 19.4 |

In the third class, today's boards have 1.6 to 2.0 times as many parts over 10 mm as the candidates, with medians
3.7 to 5.0 mm larger. The fan-out class is small and mixed: with owners picked on each placement, JL has 18
candidate parts against 14 today. On the same placements, M2 today is 1 of 131 on JL and 4 of 156 on JR. This measure
therefore does not show the candidates looser than today.

### Terms are this study's reading of DS-281, stated for review

- **Nearest.** "Nearest" is the distance from a pad on the owner net to the nearest owner pad on that net. The
  search widens in 5 mm rings. On a tie between faces, the part's own face wins.
- **Keeping M1 and M2.** A move must keep every M1 pair and M2 pad the part already met. A run without this check
  gives the same moves on both boards, so the check does not bind.
- **Order.** Parts are taken farthest first, by their DS-280 distance.
- **Remaining strays.** These are the hand-rule parts still over 10 mm from the owner pad and not jack-side. No other
  part moved.
- **Net size.** "Owner net over four pads" counts every pad on that net on the board, including fixed parts and
  jacks. ICs form their own class whatever their net.

## DS-281 runs are byte-identical

- The two DS-281 runs match on all 98 files (`run281` and `run281-b`, both run at the same path).
- Once at the end, these runs were re-run and match their earlier folders:

  | Run | Files matched |
  | --- | --- |
  | 2e | 90 |
  | 2g | 97 |
  | 2h | 97 |
  | DS-269 | 73 |
  | DS-270 | 165 |
  | DS-277 | 160 |
  | DS-279 | 88 |
  | DS-280 | 90 |
- The current stray-picture script still draws the committed DS-279 and DS-280 stray pictures byte for byte.

## DS-282 record corrections: front-face classes recorded (163 and 167 gated), census heading and reproduction note corrected

These corrections follow the independent result review (`mc04-front-replace-result-review-20261130.md`, findings 1, 3
and 7). No placement is run.

**Finding 1: front-face height classes of the DS-281 candidates.** `front-classes-ds282.json` (`front_classes_282.py`)
lists every movable part on the candidate front faces with its class, part number, height and adoption gate. The
source is the DS-277 `heights.json` of each board, read against the oracle extract of `run281`.

| Class | JL front | JR front | Gate |
| --- | --- | --- | --- |
| A | 33 | 24 | none |
| B | 29 | 23 | none |
| C | 120 | 125 | none |
| C, unregistered | 83 | 76 | adoption gate |
| D | 49 | 49 | adoption gate |
| D, identity unbound (R0603) | 31 | 42 | adoption gate |
| Total (today) | 345 (302) | 339 (323) | **163** and **167** gated |

- The gated part numbers are GRM188R71H104KA93D, RC1210FR-07499RL, LM393BIDR, OPA4197IPWR, BAV199,215 (JL only) and
  unbound R0603.
- Parts moved to the front are 46 on JL and 19 on JR. Each is listed in the record (`moved_to_front`).

**Finding 3: census heading.** The DS-281 census heading now names its measure and gives the review's owner-free
figures.

**Finding 7: reproduction outside the recorded path.** The byte-identical claims in this README hold for runs at the
same path. A run in another directory differs only in two ways:

- Run-path strings: nine to eleven files per step carry the run path, and `fixed-inputs.sha256` hashes two
  DS-277 `after.json` files that hold it.
- One relative `fp-lib-table` path: one directory level deeper, it no longer resolves, so DRC adds 199 library
  issues.

The boards themselves are byte-identical.

## DS-282 tidy pass: JL, JR and P stay candidates; M2 rises to 37.4 % and 45.5 % (goal 50 % not met), and movable pairs under 0.20 mm fall by 60 %

`run_282.sh` (same `FR_RUN` switch) runs the pre-routing tidy pass once. It works on copies of the DS-281 JL and JR
candidates and the DS-270 P candidate, under the terms of `mc04-tidy-and-net-allocation-brief-20261130.md`:

- `tidy_282.py` runs on JL and JR: the M2 steps first, then the gap step.
- `tidy_p_282.py` runs the gap step only, on P.
- `gaps_282.py` is the shared gap step.
- No IC moves. The copies are then applied, checked and measured as before. The P copy is applied with
  `apply270.py`, which voids copper that ends on a moved pad.

The record is `result-ds282.json` (`result282.py`). The pictures are `pictures/{JL,JR,P}-{rear,front}-ds282.png`
(KiCad renders).

| Item | JL | JR | P |
| --- | --- | --- | --- |
| M2 met (DS-281) | 49 / 131 = 37.4 % (39) | 71 / 156 = 45.5 % (59) | not applicable |
| Step 1 pads, 5 to 10 mm: moved / tried | 9 / 49 (4 with shoves) | 9 / 41 (6 with shoves) | not run |
| Step 2 pads, within 5 mm on the other face: moved / named | 1 / 8 | 3 / 11 | not run |
| Parts moved; gap nudges | 535; 667 | 531; 657 | 20; 20 |
| Movable pairs under 0.20 mm (smallest) | 1,035 to 412 (0.01 mm) | 987 to 399 (0.01 mm) | 25 to 4 (0.14 mm) |
| Locked front gaps under 0.35 mm (smallest) | 216 to 121 (0.015 mm) | 234 to 124 (0.015 mm) | 0 to 0 |
| Locked rear gaps under 0.20 mm (smallest) | 44 to 29 (0.0 mm) | 44 to 26 (0.0 mm) | 1 to 0 |
| Placement: overlaps (box / DRC), parity, count | 0 / 0, 0, unchanged | 0 / 0, 0, unchanged | 0 / 0, 0, unchanged |
| Fixed inputs and fixed parts; links on the board | unchanged; 10 of 10 clear | unchanged; 7 of 7 clear | unchanged; 42 of 42 clear |
| M1 missed (limit 4) | 1 (U2219/C2251) | 1 (U5203/C5223) | 1 (C122/U102) |
| Ratsnest, signals (DS-277; DS-281) | 23,086.6 mm (24,596.5; 23,053.3) | 23,393.9 mm (24,166.1; 23,367.2) | not gated |
| Verdict | tidied candidate | tidied candidate | tidied candidate |

**All 62 links: 7 fail, all net-only**, the same links as before.

- **Row counts match the review.** Step 1 starts from 49 pads on JL and 41 on JR at 5 to 10 mm. Step 2 starts from
  9 and 14 pads within 5 mm on the other face. These are the review's figures. Each move meets one pad, so M2 rises by
  10 on JL and 12 on JR.
- **Gaps are measured on the oracle extracts.** A gap is the bare courtyard box distance. The smallest movable gap
  stays at 0.01 mm. The 0.015 mm gap to a locked front courtyard is one that no nudge of 0.5 mm or less could open
  without closing another gap or losing M1 or M2. Every remaining pair is listed in the record (`remaining_gaps`).
- **Pads named in step 2** (they stay, not counted as met):
  - JL: R3113, R5175, D5120, R228, D5122, D2226, RB2317 and R3419.
  - JR: D7104, D7506, D7209, D4508, D7111, D7511, D7316, RB4513, D4420, R7232 and C7106.
- **Front faces.** Step 2 moved some parts to their amplifier's face, so the gated front parts are now 162 on JL and
  162 on JR. The earlier counts were 163 and 167.
- **P copper.** The 20 P nudges void 5 more routed tracks. P's copper DRC items (187 clearance, 27 shorting, 140
  unconnected) are voided copper, not results.

### Terms are this study's reading of DS-282, stated for review

- **Nearest pose (step 1).** "Nearest free pose" means the smallest move of the courtyard centre. A pose clear by
  0.20 mm (0.35 mm to locked front courtyards) comes first, then one clear by 0.02 mm as in DS-277. Shoves are tried
  only when both fail.
- **Order.** Step 1 takes the nearest misses first.
- **Step 2.** Step 2 uses the same two clearance tiers and no shove.
- **Which part a nudge moves.** The smaller part by courtyard area moves. When that part is an IC or finds no pose,
  the other part is tried.
- **Gap floor.** A nudge may not lower any other gap of the part below the smaller of its target and its gap before.

## DS-282 tidy runs are byte-identical

- The two DS-282 tidy runs match on all 145 files (`run282` and `run282-b`, both run at the same path).
- Once at the end, these runs were re-run and match their earlier folders:

  | Run | Files matched |
  | --- | --- |
  | 2e | 90 |
  | 2g | 97 |
  | 2h | 97 |
  | DS-269 | 73 |
  | DS-270 | 165 |
  | DS-277 | 160 |
  | DS-279 | 88 |
  | DS-280 | 90 |
  | DS-281 | 98 |
- `front-classes-ds282.json` and `result-ds282.json` are rebuilt byte for byte from the runs.

## NOT RUN

- Routing of the DS-277 candidate copies: all tracks and vias were removed. Unconnected items and copper checks are not results.
- Hand placement: not needed, because no IC is unplaced.
- Via sites for the "M1 by via" pairs: the 2.0 mm rule stays ASSUMED until routing (DS-282).
- Physical part heights: class D and flagged class C heights are not measured.
