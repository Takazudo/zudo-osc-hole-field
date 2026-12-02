# JR pilot 5 result review (DS-315), 2026-12-02

Target: `scripts/stack/studies/jr_pilot5/` at `0350b6d5` (start `5439411b`; study commits 037dac7a and 0350b6d5;
manager commits ab730b8c and 84cc5643 in between, outside the study) against
`mc04-jr-pilot5-ground-fanout-brief-20261202.md` Revision 1. This is an independent review: it changes nothing except
this file. Both routed boards and the 8L copy are unvalidated drafts.

## Verdict: ACCEPT WITH RECORD FIXES

- **Gate rows:** every gate row holds. I recomputed the hashes, footprints, planes, rule files and via counts.
- **The fix:** it is sound and correctly scoped. The rerun classes 7, 8a and 8 are byte-identical to the stopped run,
  so the fix changed only class 9. Classes 1 to 6 are untouched by construction and by hash.
- **The STOP and every superseded attempt:** recorded honestly.
- **What needs fixing:** the record does not explain its headline: unsited pins fell by half, open edges barely moved
  and "no via site" edges rose. The 6L wall time is not on pilot 4's basis. The −12V regression on 6L is left out of
  the summary. None of these needs a rerun.

## Findings

### 1. NOT BLOCKING: the record gives no reason why unsited pins halved while open edges barely moved and "no via site" rose

- **Location:** README:155–204 (the comparison and the summary give figures only); `result.json:3885` (Comparison
  evidence: basis and table, no explanation).
- **Defect:** the coordinator asked whether the record explains this; it does not. From the records:
  - **Rail pins were already being joined later.** In pilot 4 the unsited rail and ground pins were mostly joined by
    class 8. Its distribution class had 336 deferred pins; pilot 5 has 28, and class 8 process time fell from
    4,974 s to 2,126 s. Rail edges were already few among the open edges: "no via site" rail edges number 11 (6L) and
    9 (8L) in pilot 4, against 6 and 6 here.
  - **"No via site" edges are almost all signal.** Signal edges are 189 of 195 on 6L (pilot 4: 172 of 183) and 178 of
    184 on 8L (pilot 4: 160 of 169).
  - **The ladder copper took signal sites.** Unsited signal pins rose by 15 (6L) and 14 (8L). Every lost signal pin
    has class 6 fan-out copper among its obstacles (`fanout-<b>.json` `signal_pins.differences`; none gained a site).
    23 (6L) and 27 (8L) bare pins are new at "no via site" ends, all of them unsited signal pins.
  - **"No channel" fell.** It went from 263 to 240 (6L) and from 138 to 120 (8L), which roughly offsets the rise.
- **Fix:** add these four points, with their figures, under "What the corrected fan-out changed and what is still
  open".

### 2. NOT BLOCKING: the 6L wall time is not on pilot 4's basis

- **Location:** README:183, :185; `result.json:3992` (12,970 s).
- **Defect:** the 12,970 s is made of four parts:
  - classes 1 to 5: 1,366 s;
  - the run that stopped in class 9, covering classes 6 to 9: 5,824 s;
  - the rerun of classes 7 to 9: 5,499 s;
  - stage 3: 281 s.

  The rerun boards after 7, 8a and 8 are byte-identical to the stopped run's (`8484c64d…`, `087285bf…`, `c36847f5…`),
  so that work was done twice. Pilot 4's 9,469 s is one pass, as is pilot 5's 8L figure (7,928 s). The basis is
  stated in prose at README:185, but the table cell reads as comparable.
- **Fix:** mark the 6L cell as two runs, and give a single-pass figure beside it: 1,366 s plus the rerun and stage 3,
  plus class 6's share of the stopped run, from its log.

### 3. NOT BLOCKING: the 6L −12V figures got worse and the summary leaves them out

- **Location:**
  - `result.json:2674` (21 −12V edges open without the fill; pilot 4: 15);
  - README:107 (class 8a 98 of 138; pilot 4: 109 of 138);
  - README:129;
  - README:200–204 (the summary).
- **Defect:** the 6L −12V tree lost ground: 6 more edges are open and 11 fewer class 8a connections were completed.
  The comparison table has no −12V row, and "What the corrected fan-out changed" does not mention it.
- **Fix:** add a −12V row to the comparison (pilot 4 and pilot 5, both branches) and a line to the summary.

### 4. NOT BLOCKING: the rule that gives an exposed pad no neck is disclosed only among the attempts

- **Location:** `s2_fanout.py:342` ("None for a pad within 0.01 mm of the centre"); README:151 (attempts);
  `result.json:455`–`460` (the rung b term application does not mention it).
- **Defect:** the brief says rung b "leaves the pad along the pad's long axis, away from the part's centre"
  (brief:66). An exposed pad sits at that centre, so the term has no direction for it. In the first record run, a
  rounding-noise direction sent a neck out of U7403.17. The executor's reading is that such a pad has no neck. That
  reading is right, because rung d covers exposed pads, and the change is disclosed with its cost. But it is a term
  application decided after a record run, and it appears only in the attempts list.
- **Fix:** add it to `term_applications`, with the brief's STOP line on inapplicable terms (brief:139) and why it was
  not invoked.

### 5. NOT BLOCKING: the README mentions only one of the two manager commits

- **Location:** README:3 (ab730b8c only); `result.json` Inputs (`manager_commits_outside_study` lists both).
- **Defect:** 84cc5643, which restores decisions.md rows, is outside the study and changes only `decisions.md`. The
  README does not mention it.
- **Fix:** name both commits in the README.

### 6. NOT BLOCKING: the exact check covers pads, tracks and vias only, and holes and edges rely on the DRC gate

- **Location:** `result.json:538`–`539`; `s2_exactclr.py:1`–`25`.
- **Defect:** this is not a soundness problem. The check is stricter than native DRC at the FH12 lands, because it
  uses the net-class clearance instead of the 0.20 mm custom rule, so it can only refuse more. Holes, the board edge,
  keep-outs and fills stay with the router and native DRC. The same raster undercut could in principle recur at a
  round hole or an edge arc. The per-class DRC gate would catch it as a STOP, so nothing could pass unseen. The
  README states the exclusions, but it does not say that the gate is the cover.
- **Fix:** one sentence in the README saying so.

## Confirmed: the fix is sound and correctly scoped

- **Gating:**
  - `s2_netroute.py:41`, `:65` installs the wrapper for its classes only (7 link, 8a m12, 9 rest);
  - `s2_route.py:1002`–`1006` installs it only when the class is `dist`;
  - classes 1 to 5 and class 6, which uses no router, do not load it.
- **Classes 1 to 6 are unchanged:**
  - the boards after class 5 equal pilot 4's (`0f0aaf87…` 6L, `76231908…` 8L);
  - 8L ran every class after the fix and still matches;
  - the 6L class 6 board (`d97059ee…`) predates the fix, and the replay with the final scripts reproduces it.
- **Only class 9 changed:**
  - the rerun boards after classes 7, 8a and 8 equal the stopped run's byte for byte;
  - one path was refused in all (6L class 9).
- **Test:**
  - the STOP track 56836089 is refused (0.249477 mm against 0.25 mm);
  - no pilot 4 class 7 to 9 row on either branch would fail;
  - no pad fell back to its polygon.
- **STOP geometry:** I recomputed sqrt(0.07² + 0.545²) − 0.25 − 0.05 = 0.2495 mm. The record labels the raster
  cause "inference, not traced", which is honest.
- **Record of the STOP:**
  - `stop-6l-class9.json` was committed in 037dac7a, before the fix;
  - nothing was widened;
  - the stopped classes 7 to 9, the proposals, the records and the class 9 DRC are in the durable copy;
  - all seven attempts are listed with their cost (README:145–153).

## Confirmed: the gate rows

- **Inputs:**
  - `git diff --name-only 5439411b 0350b6d5` touches 85 files: 84 in the study folder, plus `decisions.md`, which is
    the manager's;
  - no tracked file is over 1 MB;
  - the worktree is clean;
  - the lock is `297300b0…`.
- **Preparation:** the stage 1 board is `aaea92b8…`, and the 8L starting copy is `6fa391a5…`, the same as pilot 4's.
- **Placement and rule files:** all 1,004 footprint blocks on both final boards are byte-identical to the stage 1
  board's, and `.kicad_pro` and `.kicad_dru` are unchanged.
- **Planes:** there are no tracks on In1.Cu or In4.Cu (6L), nor on In1.Cu, In4.Cu or In5.Cu (8L). Vias number 3,342
  and 3,167, matching the record.
- **Neck geometry (`fanout-<b>.json` items):**
  - neck widths are 0.3 to 0.5 mm, with none under 0.20;
  - the longest neck is 1.35 mm, measured from the pad centre, which is stricter than the brief;
  - second segments are at class width (0.4 or 0.5 mm);
  - the longest join is 1.5 mm;
  - all 7 rung d vias lie inside TMUX7412FRRPR pad 17 (2.6 mm square, AGND), 0.55 to 0.95 mm inside the edge.
- **Rung c joins:**
  - 206 (6L) and 205 (8L) are counted as sited, with 0 disagreements against the native join check (`joins-6.json`);
  - the 2 joins that ended unconnected (TP990019.1 and TP990021.1) are listed and not counted;
  - on the final boards, only 2 open edges touch a rung c pin.
- **Fan-out:**
  - the 190 pins are listed, and 6 remain unsited (U7106.10 to U7606.10), all with an own-part share of 1.0;
  - the 26 and 27 signal differences are listed with their obstacles;
  - the stage 0 neck-down record shows 83 of the 190 pins inside an area.
- **Link connections (182 against 184):** the explanation holds.
  - The vias of U8414.6 and U8414.7 now lie 0.585 mm apart, under the 0.6 mm diameter, so they overlap.
  - U4346.9's stub meets U4346.8's via.
  - Both nets therefore reach class 7 with one island fewer. A link connection is a spanning-tree edge, not a fixed
    set.
- **DRC:**
  - the six forbidden types are 0 on both branches;
  - the capped types are named;
  - the uncapped dangling vias are 493 (6L) and 292 (8L);
  - parity is 0.
- **Reproducibility:**
  - class 6 replays (`jr-pilot5-r6l`, `-r8l`) give the same board after class 6, the same proposal and the same join
    check;
  - the dump differs only in the board path it names, which the record states.
- **Durable copy:** `sha256sum -c SHA256SUMS` in `/mnt/project-files/osc-fh12-variant/jr-pilot5/` is OK on all 190
  lines, and the list equals `durable-files.sha256`.
- **Exit:** PASS (exit 0) agrees with the brief's Exit row (brief:119).

## NOT RUN by this review

- **KiCad DRC, refill or routing reruns:** the recorded DRC files, the byte-identical replays and the byte-equal
  rerun boards were used instead.
- **A single-pass wall time for 6L:** that is finding 2's fix.
- **The NOT RUN items the brief lists (brief:145–157):** these stay NOT RUN. They include current in the necked
  ground stubs, and thermal effect and wicking at the vias in the exposed pads.
