# Independent brief review: front-board re-placement around the FH12 sites (DS-271)

- Reviewed: `mc04-front-replace-brief-20261130.md` and the DS-271 row of `decisions.md`, at `912e3267` on
  `local/cloud-engineering-20261127`.
- Reviewer: independent reviewer (subagent), 2026-11-30. Read only; no run was made and no board was changed.
- Status of everything reviewed: unvalidated draft. The reviewer does not decide adoption.

## Verdict: ACCEPT WITH CHANGES — the method is sound, but the front-face height rule cannot be executed as written

The brief does not conflict with DS-239, DS-245, DS-248 (b), DS-264 or the project rules. Three changes are
needed before an executor starts (findings 1 to 3); the rest are clarifications that can be made in the same edit.

## What was checked, and how

- Board data: the DS-270 baseline extracts `.circuit-cache/front-evict/run270/{JL,JR}/before.json` (today's
  boards), `metrics.json` and `link-check-all.json` from the same run.
- Planes: `design/partition/partition.json` and `design/stack/geometry/stack-candidate.json`.
- Heights: the owner bundles under `.claude/skills/component-*/`, routed through the central inventory.
- Tools: `scripts/stack/studies/front_evict/` and `scripts/stack/studies/mc04_k_replace/`.
- Area and M3 figures below are my own rough counts from the extracts. They are indicative, not a screen result.

## The recorded planes support the 8.0 mm gap for both boards

- JL and JR: `face_z_mm` −10, F.Cu facing the panel, in both records. Panel thickness 2.0 mm, so the panel rear
  is at z −2 and the gap is 8.0 mm on both boards. The brief names JL only; JR has the same value.
- No other board lies in that gap over JL or JR. EL (about z −4.2 to −4.8 across the two records) covers y 164 to 277; JL and JR cover y 20
  to 164.
- The WQP518MA bundle states that the board-to-panel distance needs a physical coupon check. The 8.0 mm is a
  recorded plane, not a measured value. The brief lists the height check as NOT RUN, which is correct.

## Baselines quoted in the brief match the record

| Item | Brief | Record (`metrics.json`, today's board) |
| --- | --- | --- |
| M1 pairs | JL 208, JR 194 | JL 208 of 208 met, JR 194 of 194 met |
| M2 | JL 1 of 131, JR 4 of 156 | equal |
| Net-only link failures | at most 7 | 7 today (P-K 4, JL-P via K 3); JL-P-K-JL-L01 also has body and tail failures now |
| K run 2h | byte-equal | board SHA-256 `c12c1616…f3f21f` |

## Findings

### 1. HIGH: 87 % of the movable SMD parts have no recorded height, and 520 of them are on the front face today

Movable SMD parts (not locked, not through-hole): JL 897, JR 848, total 1745, in 15 exact part numbers plus one
group without a part number.

| Height record in the owner bundle | Part numbers | JL | JR | Total |
| --- | --- | --- | --- | --- |
| Maximum recorded | TMUX7412FRRPR (0.8 mm) | 55 | 43 | 98 |
| Nominal and tolerance only | RC0603FR-0710KL, RC0603FR-07100RL (0.45 ± 0.1), C0603C102J5GACTU (0.8 ± 0.07) | 75 | 55 | 130 |
| No height recorded | GRM188R71H104KA93D 402, BAS16GW-QX 324, RC0603FR-07100KL 196, RC1210FR-07499RL 164, BAT54S,215 98, OPA4196IDR 61, RT0603BRD07100KL 32, LM393BIDR 20, OPA4197IPWR 16, BAV199,215 9, OPA4197IDR 6 | 673 | 655 | 1328 |
| No part number on the footprint | R0603 of 1000 Ω, 5600 Ω and 22100 Ω | 94 | 95 | 189 |

- Parts with no recorded height: 1517 of 1745 (87 %). Read strictly ("recorded maximum height"), the nominal-only
  group joins them: 1647 of 1745 (94 %).
- Of the parts with no recorded height, 245 on JL and 275 on JR stand on the front face today. The brief says
  such a part "stays on the rear". It does not say what happens to one that is on the front now.
- Effect on room, from my rough count (courtyards plus 5 %, raw free area, not K's usable area):

  | Board | Combined fill, free choice of face | Rear fill if every part without a recorded maximum goes to the rear |
  | --- | --- | --- |
  | JL | 0.49 | 0.63 |
  | JR | 0.61 | 0.80 |

  The combined screen assumes that "SMD parts may choose their face". Under the height rule almost none may. The
  screen would pass on a figure the placer cannot use, and JR's rear would start near the limit before link
  zones and fragmentation between jack pins are counted. Both eviction passes failed on these rear faces.
- Heights exist outside the bundles: `mc04_c3_latch_heights/evidence.json` holds sourced maxima for the Yageo
  0603 resistors (0.55 mm), BAS16GW (1.3 mm) and BAT54S (1.1 mm), and an unregistered Murata excerpt (0.9 mm).
  The brief allows the owner bundles only.
- Change needed, one of:
  - record the maximum heights in the owner bundles first (11 part numbers; bind a part number for the 189
    resistors), following `circuit/WORKFLOW.md`, then run the screen; or
  - state in the brief which other record counts as a recorded height, whether nominal plus tolerance counts,
    and whether a front-face part without a height stays or moves.

### 2. HIGH: the screen must apply the face rule, and "usable free area" needs a definition

- Compute the screen per face with the height rule applied, not only as one combined figure (finding 1).
- "Usable free area" is not defined in the brief or in `front_evict/`. K's driver computes a usable figure;
  name that definition or give one. On these boards the free area is cut into strips by 100 (JL) and 80 (JR)
  jack courtyards on the front and their pins on the rear, so the definition changes the result.
- Say whether "the DS-245 allowance" means need plus 5 %, and whether the decoupling bands of DS-245 (2) count.

### 3. MEDIUM: M3 has no tool and no definition an executor can apply

- No script measures M3. `metrics_front.py` measures C1, C2, C4, M1, M2 and the ratsnest only.
- Needed in the brief: which nets count (AGND reaches most jack sleeves, so ground and rails must be left out);
  whether an IC wired to a jack pin is a "part" under M3; the distance measured (pad centre to pin centre, any
  face, since jack pins reach both faces); and that pots do not occur on JL or JR.
- By my reading (signal nets only, any part, pad to nearest jack pin on the net), today's boards meet M3 for 19
  of 110 parts on JL (17 %) and 7 of 86 on JR (8 %); the farthest are 65 to 80 mm away. The 95 % goal is far
  from today's layout and pulls IC blocks toward fixed jack pins, against "each IC kept with its block" where a
  block serves several jacks. The brief lists M3 under "Must-keeps" but accepts it as "reported, with a goal".
  State which it is, and report today's figure beside the result.
- M3 must be met by rectangles and rows, not by a nearest-to-jack search (finding 9).

### 4. MEDIUM: the link-zone rule does not name the face

The front connectors sit on the rear faces of JL and JR, and the link check tests rear-face courtyards plus
through-hole pads. Written without a face, the rule would also bar front-face parts opposite a connector. The
same face-blind test was the run 2g finding that DS-266 corrected. State: rear face, plus through-hole leads
from either face.

### 5. MEDIUM: the fixed list omits the partition reserves, and the GH headers need a ruling

- `partition.json` reserves on JL are not in the fixed list: `future-output-protection` [120, 143, 176.5, 161]
  (rear), `seam-rear-carrier`, `seam-front-lip` and the UNSELECTED-BULK rectangles (5 mm maximum height). JR has
  its own. Step 0 mentions "keep-outs" without naming them. List them, or say they are released.
- GH headers are listed as fixed. They are locked SMD parts on the rear: 31 on JL (2,514 mm² of courtyard) and
  30 on JR (2,581 mm²). K run 2h carries no GH header, and DS-248 (a) drops them from the link check. As fixed
  obstacles with no mate their courtyards equal about 14 % of JL's and 20 % of JR's remaining free rear area, by my
  rough count. This may be
  intended; the brief should say so, since it bears directly on the screen.
- Also fixed and not listed: the six load-wire terminals per board and the locked panel LEDs (43 on JL, 59 on
  JR). "Every locked part" covers them; "panel-hardware courtyard" should say that it means every locked
  front-face part, LEDs included.

### 6. MEDIUM: the STOP list is shorter than DS-245's, and a failed acceptance has no stated outcome

- Not in the brief's STOP list, though DS-245 stops on them: any courtyard overlap or reservation hit; a face
  above 1.00 after re-planning; any change to parity or footprint count; a part other than an IC left unplaced
  after three rounds; a hand-placed IC outside its rectangle (DS-264 (2), cited under Method only).
- DS-245 (4) edge overlaps (at most 1.5 mm, at most 15 ICs): say whether they apply here.
- The brief does not say what follows a failed acceptance item, or whether JR starts if JL fails.
- "At most 2 % of pairs missed": state the rounding. Rounded down this is 4 pairs on JL and 3 on JR.

### 7. MEDIUM: the brief assumes the link sites are final, but net allocation is still open

DS-248 (e) puts net allocation before front-board re-placement. The brief lists net allocation and FH12
footprints as NOT RUN, and all 7 net-only failures are on links that touch JL or P. If the allocation changes a
connector size or adds a link, a fixed site changes and the re-placement must be repeated. This is an accepted
order change, not a conflict, but it should be recorded as a trigger, with DS-248 (e) named.

### 8. LOW: the K method is not a tool that can be pointed at JL or JR

`k_rows.py` is specific to K (outline, cut-out, K reservations, `osc-core.json`). The executor must write a new
placer. The inputs it needs exist: every JL and JR footprint but four carries a `Block` field (JL 20 values,
JR 19), and `io-partition.json` gives the bypass pairs. Missing from the brief: who draws the first area plan
(on K the design authority's hand plan came first), and how the "INTERFACES" blocks (37 parts on JL, 36 on JR)
are treated.

### 9. LOW: no conflict with DS-239, DS-245, DS-248 (b), DS-264 or CLAUDE.md, with two notes

- DS-239: function rectangles and rows, compromises reported, no displacement-step gates. Consistent. M3 is a
  locality rule on jack boards; the brief should repeat that a radial nearest-to-jack placement is not allowed.
- DS-245 and DS-264: fill 0.95 per face, three rounds, the hand rule and the 10 same-face spills carry over.
  The 0.90 combined screen is new and stricter. No trimmer stands on JL or JR, so the trimmer line is moot.
- DS-248 (b): jacks never move; SMD parts move by rectangles and rows. Consistent.
- CLAUDE.md: positions come from the lock (rule 1); drafts stay unvalidated and unrun checks are NOT RUN
  (rule 2); the study works on copies and writes nothing under `design/`, `boards/` or `footprints/` (rule 3);
  KiCad 10.0.6 through `scripts/kicad/run.sh` (rule 4). The brief does not mention starting with
  `bash scripts/checks/regen-all.sh` (rule 3) or `pnpm circuit:check` before and after; add both.
- Finding 1's remedy touches owner bundles, which rule 7 puts under `circuit/WORKFLOW.md`.

### 10. LOW: smaller points

- Quote the fixed hashes in the brief: the lock `297300b0…`, K run 2h `c12c1616…`, `link-gate.json`
  `793b7f19…` and the `link-resite-run2e.json` hash.
- M2 "not below today's board" means at least 1 pad on JL and 4 on JR. It is measurable but nearly empty as a
  gate; the 60 % goal carries the weight and is reported only.
- "Fill" in the acceptance table should name the same definition as the screen.
- Re-running runs 2e, 2g, 2h and both eviction studies is about seven minutes each for the K runs; the brief
  could say once per board or once at the end.

## Answers to the five questions

| Question | Answer |
| --- | --- |
| Executable as written, nothing ambiguous? | No. Findings 1 to 6 leave choices to the executor that change the result. |
| Fixed inputs and STOP rules complete? | No. Partition reserves are missing and the GH headers need a ruling (5); the STOP list is short of DS-245 (6). |
| Acceptance measurable with existing tools? | M1, M2, courtyards, parity, ratsnest, link checks and reproducibility: yes (`metrics_front.py`, `link_check_all.py`, `repro_compare.py`). M3, fill, spills and the screen: no tool for these boards yet; M3 and usable area also lack a definition (2, 3). |
| Front-face rule against planes and heights? | The 8.0 mm gap holds in the records for JL and JR. The 3.0 mm limit cannot be applied: 1517 of 1745 movable parts have no recorded height, 1647 have no recorded maximum (1). |
| Conflict with DS-239, DS-245, DS-248, DS-264 or CLAUDE.md? | None found. One order change against DS-248 (e) to record (7); two CLAUDE.md steps to add (9). |

## NOT RUN

| Item | Reason |
| --- | --- |
| The step 0 screen itself | Read-only review; my area figures are rough counts on raw free area. |
| Any placer, DRC or link-check run | Not part of a brief review. |
| A search of circuit-dev-resources for the missing height sources | The private repository was not consulted; the bundles and the in-repo studies were. |
| Height of any part against the panel | No hardware; the brief lists it as NOT RUN. |
