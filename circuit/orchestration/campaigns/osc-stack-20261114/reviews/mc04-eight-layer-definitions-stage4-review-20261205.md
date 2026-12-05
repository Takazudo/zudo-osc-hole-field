# Eight-layer definitions stage 4: merge into wt-a may proceed at 4fbf93a8 (DS-322 (7), DS-324 (4))

Independent review of wt-b `b560b768..4fbf93a8` on `b065dbb9`, against the DS-322 stage 4 brief
(`mc04-eight-layer-definitions-stage4-brief-20261204.md`), DS-322, DS-324 and the stage 3 review findings 1 to 4
(`c97371aa`). Record: `scripts/stack/studies/eight_layer_definitions/` in wt-b. Every board remains an unvalidated
draft; nothing here validates, qualifies or adopts anything.

## Stage 4: no blocking finding; five record fixes, none of which gates the merge

The DS-322 (7) and DS-324 (4) conditions hold. An independent review is done, the stack tests are at 0 failures
(re-run by the reviewer at `4fbf93a8`), and no STOP condition of the brief is met except the instrument preview,
which DS-324 holds stale. The merge is allowed when no pilot runs in wt-a, followed by regen-all,
`pnpm circuit:check` and the tests, as DS-324 (4) requires.

### Stack tests are 525 passed, 0 failed at 4fbf93a8 (reviewer re-run)

The reviewer ran every `scripts/stack/*/` test directory except studies with `unittest discover` and
`/home/user/venv312/bin/python` (3.12.3), in wt-b at `4fbf93a8` with `PYTHONDONTWRITEBYTECODE=1`. The result was
525 tests, all OK, and `scripts/pcbgen/test_prepare_restore.py` passed. The working tree stayed clean. (The system
`python3` has no shapely and gives 3 import errors, so it is not a valid runner.)

### Thermal commit carries the DS-322 (2) caveat and the receipt lists every changed figure

The caveat is in `b560b768`, in README and in `receipts/thermal-changes.json`, because the generator has no note
field. `thermal-screen.json` changes only layers 6→8 and its hash. The receipt lists:

- the partition-boards pin `7005df7c→3e1b0f71`;
- CL10A105KB8NNNC and SN74HC74DR at 120 mm going NOT SHOWN→MET ON PAPER;
- the K warm region going from 6.4–8.9 K to 5.6–7.7 K;
- the K part sensor going U4538→U4530.

These are paper results, not measurements.

### K seeds match their pins, and no script names a wt-a path

Both seeds in wt-b `.circuit-cache` match their pins:

- run2h is `c12c1616…`;
- run2c is `91d26cc7…`.

`git grep` across the stage 4 scripts finds no wt-a path; only records name one. `reproduce.sh:6,18–19` copies from
wt-b's own cache.

### Link-net allocation diff is hash-only and the 8c1bee03 candidate is byte-equal

The `design/stack/geometry/links/link-net-allocation.json` diff `32fdb242..4fbf93a8` changes only the link-gate pin
and the JL/JR board hashes. `scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json` is
unchanged, with sha256 `8c1bee03…`.

### S-P35 cited text is identical; only the locator and source hash moved

The S-P35 lines were compared:

- `39b23683` lines 247 and 252–260;
- `487bf48f` lines 252 and 257–265.

They are byte-identical. The `joint-design.json` diff changes only sha256 `ddd50c69→4a7347e6`, which equals the
current `partition35.py` hash, and the locator.

### Speed-fix proof holds; test_prepare_restore is a real equivalence test

`receipts/speed-fix-proof.json` records the old-path outputs:

- JR `1dc55099` and JL `94d79e3d` from `e61379ab`;
- K `e866406a` from `4d546859`.

The K plane run log `.circuit-cache/el8-stage3/k-stage2.log` started at about 13:47, before `8cc8f7d3` (17:34),
so K really used the old path. New-path equality rests on the clean-tree reproduction.

`test_prepare_restore.py` runs 200 random cases comparing one pass against the per-block loop, and asserts that the
source uses `replace_spans`.

### refresh_pins.py has no blanket mode and requires a reason per pin

Usage is `refresh_pins.py <pin-list.json> [--check]` and there is no all-pins path. For each entry:

- it needs a reason (`refresh_pins.py:53`);
- the stored value must equal `old_sha256` or the current hash;
- cited lines are read via `git show` at `old_commit`, whose content hash must equal `old_sha256`;
- each replaced string must be unique.

`pins.json` lists 5 pins, each with a reason. The 2 preview configuration pins are under `held_not_applied`.

### Allocation guard refuses a missing K candidate, and its test covers it

`K_ALT` is removed, and `link_net_allocation.py` `main()` raises `SystemExit` when the K file is absent.
`test_link_net_allocation.py` asserts both the `SystemExit` and that `K_ALT` is absent.

### test_copper_identity is re-pinned, not weakened

Only `K_SHA` changes, to `e866406a`, which is the K output equal on both paths. Assertions and tolerances are
unchanged.

### DRC warnings by type: only lib_footprint_issues moved, and the "before" basis explains it

`receipts/drc-warnings-by-type.json` shows every type equal except `lib_footprint_issues` 199→0 on JR and JL. K is
equal by type. The "before" reports ran on a git-archive copy in `.circuit-cache/el8-before`, where the
`zudo-osc-hole-field` library is not enabled. So the 886/882 totals are inflated by an environment artefact, not by
the boards. See finding 4 for the records that still show those totals bare.

### reproduce.sh now compares itself and covers 951 outputs

At `82b15985` it compared 8,977 tracked files and checked 951 output hashes. The only differences were `drc.json`
×3 and 3 PNGs, with no untracked new files. It now runs `git reset -q` and its own sha256 comparison (blob against
worktree) into `receipts/reproducibility.json`. See finding 1 for the remaining weakness.

### Instrument-preview class C: not an extract.py nondeterminism by code reading; JL cause found, JR cause not

`extract.py` builds `parts` (`:523–535`) and `npth` (`:537–542`) by iterating `b.footprints` in board-file order. No
set or dict iteration affects either list. `extracted_utc` (`:631`, clock) and `base_commit` (`:630`, git) are stamps
by design, and `--check` drops both (`:667–668`).

The reviewer compared the Reference order of the board files:

- **JL:** the order is the same at `8a44e899` (the preview's previous `base_commit`) and `32fdb242`, but differs at
  `487bf48f`. The committed JL parts order equals the old file order. The JL reorder is therefore deterministic and
  caused by the board: the eight-layer JL file lists its footprints in another order.
- **JR:** the order is identical at all three commits, and the committed JR parts order already equals the
  `487bf48f` file order. A JR reorder therefore cannot come from board-file order. See finding 3.

DS-324 holds the preview stale. 4fbf93a8 records this correctly:

- the stale files;
- `test_extract.py`;
- the receipt;
- the three differences.

The claim that the site build does not read the preview data is backed up. The reviewer found no reference to
`extract.py`, `build.py` or `instrument-preview` in `.github/workflows/`, in `scripts/checks/run-python-tests.sh` or
in `package.json`. The committed `instrument-3d.html` is 6,680,020 bytes. The wt-b tree is clean, so the preview is
restored and uncommitted.

### P, EL, O1–O5, panel and fixtures are unchanged across 32fdb242..4fbf93a8

`git diff --name-only 32fdb242 4fbf93a8` touches only:

- `boards/osc-core`, `osc-jack-left`, `osc-jack-right`;
- `design/boards` for the same three boards;
- `design/partition`, `design/reports/instrument-readiness.json`, one cad receipt and four doc pages (all reviewed
  as class A/B in stages 1–3, `c97371aa`);
- `design/stack`, `scripts/pcbgen`, `scripts/stack` and `scripts/checks`.

No P, EL, O1–O5, panel or fixture path appears. `b065dbb9..4fbf93a8` touches only `design/stack` (allocation,
joint-design, thermal), the tests and guard listed above, and the study. `4fbf93a8` changes only the study README
and `result.json`.

### Stage 3 findings 1–4 are addressed; finding 2 leaves a durability gap

- **Finding 1 (reproducibility evidence):** addressed by `82b15985`, but see finding 1 below.
- **Finding 2 (inputs):** addressed by seeding by hash, but see finding 2 below.
- **Finding 3 (K pin):** re-pinned.
- **Finding 4 (DRC by type):** done.

## Findings

1. **NOT BLOCKING: reproduce.sh swallows generator failures.** `reproduce.sh:35` runs each stack generator as
   `$P $s >/dev/null 2>&1 || true`. If a generator crashes before writing, the committed file stays in place and
   compares "equal". A byte-identical result therefore does not prove that those 11 generators ran. Fix: fail on a
   non-zero exit, or record each exit code in `receipts/reproducibility.json`.
2. **NOT BLOCKING: the run2c seed came from the wt-a cache, and the authorisation is not in decisions.md.** Brief
   step 2 says "Do not read the first worktree's cache". README:120–128 says run2c (`91d26cc7…`) was copied from
   `/home/user/wt-a/.circuit-cache/...` as an "authorised manual seed". Neither the DS-322 nor the DS-324 row records
   that authorisation; DS-324 (3) only says the rest "stands as reported". run2c exists on neither project-files
   folder (manifest line only). With the new guard, a fresh environment therefore cannot regenerate the allocation.
   Fix: record the authorisation in the decision log, and store run2c under `/mnt/project-files/` with a hash line.
3. **NOT BLOCKING: the JR list-order change is unexplained by board order, and the receipt's cause covers JL only.**
   `receipts/preview-class-c.json` `class_c[2]` attributes the change to "the eight-layer board files list footprints
   in another order". That is true for JL and false for JR: JR's Reference order is unchanged between
   `8a44e899`/`32fdb242` and `487bf48f`, and the committed JR order already matches it. The JR claim was not
   reproduced here, because the regenerated output was restored. DS-324 (1) sends this to the 3D preview rebuild.
   That task should first show whether JR reordered at all, and if so, which input caused it.
4. **NOT BLOCKING: the stage 2/3 records still show the inflated DRC "before" totals without a note.** README:35
   reads "warnings 886→687", and the stage 2/3 acceptance receipts carry 886/882. Neither notes that 199 of each
   total are `lib_footprint_issues` from the git-archive basis. Fix: add the note inline, or point it to
   `drc-warnings-by-type.json`.
5. **NOT BLOCKING: refresh_pins checks only that a reason is present.** `refresh_pins.py:53` accepts any truthy
   reason. That satisfies DS-322 (5), and the 5 current reasons are specific. A minimum length or a required cited
   ruling would keep it that way.

## NOT RUN by the reviewer, with reasons

- **Native DRC and the rails recount:** not repeated, because the reproduction at `82b15985` covers them and the
  heavy slot is shared.
- **A second clean-tree reproduction:** 47 min heavy run, not repeated.
- **`pnpm circuit:check`:** not run in wt-b, to keep the tree read-only. DS-324 (4) requires it after the merge.
- **`extract.py` regeneration of the preview:** not run, because it writes tracked files in wt-b. The JR order
  claim is therefore unverified (finding 3).
- **The site build (`pnpm build`, `check:site`):** not run. Only a code and workflow reading was done.
