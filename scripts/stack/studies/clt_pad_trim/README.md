# CLT socket pad shortening (DS-308)

This study carries out brief `circuit/orchestration/campaigns/osc-stack-20261114/mc04-clt-pad-trim-brief-20261201.md`
(Revision 1). The owner chose option B: each `CLT-104-02-L-D-BE-K-TR` pad is shortened 0.07 mm on the NPTH side.
This is a project deviation from Samtec layout rev J fig 5, and the vendor facts are unchanged.

Every board here is an unvalidated draft. Nothing is ordered, and #318 stays HOLD.

- Start commit: `da6512ea` (`regen-all.sh` made no tracked change).
- Stages: 0 `4c7271ff`, 1 `8f8b6441`, 2 `ab0e834b`, then stage 3.
- `result.json` exits 0, and all 14 rows pass.

## Stage 0 matched the before column; the manager clarified two facts that differ from the brief

`stage0.py` writes `stage0.json`. The footprint matched every before figure:
- pads 0.89 x 1.40 at 2.26, NPTH-side edge 1.56, outer edge 2.96;
- NPTH 0.86 at 1.000;
- pad to own NPTH 0.130 (0.105 with the hole at +0.05).

All five hash lists verify. No tracked CLT coupon source exists; the GH4 coupon board does not carry the socket.

After stage 0 the manager approved two clarifications of the brief, with no design change:
- **Rule step.** EL had no `.kicad_dru` and no variant rule step; its hole clearance is `min_hole_clearance` 0.25 in
  `.kicad_pro`. `rules_trim.py` creates the EL rule file. It holds only the scoped 0.20 mm rule, and `.kicad_pro` is
  unchanged.
- **Rebuild runner.** `run_s4.sh` and `run_cut.sh` rewrite tracked results of earlier studies. Instead, `run_trim.sh`
  calls `place_joint.py` and `cut_reserve.py` directly into new cache prefixes. The tracked `result-*.json` files of
  earlier studies are not rewritten.

## Stage 1: the scoped rule passes the positive test and all four negative tests

The probe chose this condition (`probe.json`):

`A.Type == 'Pad' && B.Type == 'Pad' && A.Parent == B.Parent && A.memberOfFootprint('J60?01')`

It goes with `(constraint hole_clearance (min 0.2mm))`. The `A.Reference == B.Reference` form also passes.

The 0.25 board minimum is not a floor for a custom rule:
- without the rule file, the 0.20 case reports 8 items against 0.25;
- with it, the 0.20 case reports none.

All four negative cases still report:
- pad at 0.19 to own NPTH, against the 0.20 rule;
- track at 0.22 to a socket NPTH, against 0.25;
- another footprint's pad at 0.22, against 0.25;
- both cross-instance pairs at 0.22, against 0.25.

0.199 was not needed.

One KiCad 10.0.6 behaviour shaped the probe: a no-net track is not checked against a no-net NPTH. The probe track
therefore carries a net, as every EL track does.

## Stage 2: the trim comes from the generator alone; symbol, WRL and TW files are byte-equal

`gen_samtec_el_joint.py` keeps the vendor pad (0.89, 1.40) and adds `npth_side_trim=0.07`, with a DS-308 comment.
The socket's tool version is 2. The TW receipt stays at version 1 because its output is byte-equal.

`regen.sh` regenerated three files:
- the footprint: 8 pads 0.89 x 1.33 at ±2.295, outer edge 2.96, NPTH unchanged, descr names DS-308;
- the receipt;
- `samtec-el-joint.json`, which gains a `project_deviation` entry: vendor and project values, DS-308, and both source
  hashes.

The six files in `library-unchanged.sha256` are byte-equal: the CLT symbol and WRL, and the TW symbol, footprint, WRL
and receipt.

The owner bundle gains interaction `int-clt-104-be-pad-trim-ds308` (NEEDS BENCH), and `manifest.json` lists it. The
interaction cites DS-308, layout rev J, print CT, the fabricator capture and `result-ds301-clt-npth.json`, each by path
and SHA-256. `facts.json`, `sources.json` and `pin-map.json` are unchanged.

`pnpm circuit:generate` changed only the component index (interactions 76 to 77); the CLT record has no page of its
own.

`regen-all.sh` changed no further tracked file. `land-patterns.json` keeps the vendor land from layout J as a source
record, and no geometry record or input-hash line covers this footprint.

## Stage 3: on every EL copy the 48 pads are at 0.200 mm, with 0 own-NPTH items and parity 0

Three EL copies were rebuilt, and each compares with a baseline copy of the earlier tree, both unrefilled and refilled:

| New copy | Equivalent of |
| --- | --- |
| `cltpt4-osc-stage-optical` | eljs4 |
| `cltptcut-osc-stage-optical` | eljcut |
| `cltptm-osc-stage-optical` | mntp |

**Geometry.**
- All 48 pairs are at 0.200 mm (0.175 mm with the hole at +0.05); before, they were at 0.130.
- Pads are B.Cu, B.Mask and B.Paste: paste and mask follow the pad.

**Placement.** No footprint moved, rotated or flipped (221 footprints), and no NPTH moved.

**Boards.**
- On each unrefilled board, only the six socket footprints differ, each in the descr line and in the `at` and `size`
  of its 8 pads.
- On each refilled board, the only other change is the AGND B.Cu pour, which grows by 0.24 mm² into the freed strip.
- Every other file in each new tree equals the earlier tree.
- The P tabbed copy, rebuilt by `place_joint.py`, is byte-equal to its `stage4-tree` line (`82dd8be3…`).

**DRC.**
- Socket-pad-to-own-NPTH items: 0 on every copy. Before, the report listed 27 to 29 unrefilled (hole_clearance capped at
  199) and 48 refilled.
- Parity: 0 on all six new reports. Unconnected items: 22, as before.
- Other hole_clearance items: 101 to 101 refilled, and unrefilled not lower (a capped sample).
- Every difference between the new and baseline reports has a cause in `result.json`:
  - 6 `lib_footprint_mismatch` are gone: the baseline sockets carry the previous library footprint.
  - 1 clearance and 2 solder-mask items against a shortened pad are gone.
  - 1 `shorting_items` (an old track over J60101 pad 3) newly appears in the default report. It was already present
    in the baseline report run with `--all-track-errors`. The default report lists only the first error of each track,
    and that track's first error had been a clearance item against pad 1, which the trim removes.
  - With `--all-track-errors`, 2 shorting items between old tracks and J60401 pad 7 become clearance items at
    0.037 mm.
  - Changed description, same items (added after review N1): J60201 pad 7 (+5V) against a +12V track goes from
    0.0297 mm to 0.0792 mm on all six copies, because the pad is shortened on the NPTH side.
  - Unconnected items, compared one by one (review N1): the count stays 22. On `cltptm` (J60601 pad 7) and `cltptr4`
    (J60601 pad 3), the reported track endpoint of the same unconnected pad differs from the baseline. This is not
    caused by the trim: KiCad picks a different endpoint for that pad from run to run. In the other run, `cltptm`
    matches its baseline exactly, and the baseline `cltptbr4` itself swaps between the two runs (listed under
    `unconnected_run_to_run`).

These old tracks are the pre-rip-up routing already listed in DS-305.

**TW side.**
- The TW footprint, its pads and its post centres are unchanged.
- The socket NPTH centres are still on the TW post centres.
- `check.py` `pass_through_sites` is PASS. The overall verdict stays FAIL on its 112 `fixing_reach` errors, which were
  present at the start commit and are unchanged.

**Foot on the pad.** 0.945 mm nominal, 0.818 to 1.072 at the tip tolerance, against 1.015 before. This is ASSUMED: the
flat start of 1.538 mm is a raster read.

**Reproducibility.** Two runs agree by DS-287 terms:
- every file except the native DRC reports is byte-identical;
- the DRC reports agree in per-type counts, the parity list and the unconnected count, and item by item on
  (type, item UUIDs, description) for every type below the cap. Unconnected items are compared by count between runs,
  because KiCad's reported endpoint for the same unconnected pad varies from run to run.

Against the baseline, `drc_compare()` matches items on (type, item UUIDs, description) for uncapped types and on
(type, item UUIDs) for capped types. It also lists same-UUID items whose description changed, and compares unconnected
items one by one.

A second `regen.sh` and `--check` leave the tree unchanged.

**Checks.** `pnpm circuit:check` passed before, after stage 2 and at the end. `gen_samtec_el_joint.py --check` passes.

## The durable copy is at `/mnt/project-files/osc-fh12-variant/clt-pad-trim/`

It holds the four rebuilt trees, the stage 3 run reports and the study records, listed in `clt-pad-trim.sha256`.
`cltpt-boards.sha256` (tracked) lists the four trees relative to `.circuit-cache/`.

To reproduce: `bash scripts/stack/studies/clt_pad_trim/run_trim.sh --stage3` (stage 3, twice, then `check_trim.py`)
and `probe.sh` with `probe_eval.py` (stage 1).

## NOT RUN

- Solder joint strength and wetting on the shortened pad: no bench.
- Foot position against the pad by measurement: no parts; the foot figures rest on a raster read (ASSUMED).
- Fabricator review, and any fabricator NPTH-to-SMD-pad figure: no outward action. The retained capture gives 0.2 mm
  for NPTH to track only.
- Hole position tolerance (±0.075 mm in the retained capture) against the 0.20 mm gap: not a term here. At the hole's
  upper size the gap is 0.175 mm.
- TW top entry, mated height, the EL-to-P spacer, and any coupon or first article: no parts and no coupon source.
- EL routing: not in this task.
