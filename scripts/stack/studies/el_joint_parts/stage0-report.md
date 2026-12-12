# EL joint parts, stage 0 inventory (brief C, Revision 2 13d9ad36, checked against Revision 3 6aac1bb9)

Status: read-only inventory on unvalidated drafts. Limits ASSUMED. Nothing adopted, and #318 stays HOLD. Stage 1
waits for the design authority's reading of this report (Revision 3, DS-295).

Revision 3 (DS-295, 6aac1bb9) leaves the stage 0 items unchanged. Its new Start term, the `variant.py` rebuild
with counts equal to `result-ds285.json`, applies before any ERC or parity run; stage 0 ran neither, so the rebuild
is due at the start of stage 1. Its stage 2 courtyard term and 3D model path do not touch stage 0.

Start: worktree `/home/user/wt-b`, branch `local/osc-el-joint-sub-toggle`, start commit 088177bb.
- **Cache:** seeded from `/mnt/project-files/osc-fh12-variant/stage3/`. All 175 entries equal `boards.sha256`, re-checked after a container restart.
- **Regeneration:** `regen-all.sh` exit 0, no tracked change. `pnpm circuit:check` passes before and after.
- **Oracle:** the pinned KiCad 10.0.6 oracle (`scripts/kicad/run.sh`) read the six board copies with `extract_parts.py`. A second extraction after the restart was byte-identical.
- **Outputs:** `stage0.py` writes `stage0-data.json` and reproduces byte for byte.
- **Not rebuilt:** the `fh12v-lib` symbol library. No step here reads a schematic or symbol, or runs ERC or parity.

## 1. Sources match the inventory, and every ordered option is covered under the coverage rule

All eight files hash equal to the circuit-dev-resources README inventory.

| File (`samtec/…`) | SHA-256 | Revision | Covers |
| --- | --- | --- | --- |
| `clt/clt-1xx-02-xx-d-print-rev-ct.pdf` | `0f2251df…c6ef` | CT, 2 sheets | CLT-1XX-02-XX-D print, options, fig 1 to 6 |
| `clt/clt-1xx-02-xx-d-recommended-pcb-layout-rev-j.pdf` | `55368daf…ab9f` | J, 2016-12-20, ECN-291572, 6 sheets | land, -A holes (fig 1), -BE pass-through (fig 5, 6) |
| `clt/tle-clt-catalog-page-f-226-rev-22dec25.pdf` | `6e62ac4a…201c` | F-226 Rev 22DEC25 | ordering code, current rating |
| `tw-sm/tw-sm-print-rev-da.pdf` | `5ebc9747…1a61` | DA, 4 sheets | TW-SM print, options, fig 1 to 8 |
| `tw-sm/tw-sm-print-sheet-1-rev-cw.pdf` | `7eab7b79…9e17` | CW sheet 1 | table 1 (scan, no text layer) |
| `tw-sm/tw-sm-print-sheet-2-rev-cw.pdf` | `774e1f32…2d53` | CW sheet 2 | scan, no text layer |
| `tw-sm/tw-recommended-pcb-layout-rev-c.pdf` | `ab03319e…ee8d0` | C, 5 sheets | land, -A/-LC holes (fig 2) |
| `tw-sm/tw-sm-tw-th-catalog-page-f-226-pdf-2025-10-20.pdf` | `a165c6f3…9ee5` | F-226, 2025-10-20 | ordering code, lead-style OAL, current rating |

Coverage rule (DS-293): a figure covers the code when the options it does not show leave the land unchanged. The two
`-A` alignment holes are left out.

| Option | Where | Covered |
| --- | --- | --- |
| CLT 04 positions | print CT "No of pos. per row -02 thru -50"; layout J figures are n-scaled | yes |
| CLT `-02` lead style | print CT "-02: surface mount" | yes |
| CLT `-L` | print CT "-L: 10µ" selective gold in contact area, matte tin on tail" | yes (plating, no land change) |
| CLT `-D` | print CT "-D double row"; layout J fig 1 | yes |
| CLT `-BE` | print CT fig 6, note 11; layout J fig 5 and 6, drawn as `CLT-110-02-XX-D-BE-A` | yes under the rule: fig 5 is "same as fig 1, different as shown"; `-A` changes only the 0.76 mm holes |
| CLT no `-A` | layout J fig 1 "(use with -A option)" for the 0.76 mm NPTH | yes: holes left out |
| CLT `-K` | print CT sheet 2 fig 5, positions 4 to 50 | yes (film pad, no land change) |
| CLT `-TR` | print CT "-TR: tape and reel … 02 thru 36 pos only" | yes |
| TW 04 positions | print DA "No of positions -02 thru -36" | yes |
| TW `-02` lead style | catalogue F-226: OAL (7.85) .309 | yes; table 1 of rev DA has no text layer, CW sheet 1 is a scan |
| TW `-L` | print DA "-L: 10µ" selective gold in contact area, matte tin on tail" | yes |
| TW `-D` | print DA fig 1 "-D"; layout C fig 2 `TW-12-XX-X-D-XXX-SM` | yes |
| TW `-170` | print DA space option ".170[4.32] min", note 8 | yes |
| TW `-SM` | print DA title "SMT"; layout C fig 2 | yes |
| TW `-P` | print DA fig 6, "-P: pick & place pad (-D row: use PPP-10)" | yes (pad, no land change) |
| TW no `-A` or `-LC` | layout C fig 2 "-A or -LC option" 1.22 mm NPTH | yes: holes left out |
| TW `-TR` | print DA "-TR: tape & reel (see notes 14 & 15)" | yes |

## 2. Both codes decode from the prints; supplier lines are listing observations only

| Field | `CLT-104-02-L-D-BE-K-TR` | `TW-04-02-L-D-170-SM-P-TR` |
| --- | --- | --- |
| Series | CLT 2.00 mm low-profile socket strip | TW high-temp 2 mm SMT board stacking terminal strip |
| Positions per row | 04 (`1XX` = 104) | 04 |
| Lead style | -02 surface mount | -02, OAL 7.85 mm (catalogue) |
| Plating | -L 10µ" selective gold, matte tin tail | -L 10µ" selective gold, matte tin tail |
| Rows | -D double | -D double |
| Option | -BE bottom entry (fig 6) | -170 stacker height 0.170 in (4.32 mm) |
| Mount | (surface mount by lead style) | -SM |
| Pick and place | -K polyimide film pad (positions 4 to 50) | -P pick and place pad (PPP-10) |
| Packaging | -TR tape and reel (02 to 36 positions) | -TR tape and reel |
| Current (catalogue) | 4.2 A per pin, 2 pins powered (CLT/TMMH) | 3.9 A per pin, 2 pins powered |

Supplier lines are observations, not identity evidence. Nothing was ordered or contacted.
- **Source:** `distributor-captures/jlcpcb-lcsc/zudo-osc-hole-field-st-01b-20261114/`, `SHA256SUMS` `174f3c90…3e06` (README row).
- **Listings found:**
  - `CLT-104-02-L-D.json` (`fa1ffd0c…3504`) lists `CLT-104-02-L-D-BE-K-TR` as C6143646, extended library.
  - `d3-code-summary.json` (`807eb191…fc2a`) lists `TW-04-02-L-D-170-SM-P-TR` as C20387359, extended library, stock 0 on the capture date.

## 3. The land-pattern record is hand-kept and unhashed; two of its fields still name the top-entry code

- No script writes `design/stack/connectors/land-patterns.json`; its history is two documentation commits (5eda60f0, ae82b6be). Its SHA-256 `edd16fee…5cda` occurs in no tracked file.
- **Fields of `clt-d-2x4` that still describe the top-entry code:**
  - `part_working_code` = `CLT-104-02-L-D-K-TR`;
  - `pegs_holes.pass_through_relief_holes` status "SOURCED for -BE only; NEEDS_DESIGN for the working code", with `superseded_reason` "…the D3 working code CLT-104-02-L-D-K-TR has no -BE";
  - `pass_through.status` "SOURCED for -BE only".
- `copper_pattern` already holds `standard_top_entry_fig1` and `bottom_entry_pass_through_fig5`.
- **The bottom-entry figures are already used:**
  - `design/stack/geometry/land-pattern.json` takes the 6.42 x 8.70 mm envelope "for the bottom-entry -BE code".
  - `parameters.json` `el_relief_holes` names `CLT-104-02-L-D-BE-K-TR`, 0.86 +0.05 mm, "the screen uses the maximum diameter 0.91 mm".
  - `stack-candidate.json` uses 0.91 mm on all 48 holes and 8.70 x 6.42 mm on all six EL envelopes.

## 4. Six sites, 48 contacts: 18 signal, 12 AGND, 18 rail, all at the same pitch

Each site: centre y = 172.0 on both boards, long axis x. EL B.Cu envelope 8.70 x 6.42 mm; P F.Cu envelope 8.75 x 8.07 mm;
mated height 7.2 mm. Relief holes at x = centre −3, −1, +1, +3 and y = 171.0 / 173.0, odd pins on y 171.0.

| Site | Centre x | Replaces GH | Pin map 1 to 8 |
| --- | --- | --- | --- |
| EL-P-E1 | 218.5 | J900379 | ENV_BUFFER, AGND, AGND, NOT_RISE, NOT_FALL, +12V, −12V, +5V (all `/E1/`) |
| EL-P-E2 | 235.5 | J900381 | same pattern, `/E2/` |
| EL-P-E3 | 252.5 | J900383 | same pattern, `/E3/` |
| EL-P-E4 | 269.5 | J900385 | same pattern, `/E4/` |
| EL-P-E5 | 286.5 | J900387 | same pattern, `/E5/` |
| EL-P-E6 | 303.5 | J900389 | same pattern, `/E6/` |

The relief-hole diameter is 0.91 mm in the record and 0.86 mm in DS-28. The difference is the +0.05 mm tolerance of
layout J fig 5, taken at its maximum (`parameters.json` `el_relief_holes`).

## 5. The P candidate lacks all five tab rectangles of the record, not three; the EL envelopes are free

The P candidate outline is the record plane plus a 1.65 x 4.4 mm notch at x 92.35–94, y 182.8–187.2 (7.26 mm²).
- Edge: y = 176 for x 94–317 and y = 194 for x 1–94.
- None of the five rectangles of `candidate.tabs` is inside it. Each touches the edge from outside.

| Tab | Rectangle | Outside P | O1 | O3 | O5 | EL |
| --- | --- | --- | --- | --- | --- | --- |
| TAB-EL | 211.405, 167.465 – 310.595, 176.0 | 846.6 mm² | 187.0 | 153.0 | 119.0 | overlaps 846.6 mm² (intended: under EL) |
| TAB-CONTROL-O2 | 24.55, 176.98 – 38.45, 194.0 | 236.6 mm² | 0.15 | 0.15 | 34.15 | 171.55 |
| TAB-CONTROL-O4 | 58.55, 176.43 – 72.45, 194.0 | 244.2 mm² | 34.15 | 0.15 | 0.15 | 137.55 |
| TAB-POWER | 138.0, 171.0 – 197.0, 176.0 | 295.0 mm² | 113.6 | 79.6 | 45.6 | 13.0 |
| TAB-POWER-AGND | 94.5, 171.0 – 114.0, 176.0 | 97.5 mm² | 70.1 | 36.1 | 2.1 | 96.0 |

The O and EL columns are plan gaps in mm.

Notes on the table:
- The O planes lie at z −16 and P at z −12, so the plan gaps are not clearances in one plane.
- **Tab count:** DS-40 says "four tabs on P"; the record holds five; DS-293 names three.
  - TAB-POWER and TAB-POWER-AGND carry the six bolted power-post lands (ST-04). They are also missing from the P candidate.
  - Whether stage 4 takes only the three ruled tabs is for the design authority.
- **EL envelopes:** on the EL copy, no footprint on either face meets any of the six socket envelopes. The screen used courtyard, pad box or whole-footprint box. It included the 77 EL footprints without a courtyard.
- All six envelopes lie inside the EL outline (210–317, 164–277).

## 6. Heights fit 7.2 mm on the retained figures, with 0.59 mm to spare

| Figure | Value | Source |
| --- | --- | --- |
| Socket body height | 2.29 ± 0.05 mm (measured at bend) | CLT print CT sheet 1 |
| Stacker space (body) | 4.32 mm minimum (`-170`) | TW print DA, space option, note 8 |
| Stacked bodies | 6.61 mm against 7.2 mm; 0.59 mm left | DERIVED |
| Pin overall length | 7.85 mm (`-02`) | catalogue F-226 |
| Pin top above P F.Cu | 7.85 mm: 0.65 mm into the 1.6 mm EL board, 0.95 mm below EL F.Cu | DERIVED; ASSUMED that the OAL is measured from the tail seating plane |

## 7. Twelve placeholders with one pin map per site; the joint view exists only because they are off the board

- **References:** EL J60101, J60201 … J60601 (`board_interfaces_EL.kicad_sch`). P J60102 … J60602 (`board_interfaces_P-p2.kicad_sch`).
- **Symbol:** `fh12-variant:JointPlaceholder_2x4`, `(in_bom no) (on_board no)`.
- **Pins:** on both halves of site Ei, pin n carries `pin_map[n-1]` of `EL-P-Ei` (`variant.py` lines 139–153).
- **Joint view:** `variant.py` `export()` (lines 260–284) copies EL and P to `joint-view/tree/`. It sets `(on_board yes)` on the placeholders and exports netlists for the verifier only. `excluded_check()` (lines 286–298) confirms each board netlist equals the joint view less the placeholders.

## NOT RUN

- The coupon: top entry through the bottom-entry socket, mating and numbering on parts. The brief keeps these for later stages.
- The `fh12v-lib` rebuild. Stage 0 reads no schematic or symbol.
- Stage 1 to 4. They wait for the recheck of the blocking items and the design authority's reading.
