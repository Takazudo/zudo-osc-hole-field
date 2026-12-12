# Independent result review: K run 2e candidate (DS-256, DS-262)

- Reviewed commit: `52af8131` on `local/cloud-engineering-20261127`
- Reviewer: independent result reviewer (subagent), 2026-11-30
- Scope: `scripts/stack/studies/mc04_k_replace/` run 2e record, the bulk outputs under
  `.circuit-cache/mc04-k-replace/run2e/`, the run 2f record, and DS-250 to DS-262.
- Status of everything reviewed: unvalidated draft. Nothing here validates, qualifies or releases a board.
  The reviewer does not decide adoption.

## Verdict: ACCEPT WITH CORRECTIONS as the K candidate record; one HIGH placement defect must be recorded or fixed first

Checks C1 to C8, the lock, the reservations, the link check and reproducibility all hold when re-derived
independently. The record misses one stranded IC block (U6101) and carries several stale statements; these are
listed below. The stranded block is present in runs 2d, 2e and 2f alike, so it does not change the 2e/2f comparison.

## C1 to C8 hold on an independent re-derivation

All figures below come from my own scripts reading `run2e/fixed/board/k-after.json` and the board file, not from
`metrics.json`.

| Check | Record | Re-derived | Result |
| --- | --- | --- | --- |
| C1 count | 3669 parts | 3677 footprints = 3669 parts + 8 K-SUP; none missing, none extra, none outside the outline less 0.30 mm, none in the cut-out | equal |
| C2 courtyards | 0 `courtyards_overlap` | own box test: 0 overlaps and 0 gaps under 0.35 mm (F 2080 parts, B 1589 parts); native KiCad 10.0.6 DRC from my own run: 0 courtyard violations (types present: `silk_edge_clearance` 31, `text_height` 4, `silk_overlap` 199, `silk_over_copper` 199; 499 unconnected, expected with no routing) | equal |
| C3 reservations | 0 hits | 62 link sites (6 re-sited, L03 to L08) from `link-gate.json` plus `link-resite-run2e.json`, fixings, PE-J67, core keep-outs: 0 hits; no through-hole part or trimmer changed face | equal |
| C4 parity | pass, 12,598 pads | `metrics.json` of my own run reports 0 pad-partition differences; DRC `schematic_parity` 0 | equal (see NOT RUN) |
| C5 fixed inputs | 13 files | all 13 SHA-256 values match the working tree | equal |
| C6 M1 | 620 of 629 | 620 of 629 | equal |
| C6 M2 | 666 of 988 | 666 of 988 | equal |
| C7 ratsnest | 75,716.6 mm signals | 75,716.6 mm; rails 3758.1 / 3027.5 / 3329.3 mm; nets on both faces 367 | equal |
| C8 PD20 distance | 20.53 mm (U2201) | 20.53 mm (U2201) in my run's `metrics.json` | equal |

The board carries no tracks, vias or zones. The 46 plan areas do not overlap; the smallest gap is 2.0 mm.

## Lock is byte-equal

`design/grid/placements.lock.json` SHA-256 is `297300b067fd646624b9e501791163fa2d60702862b61568753bf92e5b88dbe8`
before and after my run. `git status` is clean after the run; the zudo-pd checkout is untouched.

## Reproducibility holds: my run gives the same board, byte for byte

I ran `run2e.sh` once into `.circuit-cache/mc04-k-replace/review-2e/run` (6 min 51 s, exit 0) and compared it with
the record using `repro_compare.py`.

- `fixed/board/k-candidate.kicad_pcb`: SHA-256 `355a866c…27f5f9` in both.
- 78 of 90 files are byte-identical. The other 12 differ only in the output directory string
  (`review-2e/run` against `run2e`) and, in the two `fp-lib-table` files, in one more `../` of relative depth.
  After replacing the directory string, 10 of the 12 have no remaining difference; the two `fp-lib-table` files
  differ in that one line only. This is the path dependence `run2e.sh` states in its header.
- All 70 files in `bulk-manifest-run2e.json` match their recorded hashes.

The recorded 90-of-90 result (`reproducibility-run2e.json`) was made with both runs in the same directory name;
my run in a different directory confirms it apart from the path strings.

## Link check reproduces: 38 of 62 failing, none on the K side

Re-running `link_check_ds249.py` on the record board gives output byte-identical to
`link-check-run2e-ds249.json`. The failures are front-board body, latch-margin and tail-zone hits, seven loops
0.66 mm under the 2.0 mm minimum, three net mismatches against the current P board and three JL-P pass-through
nets. No `K_end` entry fails. The hard part of the K-side tail zone is the slot, which C3 tests independently
(0 hits). I counted 455 K courtyards inside the 10 mm goal zones; these are goal items, not failures, under DS-249.

## Hand decisions match the record, with one exception (U219)

- N1 rear against the cut-out and the H1 face move (DS-254): present; `run2c-log.json` `moves` is `["H1"]`.
- Layout carry-over: `area-plan-run2e-layout.json` differs from the run 2d layout only in the two band edges
  111 to 119 and metadata.
- DS-247 moves: R2395 (21.97 to 6.73 mm) and R2393 (14.59 to 11.23 mm). DS-254: C1607 moved 13.91 mm. The 18
  other far parts are not moved, with reasons.
- U6101 hand pose (278.0, 24.5) is applied as recorded. See the HIGH finding.
- U219: DS-256 says its hand placement carries over, but run 2e sets no `KR_HAND`; U219 is placed by the tool
  ("in its area (rows full)") and `hand_placements` lists U6101 only. See finding 4.

## Cut-out, PE-J67 and B20 geometry match DS-256

- Edge.Cuts outline: (98,8) (314,8) (314,246) (258,246) (258,292) (4,292) (4,118.5) (98,118.5), panel frame.
- Cut-out x 4 to 98, y 8 to 118.5 = B20 envelope [1, 6.5, 96, 116.5] plus 2 mm where K borders it.
- B20 holes: H5 (5, 10.5), H7 (92, 10.5), H4 (92, 112.5), H6 (5, 112.5).
- PE-J67 [98.3, 86, 108.3, 106], both faces, clear of every other reservation.

## L03 re-site is consistent with PE-J67

K connector [108.02, 108.05, 114.12, 133.65], slot [100.37, 110.1, 101.87, 131.6], front connector
[88.62, 108.05, 94.72, 133.65], cable C26618, needed 39.84 mm, loop 10.16 mm, no member beyond its class
distance. The K connector stands 2.05 mm from PE-J67 (1.05 mm with the latch). This margin is small and depends
on the provisional PE-J67 position.

## H4/H6 erratum and the DS-262 (4) records are present

`pd20-rotate-study-run2e.json` carries `panel_standoff_fallback_status: not used (DS-251)`,
`h4_h6_inside_jl_outline`, `b20_front_fasteners` (at most 6.0 mm, captive or fitted before K and JL) and
`erratum_run2d`. The same file and `result-run2e.json` still carry older statements that contradict them; see
findings 2 and 5.

## Findings, ranked by severity

### 1. HIGH: U6101 (NOISE2) stands 141.6 mm from its function and the record does not say so

- U6101 keeps the run 2c hand pose at panel (278.0, 24.5), rear face. Under DS-254 the N1 rear rectangle moved
  to [100, 10, 135.3, 96]. U6101 now stands inside M4A's rear rectangle [275.5, 10, 312, 96], 141.6 mm from N1's.
- Its block went with N1: C6110, R6101, R6102, C6101 and C6102 are 144.6 to 144.7 mm from U6101; C6103 is
  175.6 mm away.
- C6110 is U6101's supply bypass, 143.86 mm from the supply pad. It is one of the nine M1 misses and the only
  one that is not a 3.04 to 3.12 mm near-miss.
- `result-run2e.json` gives `ics_outside_their_area: []` and does not name C6110. DS-247 correction (1), which
  counts U6101 as outside its area, is not applied. DS-245 (1) placed U6101 "beside N1"; that no longer holds.
- The same poses are in runs 2d and 2f, so this is a defect of the DS-254 carry-over, not of the run 2e changes.
- Correction: record U6101 as outside its area and C6110 as an M1 miss by name, or re-site U6101 with its block
  under a new hand decision. A re-site changes the board and needs a new run; that is for the design authority.

### 2. MEDIUM: the PD20 depth stack still uses the DS-250 pad

`pd20-rotate-study-run2e.json` computes depth with a 1.0 mm pad at 20 % (0.8 mm). DS-251 sets 4.0 mm free and
3.2 mm compressed. With 3.2 mm every PD20 plane moves 2.4 mm forward: the tightest gap falls from 8.10 to about
5.7 mm, J7 top to JL rear from 7.8 to about 5.4 mm, and the cable clearances from 18.0–19.8 to 15.6–17.4 mm.
The file also still prints the screw-head "CONFLICT" that DS-251 resolved. No gap goes negative on these
figures, but the recorded margins are overstated. All values are ASSUMED; physical fit is NOT RUN.

### 3. MEDIUM: J6/J7 panel coordinates disagree between three records

- `result-run2e.json` `power_entry` status: (89.5, 81.5) and (89.5, 94.5).
- `pd20-rotate-study-run2e.json`: (89.5, 102.5) and (89.5, 89.5).
- DS-252/DS-261 B20 positions (94, −4) and (81, −4) map to panel (90, 100.5) and (90, 87.5), centre y 94.

PE-J67 spans y 86 to 106, centre 96. It covers the last two readings and not the first. PE-J67 is PROVISIONAL,
so the 2.05 mm L03 margin above may move again.

### 4. LOW: U219 is not a hand placement in run 2e

DS-256 and `result-run2e.json` line 153 name U219 (DS-246) as a carried hand placement. The run does not apply
it. Correct the wording or apply the pose.

### 5. LOW: stale statements in `result-run2e.json`

- `pd20_fixing_on_K`: "owner choice pending; case floor recommended" (DS-251 decided this).
- `pd20_standoff_sites.verdict`: "H4, H5, H6, H7 need panel standoffs" (DS-262 (4) marks the fallback not used).

### 6. LOW: spilled-passive and outside-area counts depend on the rule used

- The record's 43 spilled passives = 29 "nearest free spot on the face" plus 14 "face-kept (spill)". Confirmed.
- By owner distance: 27 same-face spills (median 14.1 mm, maximum 30.7 mm) and 16 face-kept trimmers (maximum
  64.0 mm, RV2111). 18 spilled parts stand inside another function's rectangle.
- `metrics.json` counts 56 parts geometrically outside their rectangle (1 IC, U7105 by 0.56 mm, allowed by
  DS-245 (4)); my own count is 61 plus 26 without an area, and it includes U6101. The difference is that the
  tool leaves the hand-fixed part out.
- 42 ICs are placed "in its area (rows full)"; 25 ICs stand at 90°.

## Opinion on DS-262: the rule was applied correctly, and its outcome should be revisited

Keeping run 2e follows DS-262 as written: run 2f has 22 spilled passives against a limit of 15, and the second
run was not made. That application is sound. The outcome is not: on every measure in the acceptance list, and on
my independent checks, run 2f is equal to or better than the candidate it failed to replace.

| Measure | Run 2e (kept) | Run 2f (not adopted) |
| --- | --- | --- |
| Spilled passives | 43 | 22 |
| of which same-face (owner distance max) | 27 (30.7 mm) | 7 (38.7 mm) |
| of which face-kept trimmers (max) | 16 (64.0 mm) | 15 (37.0 mm) |
| M2 | 666 of 988 | 704 of 988 |
| M1 | 620 of 629 | 620 of 629 |
| C7 signals ratsnest | 75,716.6 mm | 74,356.0 mm |
| C8 | 20.53 mm | 28.28 mm |
| K-side link failures | 0 | 0 |
| Own checks (count, courtyards, reservations, areas) | pass | pass |
| Native DRC courtyard violations | 0 (my run) | 0 (recorded run, not re-run by me) |
| Two identical runs | PASS | NOT RUN |

- The limit of 15 is an absolute threshold that run 2e itself misses by a wider margin (43). The rule compares
  run 2f with the limit, not with run 2e, so it keeps the candidate that is worse on the very item that failed.
- 15 of run 2f's 22 spills are face-kept trimmers that cannot change face. No re-balance of rectangles removes
  them, so a limit of 15 on the total is close to unreachable for any plan of this kind. Counting same-face
  spills only, run 2f has 7.
- Run 2f does have one worse figure: its largest same-face spill distance (38.7 against 30.7 mm). U7105 also
  moves in run 2f. Neither is on the acceptance list.
- Run 2f's missing evidence is its second identical run and an independent native DRC. Both are cheap (about
  7 minutes each). Run 2f also carries the U6101 defect unchanged.

Recommendation to the design authority, who decides: revisit DS-262. Either restate the spill limit (relative to
run 2e, or excluding face-kept trimmers) and complete run 2f's second run, or record explicitly that run 2e is
kept despite being worse than run 2f on spills, M2, C7 and C8. If the U6101 block is re-sited, a new run is
needed in any case, and it should start from the run 2f layout unless there is a reason not to.

## NOT RUN

| Item | Reason |
| --- | --- |
| Routing, ERC, connected-copper evidence | The candidate has no copper; outside this study step. |
| Physical fit, open-actuator height, cable loops on hardware | No hardware; all heights and pads are ASSUMED. |
| C4 parity by an independent method | Not re-implemented; I relied on the study's `metrics.json` from my own run (0 pad-partition differences) and DRC parity 0. |
| Run 2f second identical run and native DRC by me | Not requested as a run; run 2f was checked on its recorded outputs only (own geometric checks pass). |
| J6/J7 positions against zudo-pd | zudo-pd is read-only and its positions are not final (DS-258 search open). |
| JL re-placement for the proposed JL connector sites | Not part of run 2e; the front-board link failures stand until it is done. |
| A second reproduction in a third directory | One run was requested; it matches the record. |

## Review artefacts (not tracked)

- `.circuit-cache/mc04-k-replace/review-2e/run/` and `run.log`: my reproduction.
- Scratch scripts and outputs under the session scratchpad only. No file was written outside the repository
  cache and the scratchpad.
