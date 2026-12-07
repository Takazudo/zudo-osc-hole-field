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

## S1 and S2 (DS-345, Addendum 3)

DS-345 withdraws the DS-340 lengthening. The slots are the 62 recorded rectangles (cable width + 1.0 mm long, 1.5 mm wide) with corner fillets r 0.5 mm (ASSUMED) inside each rectangle. The B3 to B6 records above are superseded results, kept for the record. S2 records are in `records/s2/`.

### S1 passed: the corner-fillet form is added, and existing definitions load equal and regenerate byte-identical

**Code changes** (`geometry.py`, `definition.py`, `sync.py`):
- The slot field gains `form: corner_fillet` beside the unchanged default `full_round`.
  - `start`–`end` spans the recorded rectangle, with `width_mm` across.
  - The corners are filleted to `end_radius_mm`.
  - Notch far-wall corners use the same r.
- The corner-fillet form needs `cable_thickness_mm` and `end_flat_over_thickness_mm`. It checks:
  - recorded length ≥ cable width + `straight_over_cable_mm`;
  - end flat (width − 2 r) ≥ cable thickness + margin.

**Inputs from the FH12 owner bundle:**
- Cable thickness is the FFC end thickness 0.3 ± 0.05 mm (`fact-fh12-*-ffc`, verdict UNSOURCED).
- The bundle gives no FFC width. The cable width stays the link-gate tail width, (n + 1) × 0.5 mm.

**Checks:**
- `s1_form_check.py` passes 25 of 25. Drawn loops are closed, and their areas and distances equal shapely and the exact formula. The fillet keys are refused on the full-round form, unknown forms are refused, and a width under 2 r is refused. The B5 full-round findings are unchanged.
- `b4_loader_equal.py`: 21 of 21 definitions load equal.
- `b4_regress.sh` into `s1-b4`: 10 of 10 boards are byte-identical against `41d80b57` (`records/s2/s1-sync-result.tsv`).
- `regen-all.sh --check` passes. The pcbgen unit suites pass.

### S2: 0 conflicts with fixed items and 0 courtyards met; 3 pads within the 0.5 mm board rule are listed for the placer

`s2_slots.py` writes `records/s2/s2-slots.json`.

**Geometry:**
- 61 slots and 1 notch. None lengthened, none short.
- Webs: at least 4.315 mm between slots, 2.37 mm to the edge (the notch's far edges: 25.24 mm) and 14.31 mm to holes.
- 5.65 mm or more to the slot's own K connector box. 0 K connector boxes are met.
- 0 courtyards met.

**End flat:** 0.5 mm against 0.5 mm needed with the nominal 0.3 mm thickness, which passes at equality. At the upper tolerance of 0.35 mm it needs 0.55 mm, which fails by 0.05 mm on every slot. This is listed for a ruling on the cable-thickness basis. It is not waived.

**For the step 5 placer:**
- Pads within the 0.5 mm board copper-to-edge rule (movable parts):

  | Link | Pad | Distance |
  | --- | --- | --- |
  | JL-K-JL-L07 | Q2106.3 | 0.495 mm |
  | P-K-P-L12.01.02.02 | Q8401.2 | 0.495 mm |
  | P-K-P-L15.01.01.01 | D4236.1 | 0.4726 mm |

- G3 placer keep-out (slot grown by 0.5 mm): 46 slots meet a courtyard or pad, covering 130 parts. They are listed per slot (`for_placer_g3`).

**Definition (B5 rerun):** the scratch definition (`records/s2/s2-scratch-osc-core.json`) loads with 0 findings. The nine keep-out cuts are listed exceptions.

**DRC (B6 rerun, KiCad 10.0.6):**

| | Base | Slotted |
| --- | --- | --- |
| Edge.Cuts loops | 1 | 1 outer + 61 inner |
| DRC errors | 0 | 3 `copper_edge_clearance` at 0.5 mm: Q8401 pad 2 0.495 mm, Q2106 pad 3 0.495 mm (segments), D4236 pad 1 0.4724 mm (arc) |
| `silk_edge_clearance` warnings | 23 | 134 |
| Unconnected (report cap) | 499 | 499 |
| Schematic parity | NOT RUN (no schematic) | NOT RUN (no schematic) |

The 3 DRC errors are the 3 desk-predicted pads.

**Areas:**
- K area lost: 1043.37 mm² native (desk 1043.466, of which the notch is 40.313).
- Keep-out area lost: 72.318 mm² of `future-rail-and-octave-protection`.

### The test_foil_collar_geometry failure predates the branch

`records/s2/foil-collar-drift.txt` holds the evidence:
- `design/partition/gh-foil-collar-proposal.json` binds `partition.json` at `d84b710e…`, recorded at `dd6c5ff6` (2026-10-05).
- `partition.json` first differs at `22380b91` (2026-11-01).
- The test passes at `dd6c5ff6`. It fails identically at the branch base `41d80b57` and on this branch: 26 failures, 2 errors, all on `source file hash drift`.
- The fix is a rebinding of the proposal, which is a tracked design change outside this task.

### NOT RUN in S1/S2

- Code review of the slot field (S3).
- The foil-collar rebinding.
- Placement moves for the 3 pads and the G3 list (step 5).
- L08 (S4).
- Router tool diameter and slot tolerance (owner's fabricator question).
- Cable bend and insertion through a filleted slot on hardware.
- Schematic parity (no schematic in scratch).
- K routing.

## DS-347: end-flat check against the upper-tolerance thickness + 0.1 mm passes on all 62 (0.5 mm against 0.45 mm)

- **Check:** the corner-fillet form now takes `cable_thickness_tolerance_mm`. The end flat (width − 2 r) must be at least cable thickness + tolerance + `end_flat_over_thickness_mm`. Here that is 0.3 + 0.05 + 0.1 (ASSUMED) = 0.45 mm, against a 0.5 mm flat.
- **S2 rerun:** the S2 scratch definition still loads with 0 findings. The geometry, DRC (3 `copper_edge_clearance`) and areas above are unchanged, because the check does not change the drawing.
- **Checks:** `s1_form_check.py` passes, including 0.36 mm giving 62 findings, 0.35 mm giving none, and a missing tolerance being refused. 21 of 21 definitions load equal, and the 10-board sync regression is byte-identical.

### No part-specific FFC drawing exists for C26618, C81339 or C29534 in circuit-dev-resources

The resource repository holds only the LX 0.5 mm same-side generic family drawing (customer code, count and length blank). Its inventory row links it to C26618 and C32128.
- **Path:** `lx/ffc-0.5mm-same-side/lx-ffc-0.5mm-same-side-generic-drawing-a1-2023-04-12-lcsc-mirror.pdf`
- **sha256:** `1866c1e6ca5591efe2aa1d1ccfcf58a3384c620ee7db50b9019a2974d30d62a8`
- **Figures:** terminal thickness T 0.3 ± 0.05 mm; insulation ST 0.121 ± 0.05 mm; total width W 0.5 × (N + 1) ± 0.08 mm.

The other files are a 40P opposite-side drawing (C31030) and a 1.0 mm drawing. Part-specific drawings for the three cables go on the owner's list.

### test_foil_collar_geometry is failing (recorded, not skipped)

`python3 -m unittest scripts.pcbgen.test_foil_collar_geometry` gives FAILED (failures=26, errors=2). All failures come from `source file hash drift: design/partition/partition.json`, which appears 54 times in the output.
- **Origin:** `22380b91` (2026-11-01). That is the first commit whose `partition.json` differs from the hash `d84b710e…` that `design/partition/gh-foil-collar-proposal.json` recorded at `dd6c5ff6`.
- **History:** the test passes at `dd6c5ff6`. It fails identically at the branch base `41d80b57` and on this branch (`records/s2/foil-collar-drift.txt`).
- **Status:** the test is left in place, unchanged and failing. Updating the proposal's recorded hash is a tracked design change outside this study.

## Files

- `k_extract.py`: oracle extract of outline loops, area, holes, courtyards and pads.
- `b3_slots.py`, `b4_loader_equal.py`, `b4_regress.sh`, `b5_definition.py`, `b6_apply.py`, `b6_run.sh`, `b6_summary.py`.
- `s1_form_check.py` and `s2_slots.py` for S1 and S2.
- `records/`: B3 to B6 results. `records/s2/`: S1 and S2 results.
