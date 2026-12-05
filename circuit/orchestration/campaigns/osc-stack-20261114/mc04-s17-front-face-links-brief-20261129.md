# MC04-S17 brief: front-face K connectors for the six links that stand on the five open ICs, Revision 3

2026-11-29. Issue #367 (MC-04 paper gate). Design authority under DS-03 (Fable design agent at high effort, model
`claude-fable-5-2`). Written at head `253c6c89` of `local/cloud-engineering-20261127`. Status: **Revision 3, pending
admission by the manager; not admitted to run**.

Review applied: `reviews/mc04-s17-brief-review-20261129.md` (`a7795f0a…37649fa5`), ADMIT AFTER FIXES on Revision 1
(`c4a33e82…88de8dc5`). All 13 required findings are applied and the 8 advisories are ruled on. The S path with a
stock opposite-side cable is now inside the study (Ruling F3b); see "Revision 2 changes". The re-check of Revision 2 (`741544fb…bae411c`; review file now `23a16426…bdbbf1ef`)
gave 2 more required findings and 4 advisories; all are applied, see "Revision 3 changes".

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
| P to K gap 17.0 mm | `design/stack/geometry/stack-candidate.json`, `candidate.stack.mated_heights_mm["P/K"]` = 17.0 (the value `links_gate.Ctx.gaps` uses), with `candidate.planes`: P rear face −13.6 mm, K front face −30.6 mm |
| Stock opposite-side 0.5 mm cables at the three sizes of the six links: C31030 (40 circuits, 50 mm), C63129 (26 circuits, 60 mm), C51068 (8 circuits, 50 mm); FH12A (top contact) and dual-contact families are named | `design/stack/connectors/flex-links.json`, st01e matching set (review, point 1). None is in `link-gate-options.json` or the inventory |
| Cable length rule of the Z path: needed = 2 × insertion + a + b + V + (π − 4) R | `link-options.json`, `cable.length_rule` |
| Latch margin 1.0 mm (ASSUMED), exempt packages; compliance limit 1.0 mm/N | `link-gate-options.json`, `latch_rule`, `compliance`; DS-87, DS-88 |
| Tail rule: first 4.0 mm hard, leads under the rest trimmed to 1.0 mm | `link-gate-options.json`, `tail_rule`; DS-61 |
| Review A3 on the front-face connector: boards at most 46 mm apart while the second end is plugged, a lock closed unseen | `reviews/da-03.md`, G1 |

The design authority read these files for this brief and ran nothing; the stock opposite-side cables and the
gap field are the reviewer's readings. Control C5 re-reads every value.

Every value is read at the base snapshot `6e5716e7`, which is what the S12 `World` reads.
`link-gate-options.json` differs between the snapshot (`441c998f…`) and head (`914dd6b1…`, four more slot
holds); no value of C5 differs.

## Rulings

All are provisional until the independent review accepts them.

### Ruling F1: the scope is six links, and the other 56 do not move

The six are P-K-P-L07, L08, L12.02.01.02, L03.01, L13.01.01.02 and L13.01.01.01. Every other link stays at its
base record: place, size, members, riders and conductor order. No signal changes link. L13.01.02.01 does not move.

### Ruling F2: two arms, two cable paths, and no flex arm

- **Arm A: the front connector stays at its record.** Only the K end changes. This is the smallest change: the
  front board's rear face keeps its field.
- **Two paths in each arm.** The U-fold with the same-side cable of the record (Ruling F3), and the S path with
  the stock opposite-side cable of the same size (Ruling F3b). A candidate names its path.
- **Arm B: the front connector moves too.** It runs only for the link or links of an IC that arm A does not
  free at rows level, and it is capped. It keeps size, members and riders. Arm B goes beyond section 1 of the paper,
  which keeps the front-board side of each link; it stays inside the wording of DS-224 and is reported apart.
- **A custom flex is not included.** It is not cheap: it needs a flex design rule and an evidence task for the flex as a part, which
  the paper names and the record lacks, and its one advantage, a shaped tail, has no model in the gate. If both arms are negative for an IC,
  the report says what a shaped tail would have to reach.

### Ruling F3: the U-fold with the same-side cable, an ASSUMED model

The front connector is on the front board's rear face and the K connector on K's front face, so the two face
each other across the gap. The stock cable has its contacts on one side and both connectors are bottom-contact.
The cable must therefore turn over once: it leaves the front connector, folds back in a U and enters the K
connector. Both openings face the link's direction d.

Along d, with m the front connector's opening, V the gap, L the cable length, 4.0 mm insertion at each end:

- S = L − 8.0 − π V / 2 is the straight cable left for the two runs. r1 is the run from the front opening to
  the fold and r2 the run from the fold to the K opening, r1 + r2 = S.
- Each run is at least 4.0 mm (the stiffened length). The K opening is at m + t with t = r1 − r2, so
  r1 = (S + t) / 2, r2 = (S − t) / 2 and |t| ≤ T = S − 8.0.
- S and T are rounded to 4 decimals with the gate's `r4` before any comparison; r1 and r2 are computed from
  the rounded S. G1 fails when |t| > T + 1e-9.
- V is taken as 17.0 mm, the whole gap. That gives the smallest T, so it is the cautious value for G1. It is not
  cautious for the rectangles: the cable length is fixed, so a real fold lower than 17.0 mm leaves π/2 mm more
  straight cable per mm of height, and the real runs are then longer than `front_run` and `KF_run` (by 3.14 mm
  each at V = 13.0) and the fold reaches up to 1.14 mm beyond `loop`. With V = 17.0: S = 15.2965 and T = 7.2965
  for a 50 mm cable; S = 25.2965 and T = 17.2965 for the 60 mm cable. The fold radius is 8.5 mm.
- The report also gives T at V = 13.0 mm (the gap less two 2.0 mm bodies): 13.5796 and 23.5796. No verdict uses
  it. For every U-fold pool candidate the report says whether G2 to G7 also pass with the runs and the
  loop of V = 13.0; S-path rectangles do not depend on V.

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
same connector serves both ends.

### Ruling F3b: the S path with a stock opposite-side cable is studied too

**Decision.** Revision 1 left out the path with no turn-over. That was wrong on the record: stock opposite-side
cables exist at all three sizes (facts table). The owner asked whether the links "can latch on the control
board front face", and a path that needs only stock parts on record belongs to that question. It is included.
It does not change the caps: each link's pool is shared between the two paths.

**Model.** With an opposite-side cable and the same FH12 connectors, the cable does not turn over. It leaves
the front connector toward +d, crosses the gap in an S, and enters a K connector that opens toward −d. This is
the Z path of the record without the slot, so the record's length rule applies with V = 17.0 and R = 2.4:

- needed = 8.0 + x + 17.0 + (π − 4) × 2.4, with x the plan distance between the two openings.
- Each end keeps 4.0 mm stiffened and one bend of 2.4 mm, so x ≥ 12.8. The cable must reach, so
  x ≤ X = L − 25.0 − (π − 4) × 2.4: X = 27.0602 for a 50 mm cable and 37.0602 for the 60 mm cable, rounded with
  `r4`. G1 fails when x < 12.8 − 1e-9 or x > X + 1e-9.
- The cable comes down at the middle: `front_run` covers the first half of x and `KF_run` the second.

| Rectangle | Board, face | Along d | Across d |
| --- | --- | --- | --- |
| `front_connector` | front board, B | m − D to m | field length |
| `front_run` | front board, B | m to m + x / 2 | W |
| `KF_run` | K, F | m + x / 2 to m + x | W |
| `KF_connector` | K, F | m + x to m + x + D | field length |

There is no `loop`; tests that name it skip it. Cable left over when x < X bows in the gap, as DS-61 allows
for the Z path; it is not modelled.

What is ASSUMED, beyond Ruling F3: the S bend itself; two bends at 2.4 mm, a radius taken from a custom flex
and not SOURCED for a stock cable, so this model is weaker than the U-fold's 8.5 mm; the middle descent; and
that the opposite-side cable seats in the same connector. The three cables are not in the options file or the
inventory. A result on this path names a part that would be a new BOM line, and it adopts nothing.

A top-contact or dual-contact connector is outside the study: that is a new connector with no land pattern
or field size in the gate.

### Ruling F4: tests for a front-face place

A candidate is a link with a path and an offset, t for the U-fold or x for the S path (arm A), or a link with a
front opening, a direction, a path and an offset (arm B).
Tests run in this order and stop at the first failure.

| # | Test | Fails when |
| --- | --- | --- |
| G1 | cable window | U-fold: \|t\| > T. S path: x < 12.8 or x > X. Both as Rulings F3 and F3b round them |
| G2 | front board | arm A: `front_run` is not under P (`model.inside(front, front_run, 0.0)`), or its first 4.0 mm meets `model.forbidden(front, 'B', …)`, or the whole run meets `model.forbidden(front, 'B', front_run, tail=True)`, or `placed.hit(front, 'B', front_run)` or `placed.hit(front, 'S', front_run)` hits, where `placed` holds every live link of the scene except the link itself. Arm B: the whole of `links_gate.check_front` with `front_run` as `front_tail`, its first 4.0 mm as `front_tail_first`, and the same `placed` |
| G3 | between the boards | `front_run`, `KF_run`, `KF_connector` or `loop` is hit by `model.between_hit_for`, own members excepted as the gate does; or `loop` is not inside both K and P (margin 0.0); or `loop` meets `model.forbidden(front, 'B', loop, tail=True)` or `model.forbidden('K', 'F', loop, tail=True)` (fixing keep-outs, holes, tabs and kept pairs stand across the gap); or `placed.hit(front, 'B', loop)` or `placed.hit(front, 'S', loop)` hits. On the S path there is no `loop`. Every `loop` clause of this row is applied to `front_run` and again to `KF_run`: inside both K and P at margin 0.0; `model.forbidden(front, 'B', …, tail=True)`; `model.forbidden('K', 'F', …, tail=True)`; `placed.hit(front, 'B', …)` with the link itself left out; `placed.hit(front, 'S', …)`. The cable may cross the gap anywhere between the two openings |
| G4 | K outline and stiffness | `KF_connector` is not inside K less the margin, or `KF_run` is not inside K (margin 0.0), or the compliance reading of `KF_connector` is above 1.0 mm/N or has no node (DS-87) |
| G5 | K front face | `model.forbidden('K', 'F', KF_connector)` hits, or `model.forbidden('K', 'F', KF_run, tail=True)` hits |
| G6 | other links | `KF_connector` or `KF_run` meets `placed.hit('K', 'S', …, web)` (a slot of another link with its web), or `loop` meets `placed.hit('K', 'S', loop)`, or any rectangle of the link meets a rectangle of another front-face link of the scene on the same board and face, `loop` against `loop` included |
| G7 | protected parts | a footprint under `KF_connector`, under `KF_run`, or within the 1.0 mm latch margin of `KF_connector` and not exempt, is protected and not anchored: S12's strict T1 (class N and class S), extended to `KF_run`; or a `KF_` rectangle or the latch margin meets the base-row courtyard, grown 0.35 mm on its face, of an anchored protected footprint (S12's T2, unchanged) |
| G8 | class distance | a member site or rider site of the link is farther from the centre of `KF_connector` than its class distance (40, 45, 55, 55 mm). Distance is `links_gate_part2.rider_distance`'s K term: from the site's `K_xy` (its `xy` when absent) to the centre of `KF_connector`. Arm B applies the same to the centre of `front_connector`. In arm A the record front connector is exempt, as Ruling P8 of the S16 brief exempted the record slot |

Footprints under `KF_connector`, `KF_run` and the latch margin are displaced like those under a rear field, and
the three rectangles are keep-outs for the re-placement on K's front face. The rear rectangles and the slot of
the link are gone from every face. The latch margin and its exempt packages are those of DS-88, applied to the
front face by this ruling. That margin was set for a latch reached from behind; on the front face it is ASSUMED
equal and may be too small (Ruling F6). The gate does not displace footprints under a rear K tail; displacing
under `KF_run` is the stricter choice. New leads to trim under `front_run` are listed, not failed.

`loop` is tested by G3 only. No footprint height is retained, so parts under the loop are listed and not judged.

### Ruling F5: scenes, acceptance and the verdict per IC

- **Direct cover.** For a scene, an IC's cover is cleared when no rectangle of any link (field, tail, slot or
  latch margin on K's rear face) meets its recorded courtyard.
- **Acceptance.** A0 (from the S16 brief, read per IC): the rows-only replay gives ('K', IC) no row. A1 to A4
  and A6 are `s12.check_rows` unchanged: A1 asks that each of the five ICs that has a row keeps its base row.
  A7 to A11 are judged by `s12.overlay_part` with `s.rows` and `s.out` set to the scene, called from the
  study's own judge on the pattern of S16's `judge_replan`, its `TypeError` handling included; the items are
  those of the S12 brief's acceptance table. A5 for a front-face link is: G1 holds (this replaces loop ≥ 0); the
  compliance reading of `KF_connector` is at most 1.0 mm/N, listed above 0.25; G8 holds; new leads to trim under
  `front_run` are listed. The 35 mm slot radius does not apply in arm A and is replaced in arm B by the radius
  of stage 4. Kept scenes are judged lite then full as Ruling Q4 of the S16b brief rules, with its cap of 10
  overlay searches.
- **Per-IC scenes.** Only the link or links of one IC move (two for U1415); the other four ICs' links stay at
  their rear record. A per-IC scene in which another open IC's row changes fails A1; the report names it.
- **Joint scenes.** The links of a set of ICs move together (stage 3).

Verdict per IC, one of:

| Verdict | Meaning |
| --- | --- |
| `FREED AT ROWS LEVEL` | a scene passes A0 for this IC, and A1 to A4 and A6 as `s12.check_rows` reads them, and passes stage 3 full |
| `ROWS PASS, STAGE 3 FAILS` | scenes pass rows; none passes stage 3 full; each failure named |
| `ROWS PASS, STAGE 3 INCOMPLETE (CAP)` | scenes pass rows, none passes stage 3 full, and at least one is `STAGE 3 INCOMPLETE (CAP)` or an unjudged `LITE UNDECIDED` |
| `COVER CLEARED, STILL BLOCKED` | legal places exist and the cover is cleared, but no scene passes rows; the failing rows are named, and whether each is a DS-150 neighbour, a class distance or a front-face part |
| `NO FRONT-FACE PLACE` | no candidate of its link passes G1 to G8 on either path; the tally per test and path is given |

For U1415, `NO FRONT-FACE PLACE` applies when L07 or L08 has no passing candidate or no pair passes G6
together; the tally is given per link. A per-IC verdict other than `FREED AT ROWS LEVEL` carries `(BOUNDED)`
when a pool or replay cap cut its candidates, or when it rests on a link whose arm B census is
`ARM B CENSUS INCOMPLETE (TIME)`. Each `FREED` verdict names its scene as `PER-IC` or `JOINT`, its
arm, and the path of each moved link. A verdict that rests on an S-path candidate says so, with the cable code.

Verdict of the run: `ALL FIVE FREED AT ROWS LEVEL (JOINT)` when one joint scene has A0 for all five and passes
A1 to A4, A6 and stage 3 full. Otherwise `n OF FIVE FREED TOGETHER (JOINT)`, n being the largest number of ICs
with A0 in one joint scene that passes those tests, with the ICs and the scene named, followed by `m MORE FREED
ONLY IN PER-IC SCENES` with the ICs named, and `(BOUNDED)` if a cap was reached for an IC that is not freed. n
is 0 when no joint scene passes.

A negative verdict is a verdict on these two models and these stock parts. It is not a verdict on a top-contact
or dual-contact connector, or on a flex.

### Ruling F6: what is recorded and not tested

- **Blind latching.** A front-face latch is closed with K at most 46 mm from the front board and cannot be
  inspected afterwards (review A3). This is an assembly risk for the owner. The study does not test it.
- **Access order, threading and K removal** for links of two kinds. `NOT RUN`.
- **Coupling (check 4), c6 and checks 2 and 3** for the six links. `NOT RUN`; the conductor order is unchanged
  along the cable.
- **Pin numbering at the K connector.** It now sits on the other face, and on the U-fold it also opens the
  other way, so its pin numbering against the conductors may be mirrored. `NOT RUN`; a matter for the generator
  task.
- **Heights** of parts under the loop and beside the K connector. Not retained anywhere.
- **The latch margin on the front face.** 1.0 mm is ASSUMED equal to the rear value. The latch is closed in a
  17 mm gap, so it may be too small.

### Ruling F7: a fresh pinned run, slices of 30 minutes, and the S16b tripwire

- **Directory.** `scripts/stack/studies/mc04_s17_front_face_links/`, cache `.circuit-cache/mc04-s17/`, durable
  copy `/mnt/project-files/osc-s17-cache/`. No file of the gate, S12, S15, S16 or S16b is edited. The study builds the record of a
  front-face link itself: the base record with `geometry` holding only the F3 or F3b rectangles and `displaced`
  holding `front B`, `K F (field)`, `K F (run)` and `K F (latch)`. It never passes such a record to
  `links_gate.displaced`, `World.scene_links`, `slot_moves.link_rects`, `links.add_placed`, `Arm1.figures`,
  `s12.link_figures` or `s12.judge`, which read the Z-path keys. The only run-time replacement is the class
  `s12.p2.Field`: a subclass, installed at import and so before the fork pool starts, whose `__init__` gives
  the base class the scene without the front-face records and then adds `front_connector` and `front_run` on
  (front, B) and `KF_connector`, `KF_run` and `KF_connector` grown by the latch margin on (K, F). The rows
  replay (`replace_all`) and the stage 3 search (`build_field`) both reach it. Control C2 and mutations M10 and
  M11 hold it to the gate's behaviour.
- **Pins.** Written before arm 0. They cover the study's code and tests, the S12 and S15 files it imports,
  `guard15.py`, the gate modules it imports, every file of `s12.PINNED_CODE`, `s12.input_pins()` verified at the
  snapshot, `flex-links.json` and this brief. The
  brief's hash is read from the file when pins are written; no constant in the code holds it.
- **Slices.** The driver runs detached under `guard15.py` in slices of at most 30 minutes. It ends each slice
  at a checkpoint by itself, and the executor starts the next. A planned continuation is not a resume. A resume
  after a container restart is allowed at most 3 times. Checkpoints are at most 10 minutes apart.
- **Digests.** `finish()` digests no file under `checkpoints/guard/`, no `run.json` and no file a running
  process still writes (DS-220).
- **A STOP ends the run.** Ruling Q5 of the S16b brief applies as written: `stop.json`, the `stop` in
  `run.json`, the durable copy under `/mnt/project-files/osc-s17-cache/stops/`, in place of the S16b path
  that Ruling Q5 names, `ruling.json` with a row ID and the hash, the `decisions.md`
  test, "a tripwire and a record, not a lock". A defect found in the study code after pins is a STOP, the end
  `--check` included. No executor clears a STOP or edits a pinned source. A STOP the executor meets outside the driver,
  the start and end checks included, is reported to the manager at once and recorded in `decisions.md` before
  anything is restarted (DS-218). M14 uses a scratch durable folder, never the real one.
- **Return codes.** Any control that reads a killed process accepts 137 or −9, as erratum 1 of the S16b brief
  rules for K3.
- **Development.** Dry runs only in the scratchpad, before pins, disclosed with their time. Every control runs
  for real at least once before pins; none is stubbed without that being disclosed.

## Procedure

### Arm 0: controls (stop on any failure)

| # | Control | Expected |
| --- | --- | --- |
| C1 | **real**: earlier studies intact | S12 `joint_search.py --check` passes. S16 `replan.py --check` gives rc 0 and `test_s16` passes (34 tests), with S16's cache restored from its durable copy and equal to S16's `bulk-manifest.json`; an absent or different cache fails C1 and no substitute is made. S16b's `--check` is not used: it fails on one digest by a known defect (DS-220) |
| C2 | **real**: the full base replay with the wrapper installed | equal to the base (S12 P8) |
| C3 | detachment and guard | the six clauses of S16b erratum 1, E1 |
| C4 | source pins | verified; a scratch copy with one byte changed is refused |
| C5 | **real**: parameters | gap 17.0; insertion 4.0; stiffened outside 4.0; cable lengths 50, 60, 50, 50 for 40, 26, 14, 8 circuits; field depth 6.1; growth 0.25; latch margin 1.0; compliance limit 1.0; tail rule 4.0; class distances 40, 45, 55, 55; way-2 radius 36.0; bend radius 2.4; the three opposite-side cables with their sizes and lengths (C31030 40 and 50, C63129 26 and 60, C51068 8 and 50). Each value is read from the snapshot files through the `World`'s context, the gap from `ctx.gaps['P/K']`, the opposite-side cables from `flex-links.json`. A difference is STOP 2 |
| C6 | fold arithmetic | S and T as in Ruling F3: 15.2965 and 7.2965; 25.2965 and 17.2965; at V = 13.0, T is 13.5796 and 23.5796. S path as in Ruling F3b: minimum 12.8; X = 27.0602 and 37.0602 |
| C7 | **real**: the base cover | for each of the five ICs the set of link rectangles on its recorded courtyard equals `BASE_ICS`; no other link has a rectangle on any of them |
| C8 | **real**: the six links | their sizes at the base are 40, 40, 8, 26, 8 and 8 circuits (L07, L08, L12.02.01.02, L03.01, L13.01.01.02, L13.01.01.01), each placed, each with front board P |
| C9 | all-stay scene | passes A1 to A11, fails A0 for all five, places no IC and clears no cover |
| C10 | worker determinism, first | run at the start of stage 2, before any pooled replay: the first 12 scenes, or all of them if fewer, are replayed in sequence and again by the pool; equal row digests. These scenes hold front-face links, so a worker without the replaced class fails here. With no scene it is recorded as not applicable, with the reason |

C8's sizes are those of `s12.BASE_LINKS` and of `link-gate.json` at `6e5716e7`; the reviewer read all six there.

### Stages

- **Stage 1, arm A candidates.** For each of the six links, with the other five at their rear record, tests G1
  to G8 on both paths. U-fold: every t = 0.25 k mm, k an integer, with |t| ≤ T: 59 values (−7.25 to +7.25) on
  a 50 mm cable and 139 (−17.25 to +17.25) on the 60 mm cable, 434 candidates in all. S path: every
  x = 0.25 k mm with 12.8 ≤ x ≤ X: 57 values (13.0 to 27.0) on a 50 mm cable and 97 (13.0 to 37.0) on the 60 mm
  cable, 382 in all. Complete, no cap. Per link and path: the tally per test. The pool of a link holds at most
  8 passing candidates: the 4 of lowest cost on each path, and if one path has fewer than 4, more from the
  other. Cost = displaced footprints + 0.25 × the offset (|t| or x − 12.8), ties by path (U first), then offset.
- **Stage 2, arm A per-IC scenes.** For each IC, every pool candidate of its link (for U1415 every pair of L07
  and L08 candidates), one rows-only replay each: at most 8 + 8 + 8 + 8 + 64 = 96.
- **Stage 3, arm A joint scenes.** The links of a set of ICs move and every other link stays at its rear
  record. The first set is every IC whose links all have a pool. If stage 2 gave two or more ICs a rows-level
  pass, the second set is exactly those ICs. A link with no pool never moves. The 200 replays are split evenly
  between the sets that exist. Scenes are ordered by summed cost, then by pool indices in the order L07, L08,
  L12.02.01.02, L03.01, L13.01.01.02, L13.01.01.01. Candidates that passed in stage 2 for their IC come before
  those that did not. G6 is tested again for the scene.
- **Stage 4, arm B.** Only for the links of an IC with no scene, per-IC or joint, that passes A0 for it and A1
  to A4 and A6 in stages 2 and 3. Stage 5 comes later and does not change this. Front openings on the 0.25 mm
  grid within 36 mm of the link's base centre, four directions; t = 1.0 k with |t| ≤ T, and x = 1.0 k with 12.8 ≤ x ≤ X; tests
  G1 to G8. The 36 mm is `ways_out.way_2_radius_mm`, measured from the link's record `centre` to the front
  opening; it is checked in C5. The front screens run once per (opening, direction) and the offsets loop inside:
  the census is about 260 000 openings per link (review, A2). The links that arm B takes, at most six, are
  censused on the 3 workers. The census of one link has a deadline of 8 minutes of wall time, set when it
  starts, on the pattern of `s12.census` (`deadline`, `complete`): openings are taken nearest the centre first
  and the model memo is dropped every 4000 openings. A census that reaches its deadline stops there. The link
  is recorded `ARM B CENSUS INCOMPLETE (TIME)` with the number of openings done, the spots found so far stay in
  its pool, every verdict that rests on it carries `(BOUNDED)`, and the report says that an incomplete census
  is not reproducible. This is a bound, not a STOP. Before pins the census of one link is timed once in the
  scratchpad and the time is disclosed. A spot is one (front opening, direction); its
  candidate is the passing path and offset of lowest cost. Pool: at most 20 spots, lowest cost first. For U1415
  both links take arm B candidates when both lack an arm A rows pass; otherwise the other link keeps its arm A
  pool. G7 includes protected footprints of P under the new `front_connector`. The record's front field, front
  tail and slot are gone from the scene. Per-IC scenes: at most 20 per IC, and 100 for U1415. Then joint scenes
  with the arm A choice for the other links: at most 200. At most 400 replays in all.
- **Stage 5, stage 3 judging.** Every rows-level passer, lite then full, per-IC scenes and joint scenes
  alike, joint first, with the overlay cap.

### Mutations

In `test_s17.py`, written and pinned before the run. STOP 3 applies when a result differs. The synthetic link is
8-way, direction +y, `front_connector` [154.2, 214.5, 163.8, 220.6], so m = 220.6, W = 4.5.

| # | Case | Expected |
| --- | --- | --- |
| M1 | synthetic, 50 mm, t = 0 | r1 = r2 = 7.6482; `front_run` [156.75, 220.6, 161.25, 228.2482]; `KF_connector` [154.2, 214.5, 163.8, 220.6]; `KF_run` equal to `front_run`; `loop` [156.75, 228.2482, 161.25, 236.7482]; G1 passes |
| M2 | synthetic, 50 mm, t = +7.2965 | r1 = 11.2965, r2 = 4.0; `front_run` [156.75, 220.6, 161.25, 231.8965]; `KF_connector` [154.2, 221.7965, 163.8, 227.8965]; `KF_run` [156.75, 227.8965, 161.25, 231.8965]; G1 passes. t = 7.2965 is T after rounding; t = 7.2966 fails G1 |
| M3 | synthetic, 50 mm, t = +7.5 and t = −7.5 | G1 fails for both |
| M4 | synthetic with a 60 mm cable, t = 17.25 and t = 17.5 | G1 passes, then fails |
| M5 | synthetic turned to −y: `front_connector` [171.2, 204.65, 180.8, 210.75], m = 204.65, 50 mm, t = +2.0 | r1 = 8.6482, r2 = 6.6482; `KF_connector` [171.2, 202.65, 180.8, 208.75]; `front_run` [173.75, 196.0018, 178.25, 204.65] |
| M6 | **real**: a `KF_connector` laid on a footprint of K's front face, chosen and pinned in the test | the footprint is listed as displaced under the field, and nothing on K's rear face is |
| M7 | latch margin on the front face | a non-exempt footprint within 1.0 mm of the field and not under it is displaced; an exempt 0603 chip there is not |
| M8 | **real**: a `KF_connector` on a protected part of K's front face that is not anchored | G7 fails and names it |
| M9 | a compliance reading of 1.01 mm/N, and a field with no node | G4 fails for both |
| M10 | wrapper identity | for a scene with no front-face link, `Field.links` built through `replace_all` and through `build_field` with the subclass equals that of the base class |
| M11 | keep-outs of a front-face link, in `Field.links` built through both `replace_all` and `build_field` | none on K's rear face and no slot on any face; `KF_connector`, `KF_run` and the latch margin on K's front face; `front_connector` and `front_run` on the front board |
| M12 | two front-face links whose `KF_connector` rectangles overlap | G6 fails for the scene |
| M13 | class distance | a site 45.01 mm from the centre of `KF_connector` in class ANALOGUE fails G8; at 44.99 mm it passes |
| M14 | the stop tripwire | N10 of the S16b brief, in a scratch durable folder |
| M15 | the killed-process acceptance | N15 of the S16b brief |
| M16 | digests | a file under `checkpoints/guard/` changed after `finish()` leaves `--check` at rc 0; a changed stage checkpoint makes it fail |
| M17 | overlay cap and lite status | N9, N11 and N13 of the S16b brief |
| M18 | one byte of a pinned source changed; one cached file altered, then removed | the driver refuses to start; `--check` fails, then prints `PARTIAL CHECK` |
| M19 | G6, slot | a synthetic other link with slot [158.0, 216.0, 163.5, 217.5] fails G6; with slot [165.0, 216.0, 170.5, 217.5] (1.2 mm from `KF_connector`, inside the 2.0 mm web) fails; with slot [170.0, 216.0, 175.5, 217.5] (6.2 mm) passes |
| M20 | G2 | a synthetic placed front tail [156.0, 226.0, 162.0, 227.0] on (P, B) fails G2 naming it; a synthetic panel pad [158.0, 222.0, 159.0, 223.0] (inside the first 4.0 mm) fails G2; the same pad at [158.0, 226.0, 159.0, 227.0] passes and is listed as a lead to trim |
| M21 | G3 | a synthetic fixing keep-out circle of radius 2.0 mm centred (159.0, 232.5) on (K, F) fails G3 for `loop` [156.75, 228.2482, 161.25, 236.7482]; centred (159.0, 242.0) it passes |
| M22 | G5 | the same circle centred (159.0, 217.5) fails G5 for `KF_connector` |
| M23 | T2 in G7 | a `KF_connector` laid on the base-row courtyard of an anchored protected footprint whose base row is on K's front face, chosen and pinned in the test, fails G7 naming it; if none exists, a synthetic row, and the test says so |
| M24 | A0 | the base rows with the row of ('K', 'U5110') removed: A0 passes for U5110 and fails for the other four; A1 to A4 and A6 pass |
| M25 | verdicts and trigger | synthetic results: an IC with one rows pass in a per-IC scene and none in a joint scene gives `0 OF FIVE FREED TOGETHER (JOINT)`, `1 MORE FREED ONLY IN PER-IC SCENES`, and no stage 4 for it; an IC with no rows pass triggers stage 4; a rows passer left `STAGE 3 INCOMPLETE (CAP)` gives `ROWS PASS, STAGE 3 INCOMPLETE (CAP)` and a `(BOUNDED)` run verdict |
| M26 | S path, synthetic 8-way, 50 mm, x = 13.0 | `front_run` [156.75, 220.6, 161.25, 227.1]; `KF_run` [156.75, 227.1, 161.25, 233.6]; `KF_connector` [154.2, 233.6, 163.8, 239.7]; no `loop`; G1 passes |
| M27 | S path window | 50 mm: x = 12.75 fails, 27.0 passes, 27.25 fails. 60 mm: 37.0 passes, 37.25 fails |
| M28 | S path turned to −y: `front_connector` [171.2, 204.65, 180.8, 210.75], m = 204.65, x = 14.0 | `front_run` [173.75, 197.65, 178.25, 204.65]; `KF_run` [173.75, 190.65, 178.25, 197.65]; `KF_connector` [171.2, 184.55, 180.8, 190.65] |
| M30 | G3 on the S path | the S link of M26 with a synthetic fixing keep-out circle of radius 2.0 mm on (K, F) only, centred (159.0, 223.0), under `front_run` [156.75, 220.6, 161.25, 227.1]: G2 passes and G3 fails naming `front_run`; centred (159.0, 250.0) G3 passes |
| M31 | census deadline | a census started with a deadline already past returns `complete` false with no opening done; the link is `ARM B CENSUS INCOMPLETE (TIME)`, the run verdict carries `(BOUNDED)`, and no STOP is written |
| M29 | pool shared between the paths | 6 passing U candidates and 6 passing S candidates give a pool of 4 and 4; 2 and 9 give 2 and 6; 0 and 3 give 0 and 3 |

M1 to M5, M13 and M26 to M28 are arithmetic on this brief's formulas, with S = 15.2965 and T = 7.2965 after
rounding, as Ruling F3 rules. M6 and M8 need a real footprint: the executor picks
each at development, pins the reference in the test, and the report names it. If K's front face has no
protected part that is not anchored, M8 uses a synthetic one and says so.

## Caps and run bounds

| Cap | Value | Reaching it |
| --- | --- | --- |
| Stage 1 | none: complete | a ceiling instead |
| Arm A pool per link | 8, shared between the two paths (at most 4 each, filled from the other) | a bound when a link has more passing candidates |
| Arm A replays | 96 per-IC and 200 joint | a bound |
| Arm B census per link | 8 minutes | `ARM B CENSUS INCOMPLETE (TIME)`, a bound |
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
| Stage 1 (816 candidates) | 15 min | 2 min |
| Stages 2 and 3 (at most 296 replays) | 45 min | 12 to 27 min |
| Stage 4 (a census of about 260 000 openings per link first, then at most 400 replays) | 60 min | 0 to 52 min: at most 16 min of census (six links, three at a time) and at most 36 min of replays |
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
- per link and path, arm A: the window, the number of candidates, the tally per test G1 to G8, and the pool
  with path, offset, cost and the displaced footprints by rectangle;
- for every verdict that rests on an S-path candidate: the opposite-side cable code, and the sentence that it is
  not in the options file or the inventory and would be a new BOM line;
- for every IC not freed: the sentence that a top-contact or dual-contact connector and a flex were not studied;
- that `replacement_scope` labels a `K F (latch)` entry "under a field" in the row record, as a known label;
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

- **It can claim**, per IC and at rows level: whether a front-face place exists for its link under the models of
  Rulings F3 and F3b, whether the cover is cleared, and what then blocks or does not block the IC.
- **It cannot claim** that a front-face link can be built, plugged, latched or inspected; that either stock cable
  takes its bends; that an opposite-side cable seats in the same connector; anything about a top-contact or
  dual-contact connector; anything about a link that needs another connector or cable; anything electrical; a gate
  replay (A12 `NOT RUN`), c6 or checks 2 to 4; or that anything is validated, qualified or released.
- A kept scene adopts nothing. Adoption is a separate reviewed generator task and an owner decision.

## What the independent reviewer must check

1. That the U-fold of Ruling F3 is the right reading of same-side cable and bottom-contact connectors, and that
   the formulas give the rectangles of M1, M2 and M5. That the S path of Ruling F3b is the right reading of an
   opposite-side cable, that the Z-path length rule may be used for it, and that M26 to M28 follow.
2. That 17.0 mm is the P to K gap in the sense the fold needs, and that taking the whole gap is the cautious
   choice.
3. That G1 to G8 leave out no screen the gate applies to a rear field that also applies on the front face, and
   that applying DS-88 to the front face is sound.
4. That G7 is S12's rule extended to `KF_run` and G8 is S12's rule unchanged, and that the arm A exemption in G8 is no wider than Ruling P8.
5. That the facts table matches the files, C8's sizes above all.
6. That a per-IC verdict cannot be read as a joint one.
7. That arm B is bounded and cannot run for an IC already freed.
8. That Ruling F7 carries every lesson of S16b: the tripwire, the return codes, the digests and the brief pin.
9. That caps, ceilings and replay time agree.

## Decision rows proposed

Not appended. The manager appends them after the review.

| ID | Date | Decision | Decided by | Basis | Reverse by |
| --- | --- | --- | --- | --- | --- |
| DS-225 (proposed) | 2026-11-29 | S17 Rulings F1 and F2: the study moves only the six links that stand on the five open ICs (L07, L08, L12.02.01.02, L03.01, L13.01.01.02, L13.01.01.01) to a K connector on K's front face with no slot, the other 56 links at the S12 base; arm A keeps each front connector at its record, arm B moves the front connector too and runs only for an IC with no rows-level pass in arm A; each arm tries two cable paths; a custom flex is not studied | Design authority (DS-03: Fable agent at high effort), owner notified | `mc04-s17-front-face-links-brief-20261129.md` (Revision 2); `reviews/mc04-s17-brief-review-20261129.md`; DS-224 | Design-authority ruling |
| DS-226 (proposed) | 2026-11-29 | S17 Ruling F3: on the first path a front-face link is modelled as a U-fold of the stock same-side cable across the 17.0 mm P gap, with the K connector facing the front connector at an offset of at most 7.2965 mm (50 mm cable) or 17.2965 mm (60 mm cable) along the link's direction; the model is ASSUMED and no bend radius is SOURCED for the stock cable | Design authority (DS-03: Fable agent at high effort), owner notified | `mc04-s17-front-face-links-brief-20261129.md` (Revision 2); `reviews/mc04-s17-brief-review-20261129.md`; DS-224 | Design-authority ruling; a sourced cable or connector fact |
| DS-227 (proposed) | 2026-11-29 | S17 Rulings F4 to F6: tests G1 to G8 for a front-face place, S12's strict protected-part rule extended to the K run and class distances on the K front face, A0 of the S16 brief read per IC and S12's A1 to A11 on the replay, with A5 restated for a front-face link, a verdict per IC and a run verdict that keeps joint and per-IC results apart, and blind latching recorded as an assembly risk and not tested | Design authority (DS-03: Fable agent at high effort), owner notified | `mc04-s17-front-face-links-brief-20261129.md` (Revision 2); `reviews/mc04-s17-brief-review-20261129.md`; DS-224 | Design-authority ruling |
| DS-228 (proposed) | 2026-11-29 | S17 Ruling F7: a fresh pinned run in its own directory, 30-minute detached slices, the stop.json and ruling.json tripwire of S16b with its durable copy under the S17 cache, the DS-218 instruction for a STOP outside the driver, the K3 acceptance of S16b erratum 1, no guard file in any digest, front-face records built by the study with `s12.p2.Field` as the only run-time replacement, and pins that cover this brief by its file hash | Design authority (DS-03: Fable agent at high effort), owner notified | `mc04-s17-front-face-links-brief-20261129.md` (Revision 2); `reviews/mc04-s17-brief-review-20261129.md`; DS-224 | Design-authority ruling |
| DS-229 (proposed) | 2026-11-29 | S17 Ruling F3b: the S path with a stock opposite-side cable of the same size (C31030, C63129, C51068 on record in `flex-links.json`) is studied beside the U-fold, modelled with the Z-path length rule at V = 17.0 mm and R = 2.4 mm, so that the K connector opens toward the front connector 12.8 to 27.0602 mm away (50 mm cable) or 12.8 to 37.0602 mm (60 mm cable); the pool of 8 per link is shared between the paths, so the caps of 696 replays and 3.5 hours are unchanged; the model is ASSUMED, the cables are not in the options file or the inventory and would be a new BOM line, nothing is adopted, and a top-contact or dual-contact connector stays outside the study | Design authority (DS-03: Fable agent at high effort), owner notified | `mc04-s17-front-face-links-brief-20261129.md` (Revision 2); `reviews/mc04-s17-brief-review-20261129.md`; DS-224 | Design-authority ruling; a sourced cable or connector fact |

## Evidenced, assumed and not established

- **Evidenced:** which rectangles lie on which IC at the S12 base; the parameter values in the facts table.
- **Assumed:** the U-fold model and its 17.0 mm height; the fold radius of the stock cable; the S path model
  and its 2.4 mm bends; the latch margin on
  the front face; that the wrapper can add front-face links without editing the gate (C2, M10 and M11 test it);
  every expected time.
- **Not established:** whether K's front face has room for any of the six fields; whether any IC is freed;
  anything about assembly.

## Revision 2 changes

| Review finding | Change |
| --- | --- |
| 1 (required) | Applied by a different route, justified in Ruling F3b: the S path with the stock opposite-side cables is studied, not excluded. The facts row, the report sentences and the "cannot claim" items are adapted; the verdict stays `NO FRONT-FACE PLACE` because both stock paths are tested, and the text says what it is not a verdict on |
| 2 (required) | Ruling F3: "cautious for G1 only", and the V = 13.0 check of G2 to G7 for pool candidates |
| 3 (required) | Gap read from `stack-candidate.json` at the snapshot; the snapshot note; C5 and the pins extended |
| 4 (required) | Rounding with `r4`, the 1e-9 tolerance, the t grid (434), the note under the mutations, M2's added line |
| 5 (required) | G2, G3, G6 and G7 replaced with the review's text; G3 and G4 also say how they apply to the S path |
| 6 (required) | Ruling F7: study-built records and the `s12.p2.Field` subclass; Ruling F5: the study's own judge and A5 restated; M10 and M11 reworded |
| 7 (required) | A0 and A1 defined once; the per-IC sentence replaced; G8's distance and exemption wording |
| 8 (required) | `ROWS PASS, STAGE 3 INCOMPLETE (CAP)`; the U1415 rule; `(BOUNDED)`; the run verdict; stage 3's sets |
| 9 (required) | Stage 4's trigger and its definitions; the arm B label in Ruling F2 |
| 10 (required) | C1, C8's note, C9 and C10 |
| 11 (required) | M19 to M25 added and M2 extended |
| 12 (required) | The S17 stop folder and the DS-218 instruction |
| 13 (required) | DS-226 and DS-227 corrected; DS-229 added for the S path |
| A1 (advisory) | superseded: the S path is studied with replays, not as a census only |
| A2 (advisory) | accepted: the front screens run once per opening, and the census has its own line in the bounds |
| A3 (advisory) | accepted: the flex sentence is the review's |
| A4 (advisory) | accepted: "S12's strict T1, extended to `KF_run`" |
| A5 (advisory) | accepted: the front-face latch margin is ASSUMED equal and may be too small (Rulings F4 and F6) |
| A6 (advisory) | accepted: A7 to A11 cite the S12 brief's table |
| A7 (advisory) | accepted: the report names the "under a field" label |
| A8 (advisory) | accepted: C10 says its scenes hold front-face links |

Also new with the S path: Ruling F3b, mutations M26 to M29, the shared pool rule in stage 1, and the opposite-side
cables in C5 and the pins. Caps and ceilings are unchanged: 96 + 200 + 400 = 696 replays and 3.5 hours.

## Revision 3 changes

| Re-check finding | Change |
| --- | --- |
| 14 (required) | Ruling F4, row G3: the S-path sentence is the review's clause list; mutation M30 added |
| 15 (required) | Stage 4: the 8-minute census deadline and `ARM B CENSUS INCOMPLETE (TIME)`; a caps row; stage 4 expected 0 to 52 min; one disclosed timing before pins; mutation M31. Ruling F5 names the new `(BOUNDED)` case. "The six links" of the review reads "the links that arm B takes, at most six", since arm B runs only for unfreed ICs |
| B1 (advisory) | accepted: the V = 13.0 check is for U-fold pool candidates |
| B2 (advisory) | accepted: stage 4's offsets are written out |
| B3 (advisory) | accepted: mirrored pin numbering at the K connector is in Ruling F6 as `NOT RUN` |
| B4 (advisory) | accepted: reviewer check 4 says G7 is extended to `KF_run` |

No ruling, cap total, ceiling or decision row text changed. The stage 4 ceiling stays 60 min.

## Revision history

| Revision | Date | Change |
| --- | --- | --- |
| 1 | 2026-11-29 | First draft after the owner's choice of DS-223 option 1 (DS-224) |
| 2 | 2026-11-29 | Review `a7795f0a…37649fa5` applied: 13 required findings and 8 advisories; the S path with stock opposite-side cables added as Ruling F3b |
| 3 | 2026-11-29 | Re-check applied: findings 14 and 15 and advisories B1 to B4. The arm B census has an 8-minute deadline per link that ends as a bound |
