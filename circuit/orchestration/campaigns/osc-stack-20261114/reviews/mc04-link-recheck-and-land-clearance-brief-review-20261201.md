# MC-04 step 7 link re-check brief and FH12 land clearance brief (DS-288): independent brief review

- Reviewed at OSC `03558f41`, read only. No source was edited and no generator was run.
- Brief A: `mc04-link-recheck-brief-20261201.md`, Revision 1, sha256 `7a7fc6a9631ad8b4b1d79e600e246a99a2188ab070f7aa6f26f0cc0106ba8238`.
- Brief B: `mc04-fh12-land-clearance-brief-20261201.md`, Revision 1, sha256 `0557250b83a7806e61fde37000feec2d868a72687e2141a246f8d372ede3a6fc`.
- The precondition of both is met: the focused check of the stage 3 re-run passed (`769a1aad`).

## Verdict: ACCEPT WITH CHANGES; three blocking findings, each a small wording fix

Both tasks are feasible with the tools and records that exist. A1, B1 and P1 make a STOP or an acceptance row
fire by construction, so they must be fixed first. B2 is not a defect of the brief, but it decides what B can
reach: no usable fabricator record is retained today, so B will stop after stage 1.

## Findings

| No. | Verdict | Finding |
| --- | --- | --- |
| A1 | blocking | "No FH12 pad is without a net" fires on the 248 mounting pads, which carry no net by design. |
| A2 | should-fix | `link_check_ds249.py` drops GH parts from the obstacles, not FH12 parts. A link's own footprint must be left out, or the body row fails on all 62 links. |
| A3 | should-fix | Several inputs have no hash on a tracked record. The durable copy's `boards.sha256` should be the pin. |
| A4 | note | "The 6 net-only failures" should name its record; a later record gives 3. |
| A5 | note | The footprint-against-box row will pass: courtyards equal the site boxes with 0.000 mm offset. |
| B1 | blocking | Two negative tests pass by construction on K, JL and JR, where the Default class clearance is already 0.20 mm. |
| B2 | note, decides the outcome | No rigid-board fabricator capability record is retained. Stage 2 will STOP. |
| B3 | should-fix | P and EL have a Default class clearance of 0.25 mm. The principle and the stage 1 count name only `Ground`. |
| B4 | should-fix | P's `clearance` is capped at 499 too. The "falls by exactly" term can hold only on JL, JR and the O boards. |
| B5 | note | Board minimum clearance is 0.0 in every copy, so nothing floors a 0.20 mm rule. EL and the O boards have no rule file yet. |
| P1 | blocking | The parallel run is not safe as written: both briefs start with `regen-all.sh`, A may re-run `run_s3.sh`, and each task's `git status` row sees the other's files. |
| P2 | note | No conflict with the project rules. |

## Brief A, step 7 link re-check

### A1. Blocking: the pad rule fires on mounting pads

- Stage 2 says "No FH12 pad is without a net unless the allocation says so".
- Each FH12 has pads `MP1` and `MP2`. On the stage 3 boards they carry no net
  (`unconnected-(J7…-MOUNT-PadMP1)`). The allocation lists contact positions only.
- Read literally, all 248 mounting pads fail, and "any pad or net difference" is a STOP.
- Change: "no FH12 contact pad". Report the mounting pads as a count, with their net state, for the routing
  briefs to rule on.

### A2. Should-fix: exclude the link's own footprint from its obstacles

- `link_check_ds249.py` builds obstacles from every footprint on the face and removes only `JST_GH` packages.
- Until now no FH12 footprint was on the boards. On the stage 3 boards each connector lies inside its own site.
- Change: say that a link's own two FH12 footprints are not obstacles of that link, and that every other FH12
  footprint is. "Stays unchanged" then holds for the rule functions (`bands`, `end_check`), which are importable.
  Its `main` reads fixed board paths and cannot be reused as it is.

### A3. Should-fix: pin the inputs to a record

- `result-ds285.json` holds hashes for `link-gate.json`, the partition, the stack candidate, the allocation
  (`8c1bee03…`), run 2e, `board-erc.json` and the lock. These match the tree.
- It holds none for the variant netlists, the master netlist, `link-gate-variant.json` or the DS-269 re-site
  record. All four live in the ignored cache.
- The durable copy has `boards.sha256` with 175 entries. I checked its board, rule and project files against the
  cache copies: all equal.
- Change: use `boards.sha256` as the pin for the board copies, and record the four missing hashes at the start,
  with the note that they are first recorded there.

### A4. Note: which earlier check

`link_net_alloc/README.md` records 6 net-only failures after DS-282 (3 P links and 3 JL-P links) and 3 after the
allocation revision. Name the record the row refers to.

### A5. Note: measurable terms

- 1,212 positions is right: 31 × 8, 19 × 40, 9 × 14 and 3 × 26.
- On K the FH12 courtyards measure 9.6, 12.6, 18.6 and 25.6 by 6.1 mm, equal to their site boxes, with 0.000 mm
  centre offset. The 0.05 mm limit and the 0.1 mm mutation are well separated.
- The stack planes, the cable parts and lengths, and the tail and slot boxes are all on record.
- The mutation set and the non-zero exit row are sound.

## Brief B, FH12 land clearance

### B1. Blocking: two negative tests cannot be reported

- Net classes in the copies' project files: K, JL, JR, O1, O3 and O5 have Default 0.20 mm and `Ground` 0.25 mm.
- "A non-FH12 pad pair at 0.20 mm" and "two FH12 footprints with lands 0.20 mm apart" are not violations on
  those boards unless one net is in the `Ground` or `Rails` class. They would pass today, and "a negative test
  passes" is a STOP.
- Change: state that each negative test pairs a `Ground` class net with another net, and that it is first shown
  to be reported without the new rule.

### B2. Note: no usable fabricator record is retained

- circuit-dev-resources holds one fabricator capability capture:
  `distributor-captures/jlcpcb-web/zudo-osc-hole-field-da-03-20261114/jlcpcb-flex-pcb-capabilities.html`. It is
  for flexible boards.
- Its README inventory lists no rigid multilayer capability document. This repository holds none either.
- So stage 0 item 3 will find nothing for this stack, and stage 2 will STOP for the owner. That is the brief
  working as written. The brief should say that the flex page does not count.
- Stages 0 and 1 are still worth running: the producer, the rule expression and the breakdown need no record.

### B3. Should-fix: the 0.25 mm figure is not only the Ground class

- P and EL have Default 0.25 mm. On P every pair of neighbouring lands with two nets is under its class
  clearance, not only pairs with AGND.
- Change: stage 1 counts same-footprint pairs against each board's own class clearances. The rule itself, 0.20 mm
  between two pads of one FH12, needs no change.

### B4. Should-fix: capped types on P

- The stage 3 record gives P `clearance` 499, capped, like K. "Falls by exactly the stage 1 count" cannot be
  shown there.
- Change: apply K's term to every board where the type is capped before or after: every remaining item listed,
  none a same-footprint pair.

### B5. Note: rule mechanics

- `rules.min_clearance` is 0.0 in every copy's project file, so no board minimum overrides a 0.20 mm rule.
- K, JL, JR and P copies have a `.kicad_dru`. EL, O1, O3 and O5 have none; for the O boards the study creates
  the file. EL has no FH12 and needs none.
- The stop on a measured gap under 0.20 mm, and the fallback of one rule per reference, are sound.

## Running A and B together

### P1. Blocking: three collisions in one worktree

- **Start.** Both briefs start with `regen-all.sh`. Two runs at once in one worktree rewrite the same tracked
  files and the same cache files, including `.circuit-cache/partition/master.net`, which A hashes.
- **Board copies.** A may take its boards from a fresh `run_s3.sh --stage3`. That script deletes and rebuilds
  `.circuit-cache/fh12s3-*` and `.circuit-cache/fh12-stage3/run`, which B's stage 1 reads.
- **Status rows.** A's "`git status` shows only the study directory" fails once B writes its own study
  directory, and the same in reverse.
- Change: run `regen-all.sh` and `pnpm circuit:check` once, before both start. Neither task re-runs
  `run_s3.sh`; both read the existing copies, checked against `boards.sha256`. Each `git status` row names both
  study directories. Each task commits only its own paths.
- **B stage 2 later.** Safe after A. In a second worktree the ignored copies do not exist; they come from the
  durable copy, checked against `boards.sha256`.

### P2. Note: project rules

- Rule 1: both keep the lock byte-equal and move nothing.
- Rule 2: both keep "unvalidated draft" and a NOT RUN list. Neither makes a fabrication file.
- Rule 4: a missing oracle is a failure in both.
- Rule 6: B forbids contact, quotes, orders and web forms, and reads a fabricator record only if it is retained.
  That is correct. With B2, the owner must retain the record before stage 2.

## NOT RUN

| Check | Reason |
| --- | --- |
| Any generator, DRC or link check | The request was read only. |
| The KiCad rule expression for "same footprint" | It is stage 0 of brief B. |
| A rigid-board capability figure | No record is retained to read. |
