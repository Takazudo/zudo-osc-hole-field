---
name: component-hirose-fh12-0-5sh
description: Use when auditing the exact Hirose FH12-8S, 14S, 26S and 40S-0.5SH(55) bottom-contact FFC connectors of the flat links between the front boards and K, including their land, body, actuator side, finger access and mating LX FFC figures.
---

# Hirose FH12-nS-0.5SH(55) flat-link connectors

Four exact orderables (C597995, C5378715, C202113, C202114) used at both ends of the flat FFC links. Read `manifest.json`,
`sources.json`, `facts.json`, `coverage.json` and `pin-map.json` together.

- The actuator and latch lip are on the **cable-entry side** and are lifted with a finger only; no thin tool (catalogue p. 17).
- Contact No. 1 sits at the polarizing-mark end (p. 4 top view, left end with the cable entry toward the viewer);
  the footprints put pad 1 at -x with cable entry at +y. The catalogue prints "No.1 contact" only on the vertical type
  (p. 11), so this is a project reading; it is UNSOURCED and needs a first-article check.
- The generic LX PH0.5 same-side drawing (A1) is cited on all four records; it prints no conductor numbering.
- Body height 2.0 mm (standard type, p. 4 Note 5); open-actuator height is not dimensioned (NOT ESTABLISHED).
- Catalogue and LX drawing bytes are LCSC-hosted copies kept in circuit-dev-resources; their facts stay `UNSOURCED`
  under the contract until a manufacturer-hosted copy is retained. Identity is distributor identity only.
- CAD assets come from `scripts/libgen/gen_fh12_connectors.py` (catalogue-derived; receipts `circuit/cad-receipts/fh12-*`).
- Link rules (tail zone, latch margin, assembly order) are ASSUMED project rules (DS-248, DS-249), not manufacturer claims.

## Human component reference

These records are not selected for publication yet; no generated page exists. Catalog: [component catalog](/docs/components/catalog/),
[cross-component rules](/docs/components/integration/).
