# v8r2 zone identities and hardened plane-step guard: the merge may proceed after the relief study's run ends

Independent review of these wt-b commits on `dc485298`:

- `de807bd9`;
- `161e7419`;
- `88c4dda4`.

It is checked against brief `mc04-v8r2-zone-identities-brief-20261205.md` (DS-328) and the notes of review
`f105b680`. Study record: `scripts/stack/studies/variant_rebuild_8l/`. Every board is an unvalidated draft, #318
stays HOLD, and nothing is adopted.

The chain `dc485298..88c4dda4` has no blocking finding. It may merge into wt-a by one regular merge after the relief
study's run ends (DS-328 (5)).

## v8r2 JR and JL differ from v8 in exactly the two zone UUID lines, and both durable hash lists check

- **Hash lists:** I re-ran `sha256sum -c` on `/mnt/project-files/osc-fh12-variant/eight-layer/boards/`.
  `eight-layer-r2-boards.sha256` passes, and `eight-layer-boards.sha256` still passes, so the v8 copies are
  unchanged.
- **Board hashes:** JR `fb58d7d5…`, JL `4035ce51…`.
- **Text diff of each v8r2 board against its v8 board:**

  | Board | Line | v8 UUID | v8r2 UUID |
  | --- | --- | --- | --- |
  | JR | 402924 | `bd74cd88` | `066cb0ce` |
  | JR | 402945 | `b7143357` | `6c9a7c09` |
  | JL | 424516 | `4b77bdce` | `ff3593c2` |
  | JL | 424537 | `90ebc320` | `0e03e870` |

  The new UUIDs equal `stable_uuid(board, 'pour', …)` as computed in `f105b680`.
- **Other files:** `diff -rq` shows no other changed file.
- **Old UUIDs:** none remains in any v8r2 project file.
- **SUPERSEDES.md:** carries the two new rows.

## reidentify_planes.py is narrow and takes its board by argument

`reidentify_planes.py` refuses in each of these cases:

- a plane zone is missing or not unique;
- the zone names name more than one board;
- the new UUID already occurs in the file;
- the output differs from the input in any line beyond those UUID substitutions.

It leaves AGND and K alone. Its records (`reidentify-osc-jack-{right,left}.json`) agree with my diff.

## The corrected v8_make.py gives the generator UUIDs directly and reproduces v8r2 and v8 K

`v8_make.py` change (e) sets the moved +12V zone and the new −12V zone to `stable_uuid(board, 'pour', …)`. The
before/after zone bookkeeping now uses the +12V zone's old UUID for the source side.

`r2_check.sh` converts the hash-checked `mnta-` references and runs `diff -rq` against the target. It STOPs on any
difference. `r2.json` records JR→v8r2, JL→v8r2 and K→v8, unchanged.

For both v8r2 boards, `r2.json` also shows:

- the step accepted the board with 0 footprints changed;
- the three planes are one island each, with areas equal to v8;
- DRC per type is equal to v8 by the DS-287 terms;
- parity is 0.

## The hardened guard refuses a changed footprint, and nothing is loosened

**The new check (`de807bd9`).** Before the write-back, each saved footprint, found by Reference, must be:

- present in the source;
- seen once;
- equal to its source block under `sexpr_canonical.canonical`, which keeps atoms and their values and ignores only
  whitespace and the order of child lists.

The count check and the after-write comparison stay. Compared with `dc485298`, the only effect is extra refusals;
no input that was refused before is accepted now.

**Tests.**

- **`test_sexpr_canonical.py`:** passes (I ran it). It covers child-order and whitespace equality, changed values,
  added and removed children, quoted parentheses and escapes, and malformed input.
- **Oracle case:** it moves C4115 by 0.1 mm in memory through a wrapped `apply_classes`. It asserts the exact refusal
  `owned-plane regeneration changed footprint C4115` and that no receipt is written. `guard.json` records exit 0 and
  both PASS lines.
- **Old step on the moved footprint:** by code reading, the `dc485298` step writes back the source block before its
  only footprint comparison. It would therefore accept the moved footprint, so the new case discriminates. My
  oracle re-run of both versions is NOT RUN (see the end).

**Outputs unchanged on accepted inputs.**

- `guard_check.sh` re-ran the hardened step on v8r2 JR, v8r2 JL and v8 K. Each output is byte-identical to the
  `a7649204` output (`8c28906c…`, `06818276…`, `70b7fe48…`).
- The clean-tree reproduction at `161e7419` (`guard-reproducibility.json`) covers:
  - 9,151 tracked files and 951 outputs;
  - every generator exit 0 except `check.py`'s designed 1;
  - only the three `drc.json` files and four renders differ;
  - no untracked new files.

**Stack tests.** I re-ran them at `88c4dda4` in a scratch worktree: 525 passed, 0 failed. `test_prepare_restore.py`
and `test_sexpr_canonical.py` both pass.

## compare_text.py now classes thickness lines on added lines only

`classify(..., added=False)` is passed for removed lines, so a removed `(thickness 0.15)` is `other`. This closes
`f105b680` note 2. The counts of the class are unchanged (98, 140, 490, all added).

## callers.json: no caller with a tracked output is in class C, and the A-class order claim holds

**Class A.** `stage2_boards.sh` runs the step on all three tracked boards. They are byte-identical at `161e7419`, so
source footprint order equals the earlier sorted order on JR, JL and K. A footprint-order difference would have
changed their bytes.

**Class B.** The B rows are scratch runs and the oracle test, with output hashes or verdicts.

**Class C.** Each C caller writes to argument or cache paths:

- `build_control_ground_feasibility.py`;
- `build_core_ground_feasibility.py`;
- `build_peripheral_ground.py`, which refuses a canonical `boards/<id>/<id>.kicad_pcb` output and refuses when that
  board exists (`:47–49`);
- `replay_power_candidate.py`;
- `apply_parallel_feeds.py`;
- the archived model-history sources, which are never executed.

By reading, none of these writes a tracked path by default. `tracked_output_in_class_c` is `[]`. The stated reason
each cannot run (pinned inputs absent or changed) was not re-verified one by one.

## The new CI step is acceptable: it adds a few minutes to a 30-minute job with clear headroom and keeps failures visible

**Where it runs.** The step runs `test_prepare_zones_only.sh` after "Check update-in-place PCB sync". It is in the
**"Python and native checks"** job (`python-checks`, `check.yml:76–172`, `timeout-minutes: 30`), not in the
documentation job.

**Required-status chain.** `python-tests` (`needs: [python-checks, frozen-replay, aggregate-regeneration]`,
`if: always()`) requires that job's success.

**Visibility.** The step has no `continue-on-error`, so a failure fails `python-checks` and then `python-tests`.
Nothing is weakened.

**Timing.**

| Measurement | Value |
| --- | --- |
| Last fully green `python-checks` (run 45957903656, main, 2026-11-27) | 16.7 min, of which unit tests 12.6 min |
| Unit tests on 2026-12-05 runs | about 12 min |
| One `prepare()` on JR, locally through the oracle | about 80 s |
| Hardened test (two `prepare()` calls), locally | about 2.5–3 min |

Allowing for a slower runner, this is about 4–6 min, which puts the job near 21–23 min and leaves about 7 min of
headroom.

**Flakiness.** The test is deterministic. It uses a tracked board and a temporary directory, needs no network beyond
the pinned image that earlier steps already pull, and its output is byte-stable by the reproductions above.

## Notes (all NOT BLOCKING)

1. **Give the new step its own `timeout-minutes` (for example 10).** A hang would then fail with this step's name
   instead of taking the whole job to its 30-minute limit. Also record the job duration of its first green run.
   Further native steps in `python-checks` will eat the headroom.
2. **The step has not run in CI yet.** On the 2026-12-05 runs of `local/cloud-engineering-20261127` (for example
   47471656113), `python-checks` fails at "Run Python unit tests". This is an existing failure, and every later
   step, the new one included, is skipped. The CI run time above is therefore an estimate.
3. **canonical() is stricter than KiCad's save normalisation.** It counts the `(thickness 0.15)` lines that KiCad
   adds as a difference. A source that was never saved by KiCad 10.0.6 (like the `mnta-` copies) would now be
   refused by the step, where before DS-328 it was accepted. This refuses rather than accepts, so it is not a
   loosening. A caller on such input would first need a plain load and save. Separately, canonical() does not keep
   the order of atoms relative to child lists. In KiCad's footprint grammar no atom follows a child list, so this
   does not affect the guard.

## NOT RUN by the reviewer, with reasons

- **My oracle re-run of the hardened test (new step, and old step on the moved footprint):** queued through
  heavy-guard for 35 min behind the wt-a JR block relief trials (`trial.sh` jr-L1, then jr-L2), then cancelled. The
  scratch worktrees were removed. The evidence rests on `guard.json` and code reading.
- **Re-running `r2_check.sh`, `guard_check.sh`, the clean-tree reproduction and native DRC:** heavy, and heavy-guard
  is held by the relief study. The committed receipts are relied on.
- **`pnpm circuit:check`:** not run in wt-b, which is kept read-only. It runs after the merge.
- **CI:** the new step has not yet run on GitHub (note 2).
- **Brief NOT RUN items:** routing, placement relief and neck-down areas on In6.Cu were not run.
