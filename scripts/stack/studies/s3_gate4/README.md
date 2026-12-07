# Gate check 4 with the DS-351 tie-class terms (Addendum 8 items 1 to 6, scratch ahead of 5c)

This is a scratch study ahead of 5c. Every board stays an unvalidated draft, and nothing is adopted. The ratios are
paper bounds on ASSUMED terms; nothing is measured. The tracked `inputs.json` and all tracked outputs are unchanged.

- **How it runs:** `gate4.py OUT_DIR` from the repository root.
- **The override:** the DS-351 terms in `tie-terms-ds351.json` are merged into a copy of `inputs.json`. The run3 copy
  (`.circuit-cache/g4/run3/inputs-override.json`) has sha256 `c879cd32…`.
- **The record:** `records/gate4.json`.

## Gate check 4 fails at 100 kΩ on five of seven links (worst 43.2), and spacing cannot fix it

- An unpatched TIE_INPUT at 100 kΩ picks up 42 to 69 times its 10 mV limit from any neighbour one ground away:
  TIE_INPUT, ANALOGUE, LED, TIE_OUTPUT or CLIP.
- Below is the ratio against the number of grounds between the two lines, on the L06 cable (C26618, 50 mm):

| Grounds between | 1 | 2 | 4 | 8 | 12 |
| --- | --- | --- | --- | --- | --- |
| TIE_INPUT → TIE_INPUT | 46.5 | 21.2 | 8.56 | 3.32 | 1.95 |
| ANALOGUE, LED or TIE_OUTPUT → TIE_INPUT | 42.1 | 19.2 | 7.75 | 3.01 | 1.77 |
| CLIP → TIE_INPUT | 69.4 | 31.6 | 12.8 | 4.95 | 2.91 |

- At 12 grounds every pair is still above 1.0, so no 40-way order meets the check with two lines of any kind.
- L08 would not change this either. Under DS-351 that returns for a ruling on the 100 kΩ victim term.

| Link | Worst ratio at 100 kΩ | Pair (aggressor → victim, one ground between) | Pairs above 1.0 |
| --- | --- | --- | --- |
| L01 | 42.16 | TIE_INPUT `/E3/SIG_TIP` → TIE_INPUT `/E3/RISE_TIP` | 95 |
| L02 | 42.03 | TIE_INPUT `/M4B/1_TIP` → TIE_INPUT `/M4B/2_TIP` | 64 |
| L03 | 42.02 | TIE_INPUT `/E3/FALL_TIP` → TIE_INPUT `/E6/SIG_TIP` | 32 |
| L04 | 42.07 | TIE_INPUT `/M4A/4_TIP` → TIE_INPUT `/M4A/3_TIP` | 95 |
| L05 | 0.898 | ANALOGUE `/N1/PINK_LEVEL` → TIE_OUTPUT `/E3/BIP_TIP` | 0 |
| L06 | 43.20 | TIE_INPUT `/W1/FOLD_TIP` → TIE_INPUT `/W1/IN_TIP` | 37 |
| L07 | 0.898 | ANALOGUE `/N1/BLUE_LEVEL` → TIE_OUTPUT `/M4B/SUM_TIP` | 0 |

## At 1 kΩ only L06 fails (CLIP → TIE_OUTPUT, 2.515), and moving its clip pair to L07 clears it

| Link | Worst ratio at 1 kΩ | Pair |
| --- | --- | --- |
| L01 | 0.606 | ANALOGUE `/A06/OFFSET_BUFFER` → ANALOGUE `/A04/IN_BUFFER` |
| L02 | 0.829 | ANALOGUE `/A03/OFFSET_BUFFER` → ANALOGUE `/A01/OFFSET_BUFFER` |
| L03 | 0.606 | ANALOGUE `/E4/RISE_BUFFER` → ANALOGUE `/E2/RISE_BUFFER` |
| L04 | 0.829 | ANALOGUE `/E2/EOC` → ANALOGUE `/E1/BIP_CORE` |
| L05 | 0.898 | ANALOGUE `/N1/PINK_LEVEL` → TIE_OUTPUT `/E3/BIP_TIP` |
| L06 | 2.515 | CLIP `/M4B/C8321d8_CLIP_N` → TIE_OUTPUT `/M4A/SUM_TIP` (2 pairs above 1.0) |
| L07 | 0.898 | ANALOGUE `/N1/BLUE_LEVEL` → TIE_OUTPUT `/M4B/SUM_TIP` |

- **No spacing on L06 itself:** L06 has 0 unused positions, so spacing cannot be added there.
- **How much spacing the pair needs:** CLIP → TIE_OUTPUT falls below 1.0 with 3 grounds between: 2.65, then 1.21,
  then 0.72.
- **The move trial:** the L06 CLIP pair goes to L07's unused tail with a ground on each side, and its L06 places
  become grounds. After the move both links read 0.898 at most.
- **Edge sensitivity:** the result depends on the CLIP edge. The worst CLIP pair reads 7.63 at 0.1 µs on L06 and
  1.31 on L04; at 1.0 µs the L06 value is 0.75.

## The 62 recorded baseline ratios reproduce, and the tracked link-electrical outputs are byte-identical

- With the override, every recorded link of `link-gate.json` gives its `link-ratios.json` ratio again, to 6 digits.
- `test_link_electrical.Retained` regenerates the five tracked link-electrical files and finds them equal.
- The link_electrical tests show the same single failure as base (`test_mom_matches_conformal_map`).

## The relocated route reproduces 22, 15, 4, 30 + 4 and 14, net for net

- The route is `io_partition60.build` with the S3 parts assigned to core and the source rows left unchanged.
- It gives the same JR-K nets and kinds as the source-emulated A7 route:

| Kind | Nets |
| --- | --- |
| `panel_tie_input` | 22 |
| `panel_tie_output` | 15 |
| `panel_tie_clip_pair` | 4 |
| `indicator_led_bridge_one_span` | 44 (14 existing and 30 new) |
| `panel_tie_led_pair` | 4 |

- **Errors in the assignment route:** 357 "split/swapped package region" errors (the assignment differs from the
  source) and the same 7 split-island errors as A7. Both are expected: the relocation file has not been edited.
- **The fix:** `panel_tie_kind` now gives the bridge check the assigned region.
- **The test:** `test_panel_tie_kinds.RelocatedRoute` failed before the fix and passes after it.

## Retained slew figures set the TIE_OUTPUT and LED nominal; no retained figure gives the CLIP edge

- **OPA4197:** SR 20 V/µs typ. Source `src-op-precision-datasheet` (sha256 `27653a7d…`), the same file in the
  OPA4197IDR and OPA4197IPWR bundles. PDF page index 7, printed page 8, Electrical Characteristics
  VS = ±4 V to ±18 V (continued), SR row.
- **OPA4196:** SR 7.5 V/µs rising and 5.5 V/µs falling typ. Source `src-op-audio-datasheet` (sha256 `d89dd600…`),
  same page and row.
- **Which nominal:** the LED and TIE_OUTPUT drivers are OPA4196IDR and OPA4197IPWR, so the nominal is the larger
  figure, 20 V/µs. These are typical figures, so the 40 V/µs upper sweep point stays.
- **LM393B:** source `src-comparator-datasheet` (sha256 `f28830c2…`), PDF page index 6, printed page 7, section 5.7.
  It gives only propagation delays: 300 ns for a TTL input and 1000 ns at 5 mV overdrive. It gives no output
  transition time.
- **CLIP edge:** the assumed 0.1, 0.3 and 1.0 µs edges stay.
- The three datasheets were read from local copies whose hashes match the bundle sources. None of these figures is
  yet a fact in its owner bundle.

## A tie pair is measured against the victim limit; the harness-relative column stays at 0.838 or below

- **Why the limit:** the harness carried no tie line, so it gives no reference. A pair with a tie class uses the
  victim's `limit_V` (ASSUMED reading).
- **Information column:** a tie aggressor driven like ANALOGUE (LED, TIE_OUTPUT, TIE_INPUT) is also compared against
  the harness ANALOGUE reference. Its worst is 0.838 (LED → ANALOGUE).
- **Pairs left out:** LED and CLIP are not victims, and the two nets of one LED are not counted against each other.

## NOT RUN

- Any measurement of coupling; the LED crosstalk bench item.
- An A7 order with the CLIP move applied, checked under T1 to T4. Only the ratio trial was run.
- 5c on tracked files: the `inputs.json` terms and the `tie_classes` rule wait for FA.
