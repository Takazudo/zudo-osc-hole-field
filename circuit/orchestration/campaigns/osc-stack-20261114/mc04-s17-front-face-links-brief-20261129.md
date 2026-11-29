# MC04-S17 brief: front-face K connectors for the six links that stand on the five open ICs, Revision 1

2026-11-29. Issue #367 (MC-04 paper gate). Design authority under DS-03 (Fable design agent at high effort, model
`claude-fable-5-2`). Written at head `253c6c89` of `local/cloud-engineering-20261127`. Status: **drafted, pending
independent review; not admitted to run**.

Basis: the owner chose option 1 of DS-223, "Study front-face links for the blockers" (DS-224, 2026-11-29 05:35Z),
on `mc04-stack-alternatives-20261128.md` (`f0e70eff…1db6c0f`).

Study only. Nothing is adopted. No board, schematic, specification, BOM, gate record, options file, generator or
generated file changes. Every board and schematic stays an unvalidated draft, check 5 stays NEEDS_DESIGN and #318
stays HOLD. Panel hardware stays at `design/grid/placements.lock.json` (`297300b0…5b88dbe8`). Nothing is bought,
built, quoted or ordered, and no supplier is contacted.

## The question

Six links have a rectangle on one of the five open ICs on K's rear face. If the K connector of each of those six
sits on K's front face, with no slot, and the other 56 links stay as they are:

1. Does each of the six find a place for its K field on the front face?
2. Is the direct cover then gone from each of the five ICs?
3. Does each IC then stand at its paper pose in a replay that changes no protected part, or do S12's binding
   causes (the protected parts beside each link under DS-150, and L08's class distances) or a crowded front
   face still block it?

The answer is given per IC. It is rows-level geometry. It says nothing electrical and nothing about assembly.

## Facts this brief rests on

| Fact | Source |
| --- | --- |
| The five ICs, their paper poses, recorded courtyards and the link rectangles on each: U1415 (L07 K field and latch margin; L08 K field, K tail and latch margin), U5110 (L12.02.01.02 K field and latch margin), U8409 (L03.01 slot and K tail), U5209 (L13.01.01.02 K field and latch margin), U5210 (L13.01.01.01 K field, K tail and latch margin) | `scripts/stack/studies/mc04_s12_five_ic_joint/s12.py`, `BASE_ICS`; S12 brief, base table |
| The base scene is the S12 `World` at snapshot `6e5716e7` | S12 brief; used by S12, S15, S16 and S16b |
| Sizes and cables: 40-way C26618 50 mm, 26-way C32128 60 mm, 14-way C68390 50 mm, 8-way C29534 50 mm; FH12 horizontal, bottom contact | `design/stack/geometry/links/link-gate-options.json`, `sizes`, `connector` (SOURCED) |
| Cable: same-side contacts; insertion 4.0 mm (DERIVED); straight stiffened length outside 4.0 mm (DERIVED); bend radius 2.4 mm taken from a custom flex, "no minimum bend radius is SOURCED for the stock cable" | `design/stack/geometry/links/link-options.json`, `cable` |
| Field: length 0.5 n + 5.6 mm, depth 6.1 mm, tail width 0.5 (n + 1) mm, growth 0.25 mm | `link-gate-options.json`, `field` |
| P to K gap 17.0 mm | `design/stack/geometry/parameters.json`, `plane_shift_mm.basis` ("P keeps its 17.0 mm gap") |
| Latch margin 1.0 mm (ASSUMED), exempt packages; compliance limit 1.0 mm/N | `link-gate-options.json`, `latch_rule`, `compliance`; DS-87, DS-88 |
| Tail rule: first 4.0 mm hard, leads under the rest trimmed to 1.0 mm | `link-gate-options.json`, `tail_rule`; DS-61 |
| Review A3 on the front-face connector: boards at most 46 mm apart while the second end is plugged, a lock closed unseen | `reviews/da-03.md`, G1 |

The design authority read these files for this brief and ran nothing. Control C5 re-reads every value.

## Rulings

All are provisional until the independent review accepts them.

### Ruling F1: the scope is six links, and the other 56 do not move

The six are P-K-P-L07, L08, L12.02.01.02, L03.01, L13.01.01.02 and L13.01.01.01. Every other link stays at its
base record: place, size, members, riders and conductor order. No signal changes link. L13.01.02.01 does not move.

### Ruling F2: two arms, and no flex arm

- **Arm A: the front connector stays at its record.** Only the K end changes. This is the smallest change: the
  front board's rear face keeps its field.
- **Arm B: the front connector moves too.** It runs only for the link or links of an IC that arm A does not
  free at rows level, and it is capped. It keeps size, members and riders.
- **A custom flex is not included.** It is not cheap: it needs a design rule and part evidence that are not on
  record, and its one advantage, a shaped tail, has no model in the gate. If both arms are negative for an IC,
  the report says what a shaped tail would have to reach.

### Ruling F3: the model of a front-face link is a U-fold, and it is ASSUMED

The front connector is on the front board's rear face and the K connector on K's front face, so the two face
each other across the gap. The stock cable has its contacts on one side and both connectors are bottom-contact.
The cable must therefore turn over once: it leaves the front connector, folds back in a U and enters the K
connector. Both openings face the link's direction d.

Along d, with m the front connector's opening, V the gap, L the cable length, 4.0 mm insertion at each end:

- S = L − 8.0 − π V / 2 is the straight cable left for the two runs. r1 is the run from the front opening to
  the fold and r2 the run from the fold to the K opening, r1 + r2 = S.
- Each run is at least 4.0 mm (the stiffened length). The K opening is at m + t with t = r1 − r2, so
  r1 = (S + t) / 2, r2 = (S − t) / 2 and |t| ≤ T = S − 8.0.
- V is taken as 17.0 mm, the whole gap. That is the smallest window. With V = 17.0: S = 15.2965 and T = 7.2965
  for a 50 mm cable; S = 25.2965 and T = 17.2965 for the 60 mm cable. The fold radius is 8.5 mm.
- The report also gives T at V = 13.0 mm (the gap less two 2.0 mm bodies): 13.5796 and 23.5796. No verdict uses
  it.

Rectangles of a front-face link, with n the size, W = 0.5 (n + 1), D = 6.1 and field length 0.5 n + 5.6:

| Rectangle | Board, face | Along d | Across d |
| --- | --- | --- | --- |
| `front_connector` | front board, B | m − D to m | field length |
| `front_run` | front board, B | m to m + r1 | W |
| `KF_connector` | K, F | m + t − D to m + t | field length |
| `KF_run` | K, F | m + t to m + t + r2 | W |
| `loop` | between the boards | m + r1 to m + r1 + 8.5 | W |

The link has no slot, no K tail and no rectangle on K's rear face. Rounding is the gate's, to 4 decimals.

What is ASSUMED: the U-fold itself, the 17.0 mm fold height, that the stock cable folds at 8.5 mm, and that the
same connector serves both ends. A path with no turn-over needs a top-contact connector or an opposite-side
cable. Neither is in the options file for these sizes, so that path is outside the study and is only named.

### Ruling F4: tests for a front-face place

A candidate is a link with a value of t (arm A), or a link with a front opening, a direction and t (arm B).
Tests run in this order and stop at the first failure.

| # | Test | Fails when |
| --- | --- | --- |
| G1 | fold window | \|t\| > T for the link's cable |
| G2 | front board | arm A: `front_run` fails the tail screens of `links_gate.check_front` (the first 4.0 mm on a pad of panel hardware, or the run on a forbidden area). Arm B: the whole of `check_front` fails for `front_connector` with `front_run` as its tail |
| G3 | between the boards | `front_run`, `KF_run`, `KF_connector` or `loop` is hit by `model.between_hit_for`, own members excepted as the gate does |
| G4 | K outline and stiffness | `KF_connector` is not inside K less the margin, or its compliance reading is above 1.0 mm/N or has no node (DS-87) |
| G5 | K front face | `model.forbidden('K', 'F', KF_connector)` hits, or `model.forbidden('K', 'F', KF_run, tail=True)` hits |
| G6 | other links | `KF_connector` or `KF_run` meets a slot of another link with its web, or a `KF_` rectangle of another front-face link in the same scene |
| G7 | protected parts | a footprint under `KF_connector`, under `KF_run`, or within the 1.0 mm latch margin of `KF_connector` and not exempt, is protected and not anchored: S12's strict T1 (class N and class S), unchanged |
| G8 | class distance | a member site or rider site of the link is farther from the centre of `KF_connector` than its class distance (40, 45, 55, 55 mm). Arm B applies the same to the centre of `front_connector`. In arm A the record front connector is exempt, as Ruling P8 exempted the record |

Footprints under `KF_connector`, `KF_run` and the latch margin are displaced like those under a rear field, and
the three rectangles are keep-outs for the re-placement on K's front face. The rear rectangles and the slot of
the link are gone from every face. The latch margin and its exempt packages are those of DS-88, applied to the
front face by this ruling. New leads to trim under `front_run` are listed, not failed.

`loop` is tested by G3 only. No footprint height is retained, so parts under the loop are listed and not judged.

### Ruling F5: scenes, acceptance and the verdict per IC

- **Direct cover.** For a scene, an IC's cover is cleared when no rectangle of any link (field, tail, slot or
  latch margin on K's rear face) meets its recorded courtyard.
- **Acceptance.** S12's A0 to A4 and A6 on a rows-only replay, as the S16 brief tabulates them, with A0 read
  per IC: the IC has no row and stands at paper. A5 and A7 to A11 are judged by `s12.judge` on kept scenes, lite
  then full as Ruling Q4 of the S16b brief rules, with its cap of 10 overlay searches.
- **Per-IC scenes.** Only the link or links of one IC move (two for U1415); the other four ICs' links stay at
  their rear record. A1 is read for that IC alone.
- **Joint scenes.** All six links move.

Verdict per IC, one of:

| Verdict | Meaning |
| --- | --- |
| `FREED AT ROWS LEVEL` | a scene passes A0 for this IC and A1 to A4 and A6, and passes stage 3 full |
| `ROWS PASS, STAGE 3 FAILS` | scenes pass rows; none passes stage 3 full; each failure named |
| `COVER CLEARED, STILL BLOCKED` | legal places exist and the cover is cleared, but no scene passes rows; the failing rows are named, and whether each is a DS-150 neighbour, a class distance or a front-face part |
| `NO FRONT-FACE PLACE` | no candidate of its link passes G1 to G8; the tally per test is given |

Verdict of the run: `ALL FIVE FREED AT ROWS LEVEL (JOINT)` when one joint scene frees all five and passes stage 3
full; otherwise `n OF FIVE FREED AT ROWS LEVEL` with the ICs named, and `(BOUNDED)` if a cap was reached for
an IC that is not freed. A per-IC result from a per-IC scene is not a joint result, and the report keeps them
apart.

### Ruling F6: what is recorded and not tested

- **Blind latching.** A front-face latch is closed with K at most 46 mm from the front board and cannot be
  inspected afterwards (review A3). This is an assembly risk for the owner. The study does not test it.
- **Access order, threading and K removal** for links of two kinds. `NOT RUN`.
- **Coupling (check 4), c6 and checks 2 and 3** for the six links. `NOT RUN`; the conductor order is unchanged.
- **Heights** of parts under the loop and beside the K connector. Not retained anywhere.

### Ruling F7: a fresh pinned run, slices of 30 minutes, and the S16b tripwire

- **Directory.** `scripts/stack/studies/mc04_s17_front_face_links/`, cache `.circuit-cache/mc04-s17/`, durable
  copy `/mnt/project-files/osc-s17-cache/`. No file of the gate, S12, S15, S16 or S16b is edited. The front-face
  geometry, displaced lists and keep-outs are added by wrapping at run time, and control C2 and mutations M10
  and M11 hold the wrapper to the gate's behaviour.
- **Pins.** Written before arm 0. They cover the study's code and tests, the S12 and S15 files it imports,
  `guard15.py`, the gate modules it imports, the two options files, `parameters.json` and this brief. The
  brief's hash is read from the file when pins are written; no constant in the code holds it.
- **Slices.** The driver runs detached under `guard15.py` in slices of at most 30 minutes. It ends each slice
  at a checkpoint by itself, and the executor starts the next. A planned continuation is not a resume. A resume
  after a container restart is allowed at most 3 times. Checkpoints are at most 10 minutes apart.
- **Digests.** `finish()` digests no file under `checkpoints/guard/`, no `run.json` and no file a running
  process still writes (DS-220).
- **A STOP ends the run.** Ruling Q5 of the S16b brief applies as written: `stop.json`, the `stop` in
  `run.json`, the durable copy under `stops/`, `ruling.json` with a row ID and the hash, the `decisions.md`
  test, "a tripwire and a record, not a lock". A defect found in the study code after pins is a STOP, the end
  `--check` included. No executor clears a STOP or edits a pinned source.
- **Return codes.** Any control that reads a killed process accepts 137 or −9, as erratum 1 of the S16b brief
  rules for K3.
- **Development.** Dry runs only in the scratchpad, before pins, disclosed with their time. Every control runs
  for real at least once before pins; none is stubbed without that being disclosed.

## Procedure

### Arm 0: controls (stop on any failure)

| # | Control | Expected |
| --- | --- | --- |
| C1 | **real**: earlier studies intact | S12 `joint_search.py --check` passes. S16 `replan.py --check` gives rc 0 and `test_s16` passes (34 tests). S16b's `--check` is not used: it fails on one digest by a known defect (DS-220) |
| C2 | **real**: the full base replay with the wrapper installed | equal to the base (S12 P8) |
| C3 | detachment and guard | the six clauses of S16b erratum 1, E1 |
| C4 | source pins | verified; a scratch copy with one byte changed is refused |
| C5 | **real**: parameters | gap 17.0; insertion 4.0; stiffened outside 4.0; cable lengths 50, 60, 50, 50 for 40, 26, 14, 8 circuits; field depth 6.1; growth 0.25; latch margin 1.0; compliance limit 1.0; tail rule 4.0; class distances 40, 45, 55, 55. A difference is STOP 2 |
| C6 | fold arithmetic | S and T as in Ruling F3: 15.2965 and 7.2965; 25.2965 and 17.2965; at V = 13.0, T is 13.5796 and 23.5796 |
| C7 | **real**: the base cover | for each of the five ICs the set of link rectangles on its recorded courtyard equals `BASE_ICS`; no other link has a rectangle on any of them |
| C8 | **real**: the six links | their sizes at the base are 40, 40, 8, 26, 8 and 8 circuits (L07, L08, L12.02.01.02, L03.01, L13.01.01.02, L13.01.01.01), each placed, each with front board P |
| C9 | all-stay scene | passes A1 to A11, places no IC and clears no cover |
| C10 | worker determinism, first | the first 12 scenes are replayed in sequence and again by the pool; equal row digests |

C8's sizes are read from the route costing's table, except L07's, which is read from `link-gate.json` at head.
That file is not the base (it is the returned S10 regeneration), so L07's size is the least sure figure here. If
the base differs, that is STOP 2 and the design authority rules.

### Stages

- **Stage 1, arm A candidates.** For each of the six links, every t from −T to +T in steps of 0.25 mm, tests G1
  to G8, with the other five at their rear record. Complete, no cap. Per link: the tally per test, and the pool:
  the 8 passing candidates of lowest cost, where cost = displaced footprints + 0.25 × |t|, ties by t.
- **Stage 2, arm A per-IC scenes.** For each IC, every pool candidate of its link (for U1415 every pair of L07
  and L08 candidates), one rows-only replay each: at most 8 + 8 + 8 + 8 + 64 = 96.
- **Stage 3, arm A joint scenes.** All six links move. Scenes are ordered by summed cost, then by pool indices
  in the order L07, L08, L12.02.01.02, L03.01, L13.01.01.02, L13.01.01.01. Candidates that passed in stage 2 for
  their IC come before those that did not. At most 200 replays. G6 is tested again for the scene.
- **Stage 4, arm B.** Only for the links of an IC that is not `FREED AT ROWS LEVEL` or `ROWS PASS, STAGE 3 FAILS`
  after stages 2 and 3. Front openings on the 0.25 mm grid within 36 mm of the link's base centre, four
  directions, t in steps of 1.0 mm; tests G1 to G8. Pool: one candidate per spot, at most 20 spots, lowest cost
  first. Per-IC scenes: at most 20 per IC, and 100 for U1415. Then joint scenes with the arm A choice for the
  other links: at most 200. At most 400 replays in all.
- **Stage 5, stage 3 judging.** Every rows-level passer, lite then full, per-IC scenes and joint scenes
  alike, joint first, with the overlay cap.

### Mutations

In `test_s17.py`, written and pinned before the run. STOP 3 applies when a result differs. The synthetic link is
8-way, direction +y, `front_connector` [154.2, 214.5, 163.8, 220.6], so m = 220.6, W = 4.5.

| # | Case | Expected |
| --- | --- | --- |
| M1 | synthetic, 50 mm, t = 0 | r1 = r2 = 7.6482; `front_run` [156.75, 220.6, 161.25, 228.2482]; `KF_connector` [154.2, 214.5, 163.8, 220.6]; `KF_run` equal to `front_run`; `loop` [156.75, 228.2482, 161.25, 236.7482]; G1 passes |
| M2 | synthetic, 50 mm, t = +7.2965 | r1 = 11.2965, r2 = 4.0; `front_run` [156.75, 220.6, 161.25, 231.8965]; `KF_connector` [154.2, 221.7965, 163.8, 227.8965]; `KF_run` [156.75, 227.8965, 161.25, 231.8965]; G1 passes |
| M3 | synthetic, 50 mm, t = +7.5 and t = −7.5 | G1 fails for both |
| M4 | synthetic with a 60 mm cable, t = 17.25 and t = 17.5 | G1 passes, then fails |
| M5 | synthetic turned to −y: `front_connector` [171.2, 204.65, 180.8, 210.75], m = 204.65, 50 mm, t = +2.0 | r1 = 8.6482, r2 = 6.6482; `KF_connector` [171.2, 202.65, 180.8, 208.75]; `front_run` [173.75, 196.0018, 178.25, 204.65] |
| M6 | **real**: a `KF_connector` laid on a footprint of K's front face, chosen and pinned in the test | the footprint is listed as displaced under the field, and nothing on K's rear face is |
| M7 | latch margin on the front face | a non-exempt footprint within 1.0 mm of the field and not under it is displaced; an exempt 0603 chip there is not |
| M8 | **real**: a `KF_connector` on a protected part of K's front face that is not anchored | G7 fails and names it |
| M9 | a compliance reading of 1.01 mm/N, and a field with no node | G4 fails for both |
| M10 | wrapper identity | for a scene with no front-face link, the scene's link list and the re-placement keep-outs with the wrapper equal those without it |
| M11 | keep-outs of a front-face link | none on K's rear face and no slot on any face; `KF_connector`, `KF_run` and the latch margin on K's front face; `front_connector` and `front_run` on the front board |
| M12 | two front-face links whose `KF_connector` rectangles overlap | G6 fails for the scene |
| M13 | class distance | a site 45.01 mm from the centre of `KF_connector` in class ANALOGUE fails G8; at 44.99 mm it passes |
| M14 | the stop tripwire | N10 of the S16b brief, in a scratch durable folder |
| M15 | the killed-process acceptance | N15 of the S16b brief |
| M16 | digests | a file under `checkpoints/guard/` changed after `finish()` leaves `--check` at rc 0; a changed stage checkpoint makes it fail |
| M17 | overlay cap and lite status | N9, N11 and N13 of the S16b brief |
| M18 | one byte of a pinned source changed; one cached file altered, then removed | the driver refuses to start; `--check` fails, then prints `PARTIAL CHECK` |

M1 to M5 and M13 are arithmetic on this brief's formulas, with S = 15.29646 before rounding. M6 and M8 need a real footprint: the executor picks
each at development, pins the reference in the test, and the report names it. If K's front face has no
protected part that is not anchored, M8 uses a synthetic one and says so.

## Caps and run bounds

| Cap | Value | Reaching it |
| --- | --- | --- |
| Stage 1 | none: complete | a ceiling instead |
| Arm A pool per link | 8 | a bound when a link has more passing candidates |
| Arm A replays | 96 per-IC and 200 joint | a bound |
| Arm B pool per link | 20 spots | a bound |
| Arm B replays | 400 | a bound |
| Overlay block searches | 10, checked before each search and kept on disk | `STAGE 3 INCOMPLETE (CAP)`, a bound |
| Worker processes | 3 | never more |
| Slice | 30 minutes | the driver ends the slice at a checkpoint |
| Resumes after a restart | 3 | STOP 6 on a fourth |

| Step | Ceiling | Expected (estimate) |
| --- | --- | --- |
| Start `regen-all.sh` and `pnpm circuit:check` | 15 min | 7 min |
| Arm 0 | 30 min | 15 min |
| Stage 1 | 15 min | 2 min |
| Stages 2 and 3 (at most 296 replays) | 45 min | 12 to 27 min |
| Stage 4 (at most 400 replays, a census first) | 60 min | 0 to 40 min |
| Stage 5 | 30 min | 0 to 10 min |
| End `--check`, tests, C1 again, `regen-all.sh --check`, `pnpm circuit:check` | 15 min | 12 min |
| **Sum** | **210 min** | |

**Wall-time ceiling: 3.5 hours cumulative across slices and resumes. Expected: about 1 to 2 hours.** The
expected times are estimates from S16b: 2.2 s per replay on 3 workers in S16, 4.5 to 5.4 s on one worker in
S16b's development, start checks 363 s, arm 0 771 s.

## Outputs and report

Tracked, in the study directory: code, `test_s17.py`, `README.md`, `pins.json`, `result.json`, small
checkpoints, guard summaries, `bulk-manifest.json`, and `candidates/` for scenes that pass stage 3 full. Not
tracked: candidate tables and replay records, in the cache with the durable copy, under the manifest. The report
is `mc04-s17-report-20261129.md`.

The report gives:

- the verdict of the run, and for each of the five ICs its verdict with the scene it rests on;
- per link, arm A: T, the number of candidates, the tally per test G1 to G8, and the pool with t, cost and the
  displaced footprints by rectangle;
- per IC: whether the direct cover is cleared; every failing row with its part; and for each failing part
  whether it is a protected neighbour under DS-150, a class-distance failure of L08 or L07, or a part of K's
  front face;
- per IC: the members of its own block on K's front face that a `KF_` rectangle displaces (the S9 reading);
- joint scenes apart from per-IC scenes; arm B apart from arm A;
- new leads to trim under `front_run`; footprints under each `loop`, listed and not judged;
- T at V = 13.0 mm, and which G1 failures it would turn into passes;
- every stage 3 lite failure with its figure; every `STAGE 3 INCOMPLETE (CAP)` and `LITE UNDECIDED` scene;
- every bound reached; every dry run; every item that is `NOT RUN`, with its reason;
- the assembly risks of Ruling F6, stated and not assessed.

## STOP conditions

1. A control of arm 0 fails, or the sources differ from the pins.
2. A parameter of C5 or a size of C8 differs from this brief.
3. A mutation result differs.
4. The S12, S16 or gate files change during the run.
5. A stage passes its ceiling.
6. A fourth resume, or the cumulative ceiling.
7. The cache or its durable copy differs from the manifest.
8. A worker count above 3, or a guard watchdog firing.
9. A STOP is final for the run. The executor writes what was found and returns. It does not edit a pinned
   source, write new pins, remove a stop record, write `ruling.json` or start again.
10. A defect found in the study code after the pins, the end `--check` included.

A result that frees no IC is a valid result, not a STOP.

## What the result can and cannot claim

- **It can claim**, per IC and at rows level: whether a front-face place exists for its link under the model of
  Ruling F3, whether the cover is cleared, and what then blocks or does not block the IC.
- **It cannot claim** that a front-face link can be built, plugged, latched or inspected; that the stock cable
  takes the fold; anything about a link that needs another connector or cable; anything electrical; a gate
  replay (A12 `NOT RUN`), c6 or checks 2 to 4; or that anything is validated, qualified or released.
- A kept scene adopts nothing. Adoption is a separate reviewed generator task and an owner decision.

## What the independent reviewer must check

1. That the U-fold of Ruling F3 is the right reading of same-side cable and bottom-contact connectors, and that
   the formulas give the rectangles of M1, M2 and M5.
2. That 17.0 mm is the P to K gap in the sense the fold needs, and that taking the whole gap is the cautious
   choice.
3. That G1 to G8 leave out no screen the gate applies to a rear field that also applies on the front face, and
   that applying DS-88 to the front face is sound.
4. That G7 and G8 are S12's rules unchanged, and that the arm A exemption in G8 is no wider than Ruling P8.
5. That the facts table matches the files, C8's sizes above all.
6. That a per-IC verdict cannot be read as a joint one.
7. That arm B is bounded and cannot run for an IC already freed.
8. That Ruling F7 carries every lesson of S16b: the tripwire, the return codes, the digests and the brief pin.
9. That caps, ceilings and replay time agree.

## Decision rows proposed

Not appended. The manager appends them after the review.

| ID | Date | Decision | Decided by | Basis | Reverse by |
| --- | --- | --- | --- | --- | --- |
| DS-225 (proposed) | 2026-11-29 | S17 Rulings F1 and F2: the study moves only the six links that stand on the five open ICs (L07, L08, L12.02.01.02, L03.01, L13.01.01.02, L13.01.01.01) to a K connector on K's front face with no slot, the other 56 links at the S12 base; arm A keeps each front connector at its record, arm B moves the front connector too and runs only for an IC that arm A does not free; a custom flex is not studied | Design authority (DS-03: Fable agent at high effort), owner notified | `mc04-s17-front-face-links-brief-20261129.md`; DS-224 | Design-authority ruling |
| DS-226 (proposed) | 2026-11-29 | S17 Ruling F3: a front-face link is modelled as a U-fold of the stock same-side cable across the 17.0 mm P gap, with the K connector facing the front connector at an offset of at most 7.2965 mm (50 mm cable) or 17.2965 mm (60 mm cable) along the link's direction; the model is ASSUMED, no bend radius is SOURCED for the stock cable, and a path that needs another connector or cable type is outside the study | Design authority (DS-03: Fable agent at high effort), owner notified | `mc04-s17-front-face-links-brief-20261129.md`; DS-224 | Design-authority ruling; a sourced cable or connector fact |
| DS-227 (proposed) | 2026-11-29 | S17 Rulings F4 to F6: tests G1 to G8 for a front-face place, S12's strict protected-part rule and class distances on the K front face, S12's A0 to A11 on the replay, a verdict per IC, and blind latching recorded as an assembly risk and not tested | Design authority (DS-03: Fable agent at high effort), owner notified | `mc04-s17-front-face-links-brief-20261129.md`; DS-224 | Design-authority ruling |
| DS-228 (proposed) | 2026-11-29 | S17 Ruling F7: a fresh pinned run in its own directory, 30-minute detached slices, the stop.json and ruling.json tripwire of S16b, the K3 acceptance of its erratum 1, no guard file in any digest, and pins that cover this brief by its file hash | Design authority (DS-03: Fable agent at high effort), owner notified | `mc04-s17-front-face-links-brief-20261129.md`; DS-224 | Design-authority ruling |

## Evidenced, assumed and not established

- **Evidenced:** which rectangles lie on which IC at the S12 base; the parameter values in the facts table.
- **Assumed:** the U-fold model and its 17.0 mm height; the fold radius of the stock cable; the latch margin on
  the front face; that the wrapper can add front-face links without editing the gate (C2, M10 and M11 test it);
  every expected time.
- **Not established:** whether K's front face has room for any of the six fields; whether any IC is freed;
  anything about assembly.

## Revision history

| Revision | Date | Change |
| --- | --- | --- |
| 1 | 2026-11-29 | First draft after the owner's choice of DS-223 option 1 (DS-224) |
