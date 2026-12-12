# Owner open items (osc-stack, 2026-12-07)

This is a draft list for the owner. It collects open items that decisions DS-340 to DS-357 send to the owner or
leave open for a source or a bench check. It adds no new claims; each row cites its decision.

- **Draft status:** every board is an unvalidated draft.
- **Orders:** #318 stays HOLD, so nothing on this list is orderable now, whatever the last column says.
- **Last column:** "Recorded as blocking an order" means only what the cited decision states.

## Sources the owner can supply

| Item | What is open | Source row | Recorded as blocking an order |
| --- | --- | --- | --- |
| FFC drawings C26618, C81339 and C29534 | The flat-cable thickness (0.3 ± 0.05 mm) and width ((n + 1) × 0.5 mm) used for the K link slots stay UNSOURCED until the exact cable drawings are retained. | DS-347, DS-349 | Not recorded. A thickness over 0.4 mm or a different width returns the slots for a ruling (DS-347). |
| WQP518MA tip-normal (TN) contact | Nothing retained confirms which WQP518MA pad is the tip-normal contact, or that it is closed with no plug in. The 22 S3 inputs rely on it to ground an unused input. The retained PJ398SM drawing is another family and is not evidence for this part. A search of Takazudo/circuit-dev-resources at f6099b67 on 2026-12-07 found no WQP518MA drawing or datasheet; it found only a JLCPCB listing capture with no drawing. | DS-352, DS-356, DS-357 (3) | **Yes.** DS-357 makes this check a release gate before any order. |
| SUB resistor values | Three SUB resistors sit on the precision series line as UNRESOLVED: R_SAW_PULL 4.7 kΩ, R_SUB_TH_HYS 1 MΩ and R_SUB_ISO 4.7 kΩ. Their exact part numbers are open, and the values are not exact per `design/stack/sub-toggle/spec.json`. They are not to be filled from memory or a same-family part. | DS-350 (1), DS-354 | Not recorded. DS-354 returns it for a ruling if an open SUB part blocks a gate FA must pass. |
| SUB three-position toggle 2MS3T1B1M2QES | Its inventory line is UNRESOLVED, with no source available (exact suffix equivalence unresolved). DS-354 keeps it explicitly open as part of the SUB feature. | DS-350, DS-354 | Not recorded. The DS-354 trigger above applies. |

## Facts the owner should know

| Item | What is open | Source row | Recorded as blocking an order |
| --- | --- | --- | --- |
| Limit on high-impedance sources | With the TN fix, an S3 jack input driven from a 10 kΩ or 25 kΩ source reads 6.1 and 15.2 times the 10 mV crosstalk limit on paper (43 at 100 kΩ). This is recorded as a known limit with a bench item and is not gated. | DS-357 (4) | Not recorded. It returns for a ruling if the owner asks for a limit on high-impedance sources. |
| TN fix outside S3 | Whether jacks outside the 22 S3 inputs also get TN to AGND is not decided. | DS-356 | Not recorded. |
| K keep-out cuts | The nine K link slots cut through the `future-rail-and-octave-protection` keep-out as listed exceptions. K loses 1,043 mm² of area. | DS-340 (2), DS-345, DS-347 | Not recorded. The owner may object, which returns the item for a ruling (DS-340). |
| Via-in-pad on JR | DS-341 put an owner card asking whether via-in-pad may be used; the measurement proceeded on the recommended option. No answer is recorded in DS-341 to DS-357. Cost is unknown, and no quote was requested. | DS-341 | Not recorded. If the owner declines, the board split or area question goes to the owner (DS-341). |
| Slot corner radius | The 0.5 mm corner fillet of the K slots is ASSUMED. The router tool diameter is a fabricator question; no contact has been made. | DS-345, DS-347 | Not recorded. |

## Bench items (open, not runnable on paper)

| Item | What is open | Source row | Recorded as blocking an order |
| --- | --- | --- | --- |
| CLIP edge | The LM393 output edge on a clip LED net stays ASSUMED at 0.1 / 0.3 / 1.0 µs (gate at 0.3 µs); the retained datasheet gives no edge time. | DS-351, DS-352 | Not recorded. |
| LED-edge crosstalk on a flat link | Bench item in the `magnitude_indicator` verification list for LED nets crossing a flat link (owner way B). | DS-348 (2) | Not recorded. Audible LED-edge crosstalk returns the item to the owner (DS-348). |
| TN contact | Bench check that TN is a normally-closed tip contact: continuity with no plug, open with a plug. | DS-352, DS-356 | **Yes**, through the DS-357 release gate above. |
| Flat-link crosstalk | The electrical behaviour of panel-tie nets on a flat link is not run. DS-343 names it the main open risk of the move to K. | DS-343 | Not recorded. |
