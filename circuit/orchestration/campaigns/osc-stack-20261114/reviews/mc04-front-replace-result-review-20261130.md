# MC-04 front-board candidates JL, JR and P: independent result review

- Reviewed at OSC `641381e2`, worktree branch `local/cloud-engineering-20261127`.
- Scope: DS-269, DS-271 and DS-278 to DS-281; brief `mc04-front-replace-brief-20261130.md`, Revisions 1 to 5.
- Candidates:
  - JL `.circuit-cache/front-replace/run281/JL/board/osc-jack-left.kicad_pcb`, sha256 `125b4fd2940c260122aa137259c8e60ab6e3f440302f922f5cd6c58f2c48c137`
  - JR `.circuit-cache/front-replace/run281/JR/board/osc-jack-right.kicad_pcb`, sha256 `043da54c1b5f594955f04551caabaca6f8e3b2c71df8060e015f92423bcc7d81`
  - P `.circuit-cache/front-evict/run270/P/board/osc-control-routed-draft.kicad_pcb`, sha256 `a462f0dbf5efa8e31d345cc91cb52e08385e31c2aff0870ac0ab3056a4d1c04d`
- Records: `result-ds281.json` sha256 `81ff21bd…f00140`, `result-ds270.json` sha256 `e72a96bf…2c1da7`.
- Every board here is an unvalidated draft. All tracks and vias on JL and JR were removed; P's copper is void.
- Method: my own scripts read the oracle extracts (`after.json` against `before.json`) and do not import the
  study's measuring code. KiCad 10.0.6 ran only through `scripts/kicad/run.sh`.

## Verdict: ACCEPT WITH RECORD CORRECTIONS

Every acceptance figure in the record equals my re-derivation. Findings 1, 3 and 6 are record corrections. Findings
2, 4 and 5 are open risks for the owner to weigh before adoption; none of them changes a recorded number.

## Findings

| No. | Severity | Finding |
| --- | --- | --- |
| 1 | Medium, record | The record has no per-part front-face class list for the candidates. `heights.json` lists today's front parts. The gated counts are JL 163 and JR 167 (item 5). |
| 2 | Medium, open risk | Parts abut. The smallest bare courtyard gap between two movable parts is under 0.05 mm on JL and JR, and 0.015 mm to a locked front courtyard. K kept 0.35 mm. No acceptance item covers this (item 5). |
| 3 | Low, record | The census heading says today's boards are looser. That holds for the owner measure only. A measure that uses no owner shows the candidates about as loose as today (item 7). |
| 4 | Medium, open risk | M2 is 29.8 % and 37.8 % against 71 % on K. A hand pass would help: 58 pads on JL and 55 on JR are close misses (item 4). |
| 5 | Low, open risk | The 2.0 mm "M1 by via" rule is ASSUMED. No retained fact supports or forbids it for either IC type. Via sites are NOT RUN (item 3). |
| 6 | Low, record | P's DRC still reports the void routed copper: 184 clearance items, 28 shorting items and 136 unconnected. The record should state that these are not results (item 6). |
| 7 | Low, record | A reproduction in another directory cannot match byte for byte: nine to eleven files per step carry the run path, and `fixed-inputs.sha256` hashes two of them. One directory level deeper, DRC also reports 199 library issues, because the relative `fp-lib-table` path no longer resolves (item 8). |
| 8 | Low | The DS-281 claim that the M1 and M2 keep-check does not bind is taken from the record; I did not re-run it (item 9). |

## 1. All acceptance items equal the record

| Item | JL | JR | P |
| --- | --- | --- | --- |
| Footprints, candidate = today | 1081 | 1027 | 454 |
| Identity differences (uuid, value, footprint) | 0 | 0 | 0 |
| Pad-net differences (pads compared) | 0 (4153) | 0 (3776) | 0 (1740) |
| Fixed parts moved (fixed parts) | 0 (184) | 0 (179) | 0 (308) |
| Movable parts moved (face changes) | 811 of 897 (49) | 774 of 848 (22) | 54 of 146 (0) |
| Courtyard overlaps, bare outlines | 0 | 0 | 0 |
| Through-hole pad hits, outside outline, reserve hits | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 |
| Native DRC: courtyard violations, parity | 0, 0 | 0, 0 | 0, 0 |
| Links on the board clear (own DS-249 check) | 10 of 10 | 7 of 7 | 42 of 42 |
| M1 pairs: same face / by via / missed | 204 / 3 / 1 of 208 | 189 / 4 / 1 of 194 | 15 / 0 / 1 of 16 |
| M1 pair missed | C2251/U2219, 4.519 mm | C5223/U5203, 8.964 mm | C122/U102, 5.312 mm |
| M2 (today) | 39 of 131, 29.8 % (1) | 59 of 156, 37.8 % (4) | not applicable |
| Ratsnest, signals, mm (today) | 23,053.3 (24,762.9) | 23,367.2 (24,068.2) | 11,703.0 (11,555.0) |

- **Fixed inputs match.** The lock `297300b0…`, link gate `793b7f19…`, link re-site run 2e `1bdd7248…` and K run 2h
  `c12c1616…f3f21f` are unchanged. All 120 entries of `inputs.json` match the tree, and `inputs.json` equals
  `inputs-after.json`.
- **All 62 links: 7 fail, all net-only.** They are `P-K-P-L01.01.02`, `P-K-P-L01.02.01`, `P-K-P-L03.01`, `P-K-P-L08`,
  `JL-P-K-JL-L01`, `JL-P-K-P-L01.01.01.01` and `JL-P-K-P-L01.01.01.02`. My re-run of the tool gives the same file
  apart from the path. The smallest loop is 2.06 mm; 137 leads need trimming.
- **Own link check.** No body hit, no margin hit outside the exempt packages and no hit in the 10 mm tail zone on
  any of the 59 links that end on these boards. The zones equal the tool's.
- **JL DRC types** are silk only: `silk_edge_clearance` 4, `text_height` 43, `silk_overlap` 199, `silk_over_copper`
  199. The 499 unconnected items follow from the removed copper and are not results.

## 2. Strays equal the record: JL 29, JR 6, none over 40 mm

- JL: 29 parts over 10 mm from the owner pad, maximum D2327 at 32.094 mm from U2319. Packages: SOD-123 19,
  SOT-23 6, 1210 4.
- JR: 6 parts, maximum D7401 at 31.833 mm. Packages: 1210 4, SOT-23 2.
- Every named distance agrees with `remaining_named` to 0.0005 mm. The 29 and 6 are the same parts as in the record.

## 3. The seven via pairs are within 1 mm in plan; nothing retained makes them unwise

| Board | Pair | IC, block | Plan distance, rail pad to pad |
| --- | --- | --- | --- |
| JL | C2247 / U2217 | OPA4196IDR, F2 | 0.915 mm |
| JL | C2248 / U2217 | OPA4196IDR, F2 | 0.727 mm |
| JL | C5142 / U5113 | OPA4196IDR, W2 | 0.025 mm |
| JR | C4675 / U4647 | OPA4196IDR, E6 | 0.777 mm |
| JR | C6117 / U6105 | OPA4196IDR, N1 | 0.025 mm |
| JR | C6118 / U6105 | OPA4196IDR, N1 | 0.025 mm |
| JR | C7309 / U7302 | TMUX7412FRRPR, A03 | 0.089 mm |

- In each pair the IC is on the rear and the capacitor on the front. All are under the 2.0 mm limit.
- The owner bundles for OPA4196IDR and TMUX7412FRRPR retain no bypass-placement fact. So no named IC makes
  opposite-face bypass unwise on the evidence held, and none supports the 2.0 mm figure either. It stays ASSUMED.
- U2217 and U6105 each have both supply capacitors on the far face. They are the two pairs to route first.
- Whether a via fits at each pad is NOT RUN; it needs routing.
- The seven capacitors are GRM188R71H104KA93D, class C unregistered, now on the front. They carry the adoption gate.

## 4. M2 misses are mostly close; a hand pass would help

Distance from each inverting-pin network pad to its amplifier pin:

| Band | JL candidate | JR candidate |
| --- | --- | --- |
| Met: 5 mm or less, same face | 39 | 59 |
| 5 mm or less, opposite face | 9 | 14 |
| 5 to 7 mm | 22 | 12 |
| 7 to 10 mm | 27 | 29 |
| 10 to 20 mm | 23 | 25 |
| Over 20 mm | 11 | 17 |
| Median (today) | 6.7 mm (23.7) | 5.4 mm (18.3) |

- The misses are SOD-123 (53 on JL, 55 on JR), R0603 (35, 40) and C0603 (4, 2). None is an IC or a fixed part.
- The amplifiers with most misses are U2219 (11), U2319 (10) and U8116 (10).
- **A hand pass would help.** On JL, 49 pads sit between 5 and 10 mm and 9 sit within 5 mm on the other face.
  On JR the figures are 41 and 14. Whether free poses exist for them was not searched.
- Against K: run 2h met 702 of 988, 71 %. The candidates meet less than half of that share.

## 5. Front faces carry 345 and 339 movable parts; 163 and 167 of them are gated

| Class | JL front | JR front | Gate |
| --- | --- | --- | --- |
| A | 33 | 24 | none |
| B | 29 | 23 | none |
| C | 120 | 125 | none |
| C, unregistered | 83 | 76 | adoption gate |
| D | 49 | 49 | adoption gate |
| Unbound R0603 | 31 | 42 | adoption gate |
| Total (today) | 345 (302) | 339 (323) | 163 and 167 gated |

- Face changes: rear to front 46 on JL and 19 on JR; front to rear 3 on each.
- **Adoption-gate part numbers on the candidate fronts:** GRM188R71H104KA93D, RC1210FR-07499RL, LM393BIDR,
  OPA4197IPWR, BAV199,215 (JL only) and unbound R0603. This equals the list in `heights.json`.
- **RB2313 and RB2113** are RC1210FR-07499RL, class D, height ASSUMED, and both stand on the JL front.
- **Finding 1.** `result-ds277.json` to `result-ds281.json` and `placement.json` hold no per-part class list for
  the candidate fronts. The correction is to record that list and the two counts.
- **Finding 2.** 240 of 345 (JL) and 240 of 339 (JR) front parts stand within 1.0 mm of a locked front courtyard.
  106 and 112 of them are under 0.1 mm, the smallest 0.015 mm, and 65 and 82 are beside locked LEDs. DS-276 (1)
  permits this. The physical and optical check is NOT RUN. P's smallest gap is 0.13 mm.

## 6. P passes with one named miss, C122 at U102

- U102 is OPA4197IPWR, TSSOP-14, on the rear; it moved in DS-270. Its +12 V pin is pad 4.
- C122 moved from panel (122.78, 274.93) to (115.75, 264.25) and ends 5.312 mm from pad 4.
- Around pad 4 stand locked RV706 (a through-hole pot), R124, the locked GH header J900134 and C111. The other
  bypass capacitor, C121 on −12 V, is met.
- The compromise is acceptable as a named miss: one supply of one amplifier, with the limit of 4 misses kept.
  Whether a hand pose nearer than 5 mm exists was not searched.
- Seven P front connectors shifted 1.4 mm along the cable axis, inside the 2.0 mm limit. Their K ends equal the gate.
- P's ratsnest rises 1.28 %. OPA4197IPWR is on the adoption-gate list.

## 7. The third class does not show a loose placement against today, but both candidates are looser than K

- **The study's census reproduces on a re-run of its tool.** With its own-owner rule: JL today 513 against 278,
  JR 472 against 292; "other" parts 443 against 230 and 407 against 248. I did not rebuild the owner rule myself.
- **An owner-free measure agrees less strongly.** For each movable non-IC part I took the distance to the nearest
  other pad on a shared signal net of four pads or fewer.

  | Board | Over 10 mm | Over 20 mm | Over 40 mm | Median |
  | --- | --- | --- | --- | --- |
  | JL today | 127 | 44 | 14 | 5.24 mm |
  | JL candidate | 142 | 49 | 4 | 5.57 mm |
  | JR today | 113 | 42 | 11 | 5.00 mm |
  | JR candidate | 131 | 41 | 6 | 5.34 mm |
  | K run 2h | 457 of 2375, 19 % | | | 3.67 mm |

- By this measure the candidates are about as loose as today: slightly more parts over 10 mm, fewer extremes. They
  are much tighter to their ICs (M2 from 1 to 39 and from 4 to 59).
- **Third class.** The 230 and 248 "other" parts over 10 mm are no worse than today on either measure, so the class
  does not show a placement looser than today. It does show one looser than K: about 25 % and 24 % of parts are
  over 10 mm against 19 % on K, and M2 is 29.8 % and 37.8 % against 71 %.
- **Finding 3.** The heading should name its measure, or say "not looser than today".

## 8. The full chain reproduces; differences are path strings only

One run of DS-277, DS-279, DS-280 and DS-281 into `rv277`, `rv279`, `rv280` and `rv281` beside the recorded runs:
exit 0 in 24 min 42 s.

| Step | Files | Identical | Differ by run path only |
| --- | --- | --- | --- |
| DS-277 | 160 | 149 | 11 |
| DS-279 | 88 | 82 | 6 |
| DS-280 | 90 | 84 | 6 |
| DS-281 | 98 | 92 | 6 |

- The two candidate boards are byte-identical to the record (`125b4fd2…`, `043da54c…`).
- One of the six files is `fixed-inputs.sha256`. It hashes the DS-277 `after.json` files, which hold the board path.
- A separate DS-281 step one directory deeper gave the same boards and showed the library-path artefact (finding 7).

## 9. The executor's readings are acceptable, with two notes

**DS-280**

- **Unanchored.** Accepted. Counting parts that rules 2 to 4 left worse is the stricter reading.
- **Owner move (rule 2).** Accepted. It never succeeded on either board, so the reading changed no result.
- **Shoves and chains, shove faces, chain swaps.** Accepted. "No farther than it started" keeps the count honest.
- **Passive by package.** Accepted. It is safer than the reference prefix.
- **Note.** Owners were picked on the DS-277 placement. The README says so and gives the own-owner rerun.

**DS-281**

- **Nearest; own face on a tie; farthest first.** Accepted. All 13 moves and the 35 remaining distances re-measure
  as recorded.
- **Keeping M1 and M2.** Accepted as a rule. That it does not bind is the executor's result, not re-run here
  (finding 8).
- **Remaining strays.** Accepted. No other part moved between DS-280 and DS-281.
- **Net size.** Accepted. Counting fixed and jack pads makes the fan-out class small (18 and 0 parts), so it
  carries little weight in the census.

## NOT RUN

| Check | Reason |
| --- | --- |
| Routing, ERC, copper DRC | JL and JR have no copper; P's copper is void. |
| Via sites for the seven via pairs | Needs routing. |
| Part heights for class D, unregistered class C and unbound R0603 | No measured or registered height is held. |
| Physical and optical clearance beside jacks, controls and LEDs | Needs parts or vendor body drawings beyond the courtyards. |
| Free-pose search for the M2 close misses and for C122 | Outside a result review; it is the hand pass itself. |
| DS-281 run without the keep-check | Not re-run; taken from the record. |
