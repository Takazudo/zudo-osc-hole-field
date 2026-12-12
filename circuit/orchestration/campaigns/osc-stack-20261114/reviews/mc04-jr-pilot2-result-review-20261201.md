# JR pilot 2 result review: ACCEPT AFTER 2 RECORD FIXES; the row verdicts and the exit FAIL are honest

2026-12-01. Independent review of the JR pilot 2 run under `mc04-jr-pilot2-routing-brief-20261201.md`
Revision 3 (DS-309). Scope: commits df7bf902, 7e6bd287, b2d2af78, d5977b1c and 86c3ea63, from start commit
84753730.

Read-only, except this file. Cheap checks only, with no KiCad, DRC or router run:
- records and scripts in `scripts/stack/studies/jr_pilot2/`;
- cache hashes in `.circuit-cache/jr-pilot2-*`;
- `sha256sum -c` of the durable copy;
- branch A's Freerouting log;
- `git` ancestry and diff.

Every board here is an unvalidated draft. Nothing is adopted, and #318 stays HOLD.

The run kept the brief. Every FAIL row is reported as FAIL, no STOP was missed, and the reproducibility claims
hold where I could check hashes. Two statements that feed the design authority's method decision must be corrected
before they are used:
- the K estimate mixes two counting bases;
- the README says 11 M2 pads have "no path at all", but branch B joined 4 of those 7 open nodes.

## Inputs pass: the executor's commits touch only the study folder

`git diff --name-only 84753730 86c3ea63` lists only `scripts/stack/studies/jr_pilot2/` paths. The five commits form
a straight line on 84753730.

80210541 and e65bd592 are not ancestors of 86c3ea63; they are on the manager line merged at 269944d0. The Inputs
row's empty `tracked_changes_since_start_outside_study` is therefore correct.

## Exit FAIL with no STOP is right

Classes 3, 4 and 5 of stage 2 are incomplete:
- taps: 5 AGND pins have no site;
- M2: 49 of 56 nodes;
- distribution: 3 AGND taps and 2 reference nets are open.

Revision 3 makes each of these a failed row, not a STOP, and the run continued as the brief says. Against the
records:
- Escapes are 280 of 280, with 118 link stub-end vias; M1 is 194 of 194; M3 is 5 of 5.
- The rung counts are `{1: 65, 2: 11, 3: 69, 4: 11}`, and no rung-4 pad was completed.
- The three distribution crossings, at 67.6, 90 and 90°, are inside 60 to 90°.
- The via-in-pad is used only at TP990013, TP990015 and TP990017.

Completion, Critical nets final and Planes are honestly FAIL. Branch B leaves 458 open edges (`final/edges.json`,
board `8a3af36b…`). 98 of 182 critical nets are open: 94 link nets, 3 M2 nodes and −12V.

## Branch A ran correctly, and attempt 2 was correctly not run

`.circuit-cache/jr-pilot2-a1/routing-work/freerouting.log` has one stage line: "Auto-routing stage started … for
1249 unrouted items". It has no pass line of any kind.

Attempt 1 was `--no-fanout --max-passes 2`, with 2 threads on 4 CPUs (`nproc`), 4096 MB heap and a 7,200 s limit.
It ended `TIMEOUT DRAFT` at 7,201.1 s with no session. Neither attempt-2 case holds: the log has no routing-pass
line, and the run did not end normally.

The DSN check (113 structure keep-outs matched; 6 image entries from the 4 NPTH holes) agrees with the brief. The
branch A board is the common base, `a5ed2ccf…`, as the brief requires.

## Reproducibility holds where hashes can be compared

I compared these hashes myself:
- Stage 2 board `01db8e89…` and stage 2b common base `a5ed2ccf…` are equal in `jr-pilot2-prep` and `jr-pilot2-r2`.
- Branch B's `board-after-b3` (`8a3af36b…`) and `prop-b3.json` (`8f4436f4…`) are equal in `jr-pilot2-b` and
  `jr-pilot2-b2`.

The first branch B run took under 7,200 s, so the brief requires a full second run, and one was done.

## Durable copy is complete: 68 entries, all hashes match

`sha256sum -c SHA256SUMS` in `/mnt/project-files/osc-fh12-variant/jr-pilot2/` passes for all 68 entries. The branch
boards equal the cache boards, and `study/README.md` and `study/result.json` equal the committed files.

## −12V In3.Cu islands: A has 6, all joined; B has 21, 5 not joined

- **A (the common base):** 6 islands, none needing a join. The 2,123.8 and 30.9 mm² islands were joined at
  stage 2b.
- **B:** 21 islands, and 5 hold −12V vias that do not reach the main fill (127.4, 41.3, 39.3, 38.7 and 33.1 mm²).
  The README's counts are right. N2 covers what they leave out.

## R1 BLOCKING (record): the Method row's K estimate mixes counting bases

**Location:** `result.json` Method; README "Method" and "Which method …"; `branch-b.json`.

**Defect.** The per-connection figure and the K count it is multiplied by are counted differently:

- **Numerator and denominator.** The 5.15 s divides 2,806.9 s by 545 completed connections. The 545 is the common
  base's refilled count (1,003) minus branch B's refilled count (458).
- **K's count.** `stage0.json` `item6_counts.boards[1].native_unconnected_edges` is 10,679, taken with zones as
  saved. It sits beside JR's as-saved 2,810.
- **What branch B routed.** Branch B built its connections from `grid_dump.py` islands of the board as saved:
  177 + 1 + 1,868 = 2,046, the common base's as-saved count. It therefore spent time on about 1,040 connections a
  refill would close. Its board carries 3,312 mm of Ground and 3,570 mm of Rails track, against 1,294 and 1,613 mm on
  the common base.
- **Time basis.** `time.process_time()` excludes the per-class oracle apply and DRC.

The 54,997 s estimate is therefore a product of two different bases. It is not "ASSUMED linear": it is
inconsistent.

**Fix:** "Method states one basis. Either use K's native open edges after an in-memory refill (`s0_edges.py …
refill` on `jr-pilot2-k`) times 5.15 s, or use the as-saved basis throughout: time ÷ (2,046 − branch B's as-saved
open edges) × 10,679. Report both, with branch B's wall time beside its process time. The README's method section
says that branch B routed connections a refill would have closed, and gives their Ground and Rails track length."

No re-run is needed. Both counts come from read-only native scripts.

## R2 BLOCKING (record): "no path at all" for the 11 rung-4 pads is contradicted by branch B

**Location:** README "Inverting nodes left open" and "What the class order and rung 4 showed"; `critical.json`
`m2.rung4_pads` requests.

**Defect.** The README says none of the 11 pads has any path on this board, so they "need placement changes".
Branch B (class 3, "M2 7 of 11 connections") joined 4 of the 7 open nodes on a fuller board. U4148.6, U7206.9,
U7306.9 and U7406.9 are absent from `branch-b.json` `open_by_net`. One of the pads it reached is R7225.2, 33.09 mm
away.

The diagnostic's result is `search_exhausted` under its own bounds:
- the rail tracks as plan-view keep-outs;
- a 40 mm window;
- the grid router's conservative raster.

It does not establish that no path exists.

**Fix:**
- "The diagnostic found no path under its bounds (rail plan-view keep-out, 40 mm window, raster margins).
  Branch B later joined U4148.6, U7206.9, U7306.9 and U7406.9, with no rung limit. List each join's vias, layers
  and length, and whether it crosses rail copper in plan view.
- The placement requests for those four nodes' pads (D4120.1, R7225.2, R7325.2, R7425.2) are marked 'joined in
  branch B'. Only U7309.9, U7406.13 and U8418.6 remain open on the result board."

## N1 non-blocking: the stage 2b −12V join goes beyond the stage 2b terms, and is not repeated after branch B

**Location:** `s2b_run.sh`, `prefan.json` `minus12v_In3_islands`, README stage 2b.

The brief joins islands after classes 3, 4 and 5 only. The 2b join is reasonable and applies equally to both
branches. But the README then declines to join branch B's 5 islands "because the brief joins only after classes 3
to 5".

**Fix:** list the 2b join in the Scripts row as a change beyond the terms, and say the two choices are not
symmetric.

## N2 non-blocking: branch B halves the main −12V fill, and the method section should say so

On B the main In3.Cu island falls from 12,309 mm² (common base) to 6,778 mm², split into 21 islands, after 5,520 mm
of In3.Cu track. For a method choice this is a plane cost beside the 545 connections.

**Fix:** add the figure to "Which method …".

## N3 non-blocking: the script fixes are within the terms or stricter

- **`s2_islands.py`.** Joined by native connectivity: more exact than geometry.
- **`s2_join12.py`.** A via pair with a 0.4 mm Rails-class track is the M2 term's allowed join. It is applied to
  islands holding −12V vias as well as pads, which is harmless.
- **`s0_edges.py`.** `BuildConnectivity()` after an in-memory refill is a correctness fix (7e6bd287). Every refilled
  count reported (stage 2's 1,006, the common base's 1,003, branches' 458 and 1,003) comes from runs at or after
  that commit.
- **`s2b_prefan.py`.** The +0.01 mm margin is stricter than the term. It removed two 0.1995 and 0.1976 mm items.
- **`s2b_run.sh` island join:** see N1.

## N4 non-blocking: the Preparation row records the stage 1 resume check as null

`result.json` Preparation has `stage1_board_equal_on_resume: null`, while `resume.json` records `equal: true`
(`aaea92b8…`).

**Fix:** carry the value across.

## N5 non-blocking: the Requests row omits the tap pins with no site

U7506.10, U5203.9, TP990019.1, TP990021.1 and TP990023.1 (class 3), and the 3 open AGND distribution taps, are not
in Requests. TP990019, 21 and 23 are likely the same kind of fenced terminal as TP990013, 15 and 17.

**Fix:** add them as requests, with the via-in-pad question for the three terminals.

## N6 non-blocking: branch B's M2 joins have no via or layer record

The Figures row asks for vias and rung per pad. The four nodes joined in class 3 have none.

**Fix:** add them (also needed for R2).

## N7 non-blocking: Freerouting tried to send analytics; `--network none` blocked it

The log shows DNS failures for `api.freerouting.app`. No outward action occurred.

**Fix:** record it as an observed attempt, so later runs keep `--network none`.

## Project rules were kept

- No part moved: 0 of 1,004 on both branches; lock byte-equal.
- KiCad ran only through `scripts/kicad/run.sh`.
- The router image is digest-pinned and offline.
- Heavy runs went through the guard, with no queue wait recorded.
- No tracked file outside the study changed.
- Nothing is called validated, and the NOT RUN list matches the brief.
