# Step 7 link re-check on the stage 3 boards (DS-248 step 7, DS-287), Revision 1

Status: Revision 1, for independent brief review. Limits ASSUMED. Nothing adopted; #318 stays HOLD. Every schematic
and PCB here is an unvalidated draft.

## Principle

Until now the link check read site boxes. The stage 3 boards carry the real FH12 footprints with their pad nets.
This task re-checks all 62 links on those footprints and pads. It checks and reports. It moves nothing.

## Precondition

The focused check of the stage 3 re-run (51527c93) has passed and its ruling on P `shorting_items` is recorded.
Otherwise do not start.

## Start

- `bash scripts/checks/regen-all.sh`, with any tracked regeneration committed before task edits.
- `pnpm circuit:check` before and after.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip.
- Record the start commit.

## Inputs, read only, each hashed before and after

| Input | Source |
| --- | --- |
| Eight stage 3 board copies (K, JL, JR, P, EL, O1, O3, O5) | `run_s3.sh --stage3` at 51527c93, or the durable copy in `/mnt/project-files/osc-fh12-variant/stage3/` if its hashes equal a fresh run |
| Link records | `design/stack/geometry/links/link-gate.json` (SHA-256 `793b7f19…54c9d`), the DS-269 re-site record, `link-gate-variant.json` |
| Net allocation | `scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json` |
| Variant netlists and master netlist | the stage 2 run recorded in `result-ds285.json` |
| Stack planes | `design/stack/geometry/stack-candidate.json` |
| Rules | DS-248 (a) as corrected by DS-249, through `scripts/stack/studies/mc04_k_replace/link_check_ds249.py` |
| Lock | `design/grid/placements.lock.json` (SHA-256 `297300b0…8dbe8`) |

## Stage 0, inventory, no edits

- List the 62 links by front board: JL 10, JR 7, P 42, O1, O3 and O5 one each. EL has none.
- For each link name its two FH12 references on the boards, its size, its cable part on record and its length.
- Name the figures `link_check_ds249.py` takes from site boxes. Each of those is re-read from the footprint in stage 1.
- Report any link whose cable part or length is not on record. That is a STOP (DS-248).

## Stage 1, geometry from the placed footprints

`link_check_ds249.py` stays unchanged as the rule source. A new script under
`scripts/stack/studies/link_recheck/` feeds it the footprint geometry in place of the site boxes.

Per link, both ends:

| Item | From | Limit |
| --- | --- | --- |
| Footprint against its site box | courtyard centre and cable entry | 0.05 mm and 0 degrees, else STOP |
| Body | FH12 courtyard against every same-face courtyard and every through-hole pad | no overlap; never on a through-hole pad or its courtyard |
| Latch margin | cable side and short ends | 1.0 mm, with the DS-248 exemptions |
| Solder-lead side, front boards | courtyard gap | 0.35 mm |
| Tail zone | 10 mm from the cable-side edge over the connector's full length | nothing on K; only leads trimmed to 1.0 mm or less on front boards |
| Beyond the slot within 10 mm | part heights | none over 2.0 mm, reported goal |
| Short ends, cable-side half, within 3 mm | part heights | none over 2.0 mm, reported goal |
| Slot | the slot in K against K footprints and K outline | as the gate record |
| Tail lateral offset | pad 1 to pad n axis of both ends, in the K frame | 0.5 mm; stage 3 reported 0.000 mm |

Cable and mating, per link:

- Board gap and K thickness from the stack planes. Both connectors sit on B.Cu of their own board; say which way each
  faces and that the cable passes the slot.
- Cable path length from the contact row of the front connector to the contact row of the K connector, through
  the slot, with the 2.4 mm planning bend radius. Report need, cable length on record, and loop.
- Loop at least 2.0 mm (ASSUMED). No fold. L07 and L08 need at most 48 mm.
- Mating heights: FH12 body 2.0 mm (SOURCED, catalogue p. 4 Note 5) against the gap on its side. Open-actuator
  height stays NOT ESTABLISHED and is reported, not judged.
- The cable against parts under its path between slot and connector on both boards: the tallest part and its
  basis class (A to E, as the front re-placement brief).

## Stage 2, pads and nets

Own code. It must not import `pin_order.py`, `variant.py` or the stage 3 board-level check.

- For every link and every position, the front pad p and the K pad n + 1 − p carry the same net on the boards.
- Each pad net equals the allocation candidate at that position: 1,212 positions, 0 differences.
- Each spare position carries AGND at both ends (DS-77).
- Each of the 26 pass-through nets is on connector pads only on the board it passes, and is continuous end to end
  through its links: the 8 JL-to-P nets through K, the EL nets through P.
- Each board pad net equals the variant netlist for that reference and pin.
- No FH12 pad is without a net unless the allocation says so.

## Acceptance

| Row | Term |
| --- | --- |
| Geometry | 62 of 62 links with no body, latch-margin, tail-zone, slot, offset or loop failure |
| Nets | 62 of 62 links with no net failure. The 6 net-only failures of the earlier check are named and shown cleared |
| Pads | 1,212 positions equal to the allocation; pairing n + 1 − p on all 62 links |
| Footprint against box | every difference listed; none above 0.05 mm |
| Goals | every goal miss listed with link, part and height basis; not a gate |
| Inputs | every input hash equal before and after; the lock byte-equal; `git status` shows only the study directory |
| Reproducibility | two runs give byte-identical records |
| Exit | any STOP or failed row exits non-zero |
| Mutation | the record of a small mutation set: one pad net swapped, one footprint moved 0.1 mm, one spare off AGND, one pass-through broken. Each must fail |

Output: `scripts/stack/studies/link_recheck/link-check-stage3.json` in the shape of `link-check-run2h-ds249.json`,
with the added pad and cable items, and a README whose headings state the results.

## STOPs

Return to the design authority with figures. Do not move a part, a site or a slot.

- Any geometric failure on a link.
- Any pad or net difference.
- A footprint more than 0.05 mm or any rotation off its site box.
- A cable part or length not on record, a loop under 2.0 mm, or a fold.
- A jack, pot or toggle that would have to move.
- A change to any input hash, to the lock or to `link_check_ds249.py`.
- A missing oracle.

## NOT RUN, to be listed in the result

- Physical cable fit, bend and latch access on a first article.
- Physical contact numbering. The order stays DERIVED on UNSOURCED figures with an ASSUMED cable path.
- Open-actuator height.
- Routing, zone refill and the DRC of routed copper.
- The EL-to-P joint parts and the SUB toggle circuit.
- Rail current and voltage drop across the links.
