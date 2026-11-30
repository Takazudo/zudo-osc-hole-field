# MC-04 K replacement study

## Link checks on the run 2c fixed candidate: 61 of 62 links fail at least one check

`link_check_2c.py` checks the 62 placed flat links in `design/stack/geometry/links/link-gate.json`, with the re-sites in `link-resite-run2.json`. It checks them against the run 2c fixed K board (`.circuit-cache/mc04-k-replace/run2c/fixed/board/k-candidate.kicad_pcb`) and the current JL, JR, P (routed draft), O1, O3 and O5 boards. It reports only and does no routing. The checks are at courtyard level on unvalidated drafts. Physical fit is NOT RUN. The output is `link-check-run2c.json`.

```sh
python3 scripts/stack/studies/mc04_k_replace/link_check_2c.py scripts/stack/studies/mc04_k_replace/link-check-run2c.json
```

The figures used:

| Figure | Value | Source |
|---|---|---|
| Latch margin | 1.0 mm | `link-gate.json`, rule DS-88. No FH12 drawing is behind it, because the Hirose FH12 catalogue is UNAVAILABLE. |
| Exempt packages | 0603 and smaller chip parts, SOD-123, SOT-23 | `link-gate.json`. ASSUMED to sit lower than the 2.0 mm connector body. |
| Finger band | 3.0 mm free strip along the actuator side | ASSUMED. The actuator side is ASSUMED to be away from the cable opening. |
| Bend radius | 2.4 mm | `link-options.json`, DERIVED for a custom flex. No minimum bend radius is on record for C26618 or C32128, so the bend verdict is NOT ESTABLISHED. |
| Insertion depth | 4.0 mm | `link-options.json`, DERIVED. |
| Stiffened straight | 4.0 mm | `link-options.json`, DERIVED. |
| Cable circuits | per cable | `link-gate-options.json`, SOURCED st01h. |

### Results

| Check | Result | Failures |
|---|---|---|
| (1) Latch margin, front end | FAIL, 51 links | 35 on P, 8 on JL, 6 on JR, 1 on O1, 1 on O5 |
| (1) Latch margin, K end | PASS | 0 links |
| (1) Finger band, front end | FAIL, 59 links | 39 on P, 10 on JL, 7 on JR, 1 each on O1, O3 and O5 |
| (1) Finger band, K end | FAIL, 31 links | — |
| (2) Cable circuits | FAIL, 1 link | JL-K-JL-L03: the C32128 cable has 26 circuits but the connector is FH12-N40 |
| (2) Cable length | FAIL, 2 links | JL-K-JL-L07 and JL-K-JL-L08 are each 2.14 mm short (52.14 mm needed, 50 mm cable). L03 at 60 mm leaves a 2.66 mm loop. |
| (2) Twist | FAIL, 2 links | JL-K-JL-L07 and JL-K-JL-L08 have tails offset sideways by 7.15 mm, so they need a fold |
| (2) Bend | NOT ESTABLISHED | Room for two 2.4 mm bends exists on every link, but no bend radius is on record for the stock cables. |
| (3) Nets on both boards | FAIL, 7 links | See the three causes below. |
| (4) Re-sited JL connectors fit | FAIL, 5 of 5 | See the re-sited JL connectors below. |

The nets fail for three causes:

- **P does not carry the E-cell nets.** P-K-P-L01.01.02, P-K-P-L01.02.01 and P-K-P-L03.01 carry `/E1`–`/E6` `ENV_BUFFER`, `NOT_FALL` and `NOT_RISE`. These nets are on K but not on P; for example, `/E1/ENV_BUFFER` is on JR. The link-gate sites do not match the current P board.
- **P-K-P-L08 has planning placeholders.** It carries the planning-only `O2`/`O4` `SUB_SEL_A` and `SUB_SEL_B` placeholders, which are not nets on any board.
- **K has no JL-P pass-through.** JL-P-K-JL-L01, JL-P-K-P-L01.01.01.01 and JL-P-K-P-L01.01.01.02 carry `/H1`, `/H2` `SLEW_BUFFERED` and the `/X1`, `/X2` buffer and selector nets. JL and P both carry them, but the K candidate has no pass-through net.

The per-pin pad check is NOT RUN, because no FH12 footprint is placed on any board yet. Non-rail nets are compared through the `project_boards.net_token` hash.

### Re-sited JL connectors: none of the five fits on JL

The figures below are the parts that would need to be moved on JL's rear face. Each hit list also counts the JST GH link header that the flat link replaces (J9000xx).

- **L03 (not moved):** move 30 parts. The connector must also come off the J606–J608 and J706–J708 jack pins.
- **L05 (moved 69 mm):** move 17 parts. The connector must also come off the J701 and J702 pins.
- **L06 (moved 52 mm):** move 14 parts, including U2317 and U8217. No through-hole conflict.
- **L07 (moved 19 mm):** move 21 parts. The connector must also come off the J206, J207, J306 and J307 pins.
- **L08 (moved 29.6 mm):** move 12 parts. The connector must also come off the J406 and J407 pins.

JL was not edited.
