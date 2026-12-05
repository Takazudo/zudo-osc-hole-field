# JR relief analysis result review (DS-314), 2026-12-02

Target: `scripts/stack/studies/jr_relief_analysis/` at `365c2ca8` (start `ac4c326b`) against
`mc04-jr-relief-analysis-brief-20261202.md` Revision 1. This is an independent review: it changes nothing except this
file. Every board involved is an unvalidated draft; no board was written.

## Verdict: ACCEPT WITH RECORD FIXES

The acceptance rows hold and no STOP was missed. I reproduced the consistency figures, the capture quotes and the ring
arithmetic. One record defect must be fixed before the lists feed the placement relief brief (finding 1). The "own
part" cause, as reported, hides a net-class term: 190 pins cannot fan out because of the Ground stub, not because of
where their part sits. The data that shows this is already in `pins-*.json`, so no rerun is needed.

## Findings

### 1. BLOCKING (record): most "own part" pins are blocked by the Ground stub width, and the README says nothing of it

- **Location:**
  - README:7, :9, :13 (the heading, the explanation and the table row);
  - `fanout_trace.py:21`–`22` (ties broken by kind order);
  - `pins-6l.json`, `pins-8l.json` (fields `class`, `main_cause.share`);
  - `jr_pilot4/s2_fanout.py:11` (Ground stub 0.50 mm).
- **Defect:** README:9 explains the 362 own-part pins this way: the own part takes 0.375 of the ring "on every
  two-pad part". The records show something else (6L; 8L agrees to within 1):
  - **Two-pad parts are only 6 of the 362.** The other 356 are multi-pad ICs.
  - **233 of the 362 are AGND pins.**
  - **190 pins have an own-part share of 1.0:** their own package rejects every candidate in the 3.0 mm ring. All 190
    are AGND pins: 184 on TMUX7412FRRPR and 6 on OPA4197IPWR.
  - **The cause is pilot 4's Ground stub (0.50 mm wide, 0.25 mm clearance).** On a 0.5 to 0.65 mm pitch package it
    reaches the neighbouring pad, so no shift, and no Default via size, can free these pins. The 41 extension pins at
    share 1.0 are all among the 73 with no shift found.
  - **The TMUX7412 roles unsited in every instance are Ground pads.** These are pads 3, 9, 12 and 14 (README:48–94);
    each of them appears 42 or 43 times among the unsited pins, always in the Ground class.
  - **334 of all 555 unsited pins are Ground class.**
  - **Ties are hidden:** 104 own-part rows tie with their next cause, 94 of them at 1.0 with M1 copper. They are
    broken by kind order, which only the script docstring states.

  The brief says this task's lists are the placement relief brief's input (brief:11). A reader of the README would
  look for placement relief where only a stub-width or via-in-pad term could help.
- **Fix:**
  - split the own-part row by net class and by share (1.0 versus less than 1.0);
  - name the Ground stub term as the cause of the share-1.0 rows, and tie the TMUX7412 "every instance" roles to it;
  - state the tie-break rule and the 104 tied rows in the README;
  - give the main-cause table by class as well.

### 2. NOT BLOCKING: the via-size measure cannot reach 340 of the 555 pins, and the README does not say so

- **Location:** README:257–264; `via-sizes.json` `legality_terms_with_size`.
- **Defect:** following the brief (brief:62), measure 6 varies only the Default via. 334 Ground and 6 Rails pins keep
  their via and stub, so at most 215 pins (6L) could change. The README heading reads as a share of all 555.

  Separately, README:259 says only the diameter and drill change. But `via-sizes.json` also records that the search
  starts at "the trial radius + 0.05 mm". That keeps the pilot's meaning, so it is not a STOP, but it should be
  listed with the other size-dependent terms.
- **Fix:** state the 215-pin ceiling (6L) and its 8L equivalent beside the table, and list the radius-relative search
  start.

### 3. NOT BLOCKING: the edges-at-stake rows do not add to their totals, and the per-block totals are missing from the README

- **Location:** README:11–17 (109+50+20+8+1 = 188 against 183; 8L 173 against 169); `analysis.json`
  `branches.*.measure3_edges.by_block_type`.
- **Defect:**
  - 5 edges (6L) and 4 (8L) end at two unsited pins with different main causes, so they count twice. The README does
    not say so.
  - Brief measure 3 asks for totals per block type as well (brief:51–52). These are in `analysis.json`, not in the
    README. On 6L they are envelope 65, offset 65, mix4_vca 40, wavefolder 9, no region 3 and noise 1.
- **Fix:** add the note on double counting and a per-block-type row.

### 4. NOT BLOCKING: the repeat denominator counts instances that lack the part, and one-instance types are set apart without saying so

- **Location:** `analysis.py:143`–`157`; `analysis.json` `measure2_repeats` (note "one instance on JR"); README:37–42.
- **Defect:**
  - **Denominator.** Roles are keyed by the library symbol, so package variants differ: 23 envelope roles and 27
    mix4_vca roles exist in fewer instances than their type has. The rule divides by all instances of the type, which
    has two effects:
    - 4 roles held only by E3 (OPA4197IPWR pads 1, 3, 5 and 12) are classed "single" although they are unsited in
      every instance that holds them;
    - 25 roles on 6L (26 on 8L) are unsited in every holding instance but are missing from the README's "every
      instance" list.
  - **One-instance types.** Under the brief's literal rule (brief:49), noise and wavefolder roles (1 of 1 instances)
    are repeating. The executor's reading, that a single instance cannot test a repeat, is defensible, but it is
    stated only in the JSON note.
- **Fix:** count the instances that hold the role, or report both denominators. State the one-instance reading in the
  README.

### 5. NOT BLOCKING: the sited-state reading and the extension are defensible but are not flagged as interpretations

- **Location:** `fanout_trace.py:23`–`32` (scope, and term (c): only previously sited pins are re-checked); README:96–98.
- **Defect:**
  - **Sited state.** The brief says "every other pin of the moved part's sited state unchanged" (brief:56). The code
    reads it as "sited pins stay sited": a gain is not a failure, and unsited pins are not checked. That is a
    reasonable reading, because a gain only helps, but the README presents it as the brief's term. The neighbours of
    a moved blocking part are also not checked; the brief does not ask for that.
  - **Extension.** Shifting pins whose main cause is their own part is outside the brief. It is recorded apart and is
    disclosed, which is right. 41 of its 91 pins have an own-part share of 1.0 and no shift can free them
    (finding 1); none was found.
  - **Heading.** It reads "35 of 57" without the caveat that only 10 shifts per branch also clear existing copper.
    The other 25 (6L) would need class 1 to 5 copper rerouted.
- **Fix:** label the sited-state reading as an interpretation. Exclude the share-1.0 pins from the extension, or mark
  them. Add "10 clear existing copper" to the shifts heading.

### 6. NOT BLOCKING: two earlier attempts and their script changes are not disclosed

- **Location:** `.circuit-cache/jr-relief-logs/run1.log:29`–`41`, `sizes.log`; script modification times; README
  (no mention).
- **Defect:**
  - A first full run failed after 1,455 s on a picture label (`KeyError: "another part's pad (opposite-face face)"`).
  - A size census run was killed at 530 s (exit 143).
  - `analysis.py`, `fanout_trace.py` and `readme.py` were changed afterwards (11:26).

  The final run started from empty folders, and its second run is byte-identical, so the figures stand. Pilot 4
  disclosed its failed attempts; this record does not. The logs are not in the durable folder either.
- **Fix:** list the two attempts and what changed in the scripts, and copy the logs into the durable folder.

### 7. NOT BLOCKING: `analysis.json` has no Reproducibility or Exit row

- **Location:** `analysis.json` `acceptance` (inputs, placement, coverage, consistency only); `reproducibility.json`;
  README:310–311.
- **Defect:** both rows are reported only in the README and in a separate file.
- **Fix:** add both rows to `analysis.json`, or point to `reproducibility.json` from it.

## Confirmed: Inputs, Placement, Coverage, Consistency, Reproducibility and the STOPs

- **Inputs:**
  - `git diff --name-only ac4c326b 365c2ca8` touches 21 files, all in the study folder, none over 1 MB;
  - the worktree is clean;
  - `inputs-before.json` and `inputs-after.json` are equal;
  - pilot 4's durable list at `ac4c326b` holds the 6L and 8L boards after class 5 (`0f0aaf87…`, `76231908…`), so
    the first STOP does not apply;
  - the circuit check passed before and after, and the regeneration changed no tracked file.
- **Placement:** no board was written; the stored boards equal their hash lines.
- **Coverage:**
  - every unsited pin has a cause row (555 and 558);
  - the main-cause and next-cause counts add up to 555 and 558;
  - repeating, single, one-instance and no-region pins add up to 555 (397+111+44+3) and 558.
- **Consistency:**
  - the 0.6/0.3 mm fan-out is 1,573/555 (6L) and 1,570/558 (8L), equal to pilot 4;
  - the bare-board 0.6/0.3 mm free and greedy counts for JR, JL and K equal `census.json` at `26ceffbe`;
  - edges at stake are 183 of 183 and 169 of 169.
- **Reproducibility:** the hashes of the 8 committed files equal those in `reproducibility.json`.
- **Durable copy:** `sha256sum -c` in `/mnt/project-files/osc-fh12-variant/jr-relief/` passes on all 13 lines, and
  the list equals `durable-files.sha256`.
- **Shift fixed parts:** the lock, locked footprints, FH12 connectors and mounting holes never move. Every found
  shift moves a C, D, R, RB or U part. The 10 per branch that clear existing copper match the shifts table.

## Confirmed: the via-ring arithmetic and the capture quotes are right

- **Capture identity:** I extracted the capture from circuit-dev-resources at `17ed3589`. The zip's SHA-256 is
  `abbf2c1e…`, and the main page's is `dd1c1999…`; both match the record.
- **Quotes:** I checked every quoted row (README:280–287) against the page text, word for word:
  - via hole size/diameter;
  - via hole-to-hole spacing;
  - plating;
  - position tolerance;
  - PTH annular ring;
  - inner-layer via clearance;
  - via to track;
  - 2 oz track and spacing.
- **No via ring row:** the page has no annular-ring row for vias; it names PTH pads, NPTH pads and blind slots only.
- **Ring arithmetic:** (0.6−0.3)/2 = 0.15 mm; (0.5−0.25)/2 = (0.45−0.20)/2 = 0.125 mm. The current 0.6/0.3 mm via
  is itself under the PTH row's 2 oz value of 0.254 mm, and the README's figures show this.
- **Acceptability:** whether any via size is acceptable is NOT RUN, as the brief requires.
- **The quoted cost note:** it covers 0.2 or 0.25 mm holes with a diameter below 0.45 mm. The README makes no cost
  statement of its own.

## NOT RUN by this review

- **Rerunning the analysis or the oracle:** I used the committed records, the durable copy and the byte-identical
  second run.
- **Checking pilot 4's Ground stub legality against fabrication or the design:** finding 1 only names the term.
- **The NOT RUN items the brief lists (brief:95–101):** these stay NOT RUN.
