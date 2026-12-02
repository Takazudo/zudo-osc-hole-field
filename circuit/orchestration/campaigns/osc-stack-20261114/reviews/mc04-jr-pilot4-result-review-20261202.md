# JR pilot 4 result review (DS-313), 2026-12-02

Target: `scripts/stack/studies/jr_pilot4/` at `fd956a24` (start `5efa19c6`; commits a4bd9144, c6dcbe9a, 75a23461,
fd956a24) against `mc04-jr-pilot4-stackup-brief-20261202.md` Revision 1. This is an independent review: it changes
nothing except this file. Both routed boards and the 8L copy are unvalidated drafts.

## Verdict: ACCEPT WITH RECORD FIXES

Every gate row holds and no STOP was missed. I recomputed the hashes, footprints, zones, plane tracks and comparison
figures, and they match the record. The superseded 8L run is disclosed honestly. The findings below are record and
wording fixes. None of them changes a gate row, the Exit row or a headline count.

## Findings

### 1. NOT BLOCKING: per-type DRC counts of 199 are capped and are not named as capped

- **Location:**
  - `result.json:3982`, `:4012` (`via_dangling/warning: 199`);
  - `result.json:3997`, `:4027` (`capped_counts` names `unconnected_items` only);
  - README:76.
- **Defect:** KiCad's DRC engine stops reporting a type after 199 items. In the final DRC of both branches,
  `via_dangling`, `silk_over_copper` and `silk_overlap` are each exactly 199
  (`.circuit-cache/jr-pilot4-{6l,8l}/stage3/final/drc.json`). The stage 1 board already shows silk at 199, and the
  8L copy check shows 199 `lib_footprint_issues`. These figures are floors, not counts. The brief's DRC row requires
  "capped counts named" (brief:125). The zero counts of the forbidden types are not affected.
- **Fix:** name these types as capped in both `capped_counts` and the README. Give the true `via_dangling` count from
  the board, or write "at least 199".

### 2. NOT BLOCKING: on 6L, class 7 changed more than the budget, and the README credits the budget alone

- **Location:**
  - `stack.py:20`, `:24`; `s2_netroute.py:135` (no −12V fill guard and no −12V plane from class 7);
  - `result.json:328` (term application);
  - `route-6l.json:3054` (In3.Cu fill in 15 islands after class 7; pilot 3 had 1);
  - README:67, :153 ("Link nets gained under the larger budget").
- **Defect:** the brief says "Class 7 runs with the new budget" (brief:71). The rule that nothing depends on the fill
  sits at branch level (brief:75), and the executor applied it from class 7 on. That reading is defensible and is
  listed in `term_applications`. But it makes 6L class 7 differ from pilot 3 in two ways:
  - the budget;
  - link copper may now cut the fill.

  Pilot 3's class 7 shows no `rule` causes (budget 84, no channel 17), so the budget probably explains most of the
  gain. The README should still not attribute the gain to the budget alone.
- **Fix:** in the README class 7 row and in the line at README:153, say that on 6L the fill guard was off from class 7.
  Also list it as a choice beside the budget.

### 3. NOT BLOCKING: the 6L comparison count still lets the In3.Cu fill join −12V

- **Location:** README:134, :144; `open-edges-6l.json` (14 −12V edges); `result.json` −12V row (15 without the fill).
- **Defect:** the Comparison row uses the refilled basis as the brief requires (brief:127). On 6L that basis still
  counts the fill as connection. The 446 therefore holds 14 −12V edges, against the 15 of the −12V row. The
  difference is small, but 6L's premise is that nothing depends on the fill.
- **Fix:** add a footnote under the table: "6L, with the In3.Cu fill removed: 15 −12V edges (446 counts 14)".

### 4. NOT BLOCKING: "8L −12V: PASS" reads as complete while 2 −12V edges stay open

- **Location:** `result.json:3274`–`3291`; README:18, :89–90.
- **Defect:** the brief's term (brief:121) is "−12V plane one area, pins with no tap listed". It sets no 0-edge target.
  The plane is one area and the pins are listed:
  - 4 fan-out pins have no site;
  - 2 distribution islands are untapped;
  - 2 −12V edges are open.

  "PASS" is literal, but beside "6l: OPEN" it implies 8L −12V is complete.
- **Fix:** use the status "one area (term met); 2 −12V edges open".

### 5. NOT BLOCKING: the M2 rung figures use a different measure from pilot 3's README

- **Location:** README:63 ("pads by rung 67, 11, 74"); `result.json:644` (`rung_counts` 67/11/78,
  `pads_by_rung_joined` 67/11/74); pilot 3 README:45 ("67 rung 1, 11 rung 2, 78 rung 3").
- **Defect:** the 6L class 3 is byte-identical to pilot 3's. A reader comparing the two READMEs sees 74 against 78
  and may think they differ. Pilot 4 gives pads joined by rung; pilot 3 gave rung counts.
- **Fix:** label the measure, or give both.

### 6. NOT BLOCKING: the superseded 8L attempt is disclosed, but its cost has no figures

- **Location:** README:30–38; `result.json:315`; `result.json:4207` ("the superseded 8L attempt not included");
  `.circuit-cache/jr-pilot4-logs/s2-8l-superseded-filled-stopped-in-class7.log`.
- **What is right:** the record states the cause:
  - the copy was saved filled, so the run started from 1,711 instead of 2,810 edges, with a fan-out set of 1,282;
  - the run was stopped in class 7;
  - it was rerun in fresh folders behind a 2,810 = 2,810 gate;
  - three earlier script errors wrote no board.

  The superseded board, its `s8-make.json`, the class 6 record and the logs are hashed in the durable folder.
- **Defect:** the record gives no figures for that attempt's cost: the heavy guard ended it at 1,587 s (exit 143,
  killed), and the copy took 37 s.
- **Fix:** add the attempt's wall and process time to the Method or Comparison notes, marked as excluded.

### 7. NOT BLOCKING: the wrappers that set the branch environment are neither tracked nor durable

- **Location:** `.circuit-cache/jr-pilot4-logs/` (`run6l.sh`, `run8l.sh`, `run8.sh`, `run3.sh`, `repro.sh`,
  `durable.sh`, `probe8.py`, `zones_probe.py`, `zp.py`); `durable-files.sha256` lists only their logs.
- **Defect:** a replay needs the following settings, which live only in these wrappers:
  - `JR4_STACK`;
  - `JR4_START_BOARD`;
  - `HEAVY_GUARD_MAX_RUN` (18,000 s = 14,400 + 3,600, as the brief requires).

  The Scripts row names the variables but not the commands.
- **Fix:** give the exact invocations in the README, or copy the wrappers into the durable folder with their hashes.

## Confirmed: the gate rows and STOP conditions hold

- **Inputs:**
  - `git diff --name-only 5efa19c6 fd956a24` touches 63 files, all under `scripts/stack/studies/jr_pilot4/`;
  - no tracked file is over 1 MB;
  - the worktree is clean;
  - the lock hash is `297300b0…8dbe8`.
- **Preparation:** `jr-pilot4-prep/stage1/board-stage1.kicad_pcb` is `aaea92b8…`.
- **6L equality:** `jr-pilot4-6l/stage2/board-after-6.kicad_pcb` is `d7a59897…`, equal to pilot 3's board after
  class 6 in its durable list.
- **8L copy:** I compared the top-level s-expression blocks of the stage 1 board and the copy (`6fa391a5…`).
  - All 1,004 footprints and the setup, general and outline blocks are byte-identical.
  - `.kicad_pro`, `.kicad_dru` and `.kicad_sch` are byte-identical.
  - The zones differ exactly as described:
    - removed: +12V In4.Cu and −12V In3.Cu;
    - added: −12V In4.Cu, +12V In5.Cu and no-signal In5.Cu.
  - The layer list is F, In1 to In6, B, and no zone is saved filled.
  - `s8_run.sh` gates parity, error items, poses, plane areas and the 2,810 open edges through `scripts/kicad/run.sh`.
- **Placement:** footprint blocks on both final boards are byte-identical to the stage 1 board's.
- **Planes:**
  - final boards have no track on In1.Cu or In4.Cu (6L), nor on In1.Cu, In4.Cu or In5.Cu (8L);
  - plane areas are recorded after every class;
  - 8L's three planes stay one area.
- **Parity and DRC:** every class gate is 0 errors and 0 parity, with earlier copper unchanged on both branches. The
  final forbidden types are 0.
- **Exit:** PASS (exit 0) agrees with the brief's Exit row (brief:130). No STOP condition is met.
- **Run conditions:** the branches did not overlap in time. Every routing script predates the 6L run; only
  `s8_make.py`, `s8_run.sh` and `s3_result.py` changed later.

## Confirmed: reproducibility and the durable copy

- **8L transform:** `jr-pilot4-r2/s8/osc-jack-right.kicad_pcb` is `6fa391a5…`, the same as the run's copy.
- **8L classes 1 to 6:** the boards after classes 1 to 6 and the class 1 to 6 proposals in `jr-pilot4-r1` are
  byte-identical to the run's. The class 6 DRC summaries are equal on every field.
- **Durable copy:** `sha256sum -c SHA256SUMS` in `/mnt/project-files/osc-fh12-variant/jr-pilot4/` is OK on all 197
  lines, and the list equals `durable-files.sha256`. It holds:
  - both final boards;
  - the 8L copy;
  - the per-class proposals and records;
  - the replays;
  - the superseded copy;
  - the logs.

## Confirmed: the comparison table matches the records, and only wall time differs in basis

- **Recomputed from the boards:**
  - vias: 3,241 (pilot 3), 3,378 (6L), 3,267 (8L);
  - track length by layer agrees within 1 mm.
- **Pilot 3 column:** matches pilot 3's records at ab15af28.
- **Sort counts:** 183/263 (6L) and 169/138 (8L), with no "other", match `open-edges-*.json`.
- **Wall time:** the bases differ. Pilot 3's figure is its second run including stage 1; the 6L and 8L figures
  exclude stage 1 and the superseded attempt. This is disclosed at README:148 and `result.json:4090`, `:4146`,
  `:4207`.
- **Via in pad:** pad-centred via legality was judged on the board after class 6 (brief:56). Later copper can only
  block more, so README:157's "at most 16" is a correct upper bound.

## NOT RUN by this review

- **KiCad DRC or refill reruns:** the recorded DRC files and the byte-identical replay were used instead.
- **A count of `via_dangling` items above the 199 cap:** that is finding 1's fix.
- **The NOT RUN items the brief lists (brief:155–167):** these stay NOT RUN; `result.json` `not_run` lists them.
