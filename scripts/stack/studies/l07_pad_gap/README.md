# JL-K-JL-L07 tail to J408/J409 pad copper

Study record for the two open rows `LINK-JL-K-JL-L07-tail-J408` and `-J409` (DS-383, DS-390). The gate screen
found the first 4.0 mm of the link's front tail 0.045 mm into J408 and J409. That screen uses pad bounding boxes
grown 0.3 mm per side. This record measures the tail against the real pad copper instead.

- Source: wt-b `local/a11-k-sequence-20261211` at `7fb244a8`, read with `git archive` (no checkout). Board and link
  record hashes are in `record.json`.
- Site: slot centre (64.42, 131.61), direction −x; the `front_tail_first` rectangle is
  (66.82, 121.36)–(70.82, 141.86) in the stack frame and (166.82, 171.36)–(170.82, 191.86) on the board.
- Oracle: KiCad 10.0.6 through `scripts/kicad/run.sh`, `measure.py` in this directory.

| Part | Measured gap | Nearest pads | Row |
| --- | --- | --- | --- |
| J408 | 0.255 mm | T, TN (Ø2.13 mm) | recorded compromise (DS-392) |
| J409 | 0.255 mm | TN (Ø2.13 mm) | recorded compromise (DS-392) |

DS-392 (3): each row is a recorded compromise: 0.255 mm measured to pad copper against the 0.3 mm screen margin,
short by 0.045 mm. The gate keeps both rows listed at exactly 0.045 mm; they go to the E20 package and no longer
count as open FA findings. wt-b applies the gate-row change.

First-article item: the cable must lie clear of the J408 and J409 solder joints (NOT RUN).

These figures are plan-view copper gaps on unvalidated draft CAD. Cable height, solder fillets and assembly
tolerance are NOT RUN.
