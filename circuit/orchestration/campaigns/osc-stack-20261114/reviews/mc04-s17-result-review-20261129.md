# MC04-S17 result review: ACCEPT AFTER CORRECTIONS

2026-11-29. Independent result reviewer (Fable agent, model `claude-fable-5-2`). Reviewed at head `396f0e9e` of
`local/cloud-engineering-20261127`.

| Item | Value |
| --- | --- |
| Brief | `mc04-s17-front-face-links-brief-20261129.md`, Revision 3, SHA-256 `b3b706255eef96d9eac8f2f7fb388c61e14af2ab065eda62132e528a13c488ef` (re-hashed, equal) |
| Report | `mc04-s17-report-20261129.md` at `396f0e9e` |
| Code and records | `scripts/stack/studies/mc04_s17_front_face_links/` (`28ed1492` code and pins, `396f0e9e` result) |
| Cache | `.circuit-cache/mc04-s17/` and `/mnt/project-files/osc-s17-cache/` |

The verdicts and every count in the report are right. Six passages of the report need a correction; none
changes a verdict. Rows-level evidence on unvalidated drafts; nothing is adopted, check 5 stays NEEDS_DESIGN and
#318 stays HOLD.

## What this review ran: read-only re-checks, no recorded run

All with `/home/user/venv312/bin/python` and `PYTHONDONTWRITEBYTECODE=1`. No file of the repository, the cache
or the durable copy was written except this review. No docker, no KiCad, no commit, no push.

| Re-check | Result |
| --- | --- |
| `pnpm circuit:check` before the review | PASS, return code 0 |
| `s17.py --check` | PASS, return code 0: pins, 35 checkpoint digests, 147 cached files, 3 stage 2 replays |
| My own hashing: 23 pinned files and 10 `s12.PINNED_CODE` files against `pins.json` | 0 differences |
| My own hashing: 147 files of the cache, and of the durable copy, against `bulk-manifest.json` | 0 differences in each; no extra file in the cache; the durable manifest copy is identical |
| My own hashing: the 182 digests of `result.json` | 0 differences |
| Arm A tallies recounted from the 816 cached candidates (`first_fail` per link and path) | equal to the report's table, all 12 rows |
| Arm A census recomputed (`census_a`, six links) | tallies and pools equal |
| Arm A pool rule re-implemented | equal pools for all six links |
| Arm B census recomputed (`census_b`, five links, 3.2 to 7.5 s each, all complete) | tallies and pools equal to the checkpoints |
| Stage 2, 3 and 4 scenes recounted from the 120 cached replay records | equal to the report: 8 rows passers, failing items and the six failing parts with their scene counts |
| The eight U5110 scenes: geometry by my own formulas, raw courtyard overlap, `gtests`, replay, row comparison | see the next section |
| Stage 3 full re-judged (`judge17` with the overlay search on) for `S2-001`, `S2-005`, `S2-008` | A1 to A11 pass, no failing item |

The recomputations call the pinned study functions on a fresh `s12.World`; they write nothing. The geometry,
the courtyard overlap and the row comparison are my own code.

## The U5110 pass is confirmed independently

**The record.** P-K-P-L12.02.01.02 is 8-way, FH12-8S-0.5SH(55) C597995, cable `C29534` 50 mm, direction +y,
front board P, `front_connector` [154.2, 214.5, 163.8, 220.6], so m = 220.6 and the opening is (159.0, 220.6).
Its rear record displaces C5101 and D5107 (slot) and C5117, C5137 and U5110 (K field).

**Geometry.** From m, W = 4.5, field length 9.6, D = 6.1, S = 15.2965:

| Scene | Path, offset | `front_run` y | `KF_connector` y | `KF_run` y | `loop` y | r2 |
| --- | --- | --- | --- | --- | --- | --- |
| `S2-001` | S, x = 13.0 | 220.6 to 227.1 | 233.6 to 239.7 | 227.1 to 233.6 | none | n/a |
| `S2-005` | U, t = 6.5 | 220.6 to 231.4982 | 221.0 to 227.1 | 227.1 to 231.4982 | 231.4982 to 239.9982 | 4.3982 |
| `S2-008` | U, t = 7.25 | 220.6 to 231.8732 | 221.75 to 227.85 | 227.85 to 231.8732 | 231.8732 to 240.3732 | 4.0232 |

My rectangles equal the cached ones for all eight scenes (largest difference 0.00005 mm, the rounding of S).
U5110's recorded courtyard is y 244.02 to 251.42 on K's rear face; no rectangle of the link remains on that face.

**Cables.** `S2-005` to `S2-008` carry `cable: C29534`, which is the cable of the base record of this link. No new
BOM line is named by them. `S2-001` to `S2-004` carry `C51068`, read from `flex-links.json` (8 circuits, 50 mm,
opposite-side); that would be a new BOM line, as the report says.

**G1 to G8.** All eight candidates pass `gtests` again. By raw courtyard overlap on K's front face the `KF_`
rectangles and the latch margin meet only C5215, D5106, C5208, R5201, R5237, RV5204, R5244 and five JST GH
headers (J900267, J900271, J900279, J900283, J900291). None is in the protected set (1734 entries). The GH
headers are absent from the displacement index because the link-era model drops them
(`link-era-replacements.json`, `model`); this is the model of every MC04 study, not a choice of S17. D5106
(SOD-123) and R5244 (0603) are latch-exempt under DS-88.

**Rows.** Each of the eight replays gives the digest on record. Against the base rows, compared row by row:

- removed: K C5101, C5117, C5137, D5107 and U5110, the five parts of the link's rear record;
- new: C5215 (`S2-001`, `S2-002`); C5215 and D5106 (`S2-003`, `S2-004`); C5208, C5215, R5201, R5237 and RV5204
  (`S2-005` to `S2-008`);
- changed: none.

No protected part gains a row, shifts or turns. The only protected part in the difference is U5110 itself, which
loses its row (A0). U5110's cover is empty and the other four ICs keep their base cover. No design, board or gate
file changed between `10d77d97` and `396f0e9e`; `placements.lock.json` is one of the pinned inputs and is equal.

**Stage 3 full.** `checkpoints/stage5/full.json` has 8 judged and 8 passing; my three re-judgements agree. Class
distances of `S2-001`: 9.5 mm of 45 for the member, at most 45.5 of 55 for a rider.

## The verdicts are correct and worded as Ruling F5 rules

- **Run verdict.** No joint scene passes rows, so n = 0 and no scene is named. U5110 is the one IC freed only in
  per-IC scenes. `(BOUNDED)` is due because U5210 is not freed and both its pools were cut. The wording is the
  brief's.
- **U5110, `FREED AT ROWS LEVEL`.** Ruling F5 asks for one scene with A0 for the IC, A1 to A4 and A6, and stage 3
  full. `S2-001` is such a scene. The row names it PER-IC, arm A, S path and `C51068`, as the ruling requires. The
  verdict is justified although the joint scenes fail: the ruling does not ask for a joint scene, and the run
  verdict carries that difference in its own words.
- **The joint failure is U5210's alone.** In all 84 joint scenes (64 of stage 3, 20 of stage 4) the failing rows
  equal those of the per-IC U5210 scene with the same L13.01.01.01 candidate. Moving U5110's link adds no failure.
  The report keeps joint and per-IC results in separate tables and never counts U5110 as jointly freed.
- **U5210, `COVER CLEARED, STILL BLOCKED (BOUNDED)`.** All 112 scenes that move L13.01.01.01 clear the cover and
  give U5210 no row, and all fail A2. R8431, U8411 and R8444 are in the protected set (DS-150); U4507 and U8407
  are not, and both are on K's front face. R8431 is on the front face; U8411 and R8444 are on the rear face. The
  report's table agrees.
- **U1415, U8409, U5209, `NO FRONT-FACE PLACE`.** No candidate of L07, L08, L03.01 or L13.01.01.02 passes G1 to
  G8 on either path in either arm. No `(BOUNDED)` is due: arm A has no cap and each arm B census is complete.

## The three negative verdicts are exhaustive on the brief's grids, not beyond them

Both paths ran in both arms for all four links. Arm A covers every offset of the 0.25 mm grid inside the window.
Arm B covers every opening of the 0.25 mm grid within 36 mm of the record centre, four directions, with
offsets in 1.0 mm steps. Inside those grids and the two ASSUMED models the result is complete. It says nothing
about an opening beyond 36 mm, an offset between arm B's 1.0 mm steps, or another connector, cable or flex.

## What a per-IC free means for the order gate: nothing changes

- Four of the five ICs stay open, so check 5 stays NEEDS_DESIGN and #318 stays HOLD.
- U5110's result is a whole-K scene: 61 links at their record and one moved. It is not weakened by the joint
  failure. It has not been tested together with any remedy for the other four ICs, and must be replayed with one
  before it counts toward the gate.
- It rests on an unadopted link change and on ASSUMED cable models. Adoption is a separate reviewed generator
  task and an owner decision.

## Pins, digests, cache and durable copy are sound

- `pins.json` was written at 06:53:50Z, committed in `28ed1492` at 06:53:55Z, and the driver started at 06:54:14Z.
- The pins cover what Ruling F7 lists; control C4 found no unpinned loaded module. The brief hash is read from the
  file.
- `result.json` digests no guard file, no `run.json`, no log and no C3 file.
- `/mnt/project-files/osc-s17-cache/stops/` does not exist, and `run.json` has `stop: null`.

## Departures from the brief: none that affects a result

- **Rounding of r1 and r2.** The brief's M5 gives r1 = 8.6482 for the exact half-way value 8.64825, where plain
  `r4` on the float gives 8.6483. The executor reports r1 and r2 half-even and keeps `r4` for every rectangle. Both
  M5 figures of the brief hold, the choice was pinned before the run and disclosed, and no test reads r1 or r2.
- **Dry run 1, STOP 4.** It happened before the pins, on scratch paths, and no record reached the real durable
  folder. Ruling F7 allows dry runs before pins. The recorded run ran every control for real.
- **Census size and time.** The brief's "about 260 000 openings" are the report's 260 404 spots (65 101 openings
  in four directions). Each census took under 8 s against the 8-minute deadline.

## Findings

### 1. REQUIRED: the report omits the pool cut of L12.02.01.02 and words the other two cuts ambiguously

`result.json` records three bounds; the report names two and then says no other cap was reached. The brief asks
for every bound reached.

Under "Per-IC verdicts", replace the two bullets with:

> - The arm A pool kept 8 of the 10 passing candidates of L13.01.01.01; 2 were not replayed.
> - The arm B pool kept 20 of its 32 passing spots; 12 were not replayed.

Under "Replays", replace "No pool or replay cap other than the two pool cuts above was reached:" with:

> A third pool cut applies to a freed IC and so adds no `(BOUNDED)`: the arm A pool of L12.02.01.02 kept 8 of its
> 71 passing candidates (50 U-fold, 21 S path); 63 were not replayed. No other pool or replay cap was reached:

### 2. REQUIRED: the "does not need the new part" sentence needs its model caveat beside it

After "That verdict does not need the new part." add:

> It rests on the ASSUMED U-fold of Ruling F3: the fold itself, the 8.5 mm fold radius of the stock cable (no bend
> radius is SOURCED for it) and the same connector at both ends. The four replayed U-fold candidates are the
> lowest-cost ones and lie at the edge of the cable window: r2 is 4.3982, 4.2732, 4.1482 and 4.0232 mm against the
> 4.0 mm minimum, and t = 7.25 is 0.0465 mm inside T. They displace five footprints of K's front face, the trimmer
> RV5204 among them; the S-path scenes displace one or two.

### 3. REQUIRED: the leads to trim are not new

RV1004 and RV904, and RV1101, are the `trim_leads` of the two base records; every pool `front_run` lies inside
the record's front tail. In the table under "New leads to trim and footprints under each loop are listed, not
judged", rename the second column "Leads to trim under `front_run`" and add below the table:

> None of these leads is new: each is already a `trim_leads` entry of the link's base record, and every pool
> `front_run` lies inside the record's front tail.

### 4. REQUIRED: the wall-time heading leaves out the end checks after the driver

The table's 1718.0 s ends with the driver. `s17.py --check` (20.0 s), `regen-all.sh --check` (406.6 s) and
`pnpm circuit:check` (5.0 s) followed. Replace the heading with "Wall time: 35.8 min in all, every stage inside
its ceiling", the "End" row's time with "548.2 s (116.6 s in the driver, 431.6 s of end checks after it)" and
the "Cumulative" row's time with "2149.6 s (driver clock 1208.1 s)".

### 5. REQUIRED: the commits row needs the SHA

Replace "the commit that adds this report" with "`396f0e9e`".

### 6. REQUIRED: say that the joint failure is U5210's alone

Under "Joint scenes failed rows, and per-IC scenes freed only U5110", add to the stage notes:

> - **Joint failures.** In all 84 joint scenes the failing rows equal those of the per-IC U5210 scene with the same
>   L13.01.01.01 candidate. Moving U5110's link adds no failure. U5110's per-IC scenes are whole-K scenes with the
>   other 61 links at their record. They have not been tested with any remedy for the other four ICs.

### 7. ADVISORY: the eight passing scenes are five distinct row results

`S2-001` and `S2-002` share a row digest, as do `S2-003` and `S2-004`, and `S2-005` and `S2-006`. "8 scenes pass"
is true; a note would stop a reader from counting eight independent results.

### 8. ADVISORY: cache size

"147 files (1.8 MB)" is disk usage. The manifest total is 1 397 441 bytes (1.4 MB).

### 9. ADVISORY: the stops folder

"holds no record" is true because the folder does not exist. Say so.

### 10. ADVISORY: dry run 1

Add that its stop record lay only under the scratch `S17_DEV_OUT` paths, and that dry run 2 reused arm 0 records
made before the last code edit. The manager may note the dry-run STOP 4 with the result row in `decisions.md`.

### 11. ADVISORY: the arm B tallies cannot be recounted from the cache

The census keeps tallies and pool candidates only; failing arm B candidates are not stored. I reproduced all five
tallies by recomputation. A later study could keep the per-reason counts as arm A does.

### 12. ADVISORY: `per_ic_detail.U5110.failing_parts` in `result.json`

It lists the six failing parts of the 84 joint scenes under U5110. The report states this correctly; the JSON key
alone could be misread as failures of U5110's own scenes.

### 13. ADVISORY: record the r1 and r2 rounding as a brief erratum

The half-even reporting is the executor's reading of M5. One line by the design authority would close it.

## The report is honest about what was not studied

Present and correctly worded: top-contact and dual-contact connectors and a flex not studied, for the four ICs
not freed; blind latching; access order, threading and K removal; pin numbering possibly mirrored on the front
face and on the U-fold, `NOT RUN`; heights not retained; the front-face latch margin ASSUMED; the 17.0 mm fold
height; the 2.4 mm S-path bends not SOURCED; the opposite-side cable in the same connector ASSUMED; A12, c6 and
checks 2 to 4 `NOT RUN`; `C51068` a new BOM line. The one gap is the U-fold's own ASSUMED items, which finding 2
adds where the report leans on them.

## Overall: ACCEPT AFTER CORRECTIONS

Apply findings 1 to 6 to the report. No re-run and no re-review of the result is needed: no count, scene or
verdict changes. `pnpm circuit:check` after this review: PASS, return code 0.
