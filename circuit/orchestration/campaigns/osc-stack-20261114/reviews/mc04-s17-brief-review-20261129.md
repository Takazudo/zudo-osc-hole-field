# MC04-S17 brief review: ADMIT AFTER FIXES (13 required, 8 advisory)

2026-11-29. Independent review of `mc04-s17-front-face-links-brief-20261129.md`, Revision 1, at head `253c6c89` of
`local/cloud-engineering-20261127`. Reviewer: Fable agent (`claude-fable-5-2`), read-only. Nothing was run except
`pnpm circuit:check` (before and after) and read-only arithmetic and JSON probes, piped to
`/home/user/venv312/bin/python` with no script file kept. No docker, KiCad, replay, commit or push.

The scope, the U-fold geometry, the gap, the six sizes and the caps are right. The brief is not ready to pin as
written: one expected value (M2) fails under the brief's own unrounded figure, the wrapper cannot do what the brief
says through `s12.judge`, four screens that the gate applies are left out, stage 4's trigger refers to verdicts that
exist only after stage 5, and the sentence that excludes a path with no turn-over is contradicted by the retained
record. Every required finding is a text change to the brief. No ruling is overturned.

## The brief file is the one named: SHA-256 confirmed

`c4a33e82825bffb276da82d8884d0567fafe442e52e0fb18f91863d688de8dc5`, 361 lines. The paper is
`f0e70eff…1db6c0f` and `design/grid/placements.lock.json` is `297300b0…5b88dbe8`, both as the brief cites, and
the lock is byte-equal at head and at the base snapshot `6e5716e7`.

## Point 1: the U-fold geometry and its figures are right; a path with no turn-over has stock parts on record for all three sizes

- **The turn-over is right.** Front connector on P's rear face: the contact face of the cable looks at P. K
  connector on K's front face, bottom contact: the contact face must look at K. A same-side cable shows the same
  face at both ends, so the face must turn over once. In a U lying on its side the outer surface looks at P on the
  upper arm and at K on the lower arm, so one U does it, and both openings face +d. The existing Z path agrees
  with this reading: there both contact faces look toward the front (DA-03 G3).
- **Recomputed.** S = L − 8.0 − πV/2. V = 17.0: S = 15.296462 and T = 7.296462 (50 mm); S = 25.296462 and
  T = 17.296462 (60 mm, L03.01 only). V = 13.0: T = 13.579648 and 23.579648. Rounded to 4 decimals these are the
  brief's 15.2965, 7.2965, 25.2965, 17.2965, 13.5796 and 23.5796. The rectangle table follows from the formulas.
- **A path that avoids the turn-over is on record.** `design/stack/connectors/flex-links.json` (st01e matching
  set, the same captures that source the same-side cables) lists stock 0.5 mm opposite-side cables at exactly the
  three sizes of the six links: C31030 (40 circuits, 50 mm, stock 136, drawing A771 retained), C63129 (26
  circuits, 60 mm, stock 493) and C51068 (8 circuits, 50 mm, stock 107). The same file's `contact_sides` entry
  says a Z or U path "is a geometry ruling", and names FH12A as the top-contact type and dual-contact parts
  (XUNPU FPC-05FB at 40 circuits, C2856837). With an opposite-side cable and the same FH12 connectors the cable
  runs as an S across the gap and the K connector opens toward −d, some 13 to 37 mm beyond the front opening
  (reviewer's estimate, not a model). That place set does not overlap the U-fold's ±7.3 mm window. The brief's
  sentence "Neither is in the options file for these sizes" is true of `link-gate-options.json` and hides this
  (finding 1).

## Point 2: 17.0 mm is the P rear face to K front face distance, and all six links cross it; taking the whole gap is cautious for G1 only

`design/stack/geometry/stack-candidate.json`, `candidate.planes`: P rear face z = −13.6 mm, K front face
z = −30.6 mm, difference 17.0 mm; `candidate.stack.mated_heights_mm["P/K"]` = 17.0, equal at head and at
`6e5716e7`. This is the value the gate uses (`links_gate.Ctx.gaps`), and the recorded `cable_needed_mm` of L07
(37.3398) reproduces with 17.0 + 1.6. The gaps today are 13.0 (O1, O3, O5), 17.0 (P) and 19.0 (JL, JR); DS-13's
12.8 and 18.8 were replaced by DA-02 E10. All six links have front board P in the base record, so all six cross
the 17.0 mm gap. `parameters.json` holds the figure only in a prose `basis` string (finding 3). The whole gap
gives the smallest T, but for a fixed cable a smaller real fold leaves more straight cable, so the real runs are
longer than the modelled rectangles (finding 2).

## Point 3: the six sizes at the S12 base are 40, 40, 8, 26, 8 and 8, L07 included

Read from `link-gate.json` at `6e5716e7` and from `s12.BASE_LINKS`: L07 FH12-N40 on C26618 50 mm; L08 FH12-N40 on
C26618 50 mm; L12.02.01.02 FH12-N8 on C29534 50 mm; L03.01 FH12-N26 on C32128 60 mm; L13.01.01.02 and
L13.01.01.01 FH12-N8 on C29534 50 mm. All six are placed with front board P; the base has 72 records and 62 live
links, so 56 others. L07 is not "the least sure figure": `s12.base_tables` already checks it against the base
(finding 10).

## Point 4: the replay can be wrapped without editing a pinned file, but only through one class and with the study's own records and judge

Read in `links_gate_part2.py`, `links_gate.py`, `slot_moves.py`, `replacement.py` and `s12.py`:

- **Keep-outs.** `links_gate_part2.Field.__init__` reads `front_connector`, `front_tail`, `slot`, `K_connector`
  and `K_tail` of every live placed record and puts them on fixed faces. `replace_all` and
  `replacement.py`'s `build_field` both look the class up as a module attribute at call time. So one subclass,
  assigned to `s12.p2.Field` before any replay and before the fork pool starts, serves the rows replay and the
  stage 3 overlay search. Its `__init__` hands the base class the scene without the front-face records and then
  adds the front-face rectangles to `self.links`.
- **Displaced lists.** `replacement_scope` and `displaced_set` read only the record's `displaced` dictionary and
  send every key other than `front B` to K. A record the study builds itself, with its own `displaced` lists,
  needs no patch there.
- **What cannot be used.** `links_gate.displaced`, `s12.World.scene_links`, `slot_moves.link_rects`,
  `links.add_placed` and `Arm1.figures` (so `s12.link_figures` and `s12.judge`) index the Z-path keys and would
  raise `KeyError`, or keep the rear rectangles if the move were marked `stay`. The brief's "judged by
  `s12.judge`" cannot work for a front-face link. S16's `judge_replan` shows the pattern that does:
  `s12.check_rows`, then `s12.overlay_part` with `s.rows` and `s.out` set (finding 6).

## Point 5: the A0 to A11 reference is not unambiguous

A0 is an item of the S16 brief, not of S12, and that table only names A5 and A7 to A11. "A1 is read for that IC
alone" has no fixed meaning: for a placed IC, A1 is empty once A0 holds, and S12's A1 also asks that every other
open IC keep its base row (finding 7).

## Point 6: M1 and M5 are right; M2's "G1 passes" is false with the brief's own unrounded S

- **M1.** r1 = r2 = 7.648231 → 7.6482; `front_run` [156.75, 220.6, 161.25, 228.2482]; `KF_connector`
  [154.2, 214.5, 163.8, 220.6]; `loop` to 236.7482. Equal to the brief.
- **M2.** The rectangles are right: `front_run` to 231.8965, `KF_connector` [154.2, 221.7965, 163.8, 227.8965],
  `KF_run` [156.75, 227.8965, 161.25, 231.8965]. But t = 7.2965 is larger than the unrounded T = 7.296462, and
  r2 = 3.999981 is below 4.0. With "S = 15.29646 before rounding", as the brief states, G1 fails (finding 4).
- **M3, M4.** ±7.5 fails; 17.25 passes and 17.5 fails. Right.
- **M5.** r1 = 8.6482, r2 = 6.6482; `KF_connector` [171.2, 202.65, 180.8, 208.75]; `front_run`
  [173.75, 196.0018, 178.25, 204.65]. Equal to the brief.
- **M13.** ANALOGUE is 45.0 mm in `ways_out.rider_distance_mm`. Right.

## Scope is faithful to DS-224 and the paper; arm B stays inside the owner's choice but goes beyond the paper's framing

The six links, the five ICs, no slot, the other 56 unchanged, study only, nothing adopted, #318 on HOLD, panel
hardware at the lock: all as DS-224 and the paper's section 1. Arm A is the paper's framing ("the front-board
side of each link … stay as they are"). Arm B moves a front connector, which the paper did not frame; the owner's
card ("can latch on the control board front face, with no slot") does not exclude it, it keeps size, members and
riders, it moves no panel hardware, and it is capped at 400 replays. It needs a label and a working trigger
(finding 9).

## The flex exclusion is justified by DS-224's own wording

DS-224 makes the flex "an optional second arm", and the paper says a flex needs "a flex design rule and an
evidence task for the flex as a part". The exclusion stands. One phrase overstates it (advisory A3).

## Caps and the 3.5 hour ceiling are consistent

96 + 200 = 296 arm A replays; arm B at most 4 × 20 + 100 + 200 = 380, under its cap of 400; 696 in all; 3 workers.
The step ceilings sum to 210 min = 3.5 h. At the cited 2.2 s (3 workers) to 5.4 s (one worker) per replay, 296
replays take 10.9 to 26.6 min and 400 take 14.7 to 36 min, inside the 45 and 60 min ceilings. Stage 1 is 5 × 59 +
139 = 434 candidates once the t grid is fixed (finding 4).

## F7 carries the four S16b lessons, with two gaps in wording

The stop tripwire (three records, `ruling.json` with row ID and hash, "a tripwire and a record, not a lock"), the
137 or −9 acceptance, no file under `checkpoints/guard/` in any digest, and the brief pinned by its file hash with
no constant in the code are all present. The durable stop folder is named only through the S16b ruling, whose
path is S16b's, and the pins do not name the S8, S9 and S10 modules the patched class reaches (finding 12).

## DS-225 to DS-228 are six-column; two need a correction

All four have ID, Date, Decision, Decided by, Basis and Reverse by. DS-225 and DS-228 are accurate. DS-226 repeats
the exclusion sentence of finding 1, and DS-227 says "S12's A0 to A11" (finding 13).

## Project rules are kept

No panel hardware moves in either arm; `placements.lock.json` is cited by hash and unchanged. Status is stated as
unvalidated draft, unavailable checks are `NOT RUN` with reasons, nothing outward is done, and the text is
English.

## Required findings

Each gives the exact text to use. "Replace" means the named passage; "add" means a new sentence or row.

1. **REQUIRED. The no-turn-over path is on record for all six links; say so and bound the verdicts.** In Ruling
   F3, replace the last two sentences ("A path with no turn-over … is only named.") with: "A path with no
   turn-over needs an opposite-side cable or a top-contact or dual-contact connector at one end. The retained
   record holds stock opposite-side 0.5 mm cables at all three sizes: C31030 (40 circuits, 50 mm), C63129 (26
   circuits, 60 mm) and C51068 (8 circuits, 50 mm) (`design/stack/connectors/flex-links.json`, st01e matching
   set), and names FH12A (top contact) and dual-contact families. None is in `link-gate-options.json`, and an S
   path across the gap has no model on record. That path is outside this study. A negative verdict here is a
   verdict on the U-fold only." Add to the facts table a row with the three cable codes and that source. In
   Ruling F5 rename the last verdict `NO FRONT-FACE PLACE (U-FOLD)`. In "It cannot claim" add: "that no
   front-face place exists on an S path with an opposite-side cable". In "The report gives" add: "for every IC
   not freed, the sentence that the S path with the stock opposite-side cable of its size was not studied".
2. **REQUIRED. "The smallest window" is cautious for G1 only.** In Ruling F3 replace "That is the smallest
   window." with: "That gives the smallest T, so it is the cautious value for G1. It is not cautious for the
   rectangles: the cable length is fixed, so a real fold lower than 17.0 mm leaves π/2 mm more straight cable per
   mm of height, and the real runs are then longer than `front_run` and `KF_run` (by 3.14 mm each at V = 13.0)
   and the fold reaches up to 1.14 mm beyond `loop`." Replace "No verdict uses it." with: "No verdict uses it. For
   every pool candidate the report says whether G2 to G7 also pass with the runs and the loop of V = 13.0."
3. **REQUIRED. The gap and every other input are read at the base snapshot, from a field and not from prose.**
   In the facts table replace the "P to K gap" row's source with: "`design/stack/geometry/stack-candidate.json`,
   `candidate.stack.mated_heights_mm["P/K"]` = 17.0 (the value `links_gate.Ctx.gaps` uses), with
   `candidate.planes`: P rear face −13.6 mm, K front face −30.6 mm". Add under the facts table: "Every value is
   read at the base snapshot `6e5716e7`, which is what the S12 `World` reads. `link-gate-options.json` differs
   between the snapshot (`441c998f…`) and head (`914dd6b1…`, four more slot holds); no value of C5 differs." In
   C5 add: "each value read from the snapshot files through the `World`'s context, the gap from
   `ctx.gaps['P/K']`; way-2 radius 36.0". In Ruling F7, Pins, replace "the two options files, `parameters.json`"
   with: "every file of `s12.PINNED_CODE`, `s12.input_pins()` verified at the snapshot".
4. **REQUIRED. Fix G1's rounding and the t grid; M2 fails as written.** In Ruling F3 add: "S and T are rounded
   to 4 decimals with the gate's `r4` before any comparison; r1 and r2 are computed from the rounded S. G1 fails
   when |t| > T + 1e-9." Replace the note under the mutation table "with S = 15.29646 before rounding" with:
   "with S = 15.2965 and T = 7.2965 after rounding, as Ruling F3 rules". In Stage 1 replace "every t from −T to
   +T in steps of 0.25 mm" with: "every t = 0.25 k mm, k an integer, with |t| ≤ T: 59 values (−7.25 to +7.25) on
   a 50 mm cable and 139 (−17.25 to +17.25) on the 60 mm cable, 434 candidates in all". With the rounded S, M1,
   M2 and M5 keep their printed values (M2: r2 = 4.0 exactly).
5. **REQUIRED. Four screens the gate applies are missing from G2 to G7.** Replace the G2, G3, G6 and G7 rows
   with:
   - G2: "arm A: `front_run` is not under P (`model.inside(front, front_run, 0.0)`), or its first 4.0 mm meets
     `model.forbidden(front, 'B', …)`, or the whole run meets `model.forbidden(front, 'B', front_run,
     tail=True)`, or `placed.hit(front, 'B', front_run)` or `placed.hit(front, 'S', front_run)` hits, where
     `placed` holds every live link of the scene except the link itself. Arm B: the whole of
     `links_gate.check_front` with `front_run` as `front_tail`, its first 4.0 mm as `front_tail_first`, and the
     same `placed`."
   - G3: "`front_run`, `KF_run`, `KF_connector` or `loop` is hit by `model.between_hit_for`, own members excepted
     as the gate does; or `loop` is not inside both K and P (margin 0.0); or `loop` meets `model.forbidden(front,
     'B', loop, tail=True)` or `model.forbidden('K', 'F', loop, tail=True)` (fixing keep-outs, holes, tabs and
     kept pairs stand across the gap); or `placed.hit(front, 'B', loop)` or `placed.hit(front, 'S', loop)` hits."
   - G6: "`KF_connector` or `KF_run` meets `placed.hit('K', 'S', …, web)` (a slot of another link with its web),
     or `loop` meets `placed.hit('K', 'S', loop)`, or any rectangle of the link meets a rectangle of another
     front-face link of the scene on the same board and face, `loop` against `loop` included."
   - G7: add "; or a `KF_` rectangle or the latch margin meets the base-row courtyard, grown 0.35 mm on its
     face, of an anchored protected footprint (S12's T2, unchanged)".
6. **REQUIRED. Say how the wrapper works, and do not call `s12.judge`.** In Ruling F7, Directory, replace "The
   front-face geometry, displaced lists and keep-outs are added by wrapping at run time" with: "The study builds
   the record of a front-face link itself: the base record with `geometry` holding only the F3 rectangles and
   `displaced` holding `front B`, `K F (field)`, `K F (run)` and `K F (latch)`. It never passes such a record to
   `links_gate.displaced`, `World.scene_links`, `slot_moves.link_rects`, `links.add_placed`, `Arm1.figures`,
   `s12.link_figures` or `s12.judge`, which read the Z-path keys. The only run-time replacement is the class
   `s12.p2.Field`: a subclass, installed at import and so before the fork pool starts, whose `__init__` gives
   the base class the scene without the front-face records and then adds `front_connector` and `front_run` on
   (front, B) and `KF_connector`, `KF_run` and `KF_connector` grown by the latch margin on (K, F). The rows
   replay (`replace_all`) and the stage 3 search (`build_field`) both reach it." In Ruling F5, Acceptance,
   replace "A5 and A7 to A11 are judged by `s12.judge` on kept scenes" with: "A7 to A11 are judged by
   `s12.overlay_part` with `s.rows` and `s.out` set to the scene, called from the study's own judge on the
   pattern of S16's `judge_replan`, its `TypeError` handling included. A5 for a front-face link is: G1 holds
   (this replaces loop ≥ 0); the compliance reading of `KF_connector` is at most 1.0 mm/N, listed above 0.25;
   G8 holds; new leads to trim under `front_run` are listed. The 35 mm slot radius does not apply in arm A and
   is replaced in arm B by the radius of stage 4." M10 and M11 are then tests of `Field.links` built through
   both `replace_all` and `build_field`; say so in their rows.
7. **REQUIRED. Define A0 and A1 once.** In Ruling F5 replace the Acceptance sentence's first half with: "A0
   (from the S16 brief, read per IC): the rows-only replay gives ('K', IC) no row. A1 to A4 and A6 are
   `s12.check_rows` unchanged: A1 asks that each of the five ICs that has a row keeps its base row." Delete "A1
   is read for that IC alone." and add: "A per-IC scene in which another open IC's row changes fails A1; the
   report names it." In the verdict table replace "passes A0 for this IC and A1 to A4 and A6" with "passes A0
   for this IC, and A1 to A4 and A6 as `s12.check_rows` reads them". In G8 replace "as Ruling P8 exempted the
   record" with "as Ruling P8 of the S16 brief exempted the record slot", and add: "Distance is
   `links_gate_part2.rider_distance`'s K term: from the site's `K_xy` (its `xy` when absent) to the centre of
   `KF_connector`."
8. **REQUIRED. Complete the verdict vocabulary and keep per-IC and joint apart in the run verdict.** In Ruling
   F5 add to the per-IC table: "`ROWS PASS, STAGE 3 INCOMPLETE (CAP)`: scenes pass rows, none passes stage 3
   full, and at least one is `STAGE 3 INCOMPLETE (CAP)` or an unjudged `LITE UNDECIDED`." Add below the table:
   "For U1415, `NO FRONT-FACE PLACE (U-FOLD)` applies when L07 or L08 has no passing candidate or no pair passes
   G6 together; the tally is given per link. A per-IC verdict other than `FREED AT ROWS LEVEL` carries
   `(BOUNDED)` when a pool or replay cap cut its candidates. Each `FREED` verdict names its scene as `PER-IC` or
   `JOINT` and its arm." Replace the run-verdict paragraph with: "Verdict of the run: `ALL FIVE FREED AT ROWS
   LEVEL (JOINT)` when one joint scene has A0 for all five and passes A1 to A4, A6 and stage 3 full. Otherwise
   `n OF FIVE FREED TOGETHER (JOINT)`, n being the largest number of ICs with A0 in one joint scene that passes
   those tests, with the ICs and the scene named, followed by `m MORE FREED ONLY IN PER-IC SCENES` with the ICs
   named, and `(BOUNDED)` if a cap was reached for an IC that is not freed. n is 0 when no joint scene passes."
   In Stage 3 replace "All six links move." with: "The links of a set of ICs move and every other link stays at
   its rear record. The first set is every IC whose links all have a pool. If stage 2 gave two or more ICs a
   rows-level pass, the second set is exactly those ICs. A link with no pool never moves. The 200 replays are
   split evenly between the sets that exist."
9. **REQUIRED. Stage 4's trigger refers to verdicts that do not exist yet; define arm B.** In Stage 4 replace
   "Only for the links of an IC that is not `FREED AT ROWS LEVEL` or `ROWS PASS, STAGE 3 FAILS` after stages 2
   and 3." with: "Only for the links of an IC with no scene, per-IC or joint, that passes A0 for it and A1 to A4
   and A6 in stages 2 and 3. Stage 5 comes later and does not change this." Add: "The 36 mm is
   `ways_out.way_2_radius_mm`, measured from the link's record `centre` to the front opening; it is checked in
   C5. A spot is one (front opening, direction); its candidate is the passing t of lowest cost. For U1415 both
   links take arm B candidates when both lack an arm A rows pass; otherwise the other link keeps its arm A
   pool. G7 includes protected footprints of P under the new `front_connector`. The record's front field, front
   tail and slot are gone from the scene." In Ruling F2, arm B, add: "Arm B goes beyond section 1 of the paper,
   which keeps the front-board side of each link; it stays inside the wording of DS-224 and is reported apart."
10. **REQUIRED. Controls C1, C8, C9 and C10.** C1: add "with S16's cache restored from its durable copy and
    equal to S16's `bulk-manifest.json`; an absent or different cache fails C1 and no substitute is made". C8:
    replace the note below the table with: "C8's sizes are those of `s12.BASE_LINKS` and of `link-gate.json` at
    `6e5716e7`; the reviewer read all six there." C9: replace "passes A1 to A11, places no IC and clears no
    cover" with "passes A1 to A11, fails A0 for all five, places no IC and clears no cover". C10: replace the
    Expected cell with "run at the start of stage 2, before any pooled replay: the first 12 scenes, or all of
    them if fewer, are replayed in sequence and again by the pool; equal row digests. With no scene it is
    recorded as not applicable, with the reason".
11. **REQUIRED. Add mutations for the tests that have none.** Add, all on the synthetic 8-way link of M1 at
    t = 0 unless stated:
    - M19 (G6, slot): "a synthetic other link with slot [158.0, 216.0, 163.5, 217.5] fails G6; with slot
      [165.0, 216.0, 170.5, 217.5] (1.2 mm from `KF_connector`, inside the 2.0 mm web) fails; with slot
      [170.0, 216.0, 175.5, 217.5] (6.2 mm) passes".
    - M20 (G2): "a synthetic placed front tail [156.0, 226.0, 162.0, 227.0] on (P, B) fails G2 naming it; a
      synthetic panel pad [158.0, 222.0, 159.0, 223.0] (inside the first 4.0 mm) fails G2; the same pad at
      [158.0, 226.0, 159.0, 227.0] passes and is listed as a lead to trim".
    - M21 (G3): "a synthetic fixing keep-out circle of radius 2.0 mm centred (159.0, 232.5) on (K, F) fails G3
      for `loop` [156.75, 228.2482, 161.25, 236.7482]; centred (159.0, 242.0) it passes".
    - M22 (G5): "the same circle centred (159.0, 217.5) fails G5 for `KF_connector`".
    - M23 (T2 in G7): "a `KF_connector` laid on the base-row courtyard of an anchored protected footprint whose
      base row is on K's front face, chosen and pinned in the test, fails G7 naming it; if none exists, a
      synthetic row, and the test says so".
    - M24 (A0): "the base rows with the row of ('K', 'U5110') removed: A0 passes for U5110 and fails for the
      other four; A1 to A4 and A6 pass".
    - M25 (verdicts and trigger): "synthetic results: an IC with one rows pass in a per-IC scene and none in a
      joint scene gives `0 OF FIVE FREED TOGETHER (JOINT)`, `1 MORE FREED ONLY IN PER-IC SCENES`, and no stage 4
      for it; an IC with no rows pass triggers stage 4; a rows passer left `STAGE 3 INCOMPLETE (CAP)` gives
      `ROWS PASS, STAGE 3 INCOMPLETE (CAP)` and a `(BOUNDED)` run verdict".
    - In M2 add: "t = 7.2965 is T after rounding; t = 7.2966 fails G1".
12. **REQUIRED. Name the stop folder and carry the DS-218 instruction.** In Ruling F7, "A STOP ends the run",
    replace "the durable copy under `stops/`" with "the durable copy under
    `/mnt/project-files/osc-s17-cache/stops/`, in place of the S16b path that Ruling Q5 names", and add: "A STOP
    the executor meets outside the driver, the start and end checks included, is reported to the manager at
    once and recorded in `decisions.md` before anything is restarted (DS-218). M14 uses a scratch durable
    folder, never the real one."
13. **REQUIRED. Correct DS-226 and DS-227.** DS-226: replace "and a path that needs another connector or cable
    type is outside the study" with "and the S path with a stock opposite-side cable (C31030, C63129, C51068 on
    record) or another connector type is outside the study, so a negative verdict is a verdict on the U-fold
    only". DS-227: replace "S12's A0 to A11 on the replay" with "A0 of the S16 brief read per IC and S12's A1
    to A11 on the replay, with A5 restated for a front-face link".

## Advisory findings

- **A1. ADVISORY. A candidates-only census of the S path would answer more of the owner's question for little
  time.** No replay is needed: the same G2 to G8 on a K connector that opens toward −d, for the three stock
  opposite-side cables. It needs one more ASSUMED model (the S bend), so it is the design authority's choice.
  Without it, finding 1's labels are enough for admission.
- **A2. ADVISORY. Arm B's census is about 260 000 front openings per link in four directions.** Run the front
  screens once per (opening, direction) and loop t inside, and give the census its own expected time in the
  bounds table.
- **A3. ADVISORY. "Part evidence that are not on record" overstates the flex gap.** `flex-links.json` holds the
  factory's flex capabilities and the 2.4 mm bend radius. Suggested text: "it needs a flex design rule and an
  evidence task for the flex as a part, which the paper names and the record lacks".
- **A4. ADVISORY. G7 is called "unchanged" but adds `KF_run`.** The gate does not displace footprints under a
  rear K tail. Displacing under `KF_run` is the stricter and sound choice; say "S12's strict T1, extended to
  `KF_run`".
- **A5. ADVISORY. The 1.0 mm latch margin was set for a latch reached from behind.** On the front face the
  latch is closed in a 17 mm gap. Ruling F6 covers the risk; add that the margin there is ASSUMED equal and may
  be too small.
- **A6. ADVISORY. Cite the S12 brief's acceptance table for A5 and A7 to A11.** The S16 table only names them.
- **A7. ADVISORY. `replacement_scope` labels a `K F (latch)` entry "under a field".** The label enters the row
  record. Report it as a known label, or name the key so that the reader is not misled.
- **A8. ADVISORY. C2 proves identity only.** Add to C10's text that its scenes contain front-face links, so a
  worker without the replaced class would fail there.

## Overall: ADMIT AFTER FIXES

Findings 1 to 13 are required before pins. None needs a new ruling beyond the texts given. A re-check of the
revised brief against these thirteen points is enough; the arithmetic, the gap, the sizes and the caps need not
be reviewed again unless they change.

## Checks run by the reviewer

| Check | Result |
| --- | --- |
| `pnpm circuit:check` before writing | rc 0, `PASS: component-spec contract; 84 lines` |
| `pnpm circuit:check` after writing | rc 0, `PASS: component-spec contract; 84 lines` |
| Replays, KiCad, docker, `regen-all.sh`, unit tests | `NOT RUN`: outside a read-only brief review |
| Probes | read-only `git show` of `6e5716e7` and head files; fold arithmetic; JSON reads of the options, candidate and connector records |
