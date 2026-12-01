# FH12 land clearance, stages 0 and 1 (DS-287, brief Revision 2, DS-289)

Status: inventory and DRC breakdown, read only, on unvalidated drafts. Limits ASSUMED. No rule was written. Nothing
is adopted, and #318 stays HOLD. Start commit a6609de9.

Inputs:
- The existing stage 3 copies: all 175 entries of `boards.sha256` match.
- The 16 stage 3 DRC reports: each is byte-equal to the durable copy in `/mnt/project-files/osc-fh12-variant/stage3/run/`.

`run.sh` runs the oracle land extract (`extract_lands.py`, KiCad 10.0.6 through `scripts/kicad/run.sh`) and
`breakdown.py` twice, and the two runs are byte-identical. `probe_rule.sh` holds the stage 0 item 4 probe.

## Stage 2 NOT RUN: it waits for the design authority, and a rigid multilayer fabricator record is retained

The brief expected a STOP for want of a rigid-board record. One is retained in circuit-dev-resources: the JLCPCB PCB
capabilities page.

| Item | Value |
| --- | --- |
| Path | `distributor-captures/jlcpcb-web/zudo-led-block-a7-20261122/jlc-pcb-capabilities.html.gz` |
| SHA-256 | `e968a533…dbafe` |
| Captured | 2026-11-22, for the zudo-led-block A7 factory-capability review |
| Kind | web page, no page numbers; sections "Traces" and "Soldermask" |

The capture is a listing observation, not a quote. Whether it counts as the retained record is for the design
authority. Figures against this stack (`design/boards/*.json`):

| Row on the page | Figure | Applies to |
| --- | --- | --- |
| Min. track width and spacing, 2 oz, multilayer | 0.15 / 0.15 mm | K, JL, JR (6 layers, 2 oz), P (4 layers, 2 oz) |
| Min. track width and spacing, 1 oz, 1- and 2-layer | 0.10 / 0.10 mm | O1, O3, O5 (2 layers, 1 oz) |
| SMD pad to pad clearance, different nets | 0.15 mm | copper weight not stated |
| Soldermask bridge, 2 oz | min. pad spacing 0.20 mm, any colour | K, JL, JR, P |
| Soldermask bridge, 1 oz | 0.10 mm (green etc.), 0.13 mm (black, white) | O1, O3, O5 |

Each spacing figure is at most 0.20 mm, a margin of 0.05 mm at 2 oz. The 2 oz mask-bridge figure equals the land gap,
a margin of 0. The flex page `jlcpcb-flex-pcb-capabilities.html` does not count and was not used. No outward action
was taken.

## Every rule file is accounted for; `rules.min_clearance` is 0.0 in every copy

| Board | `.kicad_dru` of the copy | Producer | `.kicad_pro` net classes |
| --- | --- | --- | --- |
| K | equal to tracked `boards/osc-core/osc-core.kicad_dru` | `neckdown_areas.py` | `route.py` `project_settings()` from `design/boards/osc-core.json`; `.kicad_pro` equal to tracked |
| JL, JR | equal to the tracked board file | `neckdown_areas.py` | `route.py` from `design/boards/<id>.json`; equal to tracked |
| P | equal to `design/partition/control-layout/osc-control.kicad_dru` and the control-ground-feasibility copy; no `boards/` file | `generate_control_ground_feasibility.py`, carried by `check_control_layout.py` and `control_copper_draft.py` | `control_project_source.py`. The `.kicad_pro` comes from the run 282 routed draft and differs from tracked `boards/osc-control/osc-control.kicad_pro` |
| EL, O1, O3, O5 | none | not generated next to the board | `route.py` from `design/boards/<id>.json` (O: checked by `octave_project.py`); equal to tracked |

Each copy equals the source that `run_s3.sh` copied it from. Hashes are in `result.json` `stage0.rule_files`.

Class clearances:
- K, JL, JR: Default 0.20 mm, Ground 0.25 mm, Rails 0.25 mm.
- O1, O3, O5: Default 0.20 mm, Ground 0.25 mm, no Rails class.
- P, EL: 0.25 mm for every class.

## KiCad 10.0.6 can state "two pads of one footprint"; per-reference rules are not needed

Each condition below was probed as a 0.20 mm clearance rule on scratch copies of O1. Each removed exactly the 2
same-footprint items and left every other type unchanged:
- `A.Type == 'Pad' && B.Type == 'Pad' && A.Reference == B.Reference && A.memberOfFootprint('J7?????')`
- the same condition with `A.Parent == B.Parent`
- the per-reference fallback forms

A condition naming two different references removed nothing.

O1 has one FH12, so whether the condition excludes pads of two different FH12 footprints is left to the stage 2
negative tests. The scratch copies also show 2 `lib_footprint_issues`: their library path does not resolve at that
depth. These are not stage 3 items.

## Land gap is 0.200 mm on every board; the solder-mask web is 0.200 mm

The oracle reads pad mask expansion 0 and board mask expansion 0, so each opening is 1:1 and the web between lands
equals the 0.20 mm gap. That is at the record's 2 oz mask-bridge minimum of 0.20 mm (K, JL, JR, P). The O boards at
1 oz are 0.10 mm over the green minimum. The board minimum-web setting is 0.

## Same-footprint pairs: K 749 and P 389 by own count; JL, JR and O match the native count exactly

| Board | Clearance items (native) | Own count of same-footprint pairs | Class pair, required | Listed same-footprint |
| --- | --- | --- | --- | --- |
| K | 499, capped (floor) | 749 | Default/Ground 749, 0.25 mm | 499, all listed items |
| P | 499, capped (floor) | 389 | Default/Default 97 and Default/Ground 292, 0.25 mm | 192 |
| JL | 222 | 222, equal pair for pair | Default/Ground 222, 0.25 mm, actual 0.20 mm | 222 |
| JR | 229 | 229, equal pair for pair | Default/Ground 229 | 229 |
| O1, O3, O5 | 14, 13, 10 | 2 each, equal | Default/Ground 2 | 2 |
| EL | 0 | 0 (no FH12) | | |

All JL and JR `clearance` items are new and every one is a pair of pads of one FH12. There is no pad pair across two
FH12 footprints, no item against a track, via or zone, and no item without an FH12.

## JR's 14 `items_not_allowed` are FH12 items in three future-output-protection keep-outs, all new

| Keep-out | Owner part (link) | Items |
| --- | --- | --- |
| `pcbgen:osc-jack-right:keepout:future-output-protection-BCu-19:B.Cu` | J701901 (JR-K-JR-L07) | pads 29 to 37 and the footprint |
| `…-BCu-31:B.Cu` | J701701 (JR-K-JR-L05) | pad 40, MP2 and the footprint |
| `…-BCu-1:B.Cu` | J701801 (JR-K-JR-L06) | the footprint |

No JL or JR item is new without an FH12 pad, so no STOP.

## On P, O1, O3 and O5 the FH12 items beyond land pairs are pads against void old copper

Void old copper here means tracks, vias and zone fill of the unmodified board.

| Board | `clearance` | `shorting_items` |
| --- | --- | --- |
| P (listed 499 of a capped type) | 192 land pairs. 180 FH12 pad against the AGND pour and 49 against an old track or via, all void old copper. 78 without an FH12: 76 already in the unmodified copy, 2 new (1 the same items with a renamed net) | 77: 55 FH12 pad against an old track or via (void old copper); 22 without an FH12, 19 already present and 3 new |
| O1 | 14: 2 land pairs, 9 FH12 pad against the adapter AGND pour, 3 against an old track or via | 2, both void old copper |
| O3 | 13: 2 land pairs, 9 zone, 2 track or via | 1, void old copper |
| O5 | 10: 2 land pairs, 8 zone | 5, void old copper |

The 5 new P items without an FH12 are old tracks and vias whose net changed in the variant netlist, such as a track
now on `unconnected-(J702701-MOUNT-PadMP2)`. P also has 1 new `items_not_allowed`: footprint J702501 in
`pcbgen:osc-control:keepout:COLLAR-P-OPT-17:B.Cu`.

## Straight escapes: 827 positions on K, 432 on P, 236 on JR, 232 on JL, 3 on each O board exceed 0.20 mm

These are lands whose class clearance to a neighbour on another net is above 0.20 mm. A straight escape track up to
0.3 mm wide lies 0.20 mm from that neighbour. On P, 194 of the counted neighbour relations are Default/Default at
0.25 mm. Every other relation is Default/Ground. This is a figure, not a rule.

## NOT RUN

- Stage 2, the rule. It waits for the design authority's reading of this report, including whether the record above counts.
- A track-to-land or zone-to-land rule for FH12 escapes. Stage 1 gives the figures; the design authority rules with the routing briefs.
- Rip-up of void copper on P, EL, O1, O3 and O5.
- Routing and zone refill.
- A fabricator's review of the board, and any quote or order.
- Solder bridging between lands in assembly. The mask web is a figure only.
- Physical fit of the FH12 on its lands.
