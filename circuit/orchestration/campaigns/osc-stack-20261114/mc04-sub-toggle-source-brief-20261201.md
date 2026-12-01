# SUB toggle source task (DS-02, DS-30, DS-285), Revision 1

Status: Revision 1, for independent brief review. Limits ASSUMED. Nothing adopted; #318 stays HOLD. Every schematic
and PCB here is an unvalidated draft.

## Principle

OSC2 and OSC4 lose their octave selectors and get a SUB toggle each (DS-02): PUL, −1 octave, −2 octaves. The
circuit is the ST-06 proposal in `design/stack/sub-toggle/` with the `SAW_LOGIC` clock (DS-30). This task puts it
into the FH12 variant of the sources. It takes the four `SUB_SEL` positions on P-K-P-L08 and closes the two open
`OCT_SELECTED` ends on K.

## Scope: the variant only

- Tracked generators gain parameters that default to today's behaviour. With the switch off, every tracked output
  is byte-identical.
- `design/grid/placements.lock.json`, the grid source and the panel are not edited. The ST-06 grid revision
  (uid, domain O to P, hole 7.0 to 5.2 mm) is listed as an adoption item.
- `design/stack/sub-toggle/spec.json` and its generator are read, not changed.
- `scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json` stays byte-equal. The changed
  allocation is a new file beside it.

## Start

- This task's stage 2 starts after the EL joint parts task has finished its stage 3.
- `bash scripts/checks/regen-all.sh`, with any tracked regeneration committed before task edits. One task at a
  time runs it.
- `pnpm circuit:check` before and after.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip.
- Record the start commit.
- Do not run `run_s3.sh`. Do not write to `.circuit-cache/fh12s3-*` or `.circuit-cache/fh12s3r-*`.

## Stage 0, inventory, no edits

Report all of this. Stage 2 waits for the design authority's reading.

1. **Source owner.** The file and function that generate the O2 and O4 oscillator cores, and how O4's TSSOP split
   is made. Where `R_OCT_SER` pin 1 and `/O2/OCT_SELECTED`, `/O4/OCT_SELECTED` are set today.
2. **The four traps** in `spec.json` (SUB variant composing with the O4 split; `finish()` and the +5 V branch;
   `b.cell("switch_button_input")` moving parts to P; exact contact-resistor part numbers): how each will be met.
3. **Parts.** Every part of the proposal against the inventory: owner bundle, exact line, symbol, footprint.
   Count per oscillator against ST-06 (17 parts, 299.0 mm² on K).
4. **Link positions.** P-K-P-L08 positions 26, 27, 29 and 30 and their neighbours 25, 28 and 31. Check DS-77: a run
   of two logic lines needs a ground on each side and may not include position 1 or the last position.
5. **Toggle sites.** SW201 at (31.5, 185) and SW401 at (65.5, 185) in the lock: component and hole recorded there
   today. Is each point inside the P candidate outline? What is on P and on O1, O3, O5 within 10 mm?
6. **K room.** For each of O2 and O4: the core's function area on the K candidate, the position of `PULSE_CMP`, and
   the free same-face and opposite-face room within 25 mm of it, as area and as a picture.
7. **Evidence needs.** The list in `spec.json` by part, each marked retained or open. Open needs stay open.

## Stage 1, evidence

No new part is expected. If stage 0 item 3 finds a part without an exact inventory line, follow the new-component
workflow for it in its own commit, or STOP if its source is not retained.

## Stage 2, sources under the switch

- O2 and O4 take the SUB variant of the core: `SAW_LOGIC` from the free half of `PULSE_CMP`, the SN74HC74DR
  divider, the SN74HC00DR select logic, the two conditioned contact lines on K, `R_SUB_ISO`, and `R_OCT_SER`
  pin 1 to AGND. Nets, pins and values come from `spec.json`, not from this brief.
- O1, O3 and O5 do not change.
- One 2MS3T1B1M2QES toggle per SUB oscillator on P, keeping the references SW201 and SW401. Pin 3 is the PUL throw,
  pin 2 the common to AGND, pin 1 the −2 throw.
- `SUB_SEL_A` and `SUB_SEL_B` of O2 and O4 take P-K-P-L08 positions 26, 27, 29 and 30, as the allocation labels
  them. The allocation with these four positions as signals is written as
  `link-net-allocation-candidate-sub.json`.
- `/O2/OCT_SELECTED` and `/O4/OCT_SELECTED` no longer exist as open ends. The retired list of 14 nets stays.
- The unused Schmitt sections follow the project convention: input to AGND, output open.

Checkpoint: return the stage 2 result. Stage 3 waits for the design authority.

## Stage 3, boards, on new copies

Copies of the current K and P variant candidates in a new cache directory with their own hash list.

- K: the added parts of O2 and O4 are placed by hand in each core's function area, as a designer would. Each
  bypass capacitor's rail pad lies within 3.0 mm of its supply pad (M1). The comparator network sits with
  `PULSE_CMP`. The divider and logic sit with the core, then as near as room allows.
- No existing part moves. If a part finds no room within 25 mm of `PULSE_CMP`, place it at the nearest free room,
  report the distance, and go on. Report every compromise. Do not answer "no place".
- P: the two toggles at their lock coordinates and rotation 0. If stage 0 item 5 shows a point outside the P
  outline, place nothing on P and return the figures.
- L08: the four pad nets change at both ends. Run the pad and net part of the link re-check on L08.
- The lock stays byte-equal.

## Acceptance

| Row | Term |
| --- | --- |
| Model | `python3 scripts/checks/frozen_studies.py discover scripts/stack/sub_toggle` passes, unchanged |
| Netlist | O1, O3 and O5 cores equal to the variant before this task. O2 and O4 differ from it by exactly the comparison netlist in `spec.json`; every difference listed |
| Sensitive nets | no new connection on `TIMING_CAP`, `EXPO_SUM`, the scale nodes, `LINEAR_REF`, `HF_PIN`, `LOCAL_REF5`, `REF25`, `REF4` or any `OSC_*` reference net |
| ERC | 0 errors on all 8 boards; the two `OCT_SELECTED` warnings gone; no new warning class |
| Links | the verifier passes with 62 links and 1,212 positions; L08 carries four signals where it had four spares; DS-77 holds on L08; no other position changes |
| Counts | parts added per SUB oscillator on K and on P, against ST-06 |
| Rails | the +5 V change per oscillator and in total, against 3.594 and 7.188 mA planning; 0 on ±12 V |
| Boards (stage 3) | parity 0 on K and P; 0 courtyard overlaps; 0 existing parts moved; M1 met for every added bypass or the miss listed; unique UUIDs; every compromise listed with its distance |
| Switch off | `git diff <start> -- boards schematic design symbols footprints` empty apart from the stored generator source-hash line allowed by DS-286; the lock, `spec.json` and the allocation candidate byte-equal |
| Tests | `pnpm circuit:check` passes; no schgen test that passes at the start commit fails |
| Reproducibility | the DS-287 term |
| Exit | any STOP or failed row exits non-zero |

## STOPs

Return to the design authority with figures.

- The source owner of the O2 and O4 cores cannot take a SUB variant without changing O1, O3 or O5.
- A part of the proposal has no exact inventory line and no retained source.
- DS-77 fails on L08 at the four positions, or a `SUB_SEL` line would need another position or another link.
- A new connection on a sensitive or reference net.
- An ERC error; a net difference outside the comparison netlist.
- SW201 or SW401 lies outside the P candidate outline, or its body meets a part of O1, O3 or O5 (stage 3 for P).
- A jack, pot or toggle would have to move; any lock byte change.
- A tracked output changes with the switch off.

## NOT RUN, to be listed in the result

- The four ideal simulation decks of `spec.json`, unless the task runs them; if run, their results are ideal-model
  results only.
- AS3340 saw swing around 2.4 to 2.6 V, pulse polarity and sync behaviour (ASSUMED, DS-30).
- VOL and VOH rows, bounce and the toggle's contact map (open evidence needs).
- The grid revision, the panel hole change and the lock change: adoption items.
- Routing on K and P.
- Any measurement on hardware.
