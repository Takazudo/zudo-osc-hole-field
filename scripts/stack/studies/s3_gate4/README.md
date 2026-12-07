# Gate check 4 with the jack inputs grounded (DS-352, Addendum 9; first run DS-351, Addendum 8)

This is a scratch study ahead of 5c. Every board stays an unvalidated draft, and nothing is adopted. The ratios are
paper bounds on ASSUMED terms; nothing is measured. The tracked `inputs.json` and all tracked outputs are unchanged.

- **How it runs:** `gate4.py OUT_DIR` and `desk_tn.py OUT_JSON` from the repository root.
- **The override:** the terms in `tie-terms-ds351.json` are merged into a copy of `inputs.json`. The run4 copy
  (`.circuit-cache/g4/run4/inputs-override.json`) has sha256 `dca42b48…`.
- **The records:** `records/gate4.json` (rerun) and `records/desk-tn.json` (desk step).
- **TIE_INPUT victim cases:** 0 unpatched with TN to AGND (0.05 Ω, ASSUMED); 1 patched at 1 kΩ (gate);
  2 and 3 patched at 10 and 25 kΩ (reported); 4 unpatched with TN open at 100 kΩ (the DS-351 run, for reference).

## Desk step: all 22 S3 inputs are `high_impedance_input` with TN unconnected, so no STOP

| Inputs | Cell behind the TMUX7412F switch | Follower (gain 1) | Buffered input feeds |
| --- | --- | --- | --- |
| M4A/M4B 1 to 4 (8) | `high_impedance_input`, base variant (BAT54S clamp) | OPA4197IPWR (M4A) or OPA4196IDR (M4B) | `bipolar_attenuverter` R_IN 100 kΩ and a `remote_buffer` |
| M4A/M4B ATTEN (2) | same | OPA4196IDR or OPA4197IPWR | the same, plus `magnitude_indicator` |
| E3/E5/E6 SIG (3) | same | OPA4197IPWR (E3) or OPA4196IDR | `gate_trigger_input` R_SHIFT_IN 100 kΩ, `magnitude_indicator` |
| E3/E5/E6 RISE, FALL (6) | same | OPA4197IPWR (E3) or OPA4196IDR | `envelope` R_RISE_CV / R_FALL_CV 200 kΩ, `magnitude_indicator` |
| W1 IN (1) | same | OPA4196IDR | `wavefolder` R_INPUT_ATTEN_TOP 100 kΩ, `magnitude_indicator` |
| W1 FOLD (1) | same | OPA4196IDR | `bipolar_attenuverter` R_IN 100 kΩ, `remote_buffer`, `magnitude_indicator` |
| W1 BIAS (1) | same | OPA4196IDR | `wavefolder` R_DRIVE_BIAS_BUFFER 1 MΩ, `magnitude_indicator` |

- **TN today:** unconnected on all 22; per-input rows with refs and nets are in `records/desk-tn.json`.
- **No summing inputs:** none of the 22 is `summing_node_input`.
- **TN evidence is UNSOURCED for the exact part:**
  - `pinmap-wqp518ma` labels pad TN "tip-normal label in family CAD; exact terminal mapping unverified";
  - `fact-wqp-pinout` has the verdict UNSOURCED.
- **The retained family drawing:** `circuit/sources/jack/Thonkiconn_Jack_Datasheet-new.jpg` (sha256 `fae736d9…`) is
  the PJ398SM family, not the exact part.
  - It shows a switched tip and gives a contact resistance of ≤ 0.03 Ω.
  - Nothing maps it to the WQP518MA pads, so the 0.05 Ω case stays ASSUMED. That is the more conservative value.
- **`no_inter_module_normals` (true) does not bear:** it forbids normalling from another module. A TN to AGND is a
  local ground normal.
- **`signals.jack_switch_contacts` (`"unused"`) does bear:** the fix uses the switch contact. 5c needs the standard
  owner to change this field or record an exception.
- **The other cells do not object:**
  - `input_fault_switch` gets S1 grounded with no plug; no rule was found against that.
  - `high_impedance_input` keeps R_PD, so the unpatched input still reads 0 V on paper.
- **Other jack inputs:** all 76 other jack inputs (98 in total) have the same open TN. All 180 WQP518MA in the
  specification have TN unconnected.

## Gate check 4 passes with inputs grounded: worst 0.898 for cases 0 and 1 at 0.3 µs, after both clip moves

- **Clip moves:** the L06 clip pair goes to L07 positions 11–12, and its L06 places become grounds.
- **L04's clip pair also moves:** T5 still failed on L04 (one ground to `/A06/SUM_NEG`), so its pair goes to L07
  positions 14–15.
- **Final scenario `clip_to_L07_from_L06_L04`:** T1 to T5 are clear on all seven links. The one exception is a
  DS-78 preference on L07 (see the open item below).

| Link | Case 0 (0.05 Ω) | Case 1 (1 kΩ) | Worst TIE_INPUT victim, case 0 / case 1 | Case 2 (10 kΩ) | Case 3 (25 kΩ) | Case 4 (100 kΩ) |
| --- | --- | --- | --- | --- | --- | --- |
| L01 | 0.838 | 0.838 | 0.0013 / 0.600 | 5.99 | 14.87 | 42.16 |
| L02 | 0.838 | 0.838 | 0.0013 / 0.599 | 5.98 | 14.82 | 42.03 |
| L03 | 0.838 | 0.838 | 0.0012 / 0.599 | 5.97 | 14.82 | 42.02 |
| L04 | 0.829 | 0.829 | 0.0013 / 0.599 | 5.98 | 14.84 | 42.07 |
| L05 | 0.898 | 0.898 | none on the link | 0.898 | 0.898 | 0.898 |
| L06 | 0.898 | 0.898 | 0.0015 / 0.615 | 6.14 | 15.23 | 43.20 |
| L07 | 0.898 | 0.898 | none on the link | 0.898 | 0.898 | 0.898 |

- **What sets the case 0 and 1 worst:** existing pairs, at 0.898 (ANALOGUE → TIE_OUTPUT) and 0.838
  (LED → ANALOGUE, harness ANALOGUE reference).
- **The 10 and 25 kΩ cases** read 6 to 15 (TIE_INPUT → TIE_INPUT across one ground). They are reported, not gated.
- **Spacing:** nothing is above 1.0 in a gate case, so no spacing was tried.

## The 0.1 µs CLIP edge passes only with both moves (0.851 on L07); with the L06 move alone, L04 reads 1.311

- **Both moves:** the worst CLIP pair at 0.1 µs is CLIP → TIE_OUTPUT `/W1/OUT_TIP` on L07 at 0.851. Every link is
  ≤ 0.898.
- **L06 move alone:** L04's in-place pair gives CLIP → ANALOGUE `/A06/SUM_NEG` 1.311 at 0.1 µs, and 0.387 at 0.3 µs.

## Open: the L07 clip pairs take the last signal position, against the DS-78 outer-position preference

- **The message:** `links_gate.allocation_errors` reports "outer signal positions carry ANALOGUE and CLIP, the
  preference of DS-78 asks for ranks [2, 2]".
- **Why no placement avoids it:** every L07 signal sits at positions 1–7, so any unused run that meets T5 puts the
  clip pairs after them.
- **Left for a ruling:** a reorder of L07 (an ANALOGUE after the clips) was not tried. It would go beyond the DS-352
  move.

## The 62 recorded baseline ratios reproduce and the relocated route matches A7, so neither STOP fires

- **Baseline:** with the override, every recorded link of `link-gate.json` gives its `link-ratios.json` ratio again
  (`round(r, 6)` against the 6 recorded decimals).
- **Relocated route:** it gives 22, 15, 4, 30 + 4 and 14, net for net, as in the first run.
- **STOP handling:** a mismatch in either now exits 2.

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

## A tie aggressor on an existing victim is scored against the harness ANALOGUE reference

- **The rule:** a TIE_INPUT, TIE_OUTPUT or LED aggressor on an existing class is scored against the harness
  `ANALOGUE>victim` minimum. The ratio against the victim limit is also reported (`ratio_vs_limit`).
- **CLIP and tie victims** use the victim `limit_V` (DS-351, ASSUMED).
- **Pairs left out:** LED and CLIP are not victims.

## NOT RUN

- **Measurements:** any coupling measurement; the bench checks of the TN contact (normally-closed tip contact),
  of LED and clip edges, and of crosstalk on a flat link. These are not available on paper.
- **Gain past each follower:** the gain from each buffered input to its module output was not traced. The desk step
  names the first element only.
- **JR distance of the moved clip nets:** not computed in this rerun.
- **An L07 reorder for the DS-78 preference:** not tried; it needs a ruling.
- **5c on tracked files:** the `inputs.json` cases, T5 in `tie_classes` and `allocation_errors`, the jack cell TN
  change and `jack_switch_contacts` wait for FA and the 5c instruction.
- **The TN change for jacks outside S3:** out of scope by design.
