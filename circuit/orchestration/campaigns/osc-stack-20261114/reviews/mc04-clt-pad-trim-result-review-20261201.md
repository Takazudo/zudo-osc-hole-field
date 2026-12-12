# MC04 CLT pad trim (DS-308): result review, 2026-12-01

This review covers the result of `mc04-clt-pad-trim-brief-20261201.md` on branch `local/osc-el-joint-sub-toggle`.
The commits are 4c7271ff, 8f8b6441, ab0e834b and b9d19a0b, on top of da6512ea.

The review is read only. This file is the only change it makes. The design is still an unvalidated draft: this
review validates nothing and qualifies nothing.

## No BLOCKING finding: the trim, rule and boards match the brief

The rows of `scripts/stack/studies/clt_pad_trim/result.json` were checked independently, as listed below. Each one
holds.

One non-blocking finding is listed at the end (N1): the DRC comparison is narrower than its stated terms.

## Generator: only the NPTH-side edge moves, and vendor facts are untouched

`scripts/libgen/gen_samtec_el_joint.py` changes as follows:

- The `CLT` record keeps the vendor pad (0.89, 1.40) and the outer span 5.92.
- It gains `npth_side_trim=0.07`, with a one-line DS-308 comment.
- `socket_geometry()` computes `pl - trim` and recentres the pad to `outer_span/2 - pl/2`.
- `tool_version` goes 1 to 2 for CLT; TW is still 1.
- `deviation()` carries the vendor and project values and the layout J and print CT hashes.

`gen_samtec_el_joint.py --check` was re-run here and exits 0.

The six library files in `library-unchanged.sha256` were checked:

- they verify byte for byte: the symbols, the `.wrl` models, the TW footprint and the TW receipt;
- none of them is in `git diff da6512ea..b9d19a0b`.

The bundle's `facts.json`, `sources.json` and `pin-map.json` have no diff.

## Footprint: 8 pads 0.89 x 1.33 at y ±2.295, with 0.200 mm to the own NPTH

The `.kicad_mod` geometry is:

- NPTH-side edge at 1.63 and outer edge at 2.96, so the outer span stays 5.92.
- NPTH unchanged: Ø0.86 at ±1.000.
- Pad to its own NPTH: 0.200 mm nominal, and 0.175 mm with the hole at +0.05 mm.
- The descr, the receipt, `samtec-el-joint.json` and the bundle interaction each contain "DS-308" and "project
  deviation from Samtec layout rev J fig 5".

## Board copies: 48 pairs at 0.200 mm on all six new EL copies, versus 0.13 mm on the baseline

I parsed the board files myself with shapely, without the study's `read_trim.py`. The copies checked were
`cltpt4`, `cltptcut`, `cltptm` and their refilled copies `cltptr*`. Results:

- each socket pad (0.89 x 1.33) has exactly one NPTH within 1 mm, at 0.200 mm;
- the nearest NPTH of another footprint is 4.211 mm away;
- the baseline `cltptb4` gives 0.130 mm for the same pairs.

Other copies:

- The P tabbed copy `cltpt4-osc-control` is byte-equal to `eljs4-osc-control` (`82dd8be3…`).
- All four earlier hash lists verify again after the run:
  - `stage4-tree`;
  - `ds301-cut-tree`;
  - `sub_toggle_variant/stage3-tree`;
  - `mount-agnd-boards`.

## Scoped rule: one rule, on the EL copies only, and the probe proves it

All six EL `.kicad_dru` files are identical (`b9d55111…`). Each holds one rule:
`A.Type == 'Pad' && B.Type == 'Pad' && A.Parent == B.Parent && A.memberOfFootprint('J60?01')` →
`hole_clearance min 0.2mm`.

- The P rule file is still the stage 3 file (`7b24d666…`).
- `J60?01` matches only J60101 to J60601 on EL.

`probe.json` shows the following:

| Case | Without the rule | With c1 |
|---|---|---|
| Positive (0.20) | 8 items at the 0.25 board limit | 0 items, so the board minimum is not a floor |
| Pad at 0.19 | – | 1 item, at rule min 0.20 |
| Track at 0.22 | – | still reported at 0.25 |
| Another footprint's pad at 0.22 | – | still reported at 0.25 |
| Two sockets cross-placed, each pad 0.22 from the other's NPTH | – | both pairs reported at 0.25 |

## DRC differences: each stated cause is confirmed by item UUID

I compared the default and `--all-track-errors` reports in `.circuit-cache/clt-pad-trim/s3/` with my own diff script.

**J60101 pad 3: the new `shorting_items` was already there.** The pair is track `6a7a0742` and pad `897a0513`.

- In the baseline `drc-all-cltptb4.json` this shorting item is present.
- In the baseline default report, that track's first error was a clearance item against J60101 pad 1 (AGND) at
  0.2026 mm. That item is gone because the pad moved away.
- The same track also crosses the J60101 NPTH at 0.000 mm, on both sides. This is a pre-existing EL routing defect
  that the trim does not create.

**J60401 pad 7: the type change is real.** The tracks are `6f1fdbd6` and `9b09fe29`, against pad `ca192d4c`.

- Baseline, all-track report: `shorting_items`. Baseline, default report: `solder_mask_bridge`.
- New, all-track report: `clearance` at 0.0371 mm.
- The two solder-mask items are gone from the default report, which takes `solder_mask_bridge` from 64 to 62.

**Other confirmed differences:**

- The six `lib_footprint_mismatch` items are gone.
- On the refilled copies, `hole_clearance` falls from 151 to 103 (unique items). The difference is the 48 own pairs.
  No other hole_clearance item is added or removed.
- On the unrefilled copies, `hole_clearance` is at the report cap, so the added zone/NPTH items there are a different
  sample, not new defects.
- Parity is 0 and unconnected is 22 on every copy.

## Evidence and tracked set: within the brief's items 1 to 4 and the study directory

**Bundle.** `interactions.json` adds `int-clt-104-be-pad-trim-ds308` (NEEDS BENCH), and the record lists it in
`manifest.json`. The ID sets match.

**Cited hashes.** Each hash matches its source:

- layout J `55368daf…`, print CT `0f2251df…`;
- the capture `e968a533…`, which matches `capture-log.json` in circuit-dev-resources (read with `git grep HEAD`, with
  no checkout change);
- `result-ds301-clt-npth.json` `fcbdc2e3…`.

**Generated page.** The only change to `index.mdx` is the interactions count, 76 to 77.

**Tracked set.** The 21 changed files are:

- items 1 to 3 of the brief;
- the generated `index.mdx`;
- 14 new files under `scripts/stack/studies/clt_pad_trim/`.

`regen-all.sh` produced nothing more, which `result.json` explains: no geometry record or hash line covers this
footprint. The `__pycache__/` directory is ignored and untracked.

**Durable copy.** `/mnt/project-files/osc-fh12-variant/clt-pad-trim/clt-pad-trim.sha256` has 136 lines (85 boards,
45 run, 6 study) and verifies.

- Its board lines equal the tracked `cltpt-boards.sha256`.
- Its run lines equal the local `.circuit-cache/clt-pad-trim/s3`.
- Its six study files equal b9d19a0b.

**Checks.** `pnpm circuit:check` was re-run here and exits 0. The worktree stayed clean.

## N1 (non-blocking): two DRC changes at socket pads are not listed in the result

**Location.** `scripts/stack/studies/clt_pad_trim/check_trim.py`, `drc_compare()`, and the "DRC, EL" row of
`result.json` and the README.

**Defect.** The function keys items on (type, UUIDs) and compares unconnected items by count only. Two real
differences therefore pass without a listed cause:

- **J60201 pad 7 (+5V) against a +12V track.** The default reports of all six EL copies have this clearance item.
  The UUIDs are the same, but the actual distance changes from 0.0297 mm to 0.0792 mm.
- **J60601 unconnected items.** The endpoint changes, while the count stays 22:
  - `cltptm`: pad 7, track 3.5150 mm becomes 1.3017 mm;
  - `cltptr4`: pad 3, track 1.2267 mm becomes 15.4332 mm.

Both differences follow from the shortened pads, but neither is listed. The DS-287 terms quoted in `result.json`
also say the comparison is "item by item (type, item UUIDs, description)". That is wider than what `drc_compare()`
does.

**Fix.**

- Include the description in the key for uncapped types, and compare unconnected items item by item.
- List these two differences with their cause: a socket pad shortened on the NPTH side.
- Or state the narrower key in the terms.

## NOT RUN in this review

- **No KiCad run.** Every claim could be checked from the retained reports and board files.
- **No bench, fabricator or measurement items.** These are the not_run items of `result.json`:
  - solder joint on the shortened pad;
  - foot position, which stays ASSUMED from the raster read;
  - fabricator NPTH-to-SMD-pad figure;
  - hole position tolerance against the 0.20 mm gap;
  - TW mated height and spacer.
  There are no parts and no outward actions.
