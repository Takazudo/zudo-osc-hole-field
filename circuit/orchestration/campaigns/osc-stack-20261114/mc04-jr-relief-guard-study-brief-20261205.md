# MC-04 JR relaxed-guard relief study (DS-337)

Revision 2, 2026-12-05. Design authority DS-03. Bounded executor brief.

Manager note (Revision 2): the pre-launch review's corrections are applied as written. The guard slack reaches every
place the base-distance rule is enforced; the other-instance search is defined; the R0 comparison, the met-flag cap,
the M2 met check, the owner sentence, the guard-only count and a per-run search cap are added.

## Purpose

Give option 1 of the DS-336 owner card ("Re-place parts with a looser rule") a measured figure. The block relief
study (DS-327, `1d8e7f4b`) left 204 parts without a seat. Its review found two limits that the study did not
separate: 69 parts were never seat-searched, and the guard "no M1 or M2 distance grows" rejected seats. This study
measures each limit.

## Status and limits

- Every board is an unvalidated draft. Every board made here is a scratch relief, not a candidate.
- Nothing is adopted. #318 stays HOLD. No tracked board, definition or generated page changes.
- Take no outward actions. No commits outside the study folder and this campaign folder. No push without the
  manager's word. No force push, no amend.
- Hardware positions stay fixed: `design/grid/placements.lock.json` stays byte-equal
  (SHA-256 `297300b067fd646624b9e501791163fa2d60702862b61568753bf92e5b88dbe8`). Jacks, controls, FH12 connectors,
  mounting parts and every part the relief study held fixed stay fixed.
- One KiCad oracle: 10.0.6 through `scripts/kicad/run.sh`. A missing oracle is a failure, not a skip.
- Run `pnpm circuit:check` before the first edit and after the last.
- Heavy runs go through `bash $HOME/.claude/scripts/heavy-guard.sh -- <command>`, in the background. This study
  queues behind JL classes 3 to 6 of the JL fan-out check.
- Sibling repositories are read-only. English only.

## Where

| Item | Value |
| --- | --- |
| Worktree | `/home/user/wt-a` |
| Study folder (new) | `scripts/stack/studies/jr_relief_guard/` |
| Source of scripts | `scripts/stack/studies/jr_block_relief/` at `1d8e7f4b`, copied by an edit table |
| Base board and inputs | the same pinned inputs as the block relief study's base trial; record each path and SHA-256 |
| Durable copy | `/mnt/project-files/osc-fh12-variant/jr-relief-guard/` with `durable-files.sha256` |
| Scratch | `.circuit-cache/jr-relief-guard/` |

Scope is JR only. K and JL are not run.

## Script changes

- Copy the scripts with an edit table as in the JL fan-out check (`apply_changes.py` pattern): each edit has file,
  line, old text, new text, reason and class.
- Classes: "board data", "correctness" (output byte-identical with the edit alone) and "ruled method change"
  (cites DS-337). "Other" must be empty.
- Two ruled method changes are allowed, each behind a parameter:
  1. `guard_slack_mm`: wherever the block relief study compares an M1 bypass distance or an M2 node-pad distance
     with its base value (`Guard.fast` and `Guard.ok` in `levels.py`, and `guards()` in `rb_lib.py`, used by the
     family verdict in `levels.py` and by `proof.py`), the distance may exceed its base value by at most this
     amount. At 0 every comparison is the original. Level 1 is not run in this study (its rows are not reported),
     or, if `run_board` cannot skip it, its records are reported apart and not used.
  2. `search_other_instances`: a part whose pad lies in a reserve of another instance is seat-searched once, in its
     own region instance, against the reserves of both instances, unless it was already moved; a part is moved at
     most once per run. Counts of parts without a seat are given both as entries and as distinct parts. When off,
     these parts stay unsearched as before.
- Not relaxed at any step: an M1 or M2 same-face "met" flag may not be lost; no M3 met flag changes; the count of
  node pads over 10 mm may not rise; courtyard, region, keep-out and reserve terms are unchanged.
- The routing trial (classes 1 to 6) is the block relief study's trial, unchanged. Do not add the DS-332 exact
  filter here, so that figures stay comparable with 229.

## Runs

| Run | `guard_slack_mm` | `search_other_instances` | Purpose |
| --- | ---: | --- | --- |
| R0 | 0 | off | control: must reproduce level 2 of `1d8e7f4b` |
| R1 | 0 | on | effect of the 69 unsearched parts alone |
| R2 | 0.5 | on | guard relaxed, small step |
| R3 | 1.0 | on | guard relaxed, middle step |
| R4 | 2.0 | on | guard relaxed, large step |

The steps are ASSUMED study values, not design rules.

Met flags cap the effect: a met M1 pair may grow only to 3.0 mm and a met M2 row only to 5.0 mm, whatever the slack.

## Stages

### Stage 0: inputs and control (STOP gate)

1. Record the commit, the input hashes and the lock hash.
2. Run R0. Its level record, its scratch board and its class 6 proposal must equal level 2 of `1d8e7f4b` by hash
   (process-time fields excepted, as in that study's reproducibility terms); the new parameter fields, if written, are
   the only other exception and are listed; compare with the JR level 2 files of the durable copy `jr-block-relief/`
   (`records/moves-jr/moves-L2.json`, `scratch/jr-L2/osc-jack-right.kicad_pcb`, the jr-L2 class 6 proposal). Expected figures: 114 parts moved,
   4 face changes, 204 entries without a seat (191 distinct parts), 222 unsited signal pins.
3. STOP if R0 does not reproduce. Report the first differing item.

### Stage 1: level search for R1 to R4

For each run record:

- parts moved, face changes, parts without a seat, split as before (searched with no legal seat; unsearched);
- of the searched parts with no seat, how many had every tried seat rejected by "guard (pad centres)" or "guard"
  (12 of 135 on `1d8e7f4b`);
- courtyard area of parts without a seat, with the count of parts it covers stated beside it;
- the distance cost: per M1 pair and per M2 row that grew, base and new distance; then the count grown, the
  median and the largest growth, and the largest resulting absolute M1 and M2 distances;
- met flags lost (must be 0) and M3 changes (must be 0).

### Stage 2: geometry and guards on each scratch board

- The geometry and guard checks of the block relief study (its stage 3 items 1 and 2), with the guard evaluated at
  the run's slack.
- `guards()` gains an M2 met-flag check (class "ruled method change", DS-337); at 0 slack on the `1d8e7f4b` boards it
  adds no failure.
- Native DRC on each scratch board before routing: no new error-severity item against the base, and parity 0.
- Fixed parts untouched; lock byte-equal.

### Stage 3: routing trial, classes 1 to 6

- Run the trial on each scratch board that passes stage 2. Skip a run whose scratch board equals an earlier run's
  by hash, and say so.
- Report per run: escapes of 280, M1 pairs of 194, M2 nodes of 56, class 6 connections and completed, unsited
  pins by class, and unsited signal pins beside the base figure of 229 and the level 2 figure of 222.
- State the connection-set note of the earlier study: class 6 works on a different connection count when parts
  move, so the figures are not on one set.
- Native DRC after each class: 0 errors and 0 parity, else STOP for that run and continue with the next run.

### Stage 4: result

- One table, R0 to R4: parts moved, parts without a seat, unsited signal pins, change against 229, M1 and M2
  pairs grown, largest growth.
- One sentence for the owner card, of this form: "With bypass and node distances allowed to grow by up to X mm,
  N signal pins still have no via site (229 on the base, on a different connection set); M pairs grew, the largest
  by Y mm."
- One picture per run: the base against the scratch board, moved parts and unsited pins marked.
- State plainly that the figure is unsited pins, not open connections.

## Bounds

- Wall budget: 6 hours of run time in total, wait time excluded and reported separately. At the budget, finish the
  running step, record the remaining runs as NOT RUN with the reason, and report.
- Each run's level search is capped at 45 min; at the cap the run is recorded as NOT RUN (search time) and the next
  run starts.
- The seat search may use the prefilters of the earlier study. No other speed change.
- One attempt per run. A failed run is recorded in `attempts.json`, not retried with other settings.

## STOP conditions

- R0 does not reproduce level 2.
- A fixed part moves, or the lock hash changes.
- A met flag is lost or M3 changes on an accepted move.
- The "other" change class is not empty.
- The oracle is missing.
- A file outside the study folder, the scratch folder or the durable folder would change.

## Acceptance table for the README

| Row | Condition |
| --- | --- |
| Inputs | hashes equal their pins; lock byte-equal |
| Changes | edit table complete; "other" empty |
| Control | R0 equals level 2 of `1d8e7f4b` |
| Level search | R1 to R4 recorded with the distance cost |
| Geometry and guards | pass on every scratch board used in a trial, or the rejection listed |
| Trials | classes 1 to 6 with 0 errors and 0 parity per run, or the run's STOP listed |
| Result | table, owner sentence, pictures |
| Durable copy | hash list written and checked after the write |
| `pnpm circuit:check` | before and after, with exit codes |

README headings state the verdict. End with a NOT RUN list with reasons.

## NOT RUN by design

- Classes 7 to 9 and the swap pass: open connections after a relaxed placement are not measured.
- Any electrical check beyond the M1, M2 and M3 distance terms: loop area, stability, crosstalk.
- K and JL.
- Region, outline or board-split changes.
- A second run for reproducibility; if time remains inside the budget, repeat the best run's stages 1 to 3 once and
  compare under the DS-287 terms.

## Revision log

| Rev | Date | Change |
| --- | --- | --- |
| 1 | 2026-12-05 | First issue (DS-337) |
| 2 | 2026-12-05 | Pre-launch review corrections applied (manager note at the top) |
