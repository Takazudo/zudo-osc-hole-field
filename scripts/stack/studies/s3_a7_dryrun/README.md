# 5c run A7 dry run (DS-348, DS-349; brief Addenda 5 and 6)

A7 is a scratch dry run. Every board stays an unvalidated draft, and nothing is adopted. No tracked output was written,
and #318 stays HOLD. The run is `a7_dryrun.py OUT_DIR --check4` from the repository root. It writes to
`.circuit-cache/a7/run3/`, and that output is retained here as `records/a7-dryrun.json`.

## A7 closes with 0 allocation errors on L01 to L07: all 129 JR-K nets are placed, 75 of them new

- T1 to T4 hold on every link, and so do DS-62 and DS-77 to DS-79 (`links_gate.allocation_errors`, rule a8). No unit is
  left without a position. Link ids L01 to L07 do not change.
- Each link is laid out fresh by `links_gate.allocation()`.
- 54 nets still cross and stay on their link. 80 link nets become local to K. The 75 new nets each go to the nearest
  link whose layout stays error-free, in this order: TIE_INPUT, then LED and CLIP pairs, then TIE_OUTPUT.

## Gate check 4 is NOT RUN for the tie classes; an ASSUMED proxy screen reads at most 0.838

- `link_ratios` has pair terms only for LOGIC, ANALOGUE, PRECISION, WIPER and STATIC. The ruled check therefore cannot
  be computed on TIE_INPUT, TIE_OUTPUT, LED or CLIP.
- The run first reproduces the recorded ratios of the seven baseline links, 0.828562 to 0.828584, exactly.
- It then screens the A7 links with an ASSUMED proxy:
  - LED, CLIP and TIE_OUTPUT are read as ANALOGUE;
  - TIE_INPUT is read as WIPER, a high-impedance victim with no aggressor term;
  - the two nets of one LED are not counted against each other.
- Under that proxy the largest ratio is 0.8379 (L02 and L03), and no pair is above 1.0.
- This screen is not gate check 4. Whether L08 is dropped needs a ruling on pair terms for the tie classes.

| Link | ANALOGUE | TIE_INPUT | TIE_OUTPUT | LED | CLIP | Grounds | Unused | LED pairs | Proxy ratio |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| L01 | 9 | 7 | 0 | 4 | 0 | 19 | 1 | 2 | 0.8376 |
| L02 | 8 | 4 | 0 | 10 | 0 | 18 | 0 | 5 | 0.8379 |
| L03 | 8 | 2 | 0 | 12 | 0 | 17 | 1 | 6 | 0.8379 |
| L04 | 9 | 6 | 0 | 4 | 2 | 19 | 0 | 3 | 0.8378 |
| L05 | 2 | 0 | 12 | 2 | 0 | 14 | 10 | 1 | 0.8286 |
| L06 | 2 | 3 | 1 | 16 | 2 | 16 | 0 | 9 | 0.8294 |
| L07 | 2 | 0 | 2 | 0 | 0 | 3 | 33 | 0 | 0.8285 |

## The crossing counts match the ruling: 22, 15 and 4, plus 34 new LED nets and 14 reclassed

| Kind on JR-K | Nets |
| --- | --- |
| `panel_tie_input` | 22 |
| `panel_tie_output` | 15 |
| `panel_tie_clip_pair` | 4 |
| `panel_tie_led_pair` | 4 (M4B, two LEDs) |
| `indicator_led_bridge_one_span` | 44 (14 existing and 30 new) |
| buffered signal/reference | 40 |

- The new LED nets are 30 bridge nets and 4 `panel_tie_led_pair` nets, 34 in all, as DS-348 rules. The M4B pair's
  bridge op-amp is OPA4197IPWR, so the one-span bridge rule rejects it and the panel-tie rule admits it.
- Under the 5a ruling an admitted bridge keeps its kind (finding 7). The way B reclass therefore needs the scratch
  rule `indicator_led_bridge_one_span → LED` here. In 5c that rule belongs in `inputs.json` `tie_classes`.
- `spec_fields` finds 6 gate outputs (E3, E5 and E6, EOC and STG). T4 holds for each of them.

## One net moves between links, and 49 kept nets move within their link

- `/M4A/C320656_LED_K` moves from L03 to L01, to join the other net of LED D1105 (T2).
- Each fresh layout re-orders the nets that stay on a link. 49 of them take a different position within their link.

## The longest added JR distance is 104.21 mm, against 127.28 mm in the stage 1d order

- In A7 the longest is `/M4B/C412fd1_LED_A` (D1201) to L06.
- In stage 1d the longest is `/M4B/1_TIP` to L05.
- The measure is a straight line from the panel part's locked position (`placements.lock.json`) to the JR link centre
  (`link-gate.json`).
- The 8 LED nets that stage 1d put on the added L08 have no centre, so they are left out of the stage 1d figure.

## The move is emulated at the source, so no K part seat or FH12-only input is used

- The non-panel jack-region parts of M4A, M4B, E5, E6, E3 and W1 take the core region in memory. Panel parts stay.
- `k-block-relocation.json`, `k_poses` and the FH12 K candidate are not read.
- The emulation leaves 7 split-island errors, because moved parts keep their jack-side island names. The real
  relocation renames these islands. No crossing is forbidden.

## A latent region read in `panel_tie_kind` affects only an assignment that differs from the source

- `panel_tie_kind` hands the raw specification rows (`nets[n]`) to the bridge check. That check reads each row's
  source `region`, not the assigned region.
- With the relocation applied at the source, as here and in 5c, the two agree.
- A first probe that passed a differing `assignments=` list rejected the M4B pair for this reason. That probe is not
  this record.

## NOT RUN

- Gate check 4 on the tie classes: there are no pair terms (see above).
- K placement, K seats and slots for the moved instances; the relocation file edit (5c).
- Routing, DRC and any native KiCad step.
- A8, because A7 closed.
- The bench item for LED-edge crosstalk, and any crosstalk simulation.
