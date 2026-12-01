# MC-04 EL joint parts brief (C) and SUB toggle source brief (D), DS-292: independent brief review

Reviewed at `49791232` (briefs) with the worktree at `10791711`. Read only. Every schematic and PCB named here is
an unvalidated draft. No source, generator, board copy or rule copy was written; the executor's uncommitted edits
under `scripts/stack/studies/fh12_land_clearance/` and `fh12_variant/rules_s3.py` were not touched.

## Verdict: both briefs need a revision; both stage 0 inventories may start now

| Brief | May start now | Needs a revised brief first |
| --- | --- | --- |
| C, EL joint parts | Stage 0 | Stage 1 (C3), stage 2 (C2, C5), stage 3 (C6, C7), stage 4 (C1) |
| D, SUB toggle | Stage 0 | Stage 2 (D2, D3, D4, D5), stage 3 (D1) |

Both open items the author could not settle are settled below (C1, D1, D2). Each one makes a STOP or an
acceptance row fire by construction.

## Open item 1 settled: the P candidate outline contains neither the joint tab nor the toggle sites

Edge.Cuts of `.circuit-cache/fh12s3-osc-control/osc-control.kicad_pcb`, in the lock frame (board minus 100, 50):
ten lines. The top edge is y = 176.0 for x 94 to 317 and y = 194.0 for x 1 to 94, with a notch at x 92.35 to 94,
y 182.8 to 187.2. The bottom edge is y = 292.

| Record (`stack-candidate.json` `candidate.tabs`) | Rectangle | In the P candidate outline |
| --- | --- | --- |
| `TAB-EL` | 211.405, 167.465 to 310.595, 176.0 | no |
| `TAB-CONTROL-O2` | 24.55, 176.98 to 38.45, 194.0 | no |
| `TAB-CONTROL-O4` | 58.55, 176.43 to 72.45, 194.0 | no |

The tabs exist in the stack record only. The six stacker envelopes (y 167.965 to 176.035) and both toggle points
(31.5, 185) and (65.5, 185) lie outside the outline.

## Open item 2 settled: the O2 and O4 core source is `design/spec/modules/oscillator.py`

One shared family serves O1 to O5: `finish()` at line 99, the selector and `R_OCT_SER` at lines 170 to 172,
`PULSE_CMP` at line 208. `design/spec/instrument.py` `specification()` assembles it. O4's TSSOP split is made by
`split_tssop_instances` in `design/spec/modules/io_partition.py` from
`design/partition/precision-tssop-retention.json`. All of it is under `design/`.

## Brief C findings

### C1 blocking: stage 4 fails by construction on P, and the EL-only branch has no passing terms

The STOP "The P outline does not contain a stacker envelope" fires for all six sites (table above). The brief then
places EL only, but its own rows still require "parity 0 on EL and P with the joint parts included" and "12 joint
parts with footprints", and "any STOP or failed row exits non-zero". With six stackers in the P schematic and none
on the P board, parity on P cannot be 0.

Fix, one of: (a) the design authority allows the new P copy to take `TAB-EL` from the record as generated outline,
in the copy only; (b) the brief states the EL-only branch terms: P parity expected at exactly six missing
footprints, the P half of Numbering and Boards NOT RUN with the reason.

### C2 blocking: "new files only" and the switch-off row fail by construction

- `scripts/libgen/build_symbol_lib.py` aggregates `symbols/src/*.kicad_sym` into the existing tracked
  `symbols/zudo-osc-hole-field.kicad_sym`. The FH12 precedent (`4d5fe9c6`) changed that file by 148 lines.
- `design/reports/instrument-readiness.json` lists all 114 files of `symbols/src/` by hash, the four FH12 symbols
  included. Two new symbol sources add two lines at the next `regen-all.sh`. DS-286 allows one line only.
- The precedent also wrote `circuit/cad-receipts/*.receipt.json`, `design/connectors/hirose-fh12.json`, 3D models
  and two lines of `scripts/libgen/regen.sh`.

Fix: reword to "existing symbol and footprint blocks stay byte-equal; the aggregate gains only the new symbols",
and list every allowed path in the switch-off row, including the two new hash lines.

### C3 blocking for stage 1: the allowed file list cannot pass the validator, and "strict mode" does not exist

- `.claude/skills/component-spec-audit/references/direct-routing.json` holds one case per inventory line (88 lines,
  88 cases). Two new lines need two new cases. The file is not in the stage 1 allowed list; the FH12 precedent
  changed it.
- `zudo-circuit-doc validate` accepts `--online`, `--refresh-source`, `--json` and `--config`. There is no strict
  flag, and `component-spec-audit/scripts/validate.py` is not in this repository. Name `pnpm circuit:check` as the
  term. `--online` re-downloads sources and must stay excluded.

### C4 should fix: the exact-option STOP has no coverage rule and would fire on a strict reading

What the retained Samtec files show (hashes equal the circuit-dev-resources README):

| Option | Covered by | Finding |
| --- | --- | --- |
| CLT `-BE` | print rev CT fig 6 and note 11; layout rev J fig 5 and 6 | fig 5 is drawn for `CLT-110-02-XX-D-BE-A`; no figure shows `-BE` without `-A` |
| CLT `-K` | print rev CT, positions 4 to 50, fig 5 sheet 2 | covered |
| CLT `-TR` | print rev CT, 02 to 36 positions | covered |
| CLT `-L`, `-02`, `-D` | print rev CT, catalogue F-226 | covered; not in the brief's list |
| TW `-D`, `-SM` | print rev DA fig 1; layout rev C fig 2 (`TW-12-XX-X-D-XXX-SM`) | fig 2 also draws the `-A` or `-LC` holes |
| TW `-170` | print rev DA space option, 0.170 in minimum, note 8 (repress) | covered |
| TW `-P` | print rev DA fig 6, positions 4 to 36, PPP-10 | no layout figure of its own |
| TW `-TR` | print rev DA notes 14 and 15 | covered; not in the brief's list |
| TW lead style `-02` | catalogue F-226: OAL 7.85 mm | table 1 has no text layer in rev DA; rev CW sheet 1 is a scan. Not in the brief's list |

State the rule: a figure covers the code when the options it does not show leave the land unchanged, and features
of an option not ordered (the two `-A` alignment holes on both parts) are left out of the footprint. Add `-02`,
`-L`, the position count and "no `-A`" to stage 0 item 1. "With its holes" should read "the eight 0.86 +0.05/-0 mm
NPTH pass-through holes, without the `-A` holes".

### C5 should fix: the land-pattern record is hand-kept, and its real dependants are pinned

- No script writes `design/stack/connectors/land-patterns.json`. `scripts/checks/mc02_access_contract/audit.py`
  reads `flex-land-patterns.json`, not this file. `scripts/stack/geometry/check.py` only cites it in a string
  (line 846). No file hashes it.
- The entry already holds `bottom_entry_pass_through_fig5`, and its 6.42 x 8.70 envelope is already "taken for the
  bottom-entry -BE code" in `design/stack/geometry/land-pattern.json`. The correction is `part_working_code` and
  two stale status texts. The 0.91 mm relief hole is 0.86 + 0.05, explained in `parameters.json`
  `el_relief_holes`.
- `land-pattern.json` and `parameters.json` are pinned by SHA-256 in `stack-candidate.json` and in the study specs
  `mc04_e5_blockers`, `mc04_e5_exchange`, `mc04_e5_original_face`, `mc04_r1` and `mc04_s7_*`.

Fix: replace "through its producer" and "regenerate what depends on it" with "edit `land-patterns.json` only;
a byte change in `land-pattern.json`, `parameters.json` or `stack-candidate.json` is a STOP".

### C6 should fix: a wrong numbering table passes

The verifier checks the joint "by the physical table", and the table is the executor's own derivation. The
mutation swaps two contacts on one side, which a mirrored or row-swapped table also survives. The record has a
third numbering: `relief_holes[n].center` with `pin_map[n-1]`, and the brief does not say which part's pin n
takes `pin_map[n]`.

Fix: anchor nets to the record's hole coordinates, and add an independent check on the stage 4 copies, written
apart from the table generator as `pin_order_test.py` was: at each of the 48 hole centres, the socket pad and the
stacker pad of that column and row side carry `pin_map[n-1]`. Without P placement (C1) the P half is NOT RUN.

### C7 should fix: the DS-292 gate and the variant tree are missing from the brief

- DS-292 puts stages 3 and 4 after the review of the link re-check and land clearance results. The brief says only
  "waits for the design authority's reading".
- `variant.py` writes to a fixed tree (`.circuit-cache/fh12v-*`, `fh12v-lib`, `fh12-variant/run`). Those files are
  hashed inputs "first recorded" in `link-check-stage3.json`, and the stage 3 and rule copies name
  `../fh12v-lib/fh12-variant.kicad_sym` in their `sym-lib-table`. Stage 3 overwrites them.

Fix: state the gate; write the stage 3 tree to a new output root, or copy the present tree to the durable store
first.

### C8 should fix: the parallel claim is unsafe at `regen-all.sh`

- `scripts/partition/regen.sh` re-exports `.circuit-cache/partition/master.net`, whose header carries the export
  time. Its hash now is `d8b9f8c5...` (written 02:01:45Z); `link-check-stage3.json` at `10791711` (01:59:01Z)
  records `ce4e5f9c...`. The recorded input no longer exists. Whether only the date line differs was not checked.
- `link_recheck/check.py` and `run_variant.sh` hash that file before and after a run; an overlapping `regen-all.sh`
  fails them for no design reason.
- `regen-all.sh` rewrites the tracked libraries in place. The rule copies read
  `footprints/kicad/zudo-osc-hole-field.pretty` through their `fp-lib-table` during the executor's full-board DRC.
- "One task at a time runs it" names no mechanism, and three sessions would share one dirty worktree.

Fix: run C and D in their own worktree from the durable stage 3 copy, or serialise `regen-all.sh` with a lock
file against every KiCad run; require path-scoped `git add`; compare `master.net` with the date line removed.

### C9 confirmed: the EL side is free and the heights fit on the retained figures

All six socket envelopes lie inside the EL outline (x 210 to 317, y 164 to 277). No courtyard on either face of
the stage 3 EL copy meets one; parts without a courtyard were not screened. Stacker body 4.32 mm plus socket
2.29 mm is 6.61 mm against 7.2 mm; the 7.85 mm lead ends 0.65 mm inside the 1.6 mm EL board. Add removal of the
`-K` film and the `-P` pad before mating to the NOT RUN list.

## Brief D findings

### D1 blocking: stage 3 fails by construction on P

Both toggle points are 9 mm above the P edge (y 185 against 194). The STOP fires, the brief places nothing on P,
and "parity 0 on K and P" then fails with SW201 and SW401 in the P schematic. The same two fixes as C1 apply, with
`TAB-CONTROL-O2` and `TAB-CONTROL-O4`. On the figures: the toggle courtyard (8.64 x 6.5 mm at rotation 0) fits
both tab rectangles; the nearest parts are the selector courtyards of O1, O3 and O5, 7.4 mm from each point; P has
no part within 10 mm.

### D2 blocking: the switch-off row forbids the only place the brief can edit

Any parameter added to `oscillator.py`, `instrument.py` or `io_partition.py` is a diff under `design`, which the
row requires to be empty. Those three files are also hashed in `design/reports/instrument-readiness.json` (three
lines, not the one DS-286 allows), and `oscillator.py` is pinned in
`scripts/checks/mc02_passive_options/source-pins.json` and `design/power/protection58-audit.json`, whose tests
reject a modified source.

Fix, one of: (a) apply the SUB variant as a family transform outside `design/spec`, through a hook parameter of
`project_boards.py`, so `design/` stays byte-equal; (b) restate the row as "tracked outputs byte-equal" and list
each source file and each pin that may change. Stage 0 item 1 should report every pin of those hashes.

### D3 blocking for stage 2: "the verifier passes" has no reference and raises by construction

`verify_variant` compares against `.circuit-cache/partition/master.net`, which has no SUB circuit. Lines 306 to
310 raise when the assignment plus the retired packages differ from the master packages (34 added parts), when a
reference is both assigned and retired (SW201, SW401), and when the retired packages are not exactly those of the
retired boards. `project()` also raises for a reference without an entry in the tracked
`floorplan-candidate.json`. "The retired list of 14 nets stays" cannot hold unchanged while SW201 and SW401 return
and the K end of `/O2/OCT_SELECTED` goes to AGND.

Fix: define the reference. Either the tracked master plus a declared difference list taken from `spec.json`, or a
SUB master exported to its own path. `master.net` must never be overwritten (C8). State the new retired list.

### D4 should fix: "the comparison netlist in `spec.json`" names the alternative design

In ST-06 the comparison netlist is the `PULSE_LOGIC` clock alternative (`clock_node.pulse.netlist`; README line 7
and "How to reverse"; DS-30's way back). The Netlist row should name `parts.added_K`, `parts.added_P`,
`parts.changed`, `parts.removed` and the `divider` and `gating` pin maps. The existing SYNC SN74HC14DR also
changes: `io_partition.refine` fills its five spare sections.

### D5 should fix: the panel binding is undecided with the lock fixed

The lock row for SW201 and SW401 is uid `C:Ox.OCT`, kind octave, component `alps-srbv160803`, domain O, hole
7.0 mm, rotation 180. `io_partition.region()` sends any `C:*.OCT` uid to the selector region. `spec.json` offers a
uid rename (needs the grid and the lock) or a special case. Only the special case fits this brief; say so.

### D6 should fix: the inventory STOP is ambiguous for three parts

`R_SAW_PULL`, `R_SUB_TH_HYS` and `R_SUB_ISO` are "UNRESOLVED (series representative, value not exact)" on
`line-r-precision`, as the existing `PUL_PULL` is. State whether a series line counts as an exact inventory line.
The other parts have lines: SN74HC74DR, SN74HC00DR, SN74HC14DR, 2MS3T1B1M2QES, RC0603FR-0710KL, RC0603FR-071KL,
GRM188R71H104KA93D, RT0603BRD07100KL.

### D7 should fix: two rows pass whatever the task builds

- Model: `frozen_studies.py discover scripts/stack/sub_toggle` passes today (20 tests, run in this review) and
  reads no task output.
- Rails: no producer is named for the figure compared with 3.594 and 7.188 mA.

Fix: add the ST-11 checks of `spec.json`: pin-map parity of the exported O2 and O4 netlists, and a gate-level
replay that reproduces the state table. Name the rail producer, run on the variant into the cache.

### D8 should fix: the DS-292 gate is missing, and C8 applies

The Start section names only "after C stage 3". DS-292 also requires the review of the link re-check and land
clearance results. If both stage 1 steps add inventory lines, the aggregate outputs conflict and are regenerated,
not hand-merged.

### D9 confirmed: L08 and the part count match the records

P-K-P-L08 has 40 positions; 25, 28 and 31 are ground; 26, 27, 29 and 30 are spares labelled for the four
`SUB_SEL` lines, so each run of two has a ground on each side and no end position (DS-77, on paper). The variant
records 1,212 positions. `spec.json` adds 17 parts per oscillator on K and one toggle on P.

## Project rules: no conflict found in either brief

The lock stays byte-equal, the grid and panel changes are adoption items, both parts stay unpublished, no outward
action is asked, and KiCad runs through `scripts/kicad/run.sh`.

## NOT RUN in this review

- KiCad: no brief term needed the oracle.
- `pnpm circuit:check`: not re-run in this pass.
- A content comparison of the two `master.net` versions: the earlier file no longer exists.
- Parts without a courtyard inside the EL envelopes.
