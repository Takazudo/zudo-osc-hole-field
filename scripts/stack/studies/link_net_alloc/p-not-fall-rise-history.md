# Why P does not carry the 12 NOT_FALL / NOT_RISE nets (DS-283 item 3)

This is a read-only record made at OSC `ebca2f1a`. Nothing was run or changed apart from this file and one note in
the README. All boards are unvalidated drafts.

## No removal exists: P never carried these nets; the links were sized for an EL pass-through through P

No commit and no DS row removed `/E1` to `/E6` `NOT_FALL` and `NOT_RISE` from P, because P never carried them. The
P-K links were sized for them as an **EL pass-through**: EL (`osc-stage-optical`) to P over the rigid EL joint, then
P to K. That pass-through is not yet in P's schematic source.

The DS-282 allocation read these positions as "no longer on P" and made them spares. That reading is wrong for this
cause, and the positions return to the design authority.

## Evidence from the sources

| Source | Finding |
| --- | --- |
| `git log -S` with the net name, and with the board token of `/E1/NOT_FALL` (`XAA0301884F69AD0E7337`), on `boards/osc-control` and `scripts/schgen` | No commit. The P schematic and PCB never held the net. Its history is on `boards/osc-core` and `boards/osc-stage-optical` only (`740e4709`, `2378239a`, `17a4ab2b`, `c68bbfdc`, `e7463017`). |
| `git log -S NOT_FALL -- design/partition/partition.json` | Only `ffe487d7` (nine-board partition). The GH pairs `EL-E1-EL` / `EL-E1-K` to `EL-E6-*` give `NOT_RISE` and `NOT_FALL` the driver `core` and the receiver `stage_optical`. `ENV_BUFFER` has the receivers `jack` and `stage_optical`. No pin names P. |
| `git log -S P-K-E5` | Introduced by `66cb1539` (stack geometry generator, 2026-11-14). `generate.py` turns each EL-K harness into an `EL/P` pair and a `P/K for EL` pair, "pass-through: EL nets carried EL to K through P". |
| `git log -S 'P/K for EL'` | `66cb1539`, `254d45d2`, `15aa4485` (DA-01 decisions). The link record keeps the family: `design/stack/geometry/links/README.md` row "P/K for EL: 6 sites, 18 signals". |
| `decisions.md` | DS-14 (DA-01 D3) sets the rigid EL-to-P joint and says "the six P-to-K pass-through pairs stay single-row 1×6". DS-17 has EL fed from P. DS-28 changes the EL socket and keeps the pin map. DS-39 confirms DS-14 when flex links replace the K pairs. No later row withdraws the EL pass-through. |

## Where the nets live now, by the oracle's schematic netlists

| Net | K (osc-core) | EL (osc-stage-optical) | JR | P |
| --- | --- | --- | --- | --- |
| `/E1` to `/E6` `NOT_FALL`, `NOT_RISE` (12) | yes | yes | no | no |
| `/E1` to `/E6` `ENV_BUFFER` (6) | yes | yes | yes | no |

- **12 nets:** K drives the 12 `NOT_FALL` and `NOT_RISE` nets (U4129 and its siblings), and EL receives them.
- **6 nets:** the 6 `ENV_BUFFER` nets also reach EL. They are carried to JR on JR's own links, which the DS-282 record names. The EL branch also passes through P.

## P's schematic does not reference the nets, but the stack records do

- **P's schematic:** neither the schematic nor the PCB references any of the 18 nets. The envelope sheets on P
  (`envelope_E1_P` to `envelope_E6_P`) carry other envelope nets, such as `ASR_RAW`, `CURVED`, `LOOP_RAW`, `REF5`,
  `STAGE_FALL` and `TRIG_ACTIVE`.
- **The stack records:**
  - The P link sites `P-K-E1` to `P-K-E6` appear in `link-gate.json`, `link-candidate*.json`, `stack-candidate.json`,
    `check-report.json`, `link-electrical/results.json` and `mechanics/stackups.json`.
  - The P tab of the EL joint (`EL-P-E1` to `EL-P-E6`) appears in `stack-candidate.json`, `check-report.json` and
    `mechanics/stackups.json`.

## Consequence: the 18 positions return to the design authority

- The 18 positions on P-K-P-L01.01.02, L01.02.01 and L03.01 should be read as "EL pass-through via P, waiting for the
  P pass-through source", like the JL-P pairs via K.
- **The DS-282 candidate allocation still holds them as spares.** It needs a ruling before the source task. The choice
  is either to keep the EL pass-through and add it to P's source, or to withdraw it and route EL to K another way.
- Until that ruling, P-K-P-L01.01.02 stays populated, with its positions labelled as spares.
- The FH12 source task was not started.
