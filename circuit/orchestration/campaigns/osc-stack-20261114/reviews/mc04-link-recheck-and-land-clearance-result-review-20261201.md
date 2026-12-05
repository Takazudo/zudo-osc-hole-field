# MC-04 link re-check and FH12 land clearance stage 2 (DS-290, DS-291, DS-294): independent result review

Reviewed at `088177bb`: link re-check `10791711` with the DS-294 re-run, land clearance stage 2 `7b71ba3b` with the
P scratch check. Read only, with scratch runs under `.circuit-cache/fh12-review/`. Every board named here is an
unvalidated draft; limits are ASSUMED; nothing is adopted. Terms were checked against the records and the boards.

## Verdict: both results accepted; no blocking finding, five notes for the record

| Result | Verdict |
| --- | --- |
| Link re-check under DS-291, with the DS-294 input re-run | ACCEPT |
| Land clearance stage 2 on K, JL, JR, EL, O1, O3, O5 | ACCEPT |
| P: rule 1 on the scratch copy; shorting items and capped clearance as void-copper effects | ACCEPT as DS-294 states it |

## Inputs hold: 175 and 178 hash entries match, and only `.kicad_dru` differs in the rule copies

- `.circuit-cache/fh12s3-*` against the durable `stage3/boards.sha256`: 175 of 175 match.
- `.circuit-cache/fh12s3r-*` against `fh12s3r-boards.sha256` (178 entries, `bba71fee…`): all match. The local
  list equals the durable one, and the durable `stage3-rules/boards/` tree matches it too.
- `diff -r` of each rule copy against its stage 3 copy: four `.kicad_dru` files differ (K, JL, JR, P), three are
  new (O1, O3, O5), EL has none. No other file differs. 175 + 3 = 178.
- In the four changed rule files the earlier text is a byte-equal prefix, followed by three lines: one comment
  and two rules.

## Link re-check: every row re-derived or reproduced

### `master.net` is equal to both fresh exports once the date line is removed

| File | Raw SHA-256 | Date-stripped, own computation |
| --- | --- | --- |
| `.circuit-cache/partition/master.net` | `d8b9f8c5…` | `1eddb7ba…7b0240` |
| export a | `84eb4e30…` | `1eddb7ba…7b0240` |
| export b | `56e1657b…` | `1eddb7ba…7b0240` |

The file has one `(date "…")` line. `diff` of the two exports shows that line only. The durable
`/mnt/project-files/osc-fh12-variant/master.net` is byte-equal to the file used. The `ce4e5f9c…` copy is gone
and stays not comparable: a stated residual.

### The record at `088177bb` equals `10791711` in every row but `inputs`

Compared key by key from `git show`: `status`, `stop`, `acceptance`, `inventory`, `rules`, `summary`,
`fh12_terms_DS290`, `goals`, `pass_throughs`, `links` and `durable_copy` are equal. `mutations.json` is
byte-equal. In `inputs` only the raw `master.net` hash and the new date-stripped fields differ.
`git diff 10791711 088177bb -- schematic scripts/partition scripts/checks/io_partition60.py design` is empty.

### `check.py` re-run gives the tracked record byte for byte

Run by this review on the existing oracle extracts of `link-recheck/run1`, output to the scratchpad:
`link-check-stage3.json` and `mutations.json` are byte-identical to the tracked files; 7 of 7 mutations fail.

### T1, T2, T3 and the nets, from this review's own oracle extract of the eight stage 3 boards

Own script, sharing no code with `check.py` except `net_token`. Courtyards are taken at the line centre.

| Term | Own result | Record |
| --- | --- | --- |
| Parts | 124 FH12, all on B.Cu: K 62, P 42, JL 10, JR 7, O 1 each, EL 0 | equal |
| T1 | no overlap; gaps under 0.35 mm: 0.300, 0.300 (K) and 0.011 mm (P J704001 / J704401) | equal |
| T2 | no FH12 courtyard in any corridor; nearest 0.077 mm (L04.01.02.01 against J702901), then 0.91 mm | equal |
| T3 | three facing pairs within 1.0 mm that overlap laterally: offset 8.5 mm, C 8.1 mm each, gap 0.4 mm | equal |
| T3, other facing pairs within 1.0 mm | offsets 25.5 and 42.5 mm, gaps 17.4 and 34.4 mm | pass |
| Nets | 1,212 positions on 62 links: front pad p and K pad n + 1 - p carry the allocation net; every ground and spare is AGND; 0 differences | equal |
| Mounting pads | 248, each on its own `unconnected-(…)` net | equal |

The corridor width and centre were recomputed from the pads; the slot far edge was taken from the record.

### The mutations can fail and do

Each mutation alters a deep copy of the extracted data and calls the same `run()`. A T mutation counts only when
a new STOP of its own term appears. The T3 case moves J703302 by 0.5 mm, and 0.4 - 0.5 gives the recorded
0.100 mm overlap.

## Land clearance stage 2: the counts are the reports' counts

### Rule scopes are as ruled

- Rule 1: `A.Type == 'Pad' && B.Type == 'Pad' && A.Reference == B.Reference && A.memberOfFootprint('J7?????')`,
  0.20 mm.
- Rule 2: `A.Type == 'Pad' && A.memberOfFootprint('J7?????') && (B.Type == 'Track' || B.Type == 'Arc')`,
  0.20 mm, no courtyard condition (DS-291).
- On the eight boards, 124 references match `J7` plus five characters, and all 124 are FH12 parts.

### Recount of the 24 DRC reports (stage 3, rule run 1, rule run 2)

| Board | Clearance | Same-footprint pairs | Other types | Unconnected | Parity |
| --- | --- | --- | --- | --- | --- |
| K | 499 to 0 | 499 listed to 0 | equal | 499, 499 | 0 |
| JL | 222 to 0 | 222 to 0 | equal | 499, 499 | 0 |
| JR | 229 to 0 | 229 to 0 | equal, 14 `items_not_allowed` stay | 499, 499 | 0 |
| O1, O3, O5 | 14, 13, 10 to 12, 11, 8 | 2 to 0 each | equal | 7 each | 0 |
| EL | 0 to 0 | 0 | equal | 0 | 0 |
| P | 499 to 499, capped | 192 listed to 0 listed | `shorting_items` 77 to 85; the rest equal | 409, 409 | 0 |

Run 1 and run 2 agree in every count. On K the type is uncapped after the rules and holds 0 items, so no
same-footprint pair is hidden there.

### Own DRC of two rule copies agrees

`kicad-cli pcb drc --schematic-parity --severity-all` through `scripts/kicad/run.sh`, KiCad 10.0.6, output to
`.circuit-cache/fh12-review/rr/`. The rule copies matched their hash list afterwards.

- JL: identical to the durable run 1 report apart from the `date` field.
- O1: the violations are the same multiset; 7 unconnected items in both.

### Negative and positive tests: recounted from the 14 scratch reports

| Test | Without the rules | With the rules |
| --- | --- | --- |
| Via 0.20 mm | reported, Ground 0.25 | reported, Ground 0.25 |
| Zone 0.20 mm | reported | reported |
| Pad of a second FH12 (J799998 pad 1 against J700102 pad 40) | reported | reported, Ground 0.25 |
| Track 0.19 mm | reported | reported under rule 2, 0.20 |
| Track 0.20 mm past the row end | reported | not reported |
| Track 0.20 mm inside the courtyard | reported | not reported |
| 0.30 mm escape, AGND neighbour 0.20 mm | reported | not reported |

In every "with" report the same-footprint count is 0, and every type other than `clearance` has the count of its
"without" report.

### P scratch check: 389 to 0, nothing else changed

- The two stripped boards are byte-identical: 369 footprints, 0 segments, 0 arcs, 0 vias, 0 zones.
- Their rule files are byte-equal to the stage 3 P file ("without") and to the rule copy's file ("with").
- Without the rules: 389 clearance items, all two pads of one FH12, uncapped. With: 0.
- `silk_edge_clearance` 1, `silk_overlap` 91, `silk_over_copper` 148, unconnected 499 and parity 0 in both.
- Own count on the P board: 389 adjacent land pairs on different nets across the 42 FH12 parts.

### The 8 new P shorting items are FH12 pads against old tracks

Set difference of the two P reports: 8 items added, none removed, on J702801 (2), J703501, J704101 (3),
J702501 and J706101. `items_not_allowed` and `hole_clearance` are unchanged. The board file is byte-equal with
and without the rules, so these overlaps exist in the stage 3 copper; the rules did not create them. With the
rules the 499 listed clearance items are 431 pad to zone, 54 pad to track and 14 pad to via; none is a pad pair.

## Notes for the record

1. **T1 is a line-centre figure.** At 0.011 mm, the 0.05 mm courtyard lines of J704001 and J704401 overlap as
   drawn. The native courtyard check reports 0, and the pair is on the first-article list.
2. **Unconnected items are comparable by count only.** In the O1 re-run three of the seven items name a
   different far end than the durable report. This is the DS-287 term; a byte comparison would fail.
3. **Rule 2 follows the neck-down rule in the K, JL and JR files**, so inside a neck-down area an FH12 land
   against a Default track takes 0.20 mm, not 0.15 mm. That is stricter; nothing is relaxed by the order.
4. **The P scratch check exercises rule 1 only.** It also removes the 87 rule areas, and with no track left rule 2
   has nothing to act on. Rule 2 on P is seen in the full run: 30 listed items name it.
5. **The negative tests ran on K only.** The rule text is the same on every board; P and EL use 0.25 mm for every
   class.

## NOT RUN in this review

- The oracle extract step of `link_recheck/run.sh`: the existing `run1` extracts and this review's own earlier
  extract were used.
- Pass-through, cable, mating and slot rows: reproduced by the `check.py` re-run, not re-derived independently.
- Full-board DRC of K, JR, P, EL, O3 and O5: reports recounted, not re-run.
- `run_negative.sh` and `run_p_strip.sh`: reports recounted and scratch boards inspected, not re-run.
- Anything physical: cable fit, latch access, actuator length, mask web, routing.
