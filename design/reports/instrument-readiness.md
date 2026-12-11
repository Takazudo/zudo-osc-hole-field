# Current instrument readiness

ENGINEERING COVERAGE ONLY; NOT ORDER READY; NOT A MANUFACTURING BOM

Offline source and retained-file reconciliation. No new native, physical, availability or assembly acceptance.

Reconciliation: DISCREPANCIES; discrepancies: 189.

| Unit | Disposition | Retained complete native open edges | Identity-declared fitted rows | Incomplete fitted identity rows |
| --- | --- | ---: | ---: | ---: |
| EL | canonical unvalidated draft | STALE/UNBOUND | 96 | 48 |
| JL | canonical unvalidated draft | STALE/UNBOUND | 956 | 94 |
| JR | canonical unvalidated draft | STALE/UNBOUND | 899 | 95 |
| K | canonical unvalidated draft | STALE/UNBOUND | 2589 | 1146 |
| O1 | canonical unvalidated draft | STALE/UNBOUND | 2 | 0 |
| O2 | canonical unvalidated draft | 0 | 3 | 0 |
| O3 | canonical unvalidated draft | STALE/UNBOUND | 2 | 0 |
| O4 | canonical unvalidated draft | 0 | 3 | 0 |
| O5 | canonical unvalidated draft | STALE/UNBOUND | 2 | 0 |
| P | candidate; RV601 edge tab not adopted into canonical partition | 0 | 321 | 14 |

The JSON companion contains exact file hashes, designator groups, membership discrepancies and owner identity states. Declared identities are not procurement or performance approval.

P remains a geometry candidate. The panel is a separate board-only unit. Experimental, historical single-jack and alternative control files are excluded explicitly.

## Open requirements

- #311/#43: complete K routing, then fresh exact-byte native adoption evidence; JL/JR residual routing remains.
- #39/#38: adopt the control candidate geometry and establish connected-copper electrical limits on selected sources.
- #59/#57: replace abstract source/protection boundaries with exact circuitry; external supply realization and physical qualification remain open.
- #21: resolve incomplete identities and exact owner evidence; supplier availability and assembly scope remain unaccepted.
- #55/#64/#65: selector mechanics, optical/thermal performance and integrated fit require their actual evidence; no measurements are inferred.
- Owner-confirmed ENV G07 semantics require implementation and timing verification; any provisional D4233/SEL acceptance remains separate. Manufacturing readiness requires the current decision register.
- No manufacturing exports are authorized by this manifest alone; all applicable pre-order gates and exact revision review must pass.

## Wire-harness results (link family fh12_flat_link)

- `design/partition/connector-packing-candidate.json`: SUPERSEDED (wire-harness family, DS-353): not a check of the current design. Flat-link record: design/stack/geometry/links/link-gate.json.
- `design/partition/loom-candidate.json`: SUPERSEDED (wire-harness family, DS-353): not a check of the current design. Flat-link record: NOT RUN for flat links.
- `design/partition/mechanical-candidate.json`: SUPERSEDED (wire-harness family, DS-353): not a check of the current design. Flat-link record: NOT RUN for flat links.
- `design/partition/board-stack-candidate.svg`: SUPERSEDED (wire-harness family, DS-353): not a check of the current design. Flat-link record: NOT RUN for flat links.
- `design/partition/partition.json /power/GH_normal_return_bounds`: SUPERSEDED (wire-harness family, DS-353): not a check of the current design. Flat-link record: design/stack/link-electrical/fa-contact-bounds.json.
- `design/partition/partition.json /connectors`: SUPERSEDED (wire-harness family, DS-353): not a check of the current design. Flat-link record: design/stack/geometry/links/link-gate.json.
- `design/reports/connectors.json`: SUPERSEDED (wire-harness family, DS-353): not a check of the current design. Flat-link record: design/stack/geometry/links/link-gate.json.
- `design/partition/gh-baseline-6093081c.json`: SUPERSEDED (wire-harness family, DS-353): not a check of the current design. Flat-link record: design/stack/geometry/links/link-gate.json.
- `design/partition/orientation-oracle.json`: SUPERSEDED (wire-harness family, DS-353): not a check of the current design. Flat-link record: design/stack/geometry/links/link-gate.json.

## Open release gates of the flat links

- all-contacts derating of the joint part is not retained in its bundle; temperature rise with every contact powered is a bench item before any order
- NOT RUN for flat links: coupled share at field positions (not required, DS-360)
- NOT RUN for flat links: flat-link loom, mechanical and drawing analyses (DS-359)

## FA open findings: 24 rows, none accepted (design/partition/fa-open-findings.json)

- LINK-JL-K-JL-L03-tail-J607 (link)
- LINK-JL-K-JL-L03-tail-J608 (link)
- LINK-JL-K-JL-L07-tail-J407 (link)
- LINK-JL-K-JL-L07-tail-J408 (link)
- LINK-JL-K-JL-L07-field-J407 (link)
- LINK-JL-K-JL-L08-tail-J706 (link)
- LINK-JL-K-JL-L08-tail-J707 (link)
- LINK-JL-K-JL-L08-field-J706 (link)
- LINK-JL-K-JL-L08-field-J707 (link)
- LINK-P-K-P-L06.01.01-tail-RV204 (link)
- SLV-U1 (fixing)
- SLV-U2 (fixing)
- SLV-L1 (fixing)
- SLV-L2 (fixing)
- POWER-JR-+5V (power post, accepted, not applied)
- POWER-JR-AGND1 (power post, accepted, not applied)
- POWER-JR-AGND2 (power post, accepted, not applied)
- POWER-JR-AGND3 (power post, accepted, not applied)
- POWER-P-+12V (power post, accepted, not applied)
- POWER-P--12V (power post, accepted, not applied)
- POWER-P-+5V (power post, accepted, not applied)
- POWER-P-AGND1 (power post, accepted, not applied)
- POWER-P-AGND2 (power post, accepted, not applied)
- POWER-P-AGND3 (power post, accepted, not applied)
- stale: `design/stack/mechanics/stackups.json parameters.a5.st08_a1_sleeves`
- stale: `design/stack/mechanics/README.md`

## Assembly responsibility

- All electrical soldering and required programming must be completed externally before delivery; no owner soldering is assumed.
- Supplier availability and assembly acceptance are UNKNOWN; declared supplier codes are not stock evidence.
- Harnesses, mates, contacts, wire, supports, knobs, carriers, enclosure and programming/calibration are separate assembly obligations; PCB population coverage is not the complete purchased assembly BOM.
- DNP parts and non-procured copper/support geometry are excluded from fitted procurement counts.
