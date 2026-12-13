# Read-only aggregate regeneration timeout diagnosis

Head inspected: 0755535b46939c82d70703277b347bc4ebb7252a. No repository changes, native regeneration, CI retries or timeout changes made.

## Exact runs and timings

| Run / head | Python tests | Aggregate regeneration | Job result |
| --- | ---: | ---: | --- |
| 39139211137 / 49cb773954a24439f0fd302f5937c5a1a9aca013 | 621 s | 341 s, completed | success, 19m04s |
| 39141920865 / b81d0a19f18168a4da9578ef2d155b809ec40cd4 | 1053 s | 507 s, interrupted | cancelled, 30m14s |
| 39144277825 / 0755535b46939c82d70703277b347bc4ebb7252a | 1062 s | 497 s, interrupted | cancelled, 30m14s |

Decoded full logs retained at /tmp/osc-ci-timeout-{green,first,second}.log. Original GitHub jobs: 117709964584, 117717916608, 117724826265 respectively. All three runs used Ubuntu image 20261012.334.1 and runner2.337.0; green was centralus, both later runs eastus. Region is correlation, not proof of the performance cause.

## Where cancellation occurred

Exact workflow command: `bash scripts/checks/regen-all.sh --check`, within the existing 30-minute Python job. Both reached `bash scripts/schgen/smoke.sh --generated`.

First: instrument ERC PASS at16:15:25.038; netlist verification PASS at16:15:39.355; cancellation16:15:46.186. The next command is `python3 scripts/schgen/audit_master.py "$scratch/netlist.net" --check`; no completion message appeared. This is the likely interrupted child, inferred from sequential shell order, not a traced process record.

Second: instrument ERC PASS at16:46:55.983; cancellation16:47:05.609 before netlist verification PASS. The outstanding portion was native netlist export and/or `verify_netlist.py`. Logs do not identify which process was active, so an exact leaf beyond this interval cannot honestly be asserted.

Green: ERC PASS15:27:54.123, pin-net PASS15:28:02.575, master audit PASS15:28:06.869, mutation control PASS15:28:11.014; then exports, monitor checks and final WRL check completed15:28:42.268. Both cancellations occurred near the end of a progressing pipeline, not inside the large floorplan computation.

## Work added versus existing cost

The preview adds two source tests: panel suite14→16 tests,1.092→5.698/5.718s. Its browser suites are outside scripts/design discovery; aggregate regeneration does not invoke the new preview builder or tessellator.

Unchanged architecture suite1281 tests:387.197→663.379/673.955s. Even exact frozen Stage34 replay (14 tests, original9d9aa404 checkpoint) increased75.294→136.901/140.273s. Existing pcbgen662 tests increased55.609→88.884/88.717s. This broad slowdown is consistent with lower runner throughput; hardware/CPU telemetry is absent, so its cause is not proven.

`python3 scripts/checks/partition35_floorplan.py` consumed197.255→326.761/327.277s, measured between its predecessor and its own completion message. It completed successfully with identical reported package counts. This accounts for most aggregate work and is not new preview work.

## Unchanged output evidence and unnecessary regeneration

Git comparison49cb773..HEAD reports no changes in the workflow, aggregate wrapper, geometry/library/schematic/partition/native generators, design specifications/reports, schematic exports, boards, footprints or circuit evidence. Changes are preview/editor files and scripts/panel/test_component_preview.py. The prior green aggregate run completed its final tracked-output comparison; the retained native outputs and their source inputs remain identical. This establishes preserved historical output evidence, not completion of a fresh native run on the current head.

`regen-all.sh --check` does not select affected generators. It invokes each generator in write mode, then compares the before/after tracked diff. `partition35_floorplan.py --check` also calls full build() before comparison; switching to --check alone will not save its327s. There is no complete persistent input/output digest receipt for that computation. Its lru_cache only memoizes footprint reads within one process.

## Recommendation before changes

Smallest conservative correction: move the unchanged aggregate command and its drift-artifact handling into a separate job with the same30-minute limit and pinned environment, starting from a fresh checkout. Keep every assertion and generator. The measured complete aggregate cost was5m41s on the successful runner; later runs reached8m17s/8m27s before cancellation near the end. Roughly9–10minutes on those slower runners is an estimate, not a completed measurement. The current problem is sharing one30-minute budget with18minutes of tests and other native checks. No timeout increase or output/cache trust policy is necessary. Verify that the fresh job reproduces the same prerequisites, and keep deterministic clean-output comparison.

A narrower runtime optimization could reuse the unchanged floorplan/native evidence, but only after adding a complete source/tool/output digest binding and mutation tests that fail closed. It would save work unrelated to preview edits, but is more semantic change than separating the existing command. Do not simply bypass generation on a green status, a timestamp, or a partial path list.

Any workflow edit also needs the reviewed historical-context binding updated: architecture_history.py explicitly pins .github/workflows/check.yml to ed3a6612. Do not loosen that guard or rewrite historical assertions. Add per-command start/end timing if exact future leaf-process attribution is desired.

## Authorized correction

The follow-up separates aggregate regeneration into an independent 30-minute job.
Its checkout, Python/Node pins, numerical/browser setup, exact regeneration shell
command and drift artifact upload are copied unchanged. The other worker retains
all unit and native commands. The existing `Python unit tests` check name becomes
an `always()` gate requiring both worker results to equal `success`; failure,
cancellation, skipped and absent results fail. Documentation and DRC jobs are
unchanged. No timeout increase, historical skip or cached-output trust is added.
This duplicates checkout, setup, dependency/browser installation and native image
pull work on two disposable runners, trading extra runner resources for separate
bounded execution budgets. It does not prove a physical or hardware result.

Workflow regression tests compare both workers against the immutable pre-split
0755535 checkpoint, preserving all original commands and setup. They execute the
actual gate shell over all 25 pairs of success/failure/cancelled/skipped/missing
results. Local normal and optimized runs pass four tests each. Actionlint 1.7.7
passes (`-shellcheck=`: shellcheck is not installed; gate shell is exercised by the
regressions). The initial `go install` attempt failed because this environment's
`go` executable is not the Go compiler; the official prebuilt actionlint release
was used instead. No repository dependency or tool version changed.

The historical adapter's ten current-context paths remain byte-bound to an exact
commit containing the reviewed workflow split; seven original checkpoints and
all eight historical modules remain unchanged. Updating this pin is an explicit
context-policy review, not a new exemption. Local native regeneration is NOT RUN;
exact-head GitHub CI supplies the fresh aggregate/native result separately.

## 2026-11-14: the unit-test step outgrew the Python and native job

Pull request 358 (head `fd4325e`), run 43649982591: `Python and native checks`
was cancelled by its 30-minute limit during its last native step, and the
required `Python unit tests` gate failed because of it. No test failed.

| Part of the job | Run 43649982591 (pull request 358) | Run 43645273884 (main at `ce47261`) | Run 43643426012 (head `c594486`, the same tree as that main run) |
| --- | ---: | ---: | ---: |
| Setup before the tests | 60 s | 61 s | 49 s |
| Step "Run Python unit tests" | 1582 s | 1528 s | 959 s |
| Native steps after it | 134 s, then cancelled in the last step, which needs 42 to 64 s | 197 s | 135 s |
| Job | cancelled at 30 min 15 s; about 30 min 40 s needed | 29 min 48 s, passed with 12 s to spare | 19 min 6 s |

Inside the 1582 s test step: `frozen_studies.py replay` 774 s; discovery under
`scripts/checks/` 359 s; `scripts/pcbgen/` 124 s; `scripts/stack/geometry/` 120 s;
`design/spec/` 62 s; `scripts/schgen/` 33 s; `design/spec/modules/` 28 s;
`scripts/stack/fixings/` 26 s; `scripts/stack/mechanics/` 14 s; every other folder
below 10 s; 3748 tests.

Cause: the same tree took 959 s and 1528 s on two runners, a runner factor of
1.6. The stack studies of this campaign add 164 s; the job was already at its
limit on a slow runner before pull request 358 added 26 s of fixing tests. The
superseded study replay alone is about half of the step.

Correction, following the 2026-11-03 precedent: no timeout increase, no skipped,
shortened or cached check. `run-python-tests.sh` takes one optional mode. No
argument or `all` is unchanged; `frozen` runs only `frozen_studies.py replay`
and fails when the registry script is absent or reports no executed test;
`current` runs only the current-tree discovery of every folder. The two counts
add up to the `all` count, and each `NOT RUN` line appears in the mode whose work
it bounds. A new `frozen-replay` job, "Superseded study replay", copies the
pinned setup of `python-checks` unchanged with a 30-minute limit and runs
`frozen`; `python-checks` runs `current` and is otherwise unchanged. The
required `Python unit tests` gate needs all three workers and rejects anything
except three successes. Expected slow-runner times: `python-checks` about
60 + 808 + 200 s (18 min), the replay about 60 + 774 s (14 min). This duplicates
checkout, setup and browser installation on a third disposable runner.

`test_ci_job_split.py` compares all three workers with the immutable pre-split
`0755535` checkpoint, runs the three runner commands on the real tree with a
stand-in `python3` to show that `current` and `frozen` together make exactly the
calls of the pre-split command, and executes the gate shell over all 125 triples
of success/failure/cancelled/skipped/missing results.
`architecture_history.py`, `frozen_studies.py` and `frozen-studies.json` are
byte-identical, so the replay's pinned bindings are unchanged.

## 2026-12-13: the all-roots unit run outgrew the Python and native job (DS-399)

Run 49071185844 (wt-a head `23f8b5af`), job 150944876098: "Run Python unit tests" ran from
05:22:21 to 05:51:27 and was cancelled at the 30-minute job limit. Every native step after it was
skipped. Cause: since `267ffbaa` (DS-398 (5)) the current-tree run visits all 80 discovery roots
instead of stopping at the first failing one; the local census at `737920c0` spends 2174 s in them,
1046 s of it in `scripts/stack/studies/mc04_s8_replacement`.

Correction, following the precedents above: no timeout increase and nothing skipped. The current-tree
run moves into four worker jobs, one per named shard of `scripts/checks/python_test_shards.py`
(`run-python-tests.sh current SHARD`), each with the unchanged pre-split setup and its own 30-minute
budget. Every discovery root belongs to exactly one shard; a root in no shard or in several stops the
run, and `test_ci_job_split` checks the assignment, the shard/worker correspondence and the mutations.
`Python and native checks` keeps every native step and no longer contains the unit step. The required
`Python unit tests` gate requires all seven worker results to equal `success`.

| Shard | Roots | Local census seconds (737920c0, `--jobs 2`) |
| --- | ---: | ---: |
| `checks` | 18 | 388 |
| `stack` | 32 | 430 |
| `stack-s8` | 1 | 1046 |
| `other` | 29 | 309 |

The 2026-11-14 run measured `scripts/checks/` at 359 s on its slower runner, against 367 s locally
now, and runners differed by a factor of up to 1.6. On those terms `stack-s8` needs about 17 to
28 minutes of test time plus about 2 minutes of setup; it is the shard closest to the limit, and a
root-level shard cannot split it further. Exact-head CI supplies the measured result.
