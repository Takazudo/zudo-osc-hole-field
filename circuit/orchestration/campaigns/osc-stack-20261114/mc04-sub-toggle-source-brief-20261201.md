# SUB toggle source task (DS-02, DS-30, DS-285), Revision 7

Status: Revision 7 after the DS-301 fixes (DS-302): two mechanical steps, then one independent review. Earlier: Revision 6 after the stage 3 STOP (DS-301); fixes run, then one independent review. Earlier: Revision 5 after the checkpoint (DS-300). Earlier: Revision 4 after the design authority's reading of stage 0 (DS-297). D has no stage 1 work; stage 2
follows the EL joint parts task's stage 3. Limits ASSUMED. Nothing
adopted; #318 stays HOLD. Every schematic and PCB here is an unvalidated draft.

## Principle

OSC2 and OSC4 lose their octave selectors and get a SUB toggle each (DS-02): PUL, −1 octave, −2 octaves. The
circuit is the ST-06 proposal in `design/stack/sub-toggle/` with the `SAW_LOGIC` clock (DS-30). This task puts it
into the FH12 variant of the sources. It takes the four `SUB_SEL` positions on P-K-P-L08 and closes the two open
`OCT_SELECTED` ends on K.

## Scope: the variant only

- Nothing under `design/` changes, except the stored generator source-hash line of `project_boards.py` in
  `design/reports/instrument-readiness.json`, which DS-286 allows. The core source is `design/spec/modules/oscillator.py`, assembled by
  `design/spec/instrument.py` and split by `design/spec/modules/io_partition.py`; all three are pinned by hash
  in `design/reports/instrument-readiness.json`, `scripts/checks/mc02_passive_options/source-pins.json` and
  `design/power/protection58-audit.json`, and stay byte-equal.
- The SUB core is a transform in the variant study. It acts on the `oscillator_tssop_o2` and
  `oscillator_tssop_o4` families that `specification()` returns, after `finish()` and `refine()`, and is passed
  to `scripts/schgen/project_boards.py` through a hook parameter that defaults to none. It does not patch or
  wrap any function of `design/spec`.
- New designators come from a table declared in the study: per family RB35 to RB43, U19 to U21, C54 to C60; the
  toggle keeps the selector's reference. The study checks that each is unused, that the form matches the
  family's own, and that no existing reference changes. They are provisional until ST-11.
- The added SN74HC14DR is declared unit by unit from `spec.json` `gating.schmitt_packing`.
- Panel binding: the lock rows of SW201 and SW401 keep uid `C:Ox.OCT`, component, hole and rotation.
  `region()` is not edited. The variant's partition overlay assigns the two toggles to P. The uid rename, the
  component, the 5.2 mm hole and the rotation are adoption items.
- `design/grid/placements.lock.json`, the grid source and the panel are not edited. The ST-06 grid revision
  (uid, domain O to P, hole 7.0 to 5.2 mm) is listed as an adoption item.
- `design/stack/sub-toggle/spec.json` and its generator are read, not changed.
- `scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json` stays byte-equal. The changed
  allocation is a new file beside it.

## Start

- This task runs in the same second worktree as the EL joint parts task.
- Stage 0 and stage 1 may run now.
- Stage 2 starts after the EL joint parts task's stage 3. The review of the link re-check and land clearance
  results has landed (0822bc3b), so that gate is met.
- Stage 3 starts after the EL joint parts task's stage 4, because it uses the tabbed P copy.
- `git add` by path only. If both tasks add inventory lines, the aggregate outputs are regenerated, not
  hand-merged.
- `.circuit-cache/partition/master.net` is never overwritten by this task's outputs. It is hashed raw and with
  its date line removed.
- `bash scripts/checks/regen-all.sh`, with any tracked regeneration committed before task edits. One task at a
  time runs it.
- `pnpm circuit:check` before and after.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip.
- Record the start commit.
- Do not run `run_s3.sh`. Do not write to `.circuit-cache/fh12s3-*` or `.circuit-cache/fh12s3r-*`.

## Stage 0, inventory, no edits

Report all of this. Stage 2 waits for the design authority's reading.

1. **Source and pins.** Confirm the owner files named under Scope. List every record that pins any of them by
   hash. Say where the transform can act: on the specification that `specification()` returns, before or after
   `finish()` and `refine()`, and what of those two functions the SUB parts need (the +5 V bypass branch, the
   spare Schmitt sections of the SYNC SN74HC14DR).
2. **The four traps** in `spec.json` (SUB variant composing with the O4 split; `finish()` and the +5 V branch;
   `b.cell("switch_button_input")` moving parts to P; exact contact-resistor part numbers): how each will be met.
3. **Parts.** Every part of the proposal against the inventory: owner bundle, exact line, symbol, footprint.
   Count per oscillator against ST-06 (17 parts, 299.0 mm² on K).
   `R_SAW_PULL`, `R_SUB_TH_HYS` and `R_SUB_ISO` sit on the series line `line-r-precision` as UNRESOLVED (series
   representative, value not exact), like the existing `PUL_PULL`. A series line counts as an inventory line for
   this variant; the status is carried and listed.
4. **Link positions.** P-K-P-L08 positions 26, 27, 29 and 30 and their neighbours 25, 28 and 31. Check DS-77: a run
   of two logic lines needs a ground on each side and may not include position 1 or the last position.
5. **Toggle sites.** The lock rows of SW201 and SW401 as they are. The two points lie on `TAB-CONTROL-O2` and
   `TAB-CONTROL-O4`, which the tabbed P copy of the EL joint parts task carries. Report the toggle courtyard
   against each tab rectangle and against the selector courtyards of O1, O3 and O5.
6. **K room.** For each of O2 and O4: the core's function area on the K candidate, the position of `PULSE_CMP`, and
   the free same-face and opposite-face room within 25 mm of it, as area and as a picture.
7. **Evidence needs.** The list in `spec.json` by part, each marked retained or open. Open needs stay open.
8. **Verifier and producers.** The lines of `verify_variant` and `project()` that raise on added packages, on a
   reference both assigned and retired, on the retired packages and on a reference missing from
   `floorplan-candidate.json`. The producer of the rail ledger and whether it can run on a variant into the cache.

## Stage 1, evidence

No new part is expected. If stage 0 item 3 finds a part without an exact inventory line, follow the new-component
workflow for it in its own commit, or STOP if its source is not retained.

## Stage 2, sources under the switch

- O2 and O4 take the SUB core through the transform. Parts and pins come from `spec.json`: `parts.added_K`,
  `parts.added_P`, `parts.changed`, `parts.removed`, and the `divider` and `gating` pin maps. The
  `clock_node.pulse` netlist is the rejected alternative and is not used. The existing SYNC SN74HC14DR changes:
  its five spare sections are filled.
- **Reference.** A SUB master netlist is exported from the transformed specification to its own path. Check 1:
  SUB master against the tracked master differs by exactly the declared list from `spec.json`, for O2 and O4.
  Check 2: the variant against the SUB master, as `verify_variant` does today.
- **Floorplan.** The new references get entries in an in-memory overlay; `floorplan-candidate.json` stays
  byte-equal.
- O1, O3 and O5 do not change.
- One 2MS3T1B1M2QES toggle per SUB oscillator on P, keeping the references SW201 and SW401. Pin 3 is the PUL throw,
  pin 2 the common to AGND, pin 1 the −2 throw.
- `SUB_SEL_A` and `SUB_SEL_B` of O2 and O4 take P-K-P-L08 positions 26, 27, 29 and 30, as the allocation labels
  them. The allocation with these four positions as signals is written as
  `link-net-allocation-candidate-sub.json`.
- **Retired list.** The selector packages SW201 and SW401 (SRBV160803) are removed by the transform and are no
  longer retired packages; the toggles reuse the references. `/O2/OCT_SELECTED` and `/O4/OCT_SELECTED` cease to
  exist, their K end going to AGND. The retired list becomes the O2 and O4 boards, their four harnesses and the
  12 `OSC_OCT0..5` board-net pairs. The executor states the exact list and the verifier matches it exactly.
- The unused Schmitt sections follow the project convention: input to AGND, output open.

Checkpoint: return the stage 2 result. Stage 3 waits for the design authority.

## Stage 3, boards, on new copies

Copies of the current K and P variant candidates in a new cache directory with their own hash list.

- K: the added parts of O2 and O4 are placed by hand in each core's function area, as a designer would. Each
  bypass capacitor's rail pad lies within 3.0 mm of its supply pad (M1). The comparator network sits with
  `PULSE_CMP`. The divider and logic sit with the core, then as near as room allows.
- No existing part moves. If a part finds no room within 25 mm of `PULSE_CMP`, place it at the nearest free room,
  report the distance, and go on. Report every compromise. Do not answer "no place".
- P: the two toggles at their lock coordinates, rotation 0, on the tabbed P copy of the EL joint parts task. The
  lock row's rotation of 180 belongs to the selector; the difference is recorded.
- L08: the four pad nets change at both ends. Run the pad and net part of the link re-check on L08.
- No added part lies in an FH12 tail zone, a cable corridor, a slot, a keep-out, the cut-out margin or over a
  hole. The stage 0 free-room figure is courtyard level only.
- The `link_recheck` study is re-run on the new K and P copies and must pass 62 of 62 on every row.
- The lock stays byte-equal.

## Acceptance

| Row | Term |
| --- | --- |
| Model | pin-map parity: the exported O2 and O4 netlists equal the `divider` and `gating` pin maps of `spec.json`, pin by pin. Gate-level replay: the gate network read from the exported netlists reproduces the state table of `spec.json` in the `sub_toggle` model, every row. `frozen_studies.py discover scripts/stack/sub_toggle` still passes; it is a precondition, not the test |
| Netlist | Check 1 of stage 2: the difference list equals `parts.added_K`, `parts.added_P`, `parts.changed` and `parts.removed` for O2 and O4, every difference listed. O1, O3 and O5 cores equal |
| Sensitive nets | no new connection on `TIMING_CAP`, `EXPO_SUM`, the scale nodes, `LINEAR_REF`, `HF_PIN`, `LOCAL_REF5`, `REF25`, `REF4` or any `OSC_*` reference net |
| ERC | 0 errors on all 8 boards; the two `OCT_SELECTED` warnings gone; no new warning class |
| Links | Check 2 of stage 2 passes with 62 links and 1,212 positions; L08 carries four signals where it had four spares; DS-77 holds on L08; no other position changes; the retired list equals the stated new list |
| Counts | parts added per SUB oscillator on K and on P, against ST-06 |
| Rails | NOT RUN: `build_oscillator_current` counts HC logic inside a fixed 5 V reserve and would read 0. The planning figures 3.594 and 7.188 mA are quoted from ST-06 `rail_delta.proposed`, which counts one added Schmitt package. |
| Designators | the declared table is collision-free in both families; 0 existing references changed against the variant before this task |
| Links after placement | `link_recheck` on the new K and P copies: geometry, T1 to T3, pads and nets true on 62 of 62, with the SUB allocation file. For the 18 EL nets through P, the P pads are the FH12 link pads plus exactly the one stacker pin of `joint-pin-tables.json`. The joint rule is chosen from the board: with stacker footprints on P, the stacker pin is required; with none, connector pads only. The original `link_recheck/run.sh` on the stage 3 copies reproduces its tracked record byte for byte |
| Undeclared parts | the specification part and every schematic symbol block of every part outside the declared list equal the variant before this task. A netlist difference is allowed only as the exporter's field pick on a multi-unit package with mixed `Role` values; each is listed with the package's unit table |
| L08 after refill | on a scratch copy with zones refilled, no `clearance` item between an FH12 pad and a zone fill or a part added by this task; items against old tracks and vias listed as void |
| Pins | every hash that pins `oscillator.py`, `instrument.py` or `io_partition.py` is unchanged |
| Boards (stage 3) | parity 0 on K and P; 0 courtyard overlaps; 0 existing parts moved; M1 met for every added bypass or the miss listed; unique UUIDs; every compromise listed with its distance |
| Switch off | `git diff <start> -- boards schematic design symbols footprints` empty apart from stored hash lines that follow a file this task may change (`project_boards.py`, `verify_cross_board.py`); nothing under `design/spec` differs; the lock, `spec.json`, `floorplan-candidate.json` and the allocation candidate byte-equal |
| Tests | `pnpm circuit:check` passes; no schgen test that passes at the start commit fails |
| Reproducibility | the DS-287 term |
| Exit | any STOP or failed row exits non-zero |

## STOPs

Return to the design authority with figures.

- An attribute of an undeclared part changes and cannot be removed from the transform.
- The transform cannot produce the SUB core without changing a file under `design/`, or without patching or
  wrapping a function of `design/spec`.
- A part of the proposal has no inventory line at all and no retained source. A series line with UNRESOLVED status is not this STOP.
- DS-77 fails on L08 at the four positions, or a `SUB_SEL` line would need another position or another link.
- A new connection on a sensitive or reference net.
- An ERC error; a net difference outside the declared list.
- A toggle courtyard leaves its tab rectangle, or meets a courtyard of O1, O3 or O5 (stage 3 for P).
- A jack, pot or toggle would have to move; any lock byte change.
- A tracked output changes with the switch off.
- The SUB master differs from the tracked master outside the declared list.
- `master.net` or `floorplan-candidate.json` would be overwritten.

## NOT RUN, to be listed in the result

- The four ideal simulation decks of `spec.json`, unless the task runs them; if run, their results are ideal-model
  results only.
- AS3340 saw swing around 2.4 to 2.6 V, pulse polarity and sync behaviour (ASSUMED, DS-30).
- VOL and VOH rows, bounce and the toggle's contact map (open evidence needs).
- The grid revision, the panel hole change and the lock change: adoption items.
- Routing on K and P.
- Any measurement on hardware.
- Routing terms for the SUB logic-edge nets over 25 mm and for O4's `R_SUB_ISO` stub: in the K routing brief.
- O4's SUB logic placed with its core: at adoption, with ST-11.
- The lever direction that reads PUL on the panel, and the lock's rotation for the toggle: adoption items.
- The SUB core in `oscillator.py` (ST-11) and its final designators; the variant boards are re-synchronised then.

## Revision log

- Revision 1 (SHA-256 `a7017f1bd4b5d75e837c680942bd699c4b3908aa7479fed7192d5c60f8ea7632`): first brief, DS-292.
- Revision 2: applies the design authority's text changes of DS-293 after the brief review at c65a589c, findings D1 to D9.
- Revision 3: applies the design authority's text changes of DS-295 after the focused recheck at 25e46d6e.
- Revision 4: applies the wording changes of DS-297 after the stage 0 report (wt-b 74a799db): restated transform, declared designator table, the added SN74HC14DR, STOP, Designators and Rails rows.
- Revision 5: applies DS-300 at the checkpoint (wt-b 14448bfa): Switch off and Rails rows, stage 3 clearances and link re-check, the Schmitt-count bullet removed.
- Revision 6: applies DS-301 after the STOP at wt-b a895a91b: amended pass-through term, Undeclared parts and L08 after refill rows, one STOP.
- Revision 7: applies DS-302 after the fixes at wt-b b276ef3e: Undeclared parts, L08 after refill and Links after placement rows, two NOT RUN items.
