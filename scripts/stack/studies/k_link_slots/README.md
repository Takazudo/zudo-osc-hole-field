# K link slots census (DS-339 part B)

This is an unvalidated desk study. No board, definition, generator or K outline was edited. Nothing is adopted, and #318 stays HOLD.

- Brief: `circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-fixed-cap-relief-and-k-slots-brief-20261206.md`, Revision 1.
- Decision: `decisions.md` row DS-339.
- Start commit: `0b87387d`.

## B0 passed: all 62 slots match the FH12 variant's K connectors

`b0_slots.py` checks each slot against `b0-slots.json`.

**Inputs:**
- `design/stack/geometry/links/link-gate.json`, together with the run 2e re-sites in `mc04_k_replace/link-resite-run2e.json`. Six of the 62 slots are re-sited.
- The two K copies of the FH12 variant. Each equals its hash-list line, and each holds 62 FH12 footprints with `LinkEnd = K`:

| Copy | SHA-256 | Equal to hash list | FH12 with LinkEnd K |
| --- | --- | --- | --- |
| `eight-layer/boards/v8-osc-core` | `2d6ddeaa…` | yes | 62 |
| `mount-agnd/boards/mnta-osc-core` | `68e34bd5…` | yes | 62 |

v8r2 has no K copy because v8r2 revised JR and JL only. Every link's K connector rectangle matches the courtyard box of the FH12 with that `LinkId`:

- every connector is on B.Cu;
- the largest corner difference is 0.0005 mm, against a 0.05 mm tolerance;
- no link mismatches.

Slot sizes (width × height in the panel frame): 5.5 × 1.5 (29), 1.5 × 21.5 (16), 8.5 × 1.5 (9), 21.5 × 1.5 (3), 14.5 × 1.5 (3), 1.5 × 5.5 (2).

### link-gate.json has 72 entries because it keeps every link the search created

Only 62 of the 72 entries are placed:

- **7 dissolved:** placed, then removed by the consolidation pass (`links_before` 69, `links_after` 62). Their signals ride out on other links. One is `JL-P-K-P-L01.01.02.01`; the other six are P-K links.
- **3 never placed:** their signals went as riders on other links (`riders (way 1)`): `P-K-P-L12.01.02.01`, `P-K-P-L14.01.01.01` and `P-K-P-L14.02.01.01`.

The summary block counts only the 62 placed links.

## B1: 40 of 62 slots are clear; 21 meet a definition hole or keep-out, 1 sits 0.38 mm from the cut-out edge, and all 62 need rounded corners

`b1_census.py` writes `b1-census.json`. The K candidate is the run 2h fixed board (`k-candidate.kicad_pcb`, `c12c1616…`), read through its oracle extract `k-after.json`.

The extract's Edge.Cuts equals the board file's own Edge.Cuts. A pad-position check confirms the courtyard transform to within 0 mm. No new oracle run was needed.

| Check | Slots |
| --- | --- |
| Candidate courtyard inside the slot (F / B) | 0 / 0 |
| Candidate copper in the slot or within 0.2 mm (capture: copper clearance from routed slots) | 0 |
| Candidate hole within 0.2 mm | 0 |
| Own K connector rectangle on a candidate B.Cu courtyard | 0 |
| Other link's K connector overlapped | 0 |
| Definition hole within 0.2 mm that the candidate no longer has (K-SERVICE, dropped by mc04 Ruling 3) | 16 |
| Definition keep-out `future-rail-and-octave-protection` (B.Cu, x 180 to 256, y 220 to 290) cut | 9 |
| Inside the candidate outline / inside the definition outline | 62 / 62 |
| Under 2.0 mm to the edge: `JL-K-JL-L05`, 0.38 mm to the DS-256 cut-out edge x 98, over 21.5 mm | 1 |
| Web to the nearest other slot under 2.0 mm (minimum 3.905 mm) | 0 |
| Width at least 1.0 mm (capture: minimum non-plated slot), also at −0.2 mm tolerance | 62 |
| Length at least 2 × width | 62 |
| Drawn as a sharp rectangle (capture: rectangular slots without rounded corners not supported) | 62 |

**Planes.** Every slot is a through cut. It therefore cuts each continuous plane of the `osc-core.json` stackup:
- In1.Cu AGND, In4.Cu −12 V and In5.Cu +12 V;
- the F.Cu and B.Cu local AGND fills.

The total cut is 1,048.5 mm² per plane. No zones exist on the candidate, so no filled copper was measured. The candidate's layer table also holds only F.Cu, In1 to In4 and B.Cu. With a 3.905 mm minimum web, no chain of slots closes a plane.

**Fabricator rule.** The figures come from the JLCPCB capability capture of 2026-12-01 in circuit-dev-resources: `distributor-captures/jlcpcb-web/zudo-osc-hole-field-pcb-capabilities-20261201`, archive `abbf2c1e…`, main html `dd1c1999…`. It states:
- minimum non-plated slot width 1.0 mm;
- non-plated slot tolerance ±0.2 mm (non-plated slots are made by CNC);
- rectangular slots without rounded corners are not supported;
- copper clearance of at least 0.2 mm from routed slots and routed edges.

It does not state the router tool diameter, so the inside corner radius is open.

The project's own rule (`flex-land-patterns.json` `slot_rule`) is ASSUMED: width = tail + 2 × 0.5 mm, and length at least 1.5 mm.

## B2 returns for a ruling: K's outline is owned by `design/boards/osc-core.json`, drawn by `scripts/pcbgen/sync.py`, and the format has no field for slots

`b2_owner.py` writes `b2-outline-owner.json`.

**Who owns what:**
- **Specification:** `design/boards/osc-core.json`, fields `outline` and `corner_radius_mm` (0). It also owns `mounting_holes`: 196 K-SERVICE and 8 K-SUP.
- **Loader:** `scripts/pcbgen/definition.py`. It reads no inner cut-out field.
- **Generator:** `scripts/pcbgen/sync.py`. It draws Edge.Cuts from `definition.outline` through `scripts/pcbgen/geometry.py` `outline_segments` as one closed loop with stable ids (board, `outline`, i). It also places the definition's mounting holes.
- **Candidate outline:** the run 2h candidate's outline, with the DS-256 cut-out x 4 to 98, y 8 to 118.5, was written by the study script `mc04_k_replace/apply_k.py`, not by the generator. The definition does not have the cut-out yet.

**Edits needed (none made):**
1. `osc-core.json` `outline`: add the DS-256 cut-out. Under DS-256 this happens only at adoption.
2. `osc-core.json`: add a new field for the 62 slots, holding the link id, the rectangle and the corner radius.
3. `definition.py`: check the slots against the outline, the web, the holes and the keep-outs.
4. `sync.py`: draw each slot as a closed Edge.Cuts loop with stable ids, and remove stale slot ids.
5. `osc-core.json` `mounting_holes`: drop the K-SERVICE holes and re-site K-SUP-1 as the candidate already does.

**Rulings needed:**
- **Corner radius.** One option is full round ends of r 0.75 mm on the 1.5 mm width. With the slot rule's tail of at most 0.5 mm thickness, that keeps the tail corner about 0.4 mm inside (ASSUMED).
- **The 9 slots in the B.Cu keep-out.** Allow the through cuts, shrink the keep-out, or re-site the links.
- **`JL-K-JL-L05`.** Move the slot to x 100 or more, or open it into the cut-out.
- **Timing.** Whether the slot edit waits for the DS-256 adoption.

## NOT RUN

| Item | Reason |
| --- | --- |
| K outline edit, definition, loader or generator change | brief: B2 returns for a ruling first |
| Oracle read of K's Edge.Cuts | not needed: the existing extract equals the board file's Edge.Cuts |
| Plane fill loss measured in copper | the K candidate has no zones; planes exist only in the definition stackup |
| Physical fit of the FH12 tails through the slots | desk study |
| Any order, quote or fabrication file | never |
