# K link slot preparation (DS-339 / DS-340, Addendum 1 Part B, B3 to B6)

This is an unvalidated desk and scratch study. The tracked `design/boards/osc-core.json`, the tracked boards, the tracked generated outputs and the preview are unchanged. Nothing is adopted, and #318 stays HOLD.

- **Brief:** `circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-fixed-cap-relief-and-k-slots-brief-20261206.md`, Addendum 1 Part B.
- **Inputs:**
  - `scripts/stack/studies/k_link_slots/` (B0 to B2)
  - `design/stack/geometry/links/link-gate.json`
  - the run 2h K candidate `.circuit-cache/mc04-k-replace/run2h/fixed/board/k-candidate.kicad_pcb`, sha `c12c1616…`
- **Branch:** a fresh local branch `local/k-link-slots-prep-20261206` from `origin/local/cloud-engineering-20261127` at `41d80b57`. The unmerged JL chain (`b9dc0cbb`) is not touched.
- **Oracle:** KiCad 10.0.6 through `scripts/kicad/run.sh`. Heavy runs went through heavy-guard.
- **Scratch outputs:** `.circuit-cache/k-slots-prep/`. Small copies are kept in `records/`.

## B3 returns for a ruling: 29 lengthened slots meet a part or the edge

`b3_slots.py` writes `records/b3-slots.json` and `records/b3-def-slots.json`. Every slot has full round ends of r 0.75 mm (ASSUMED).

**Lengthening.** The straight part must be at least the cable width plus 1.0 mm (ASSUMED). The FH12-Nn cable width is (n − 1) × 0.5 + 1.0. Every one of the 62 straight parts was the cable width minus 0.5 mm, so all 62 were lengthened symmetrically by 1.5 mm.

**Clear results:**
- The web between slots is at least 3.026 mm, which is 2.0 mm or more.
- The web to holes is at least 14.25 mm.
- `JL-K-JL-L05` is now a notch into the DS-256 cut-out:
  - It opens to the edge at x 98 and spans y 32.49 to 55.49 (KiCad frame).
  - The far-wall corners are r 0.75.
  - The notch itself is clear.

**Returns for a ruling (29):**
- 27 meet courtyards (all F side).
- 19 have F.Cu pads within 0.2 mm, and 11 of these overlap a pad (distance 0.0).
- 2 have an edge web of 1.6667 mm, under the 2.0 mm minimum: `P-K-P-L01.01.01` and `P-K-P-L10.01.01.01`.
- With the original sharp rectangles, 0 courtyards are met. The conflicts come from the lengthening and the round ends.

| Link | Why it returns |
| --- | --- |
| O-K-O3 | RVO1406 courtyard; RVO1406.3 |
| O-K-O5 | RB1115 courtyard; RB1115.2 |
| JL-K-JL-L01 | R4176 courtyard; R4176.1 |
| JL-K-JL-L03 | R7324 courtyard; R7324.2 |
| JL-K-JL-L04 | D2140, U2113 courtyards |
| JL-K-JL-L07 | D2120 courtyard; D2120.1 |
| JR-K-JR-L06 | RB4604 courtyard; RB4604.1 |
| JR-K-JR-L07 | RB4631 courtyard; RB4631.1 |
| P-K-P-L01.01.01 | edge web 1.6667 mm |
| P-K-P-L03.01 | D4434, R4461 courtyards; D4434.2, R4461.1 |
| P-K-P-L04.01.02.01 | RB4231 courtyard |
| P-K-P-L04.02.01.02 | U4232 courtyard; U4232.13 |
| P-K-P-L06.01.02.01 | RB1521 courtyard; RB1521.2 |
| P-K-P-L06.02 | R1449 courtyard |
| P-K-P-L10.01.01.01 | edge web 1.6667 mm |
| P-K-P-L10.02 | C5216 courtyard; C5216.1 |
| P-K-P-L11.01.01.01 | R1255 courtyard |
| P-K-P-L11.01.01.02 | R4538 courtyard |
| P-K-P-L11.01.02.01 | U4523 courtyard; U4523.6 |
| P-K-P-L12.01.02.02 | D8414, Q8401 courtyards; Q8401.2 |
| P-K-P-L12.02.01.01 | R4274 courtyard |
| P-K-P-L13.01.01.02 | C4557 courtyard |
| P-K-P-L13.01.02.01 | R4574 courtyard; R4574.2 |
| P-K-P-L14.01.02.02 | C4230 courtyard; C4230.1 |
| P-K-P-L14.02.01.02 | D4234 courtyard; D4234.1 |
| P-K-P-L15.01.01.02 | RB4234 courtyard; RB4234.2 |
| P-K-P-L15.01.02.01 | U4235 courtyard; U4235.8, U4235.9 |
| P-K-P-L15.01.02.02 | Q4206 courtyard |
| JL-P-K-JL-L01 | R2193, RB2115 courtyards; R2193.2, RB2115.1 |

For information only (not applied): 22 of the 29 would clear if lengthened on one side.

**Areas:**
- Reserved keep-out area lost: 90.153 mm² of `future-rail-and-octave-protection`, cut by 9 slots.
- K area lost: 1167.035 mm² by shapely, of which 42.998 mm² is the notch.

## B4 passed: the slot field is added, and every existing definition loads and regenerates byte-identical

**Code changes:**
- `scripts/pcbgen/definition.py`
  - Adds the optional `slots` field: end radius, minimum web, straight-over-cable, and items of kind `slot` or `notch` with `keepout_exceptions`.
  - Adds `slot_findings`, which checks straight length, core inside the outline, outline web (skipping a notch's open edge), web between items, hole web, unlisted keep-out cuts and listed exceptions that are not cut.
  - `load_definition` refuses any finding.
- `scripts/pcbgen/geometry.py` adds the slot and notch geometry.
- `scripts/pcbgen/sync.py`
  - Draws slots on Edge.Cuts with stable ids and splices notches into the outline.
  - When a definition has no slots, it keeps the old path.

**Checks:**
- `b4_loader_equal.py`: 21 of 21 `design/boards/*.json` load equal under the `41d80b57` loader and the new loader.
- `b4_regress.sh` (heavy-guard PASS): old and new sync were run on scratch copies of 10 boards. All 10 are byte-identical (`records/b4-sync-result.tsv`).
- `regen-all.sh --check` passed after the edits.
- Unit tests `test_pure`, `test_region_definition`, `test_octave_geometry`, `test_placement_geometry` and `test_control_geometry_replan` passed.
  - `test_foil_collar_geometry` fails on hash drift in the unchanged `design/partition/partition.json`.
  - That test does not import the edited modules, so the failure was already there before this change.

## B5 lists 2 failures: the scratch definition is refused for two 1.6667 mm edge webs

`b5_definition.py` writes `records/b5-scratch-osc-core.json` and `records/b5-definition.json`. The scratch definition carries:
- the DS-256 cut-out outline;
- the candidate's 8 K-SUP holes;
- the 61 slots and the notch;
- the nine `future-rail-and-octave-protection` cuts as listed exceptions.

**Findings (listed, not waived):**
- `P-K-P-L01.01.01`: web 1.6667 mm to the outline.
- `P-K-P-L10.01.01.01`: web 1.6667 mm to the outline.

`load_definition` refuses the definition with these two findings. The keep-out exception term works. Negative tests behave correctly: an unlisted cut fails, and a listed but uncut exception fails.

The keep-out `COLLAR-K-SUP-1` still sits at the old K-SUP-1 site inside the DS-256 cut-out. No slot cuts it.

Reserved keep-out area lost: 90.153 mm².

## B6 lists 42 DRC errors: copper_edge_clearance at lengthened slot ends

`b6_apply.py` and `b6_run.sh` draw the slots through `sync.draw_edges` on a scratch copy of the K candidate. They run native DRC with the osc-core project rules. `b6_summary.py` writes `records/b6-summary.json`.

| | Base candidate | Slotted candidate |
| --- | --- | --- |
| Edge.Cuts loops | 1 | 1 outer + 61 inner (62 less the notch) |
| Outline area | 75077.0 mm² | 73910.1577 mm² |
| DRC errors | 0 | 42 `copper_edge_clearance` |
| Unconnected (report cap) | 499 | 499 |
| `silk_edge_clearance` warnings | 23 | 177 |
| Schematic parity | NOT RUN (no schematic) | NOT RUN (no schematic) |

K area lost: 1166.84 mm² by native outline. The shapely figure is 1167.035 mm².

**The 42 errors:**
- 41 are on slot-end arcs.
- 1 is on a straight side: Q2106 pad 3 at 0.495 mm.
- The board rule `min_copper_edge_clearance` is 0.5 mm. The fabricator capture says 0.2 mm.
- 33 parts are involved: C4230, C4557, C5216, D2120, D2140, D4234, D4236, D4434, Q2106, Q8401, R1255, R1449, R2193, R4176, R4247, R4274, R4461, R4538, R4574, R7216, R7324, RB1115, RB1521, RB2115, RB4234, RB4604, RB4631, RVO1406, U2113, U4212, U4232, U4235, U4523.

## The fabricator question list gains one item: router tool diameter

The question for the owner's fabricator list: what router tool diameter is used for inside corners and slot ends? It sets the smallest inside radius, which is the r 0.75 mm (ASSUMED) slot end and the notch far-wall corners.

No tracked question-list file exists, so the question is recorded here.

## NOT RUN by design or for a stated reason

- K routing, placement changes and link re-siting: excluded by the brief. The B3 returns need a ruling first.
- Adopting slots in the tracked `design/boards/osc-core.json`: excluded by the hard rules, and B5 is refused.
- Merge into wt-a, and the C3 list for K: excluded by the brief.
- Schematic parity in the B6 DRC: the scratch board has no schematic beside it.
- Physical fit, routing tolerance and fabricator acceptance of the slots: no fabricator answer, and nothing built.

## Files

- `k_extract.py`: oracle extract of outline loops, area, holes, courtyards and pads.
- `b3_slots.py`, `b4_loader_equal.py`, `b4_regress.sh`, `b5_definition.py`, `b6_apply.py`, `b6_run.sh`, `b6_summary.py`.
- `records/`: B3 to B6 results.
