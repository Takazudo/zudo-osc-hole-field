# FH12 land clearance, stages 0 to 2 (DS-287, brief Revision 2, DS-289, DS-290, DS-291)

Status: inventory, DRC breakdown and rule copies on unvalidated drafts. Limits ASSUMED. Rules are written only into
`.circuit-cache/fh12s3r-*/` copies; no tracked file or producer changed. Nothing is adopted, and #318 stays HOLD.
Start commit a6609de9; stage 2 completed from 10791711 (DS-291). Stage 2 runs: `fh12_variant/rules_s3.py --stage3`,
`run_negative.sh`, `run_full_drc.sh`, then `stage2.py result-stage2.json`.

Inputs:
- The existing stage 3 copies: all 175 entries of `boards.sha256` match.
- The 16 stage 3 DRC reports: each is byte-equal to the durable copy in `/mnt/project-files/osc-fh12-variant/stage3/run/`.

`run.sh` runs the oracle land extract (`extract_lands.py`, KiCad 10.0.6 through `scripts/kicad/run.sh`) and
`breakdown.py` twice, and the two runs are byte-identical. `probe_rule.sh` holds the stage 0 item 4 probe.

## Stage 2 (DS-291) STOPs on P: rule 2 unmasks 8 shorting items and P's clearance stays at the 499 cap

Seven boards meet brief B Revision 2 acceptance. P fails it on two rows, so the run STOPs there (`result-stage2.json`, `acceptance`).

| Board | Clearance, stage 3 to rules | Reference (DS-290) | Same-footprint items left | Other types | Result |
| --- | --- | --- | --- | --- | --- |
| K | 499 (cap) to 0 | listed-items term, own count 749 | 0 | unchanged | met |
| JL | 222 to 0 | exactly 222 | 0 | unchanged | met |
| JR | 229 to 0 | exactly 229 | 0 | unchanged | met |
| O1, O3, O5 | 14/13/10 to 12/11/8 | exactly 2 each | 0 | unchanged | met |
| EL | 0 to 0 | no FH12 | 0 | unchanged | met |
| P | 499 (cap) to 499 (cap) | listed-items term, own count 389 | 0 listed | shorting_items 77 to 85 | **not met** |

The two P failures:
- **Shorting items rise by 8.** Each new item pairs an FH12 pad with void old track copper, on a track whose 0.200–0.233 mm item to another FH12 pad rule 2 now relaxes. KiCad reported one item per track before, so the relaxed items had masked these overlaps. They involve J704101, J702801, J703501, J702501, J706101 and J706001.
- **Clearance stays at the cap.** All 192 listed same-footprint items are gone, and 203 hidden items take their place. 431 of the 499 are pad-to-zone items, so the listed-items term cannot be shown for P.

Rule 2 also relaxes 11 P items that are not same-footprint pairs: FH12 pads against void old track copper at 0.200–0.233 mm under P's 0.25 mm class. That is inside DS-291's scope (pad to track). On O1 and O3, the 2 remaining pad-to-track items now name the rule but stay reported (actual 0.029 and 0.140 mm).

Rows that pass on all eight boards:
- parity 0 and courtyards 0, as at stage 3;
- unconnected counts unchanged (K, JL, JR at the 499 floor);
- no new clearance item where stage 3 was uncapped;
- DS-287 reproducibility between two runs: parity items, courtyard items, per-type and unconnected counts, with a capped type as a floor.

### DS-294: on P stripped of copper, rule 1 takes 389 same-footprint items to 0, with nothing else changed

`run_p_strip.sh` copies the P rule copy twice and removes every track, via and zone with `strip_copper.py`.
- Removed: 3,978 tracks, 526 vias, 3 copper zones and 87 rule areas.
- Kept: 369 footprints and the outline.
- The P rule copy stays equal to its hash list.

`p_strip.py` writes `result-p-strip-ds294.json`.

| Run | Clearance | Same-footprint | Other types | Unconnected | Parity |
| --- | --- | --- | --- | --- | --- |
| Without the rules | 389, all listed | 389 | silk_edge 1, silk_overlap 91, silk_over_copper 148 | 499 (floor) | 0 |
| With the rules | 0 | 0 | the same | 499 (floor) | 0 |

On the P rule copy as it is, the shorting items (77 to 85) and the capped clearance are recorded as void-copper
effects, against the P rip-up (DS-294). The six connectors are J702501, J702801, J703501, J704101, J706001 and J706101.

### Rules: rule 1 unchanged, rule 2 simplified as ruled

`fh12_variant/rules_s3.py --stage3` writes `.circuit-cache/fh12s3r-<id>/`, byte copies of the stage 3 trees. Each
`.kicad_dru` keeps its existing text byte-equal and gains three lines:
- the comment, which quotes the two JLCPCB rows: "Min. track width and spacing (2 oz) Multilayer: 0.15 / 0.15 mm (6 / 6 mil)" and "SMD pad to pad clearance (different nets) 0.15mm";
- rule 1: `A.Type == 'Pad' && B.Type == 'Pad' && A.Reference == B.Reference && A.memberOfFootprint('J7?????')`, 0.20 mm;
- rule 2: `A.Type == 'Pad' && A.memberOfFootprint('J7?????') && (B.Type == 'Track' || B.Type == 'Arc')`, 0.20 mm.

O1, O3 and O5 have their rule file created; EL gets none. The pattern matches exactly the 124 FH12 references.

Every board file and every other file is byte-equal to its stage 3 copy; only `.kicad_dru` differs.
- Hash list: `.circuit-cache/fh12s3r-boards.sha256`, 178 entries, SHA-256 `bba71fee…72fa9e`.
- Durable copy: `/mnt/project-files/osc-fh12-variant/stage3-rules/`, with `boards/`, the hash list, both DRC runs, `rules.json` and `result-stage2.json`.

### Negative tests stay reported with the rules; positive tests are relaxed

Each test was first shown reported without the rules. Tests ran on scratch K at J700102, land 10 (Default class).

| Test | Kind | Without the rules | With the rules |
| --- | --- | --- | --- |
| Ground via, 0.20 mm from the land | negative | Ground 0.25, actual 0.20 | reported |
| Ground zone, 0.20 mm (other FH12 parts off) | negative | reported | reported |
| Another footprint's pad, 0.20 mm (second FH12, other FH12 parts off) | negative | reported | reported |
| Ground track, 0.19 mm past the end of the land row | negative | Ground 0.25, actual 0.19 | reported, rule 0.20, actual 0.19 |
| Ground track, 0.20 mm past the end of the land row (DS-291 stated effect) | positive | reported | not reported |
| Ground track, 0.20 mm, inside the courtyard | positive | reported | not reported |
| 0.30 mm escape track, AGND neighbour 0.20 mm away | positive | reported | not reported |

The DS-290 negative test "track outside the courtyard" is withdrawn (DS-291). The JR keep-out trim belongs to the JR
pilot routing brief and is NOT RUN here.

## The JLCPCB capture is cited as a planning basis, 0.05 mm under the rule

The capture is `jlc-pcb-capabilities.html.gz` (SHA-256 `e968a533…dbafe`), captured 2026-11-22, a web page with no page numbers.

Rows cited:
- "Min. track width and spacing (2 oz) … Multilayer: 0.15 / 0.15 mm (6 / 6 mil)"
- "SMD pad to pad clearance (different nets) 0.15mm"

These give 0.15 mm against the 0.20 mm rule, a margin of 0.05 mm, on 2 oz multilayer outer copper. No fabricator is
selected and nothing is ordered; the figure is not a qualification. The rule comment line carries this text.

## A second capture of 2026-12-01 gives the same rows; the 2 oz mask web stays at its limit

The owner saved https://jlcpcb.com/capabilities/pcb-capabilities on 2026-12-01. It is retained in circuit-dev-resources
as `distributor-captures/jlcpcb-web/zudo-osc-hole-field-pcb-capabilities-20261201/`:
- zip SHA-256 `abbf2c1e…1f55`;
- main HTML `dd1c1999…8242`;
- `SHA256SUMS` `75140a07…6024`.

Its rows match the 2026-11-22 capture above. The FH12 owner bundle records them, with the per-board conditions, in
interaction `int-fh12-land-spacing-fabricator`:
- 0.20 mm meets SMD pad to pad (0.15 mm) on every FH12 board.
- The mask web is 0.20 mm against the 2 oz bridge minimum of 0.20 mm (any colour) on K, JL, JR and P, so the margin
  is 0.
- On the 1 oz boards (O1, O3, O5) the web is over the 0.10 mm (green) or 0.13 mm (black or white) minimum.
- No record fixes the circuit-board mask colour.

This is no review of the design and no guarantee against solder bridging.

## JR keep-outs BCu-19, BCu-31 and BCu-1 lose 50 to 76 % of their area to the FH12 courtyards

`scripts/pcbgen/sync.py` writes each keep-out as a B.Cu rule area. Each disallows tracks, vias, pads, zone fills and
footprints. They are drawn from `design/boards/osc-jack-right.json`.

The keep-outs are the remaining allowance of the partition reserve `future-output-protection`: `[177.5, 143, 310, 161]`,
status "PROPOSAL #59 unknown geometry". That allowance is 43 keep-outs totalling 494.28 mm².

| Keep-out (board frame) | Area | FH12 (link) | Overlap with the courtyard |
| --- | --- | --- | --- |
| BCu-19 `[340.3, 193, 347.7, 196.85]` | 28.49 mm² | J701901 (JR-K-JR-L07) | 21.77 mm² (76 %) |
| BCu-31 `[374.3, 193, 381.7, 196.85]` | 28.49 mm² | J701701 (JR-K-JR-L05) | 17.88 mm² (63 %) |
| BCu-1 `[289.3, 193, 296.7, 196.85]` | 28.49 mm² | J701801 (JR-K-JR-L06) | 14.32 mm² (50 %) |

Together the overlaps are 53.97 mm², 11 % of the allowance. What the reserve needs at these places is not fixed by
any record: the #59 protection geometry is OPEN. No site moved.

## P's project file differs from the tracked file and is unchanged

| File | SHA-256 |
| --- | --- |
| Copy | `2cc7a673…6fdfb`, from the run 282 routed draft |
| Tracked `boards/osc-control/osc-control.kicad_pro` | `e8c2f32e…66cee` |

## Mask web stays an open fabrication-preparation item

The web between lands is 0.200 mm (1:1 openings), against the 2 oz soldermask-bridge minimum of 0.20 mm: zero margin.
DS-290 lists three options: accept at the limit, use a ganged opening, or change the outer copper. The footprint is
not changed. Solder bridging is NOT RUN.

## Stage 0 found a rigid multilayer fabricator record (DS-290: it counts)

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

- The JR keep-out trim: it belongs to the JR pilot routing brief (DS-291).
- A resolution of the P STOP: rip-up of P's void old copper goes with the P routing brief; nothing was changed here.
- A track-to-land or zone-to-land rule for FH12 escapes. Stage 1 gives the figures; the design authority rules with the routing briefs.
- Rip-up of void copper on P, EL, O1, O3 and O5.
- Routing and zone refill.
- A fabricator's review of the board, and any quote or order.
- Solder bridging between lands in assembly. The mask web is a figure only.
- Physical fit of the FH12 on its lands.
