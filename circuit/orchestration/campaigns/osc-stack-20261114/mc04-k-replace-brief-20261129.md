# MC04 K re-placement brief: cut the PD20 corner out of K first, reserve the link sites, then lay K out in hand-style rows

2026-11-29. Issue #367. Design authority under DS-03 (Fable design agent at high effort, model
`claude-fable-5-2`). **Revision 3**, written at head `c6f1fdf6` of `local/cloud-engineering-20261127`, after
the independent review `reviews/mc04-k-replace-brief-review-20261129.md` (ADMIT WITH CORRECTIONS). Status:
**draft; every correction of that review is applied; no generator run before admission
(DS-237)**. The revision log is at the end.

Basis: DS-237 (re-place K around the links), DS-238 (the PD20 supply goes first, in K's upper corner on the JL
side; supersedes DS-235), DS-239 (no circle placement on any board; K gets a corner cut-out and the existing
zudo-pd PD20 boards mount in it as their own boards, not redrawn into K's schematic) and DS-240 (PD20 may be
changed to fit, in zudo-pd, through its own workflow and a pull request).

Nothing is adopted. The result is a candidate K placement in a study directory. Every board and schematic stays
an unvalidated draft, check 5 stays NEEDS_DESIGN and #318 stays HOLD. No purchase, quote or supplier contact.

## The governing principle is the owner's: place K as a human PCB designer would

1. Cut the PD20 corner out of the board and put the supply at the case edge. Start everything else after that.
2. Define rectangular areas, generally by function.
3. Place the parts one by one inside them, keeping the proximities that matter.
4. Accept that not every preference can be met. Report what was compromised; do not fail on it.
5. The displacement steps (12/12/25 mm), zero node growth and nearest-to-target packing are **not** rules of
   this task. **The nearest-to-centre "circle" placement is discarded for every board of this campaign,** not
   only K (DS-239).
6. "No place" is not an outcome for any part. If something does not fit, the area plan is changed.

This brief is short on purpose. It has hard constraints, two must-keeps, goals, a few checks and a few stops.

## Scope: K only, in three steps

| Step | What | Output |
| --- | --- | --- |
| A | Fix the PD20 cut-out and its envelope | a candidate K outline and `pd20-requirements.json` |
| B | Re-site by hand the link and fixing sites that the cut-out removes | `link-resite.json` |
| C | Place every K part in the remaining outline | the candidate K board |

- **Fixed:** the front boards (JL, JR, P, O1 to O5, EL), `design/grid/placements.lock.json`, and every link site
  of `link-gate.json` that the cut-out does not touch. K carries no placement-lock hardware (`placement_uids`
  is empty in `design/boards/osc-core.json`), so the lock rule here is that the lock file stays byte-equal.
- **Read-only here:** `/home/user/zudo-pd`, read with `git show` at commit
  `3a55b4c551e111c0c2e73751cf2c2cce0603164d`. No PD20 file is changed by this task; PD20 changes go through
  zudo-pd under DS-240.
- **Not in scope:** routing, the front boards' own displaced parts (JL `U1318` still has no position in the gate
  record), the K-side power connector part (#57), the case, adoption into the sources.

## Inputs, by SHA-256 (read at head `0a25b275`)

| Input | SHA-256 |
| --- | --- |
| `design/stack/geometry/links/link-gate.json` | `793b7f1962a1c14855b11a36cba57f7544f20ac7c889b3d2e3135ab96be54c9d` |
| `design/grid/placements.lock.json` | `297300b067fd646624b9e501791163fa2d60702862b61568753bf92e5b88dbe8` |
| `boards/osc-core/osc-core.kicad_pcb` | `2c7535d13e88a0d4b9a438d51919829708c7c5825753dad7bb3e50a660c871b3` |
| `schematic/boards/osc-core.net` | `c2fcab974ae0783c8711d378ded5473f6498797a4e7655216166bf888f85d6c0` |
| `schematic/boards/osc-core.kicad_sch` | `6ed624f1e98f34a1b604de26bea9080376f3502985b0dd49f3e3529189035d76` |
| `design/boards/osc-core.json` | `6dbdf04428a21e26bce52bfcf9dbd30c4c7423b94c74a16eb794f8e0e37fc17b` |
| `design/partition/partition.json` | `09a5ae28137297458a9c36a306673b457abd4e80e4952f32914323513dc732d4` |
| `design/partition/floorplan-candidate.json` | `12083ea177cad1492f07fa96ad6dbfea8e5f8d2d347199bb555475c5b9e75a38` |
| `design/stack/geometry/README.md` (planes and gaps) | `aeaa25f6f7cccb5dcfa3e6f1697bab262f57e339d337a956efa2da8236b0d055` |
| `scripts/pcbgen/place.py` | `e235d5b9e5b1960431dc68806df03e619c6e3b743783dc1f8c05556b1b8b5a6c` |
| `scripts/checks/partition35_floorplan.py` | `0ab596819609c147af28d269e0d15d02aecd49144c94f4075a21473057a1e109` |
| `scripts/checks/jack_locality.py` | `5b3bc688e9a7492ef713819a316d0e18cda3d8f43b34012fa7b784525dfcb02a` |
| `scripts/partition/k_block_poses.py` | `f35adb050f47e9d440b7f787623a4987d45d73e3fcacdc05c4514e68b8b2b2af` |
| `scripts/stack/studies/mc04_s13_node_cap_budget/result.json` | `4310cbbc97420817b15ae6b56b480836d8d0d6a067651edebc7c9f59fe93ca1a` |
| `scripts/stack/studies/mc04_s14_feedback_capacitor/result.json` | `80fddefb8873be2f670bfe4fea5bc307bcfb9670233b5c341908d8735df80b8f` |
| `scripts/kicad/run.sh`, `scripts/kicad/pin.env` | `bc74f0ad…272a0`, `769e2be0…3246` (full values in the S13 brief) |
| zudo-pd at `3a55b4c5`: `boards/board-b20-draft/mechanical-check.json`, `board-b20-draft.kicad_pcb`, `boards/board-p/mechanical.json`, `3dp-files/adhesive-leg/README.md`, `doc/…/architecture/board-contract.md` | pinned by the commit |

Context only, not inputs: `/mnt/project-files/osc-k-open-area/pack.json` (`21196f3a…afe85`) and the owner's
screenshot `owner-pd-corner-20261129.png` in the same folder.

## What K holds today (read for this brief, not run)

- 4069 footprints: 2015 on F.Cu, 2054 on B.Cu; 461 locked (204 mechanical holes, 196 GH headers, 18 load-wire
  terminals, 4 test pads and 39 others).
- 196 GH headers, all on F.Cu: 123 of 3, 10 of 7 and 63 of 8 contacts.
- 329 SOIC-14, 100 TC33X trimmers, 1844 R0603 and 938 C0603.
- 31 functions (`Block` field; the `K-…` families of `design/boards/osc-core.json`), in 64 named groups
  (`Island` field, about 200 parts each for the largest). Neither field names a single IC's circuit.
- 62 placed links. Their K reservations take about 1050 mm² per face (slots), 3600 mm² (tails) and
  5800 mm² (connectors) of an outline of 85 464 mm² per face.
- Area, from the coordinator's courtyard screen (not re-counted here): K parts 65,700 mm² against about
  176,000 mm² over both faces. The review notes that the 65,700 mm² includes about 11,900 mm² of GH headers
  that are dropped.
- 196 `K-SERVICE` holes: one Ø2.2 mm latch-hook hole per K header, on a 17 mm grid (`partition.json`,
  `K_service_apertures`; review, finding 8a).

**Where today's poses come from.** All 3865 components of the K netlist carry a `FootprintOriginMm` source
field. `place.py` only checks such anchored parts; its `candidate_centres()` search does not run for them. The
poses come from the floorplan generator, which puts each part at the free pose nearest a target
(`jack_locality.nearest`, used by `partition35_floorplan.py` and `k_block_poses.py`). The floorplan code was
read at its entry points and docstrings only.

## Step A: the PD20 cut-out

### What PD20 is, from zudo-pd at `3a55b4c5`

| Item | Value | Source |
| --- | --- | --- |
| Board B20 | 110 × 85 mm, four HC-11 corner holes; 282 parts on its front, 26 low parts on its back | `mechanical-check.json`; my count in `board-b20-draft.kicad_pcb` |
| Board P r3 | 27 × 40 mm, mates face to face on B20's front at J5 | `boards/board-p/mechanical.json`; `pd_mating` in `mechanical-check.json` |
| USB-C receptacle | on P; opening at P's edge y = 0. With the mating map (x, y) → (y − 0.5, x + 12) that is 0.5 mm outside B20's left edge, at B20 y ≈ 25.5 | `mechanical.json`, `usb`; `board-contract.md` |
| Outputs | screw terminals J6 (GND, −12 V) and J7 (+5 V, +12 V) at x = 7, y = 48 and 61, near the same left edge | `mechanical-check.json`, `terminal_blocks` |
| Mounting | front face down on printed adhesive legs, 18 mm seating height, 14 × 14 mm bases | `3dp-files/adhesive-leg/README.md` (written for Board B; B20 has the same four holes) |
| Height under the board | P's substrate reaches 12.7 mm and the terminal drawing maximum 14.2 mm below the board's front | zudo-pd project record for Board B; **for B20 `physical_stack_and_cable_fit` is "NOT MEASURED"** |

### The cut-out: K's corner at the JL side, x 4 to 116, y 8 to 98, measured from the case wall

- **Owner's box, confirmed.** Read from the screenshot against K's outline (rear view, so mirrored in x):
  x 6 to 141, y 14 to 93 in the panel frame. The coordinator and the reviewer read the same box within 2 mm.
- **Envelope, from the case wall.** The only wall on record is x = −2 (`partition.json`, PROPOSAL). The PD20
  envelope stands against it. With today's PD20 (116 × 91 mm with leg bases) that is x −2 to 114, y 5 to 96, and
  with 2 mm to K (ASSUMED) the cut-out is **x 4 to 116, y 8 to 98** (10,080 mm² per face). The final figure
  follows the PD20 change of DS-240 (see "PD20 changes"), within the limits x ≤ 120.7 and y ≤ 98.2.
- Those limits keep `L02` (slot from x 120.75) and `L03` (connector with its latch margin from y 98.2)
  untouched. The cut-out is shorter than the owner's box in x and about 5 mm taller in y.
- **Candidate K outline:** (116, 8), (314, 8), (314, 246), (258, 246), (258, 292), (4, 292), (4, 98),
  (116, 98).
- **JL's supports on this wall.** `JL-SUP-1` (6.5, 22.5) and `JL-SUP-2` (6.5, 80) hang JL from an "enclosure
  side carrier" on the same wall (`partition.json`, `supports`): carrier geometry NOT ESTABLISHED.
- **Input side:** B20's long side lies along x, so its left edge with the USB-C receptacle is at the **left
  case wall (the JL side)**. The cable leaves through the left side wall. A top exit would need B20 turned,
  110 mm down the board, which does not match the owner's box.

### Depth there: fits by nominal arithmetic, NOT ESTABLISHED

| Figure | Value | Source |
| --- | --- | --- |
| JL rear face | −11.6 mm | coordinator's note; JL to K mated height 19.0 mm with K front copper at −30.6 mm (`design/stack/geometry/README.md`) |
| Case rear wall, inside | −40 mm | `parameters.json`, `enclosure_inside_depth_mm` (DS-238 keeps it) |
| Depth under JL with K cut away | 28.4 mm | difference |
| PD20 from the rear wall to B20's back surface | 19.6 mm | 18 mm leg plus 1.6 mm board |
| Left between B20's back surface and JL's rear face | 8.8 mm | difference |
| On B20's back: M3 screw heads and through-hole tails | heights NOT ON RECORD (PD20 requirement P4) | zudo-pd |
| On JL's rear here: FH12 connectors and cable tails of the re-sited links | heights NOT ON RECORD | `link-gate.json` |

- **Verdict: fits by these nominal figures; not shown to fit.** Out of the 8.8 mm come B20's back-side parts
  (26 low parts, heights not on record) and JL's rear parts. The tallest retained class on JL's rear is a
  5 mm bulk reserve (3 items), then SOIC-14 at 1.75 mm; 510 JL rear items have no height on record
  (`design/stack/geometry/README.md`, "Facing heights").
- Under B20 the 18 mm legs leave 3.8 mm over the 14.2 mm terminal envelope. That is a Board B record.
- JL does lie over this corner. No other corner was screened, because nothing here fails on record.
- B20 is seen from its back in the panel frame. The executor writes the B20-to-panel transform (rotation and
  mirror) in `area-plan.json` before step B and states where the USB opening, J6 and J7 land. JL starts at
  y = 20; the strip y 8 to 20 has no board over it.

### Three conflicts to report, with dimensions

1. **Four link sites and one fixing stand in the cut-out.** `JL-K-JL-L05`, `L06`, `L07` and `L08` lie wholly
   inside it. All are 40-circuit links. The sleeve fixing `SLV-U1` at (74, 28) and K support `K-SUP-1` at
   (6.5, 10.5) are inside too. `L01`, `L02` and `L03` are outside. These four sites cannot stay fixed
   (step B).
2. **The USB opening and the terminal wire entries are on the same edge of B20.** With the receptacle at the
   wall there is no room on record for wires to enter J6 and J7 from that side. The wire entry direction on
   B20 is taken from the Board B contract ("facing left") and was not read for B20. Requirement P1.
3. **The receptacle is behind the leg bases.** The bases reach 3 mm beyond B20's edge and P only 0.5 mm, so
   with the bases at the wall the opening is 2.5 mm behind it. (Revision 2 measured from K's corner; from the
   wall on record its opening was 8.5 mm inside: review, finding 1.) Requirement P2.

### PD20 changes (DS-240): a list handed to zudo-pd; this task writes the list only

Step A writes `pd20-requirements.json` in the study directory.

| # | Requirement on PD20, handed to zudo-pd under DS-240 | Resolves | How PD20 still serves as a general supply |
| --- | --- | --- | --- |
| P1 | J6 and J7 leave the USB edge (B20 x = 0). They go to one of the two B20 edges that face K in this mounting, zudo-pd's choice: the y = 0 edge (pogo row and L1, L3, L7 are there today) or the x = 110 edge. Wire entries face outward | conflict 2; H7 follows the choice | the screw terminals stay, with the same four rails and labels on both faces; a bench user wires them from a long edge, away from the USB cable |
| P2 | No leg base or board edge stands further out than the receptacle's opening; the two wall-side leg holes move inboard or P's overhang grows by at least 2.5 mm | conflict 3 | a receptacle that is the outermost point also suits any other case wall, and changes nothing on a bench. Preferred: one leg or bracket set with a standalone mount and a wall mount, as an added printed part, so the board need not differ |
| P3 | Envelope with leg bases no larger than 118 × 93 mm, and inside x ≤ 118.7, y ≤ 96.2 when set at the wall | finding 1; L02, L03 | today's 116 × 91 mm already meets it; it is an upper bound, so the standalone board need not shrink or change shape |
| P4 | Stated maximum height on B20's back face (screw heads, through-hole tails) | finding 6 | a figure in PD20's mechanical record, useful to any enclosure; no part changes for it |
| P5 | J10 and J11 (Eurorack headers) are not used by this project; whether they stay is zudo-pd's choice | outline room | they stay for the general product unless zudo-pd decides otherwise; this project asks only that they be left unused |

**PD20 stays a general-purpose supply (DS-241).** These are PD20 product changes,
not an OSC-only adaptation. A change that suits both uses is preferred; new legs, mounting parts or other
added parts are acceptable. The standalone column is this brief's reading, for zudo-pd to confirm in its own
workflow; nothing in it is established. No requirement asks for an OSC-only board variant.

K is placed against the P3 envelope, not against today's B20, so the K run does not wait for the PD20 pull
request. Each requirement is NOT ESTABLISHED until zudo-pd records it at a new pinned commit.

## Step B: re-site what the cut-out removes, before any K part is placed

Why by hand: with JL fixed none of the four reaches K. Their JL connectors lie 31 to 80 mm from the cut-out's
inner edge and the cables on record leave 10.66 or 20.66 mm spare (review, finding 3, from `link-gate.json`).
The generator also writes `link-gate.json`, which stays fixed here, and carries the discarded step rules.

- The links are sited by hand in `link-resite.json` in the study directory. `links_gate.py` is not run. Only
  the physical figures of the link record bind: slot, tail and connector sizes, 4.0 mm insertion, 2.4 mm bend
  radius, 1.0 mm latch margin and cable length.
- Per link, first that works: (a) a K site within a 50 or 60 mm cable; (b) a candidate JL connector site beside
  the cut-out's inner edge with a K site opposite, recorded as a proposed JL change (no JL file written);
  (c) a longer cable, its length and signal classes listed against `ways_out.limits_mm`.
- (b) and (c) are reported compromises, not a STOP. Step C proceeds with the K site reserved. A JL link-connector
  site change is allowed as a proposal (manager ruling relayed 2026-11-29, recorded in proposed row DS-242). It
  covers FH12 link connectors on JL's rear face only. No jack, control or other lock hardware moves,
  `placements.lock.json` stays byte-equal and no JL file is written (H4).
- `SLV-U1` and `K-SUP-1` go to the nearest free K site outside the cut-out; the distance moved is reported.
- The cables of those links must pass between JL's rear face and PD20 or beside it. Room is NOT ESTABLISHED.

## Rulings for this task

1. **The work is a candidate, kept in one study directory.** `scripts/stack/studies/mc04_k_replace/` holds the
   candidate outline, `pd20-requirements.json`, `link-resite.json`, the area plan, the pose table, the
   candidate board, the
   report and the pictures. `boards/osc-core/`, the schematic sources, `design/partition/`,
   `design/boards/` and `design/stack/` are not written. Adoption is a later reviewed step, after the owner
   has seen the pictures.
2. **The generator change is a new K-only placement mode,** in new files (proposed:
   `scripts/partition/k_rows.py` and a small applier run under the oracle). `place.py`,
   `partition35_floorplan.py`, `jack_locality.py` and every front-board path stay byte-equal.
3. **The GH harness headers on K are left out of the candidate** (manager ruling, Q5). Every GH header that
   `partition.json` lists as a harness end is dropped; any other stays and is placed. The `K_connector`
   reservations stand in for the FH12 parts. The `K-SERVICE` hole of each dropped header is dropped with it
   and listed. The eight `K-SUP` holes stay.
4. **All copper is removed from the candidate.** K routing restarts after placement (DS-237).
5. **The area plan is a hand-written, reviewed data file** (`area-plan.json`). A script may draft it; the
   executor then edits it as a designer would and says what was edited.
6. **PD20 is not re-implemented.** No PD20 part enters K's schematic, so PD20 triggers no component evidence
   in this repository. The one new K part is the power connector that takes the harness from J6 and J7, at
   the K edge those terminals face after requirement P1. It is NOT SELECTED (#57) and needs an owner bundle
   under `circuit/WORKFLOW.md` before it enters the source.
7. **A whole block may change face** when the area plan asks for it (manager ruling, Q3).
8. **The reserve `future-rail-and-octave-protection` may be re-sited but keeps its area** (manager ruling,
   Q4): 76 × 70 mm, 5320 mm², on K's rear face.

## Hard constraints: the physical ones only

| # | Constraint | Value |
| --- | --- | --- |
| H1 | Outline with the PD20 cut-out | the candidate outline of step A, with the 0.30 mm edge margin |
| H2 | Link reservations, placed first | K rear face: `K_connector` grown by the 1.0 mm latch margin, `K_tail`, `slot`. K front face: `slot`. The 58 untouched links and the four re-sited in `link-resite.json` |
| H3 | Fixings | the fixing keep-outs of `link-gate.json` (with step B's changes); the support holes and collars, the bulk reserves and the other mechanical holes of `osc-core.json` that remain on the board, the dropped `K-SERVICE` holes left out |
| H4 | Lock hardware | `placements.lock.json` byte-equal; no front-board file changes |
| H5 | Courtyard clearance | 0.35 mm between courtyards on one face (the floorplan's figure) |
| H6 | Sides | a part with a through-hole pad keeps its face; a trimmer keeps its access face (ST-07); a bypass capacitor is on its IC's face. Other surface-mount parts take the face the area plan gives their block. A through-hole pad grown by 0.30 mm is an obstacle on the opposite face (`parameters.json`, `obstacle_model`) |
| H7 | Power entry | a reserved site for the K power connector at the cut-out's inner edge that P1's choice faces. Until zudo-pd chooses, both are reserved: one at the inner y edge and one at the inner x edge, each 20 × 10 mm on both faces (ASSUMED); the unused one is released at adoption |

Locked non-mechanical parts (39) stay where they are unless they stand on a reservation or in the cut-out;
then they are unlocked, placed and listed.

## Must-keeps: two, measured and reported

| # | Must-keep | Measure |
| --- | --- | --- |
| M1 | Decoupling next to its supply pins | each bypass capacitor's rail pad within 3.0 mm of its IC supply pad, same face (the project's existing screen, `scripts/partition/README.md`) |
| M2 | Op-amp feedback and gain parts adjacent | every part with a pad on an amplifier's inverting-input net (roles such as `R_FB`, `C_FB`, `R_IN`, `C_FAST`, `R_INV`, `R_GTOP`, `R_GBOT`) has that pad within 5.0 mm of the amplifier pin, same face. 5.0 mm is ASSUMED, a designer's figure |

Amplifiers for M2: OPA4196IDR, OPA4197IDR, OPA4197IPWR (inverting pins 2, 6, 9, 13) and the inverting pins of
LM13700M and LF398M from their component bundles. A section wired as a follower (298 of 680 OPA sections) has
no M2 part. Comparators and logic are outside M2. Netlist roles are prefixed (`remote_buffer:R_FB`), so M2 is
read from the nets and pins, not from role names.

| Amplifier | Inverting pins |
| --- | --- |
| OPA4196IDR, OPA4197IDR, OPA4197IPWR | 2, 6, 9, 13 |
| LM13700M, LF398M | from the bundles `component-ti-lm13700m-nopb` and `component-ti-lf398m-nopb` |

A must-keep that is not met is first answered by changing the area plan (a larger or moved rectangle). One
still unmet after three rounds is a reported compromise with its distance (C8); it does not fail the part or
the run.

## Goals: best effort, each reported with what was compromised

- A block sits near its own link connectors, and near where it stands today.
- Parts on a non-inverting input (`R_W`, `C_W`, `R_FAIL`) sit near that pin; an `R_ISO` near its output pin.
- The sensitive packages of DS-97 (AS3340D, LF398M, REF5050AIDR) keep their timing, hold and reference parts
  beside them, away from logic blocks where the plan allows.
- A block stays on one face. A row keeps one IC orientation.
- **Heat and switching noise of PD20.** PD20 stays one block in its cut-out. The re-sited rail-protection
  reserve and the power entry go in the first rows beside the cut-out, then logic and indicator circuits. The
  goal is at least 15 mm (ASSUMED) from the cut-out edge to any DS-97 package and to any of the 64 protected
  nets. The report gives the smallest distance reached. B20's switching parts are on its front, which faces
  the rear wall; no thermal or noise figure is on record for PD20 in this case. DS-99 predates a supply
  inside the case; PD20's dissipation is NOT ON RECORD and stays open.
- **S13 and S14 basis, as a report and not a gate.** For the 64 protected nets of the S13 brief, the report
  gives `C_est` at the new poses (Ruling 4 of that brief) beside `C_paper` and `C_lim` from the two result
  files. A net that grows is listed with its figures; it does not stop the run. Model evidence, ASSUMED terms.

## Method for step C

1. **Reserve.** Mark H1 to H3 and H7 on both faces. Report the free area per face.
2. **Size the blocks.** A block is an IC with the parts on its signal nets (DS-237). Ownership, first rule
   that applies: (1) a bypass capacitor belongs to the IC named by `decouples_ref` in
   `design/reports/io-partition.json`; (2) a part on an amplifier's inverting-input net belongs to that
   amplifier's package; (3) a part on an IC's non-inverting input or output net belongs to that IC; (4) otherwise
   the IC it shares most signal nets with, ties to the IC in the same `Island`, then the lower reference; (5) a
   part with no IC on its nets takes the owner of a part it shares a signal net with; (6) the rest go in a named
   "loose parts" row of their function. The report counts parts per rule. Rectangle area = sum of courtyards
   grown by 0.35 mm, times a routing allowance of 1.6 (ASSUMED, from the desk screen). Sum per function;
   compare with the free area before placing anything, and say so if a face is over about 80 % full. The
   comparison is made without the dropped headers.
3. **Plan the areas.** One rectangle or L-shape per function (the 31 `Block` values, split by `Island` where
   that reads better), set around the reservations, in rows or columns with a channel between rows. Channels
   (ASSUMED, reported): 2 mm between rows, 5 mm between functions, a 10 mm part-free strip in front of each
   `K_connector`. Rows run parallel to the nearest slot's long side. Write `area-plan.json`.
4. **Place.** Inside each area, IC by IC in rows: the IC, then its bypass capacitors (M1), then feedback and
   gain parts (M2), then the rest, each at the nearest free spot in its block rectangle. Blocks pack row by
   row, not around a centre.
5. **Adjust.** If a part or a must-keep does not fit, change the plan and place again. At most three rounds.
6. **Check and draw.** Run the checks below; render both faces with the cut-out, the areas and the block
   rectangles labelled.

## Checks on the candidate (pinned oracle, KiCad 10.0.6 through `scripts/kicad/run.sh`)

| # | Check | Passes when |
| --- | --- | --- |
| C1 | Every K footprint placed | each netlist component except the headers of Ruling 3 is inside the candidate outline, once; the dropped headers and `K-SERVICE` holes are listed |
| C2 | Courtyards, native DRC | no courtyard-overlap item |
| C3 | Reservations | no courtyard meets a link reservation, a fixing keep-out or the power entry site, and none lies in the cut-out |
| C4 | Schematic parity | the only differences are the dropped headers of Ruling 3, listed by reference |
| C5 | Fixed inputs | lock file, front boards, `link-gate.json` and the zudo-pd checkout unchanged before and after |
| C6 | Must-keeps | reported: M1 and M2 met for every part, or the part is named with its distance |
| C7 | Ratsnest length, before and after | reported, not gated: the sum of minimum-spanning-tree lengths over pad centres per net, rails apart, header pads left out on both sides, with today's board as "before" |
| C8 | Compromise list | every unmet goal and must-keep named with a figure; the step B fallbacks; the 64 protected nets tabled; the PD20 distances; parts per ownership rule |

Unconnected-item and other routing rows of the DRC are expected on a board with no copper and are counted only.
The owner judges from the pictures whether the layout is organized.

## STOP conditions

- The oracle is missing or is not KiCad 10.0.6. A missing oracle is a failure, not a skip.
- An input hash differs from the table, or zudo-pd is not at the pinned commit.
- A fixed input changes, or a file outside the study directory is written.
- The courtyard area a face needs exceeds its free area after reservations. Report the shortfall in mm² per
  face and per function.
- After three plan rounds a part is still unplaced: STOP and report it. A must-keep still unmet is listed with
  its distance under C8 and the run completes.
- Bounds: one work session of 4 hours wall time, 30 minutes per oracle call.

## NOT RUN, and effort

- **NOT RUN for this brief:** everything. It is a desk document; only file reads and read-only counts were
  made.
- **NOT RUN by the task, and still open after it:** routing, ERC, connected-copper evidence, the link gate's
  latch-reach verdicts against the new K neighbours (34 are "NOT SHOWN" today), the electrical check of the
  re-sited links, the front boards' displaced parts, check 5 as a whole, the physical fit of PD20, its legs,
  its plug and its wires in the case, PD20's heat and noise in the case, every PD20 requirement P1 to P5 (no
  PD20 change exists yet), the JL carrier on the wall, and adoption.
- **Effort, as estimates:** 1 review cycle for this brief; 1 work cycle for steps A and B; 2 to 3 work cycles
  for the mode, the area plan and the candidate; 1 review cycle for the result; then the owner's look at the
  pictures.

## Open question for the owner

1. **Cut-out size and wall.** x 4 to 116, y 8 to 98 is about 5 mm taller than the marked box and stands at
   the left side wall, where the USB-C cable leaves. Is that right?

The wire and plug questions of Revision 2 are now PD20 requirements P1 and P2 (DS-240). A proposed JL
connector-site change in step B is allowed by the manager and is reported. Questions 3 to 5 of Revision 1 are
Rulings 3, 7 and 8.

## Decision rows proposed for the manager

Not appended. The manager appends them.

| ID | Date | Decision | Decided by | Basis | Reverse by |
| --- | --- | --- | --- | --- | --- |
| DS-242 | 2026-11-29 | K re-placement brief Revision 3, with every correction of its independent review applied: step A the PD20 cut-out measured from the case wall on record (x 4 to 116, y 8 to 98 mm, 10,080 mm² per face) with five requirements on PD20 (P1 to P5) handed to zudo-pd under DS-240, each worded so that PD20 stays a general-purpose supply, K being placed against the P3 envelope without waiting for that pull request; step B hand-siting of the four JL links, `SLV-U1` and `K-SUP-1` that stand in the cut-out, with reported fallbacks (K site, proposed JL connector site, longer cable); step C placement by areas and rows with a six-step part-ownership rule. Hard constraints are physical only; two must-keeps (decoupling within 3.0 mm; feedback and gain parts within 5.0 mm of the inverting pin, ASSUMED) are reported, as are all goals; only an unplaced part stops the run. The candidate stays in `scripts/stack/studies/mc04_k_replace/`; GH harness headers and their `K-SERVICE` holes are left out; a block may change face; the rail-protection reserve keeps 5320 mm². Depth under JL fits by nominal figures only, NOT ESTABLISHED. Nothing adopted; #318 stays HOLD | Design authority (DS-03: Fable agent at high effort); manager rulings on Q3 to Q5 and on JL connector sites | `mc04-k-replace-brief-20261129.md` Revision 3; `reviews/mc04-k-replace-brief-review-20261129.md`; DS-237 to DS-241 | Owner message, or a STOP in the brief |

## What the independent reviewer should check

- The counts under "What K holds today", and the statement that K's poses come from the floorplan generator.
- The cut-out against the wall on record, and the list of sites inside it (four links, one sleeve, one
  support).
- The PD20 figures against zudo-pd at the pinned commit, and which of them are Board B records used for B20.
- The depth arithmetic, and that "fits by nominal figures" is not read as a fit.
- That the review's correction texts are entered as given (findings 1 to 8), and the one addition below.
- That the hard constraints are physical ones only, and that nothing in the checks brings a gate back in.
- The two must-keep distances, and whether the block rule (an IC and the parts sharing most signal nets with
  it) gives sensible blocks for shared parts.

## Revision log

- **Revision 1** (SHA-256 `5021593415b9963ab610e67b0fbcbcf90ae59e0cb36d8d48c84874c481dc5fc3`, head
  `6fc28951`). First issue, with an 8-pin inlet reservation under DS-235.
- **Revision 2** (head `0a25b275`). DS-238 supersedes DS-235; owner message of 21:43Z.
  - The inlet section and its reservation are removed. PD20 mounts as its own boards in a K corner cut-out
    (step A), with the depth comparison and three reported conflicts.
  - Step B added: the six link sites, the sleeve fixing and the K support in the cut-out are re-sited first.
  - The discarded circle placement is stated as a standing rule for all boards (proposed DS-239).
  - Manager rulings on Q3 to Q5 entered as Rulings 3, 7 and 8; the rail-protection reserve's size stated.
  - PD20 heat and noise separation added as a reported goal; power entry site added as H7.
  - No schematic copy of PD20 is planned; the first relayed reading of DS-238 (integration into K's schematic,
    tall parts on K's front face) was overridden before this revision and is not in it.
  - Proposed rows renumbered from DS-239.
- **Revision 3** (head `c6f1fdf6`; Revision 2 was SHA-256
  `22882cd8f8a76166e318c87256db354f09607dd3ca3201560cdadc2ea8992602`). After the independent review, ADMIT WITH
  CORRECTIONS. All applied, with the reviewer's text where given; none rejected.

| Finding | Applied |
| --- | --- |
| 1 HIGH, wall 6 mm further out | "Envelope" bullet replaced with the review's text; cut-out x 4 to 116, y 8 to 98; outline, H2 (58 + 4 links), conflicts 1 and 3 and the open question follow; JL-SUP-1 and JL-SUP-2 listed |
| 2 HIGH, DS-240 | section "PD20 changes" with P1 to P5 and `pd20-requirements.json` added; scope line and Ruling 6 changed; K placed against the P3 envelope |
| 3 HIGH, step B would stop | generator call replaced by hand-siting in `link-resite.json` with fallbacks (a) to (c), reported; the STOP line deleted |
| 4 HIGH, block rule | the six-step ownership rule replaces `cluster_order()` in method step 2 |
| 5 HIGH, M2 pins | amplifier list and pin table added under M2 |
| 6 MEDIUM, depth | two rows added to the depth table; B20-to-panel transform and the y 8 to 20 strip stated |
| 7 MEDIUM, gate | the must-keep STOP is now a reported compromise; C6 marked "reported" |
| 8a to 8g | `K-SERVICE` holes dropped with their headers (Ruling 3, H3, C1); channel widths; through-hole pad obstacle (H5 of the review is H6 here); the proposed row renumbered (now DS-242, DS-241 being taken); slot area per face; DS-99 note; comparison without dropped headers |

  Two additions beyond the review's text: a pin table under M2 that repeats the review's pin list, and a
  fourth column in the PD20 table saying how PD20 still serves as a general supply, both as the coordinator
  asked. The conflict 3 figure is corrected to the wall reference and says so.
