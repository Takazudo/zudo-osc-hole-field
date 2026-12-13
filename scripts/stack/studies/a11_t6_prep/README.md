# Addendum 11 T6 preparation

Study and measurement only (DS-391). No tracked board, pose, definition or partition is written. All boards are unvalidated drafts. The figures are courtyard-level screens and paper mechanics on ASSUMED models.

## What runs

`t6_prep.py --root <tree> [--grid 0.5 --grid 0.25] [--out file]` imports the target tree's own T1 screens (`scripts/stack/studies/a11_site_plan/fixings_plan.py`). Nothing is re-implemented. The run does five things:

1. **Applied holes.** It reads the hole footprints `MH_<board>-<sleeve>` for SLV-R1, SLV-U2, SLV-L1 and SLV-L2 from the target boards. For each sleeve it checks:
   - that every board crossed needs, and has, a hole;
   - that the holes coincide;
   - how far they sit from `fixing-sites.json`.

   DS-76 access holes are checked separately, against the board definition and the board file.
2. **ST-08.** It runs `sleeve_point` at each applied hole. Each sleeve's own MH holes are excluded from its keep-out hits; posts come from the target `fixing-sites.json`.
3. **ST-03.** It runs `st03` on the posts plus the applied sleeves, on the covering grid of record (0.5 mm).
4. **Corner-strain convergence (DS-385).** It computes the ST-03 strain figure on the 0.5 and 0.25 mm grids. Growth over 10 % (ASSUMED) returns for a ruling on an inner corner radius. A grid that is not requested, or that cannot be built, is recorded as NOT RUN with its reason.
5. **Outline check.** It compares the mechanics K outline with the screens' K outline.

Link-field clearance is the T1 links gate. This preparation does not load it, so it is NOT RUN here.

## Records

- `records/dry-run-wtb-0d6ef329.json`: the dry run against wt-b `local/a11-k-sequence-20261211` at 0d6ef329. The run used a detached sparse scratch worktree, and wt-b's checkout was not touched. Input hashes are recorded.
- `closing-plan.json`: the planned closing step for each T6-owned `ci_baseline_rows` group, and the order of those steps after the merge.

## 0.25 mm grid: NOT RUN on this machine

The record solver (`stack_mechanics_a5.Grillage`, SuperLU with nested-dissection order) cannot factor the 0.25 mm model, which has about 1.2 M nodes, on a 15 GB host:

| Memory cap | Result |
| --- | --- |
| 12 GB | `MemoryError` |
| 14.2 GB | SuperLU `Can't expand MemType 1` |
| 14.2 GB (run outside the tool) | `gstrf was called with invalid arguments` |

An ILU-preconditioned CG solve of the 0.5 mm model did not finish one solve in 14 CPU-minutes.

To get the 0.25 mm figure, one of these is needed:

- a host with more memory;
- a solver ruling, for example an iterative solve verified against the direct 0.5 mm result.

The 0.5 mm peak lies on the re-entrant corner of the cut K at (98, 118.5), not on a fixing node. A sharp re-entrant corner is singular in plate bending, so growth under refinement is expected (ASSUMED, not measured).
