# JR hand-routing trial (osc-jack-right): results, batches 1–10

Scratch study on ball-lightning, KiCad 10.0.6 pcbnew interactive router (X). Every board here is an unvalidated draft.
Rules held in every batch: no footprint moved, rotated or flipped; no existing track deleted by hand (only own stubs);
Walk around first, Shove only if it failed; default via 0.6/0.3.

## Outcome: 36 edges routed, 0 DRC errors, unconnected 282 → 247

- 172 edges listed below: 36 routed, 120 failed, 16 skipped by pattern or not attempted. E102–E198 except E108 (96 edges) were never tried.
- Final board = `batch9/` (sha256 `b7c9d1f015d63db05f6b67a92d2446acd069f445bddf2b26ed96074917331f26`); batch 10 changed nothing and was not saved.
- Schematic parity: NOT RUN in every DRC (the bundle has no schematic); the parity list in each drc.json is empty for that reason.

## Per-batch summary

Segment, via and footprint counts are recomputed from each saved board; footprints moved is compared with `start/` (1004 footprints).
DRC is `kicad-cli pcb drc --schematic-parity --refill-zones --severity-all --format json`.

| Batch | Edges | Routed | Failed | Skipped | DRC errors | Warnings | Unconnected | Segments | Vias | Footprints moved | Saved board sha256 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| start (baseline) | – | – | – | – | 0 | 861 | 282 | 29285 | 3228 | 0 | `909bc917f849d8edbde58937f748598c81ea5dced81c0c646c59ed4fd94ed19a` |
| 1 (edges 1–10, `after/`) | 10 | 8 | 2 | 0 | 3 (clearance) | 865 | 274 | 29371 | 3231 | 0 | `b6040211b6f088390fadad4bf294ea68ae0ac204efc34d2aeafe5d7aa44628af` |
| 1 step A (repairs, `stepA/`) | – | – | – | – | 0 | 861 | 274 | 29368 | 3231 | 0 | `b28554db5aa58fb87fa081303f85eb4d341e8db66e0ef8e0efe93df7491741c9` |
| 2 (edges 11–30) | 20 | 12 | 8 | 0 | 0 | 861 | 262 | 29458 | 3232 | 0 | `1fc4912927da52fd64b055372d70abc087083e1e23961f32cd2e42154334341d` |
| 3 (B3-01–20) | 20 | 3 | 17 | 0 | 0 | 861 | 259 | 29483 | 3233 | 0 | `0d4d3787dde8446910fcccfcbdded9ec177c9e74aeeb4035fe6107deb1e107d7` |
| 4 (B4-01–20) | 20 | 0 | 20 | 0 | 0 ¹ | 861 | 259 | 29483 | 3233 | 0 | `0d4d3787dde8446910fcccfcbdded9ec177c9e74aeeb4035fe6107deb1e107d7` |
| 5 (E001–E020) | 20 | 3 | 17 | 0 | 0 | 861 | 256 | 29511 | 3233 | 0 | `27955c9ed88897018dbdb87ac01203ce24e5adcc24143aaa14a20d112288befc` |
| 6 (E021–E040) | 20 | 5 | 12 | 3 | 0 | 861 | 252 | 29553 | 3233 | 0 | `5ad8cff81bccb336e82bb039c6dc9bd7badf802e8889aa085e56b20eaf00b6eb` |
| 7 (E041–E060) | 20 | 2 | 14 | 4 | 0 | 861 | 250 | 29575 | 3234 | 0 | `dab381408140ca8e6ba6e386c35794196fc07e565b80f6c2819e8024be54ff4a` |
| 8 (E061–E080) | 20 | 2 | 16 | 2 | 0 | 861 | 248 | 29609 | 3235 | 0 | `ba1da6358fb946ad5476ad4584c253f31c3066511108c07d44743c0f636372d0` |
| 9 (E081–E100) | 20 | 1 | 12 | 7 | 0 | 861 | 247 | 29632 | 3235 | 0 | `b7c9d1f015d63db05f6b67a92d2446acd069f445bddf2b26ed96074917331f26` |
| 10 (E101, E108 only) | 2 | 0 | 2 | – | – ² | – | 247 | 29632 | 3235 | 0 | not saved (board = batch 9) |

¹ Batch 4 left the board byte-identical to batch 3, so DRC was not rerun; `batch4/drc.json` is a copy of batch 3's (same sha256).
² The run stopped after two failed tries in batch 10; nothing was committed to the board.

- `via_dangling` is reported at exactly 199 in every run, so that list looks capped. In batch 9 one listed entry changed
  (X0D918 at 326.7, 83.25) because E091 cleared another; nothing within 1 mm of it changed.

## DRC repairs made

| When | Problem | Cause | Repair |
| --- | --- | --- | --- |
| Step A (after batch 1) | 2 clearance errors, 0.150 mm on In3.Cu at ~(316.65, 121.5–122.25), nets XC960027… / X6989F0D… | Edge 3 Shove | Rerouted own In3 C960 track over the shoved 2F5B via |
| Step A | 1 clearance error, 0.154 mm on B.Cu, net X80903D… vs D8420 pad 2 at (315.08, 121.0) | Edge 3 route | Moved own 80903 B.Cu segment off D8420 pad 2 |
| Step A | Dangling 1.77 mm B.Cu stub at (295.5, 76.5), net XB3B331… | Edge 10 leftover | Deleted (own stub) |
| Step A | Dangling B.Cu stub at (317.0, 81.0), net XB1BBEE… | Edge 4 | Deleted (own stub) |
| Step A | hole_to_hole: AGND vias at (309.0, 125.03) and (308.6, 125.18); dangling AGND In3 stub at (309.6, 125.0) | Edge 5 Shove | Nudged own 9FB7 segment, moved the shoved AGND via clear, joined the AGND In3 stub to it |
| Batch 3 | hole_to_hole from a via placed on top of an existing via (B3-09) | Own via | Undone; rerouted onto the existing via |
| Batch 3 | holes_co_located: duplicate stacked X7002 via (B3-14) | Own via | Deleted the duplicate |
| Batch 6 | 2 clearance errors at E023 | Own E023 segment | Nudged own segment 0.3 mm |
| Batch 6 | hole_to_hole: AGND via shoved by E033 | E033 Shove | Dragged the shoved AGND via clear |
| Batch 7 | 1 clearance error, 0.15 mm, near the neck-down area | Own E058 segment | Nudged own segment 0.25 mm |
| Batch 9 | Dangling 0.42 mm AGND In2.Cu stub at ~(307.8, 94.4) | E091 Shove moved the AGND via to (308.35, 94.88) | Added a 0.7 mm In2 AGND track from the stub to the moved via |
| Batch 4 | B4-16 left the pad on F.Cu with no via (unrouted 495 → 496) | Own partial route | Undone (cmd+Z) before saving |

## Per-edge table

Edge ids: batches 1–2 use the coordinator's edge numbers (1–30); batches 3–4 use B3-/B4- picks from the DRC unconnected
list; batches 5–10 use E001–E198, the 198 remaining edges sorted shortest first. "Walk around + Shove" means both modes
failed. "not recorded" means the routing log does not say which mode was used. Vias added is per edge where the log
records it; the per-batch via counts above are the check. Layer F/B = F.Cu/B.Cu; "via" = an existing via end.

Where the batch reports and the routing log disagree, the table follows the report and the note says so (E041, E042,
E044, E059, E074, E082). E001 is the same edge as batch 1 edge 2 (retried). Batch 3 reports +1 via each for B3-09 and
B3-14, but the board's via count rose by 1 in batch 3 (one own via was undone/merged during the repairs above).

| Batch | Edge | From | To | Net | Layer(s) | Result | Router mode | Reason / note | Vias added |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | B1-01 | track end (327.900,148.188) [D8409.3 side] | U8414.5 | X134E4973705132A84C3F | F → B | ROUTED | Shove (Walk around: no via spot) | – | 1 |
| 1 | B1-02 | U8402.15 | R8405.1 | X1797BCAB44E8DAA4DE00 | F | FAILED | Walk around + Shove | QFN pad 15 escaped only under heavy Shove; +12V F.Cu diagonal blocks the way to R8405.1, no via site; undone | 0 |
| 1 | B1-03 | U8418.7 | D8429.1 | X80903D5031278C4090D3 | B | ROUTED | Shove (Walk around stuck) | left 3 clearance errors (fixed in step A) | 0 |
| 1 | B1-04 | U8404.15 | R8425.1 | XB1BBEEA77EE7384F92A0 | F → B | ROUTED | Shove (Walk around stuck at pad) | left a dangling B.Cu stub (removed in step A) | 1 |
| 1 | B1-05 | U8415.2 | U8416.3 | X9FB7DB33D0774EE87032 | F | ROUTED | Shove (Walk around partial, undone) | shoved two AGND vias together (hole_to_hole, fixed in step A) | 0 |
| 1 | B1-06 | D8435.2 | D8437.1 | XBBD59402DD97868CDFB7 | F | ROUTED | Walk around | – | 0 |
| 1 | B1-07 | R8307.1 | track end (293.495,124.500) | XCFB92733AF975AE666F0 | F | ROUTED | Shove (Walk around stalled at the via) | – | 0 |
| 1 | B1-08 | R8336.2 | U8305.15 | XE77F5723F212D8B61446 | F | ROUTED | Walk around | – | 0 |
| 1 | B1-09 | D8308.3 (via track end F) | U8314.3 | X6EA77A73C015875EACFB | F → B | FAILED | Walk around + Shove | no via site off U8314 pad 3 (B.Cu SOIC); two tries grabbed a neighbouring net; undone | 0 |
| 1 | B1-10 | R8350.1 | U8306.15 | XB3B331A64107EAE5B0EA | F → B | ROUTED | Shove (Walk around: via hit the QFN pad) | left a 1.77 mm B.Cu stub (removed in step A) | 1 |
| 2 | B2-11 | R4505.1 | U4502.15 | X4A748B9D371AA989BA23 | F → B | FAILED | Walk around + Shove | U4502 QFN pad 15 boxed in; no legal via within ~2.8 mm | – |
| 2 | B2-12 | R7309.1 | U7303.15 | X2AB0E286C4E0570EED48 | F → B | FAILED | Walk around + Shove | U7303 pad 15: a via there collides with AGND vias | – |
| 2 | B2-13 | U4303.15 | R4310.2 | X921E5D6D6F789A7D16D7 | F → B | FAILED | Walk around + Shove | U4303 pad 15 walled in by net 79D7 escape | – |
| 2 | B2-14 | track end (359.000,102.745) | U4346.10 | X0AF4B6DFF9B2FB8891D9 | F → B | ROUTED | Walk around | – | 0 |
| 2 | B2-15 | R7106.2 | R7105.1 | XBFEDE8D794AEF63BC667 | F → B | ROUTED | Walk around | – | 0 |
| 2 | B2-16 | U7609.10 | U7609.12 | X31F914D5C9FE2488242A | B | FAILED | Walk around + Shove | -12V pad 11 sits between the pads; no legal via within 2 mm | – |
| 2 | B2-17 | U7306.8 | U7306.12 | XC342815AAABB88EF8DB3 | F | ROUTED | Shove (Walk around blocked) | – | 0 |
| 2 | B2-18 | U7106.12 | U7106.8 | XCC3D11ADA365B386C3F5 | F | ROUTED | Shove | – | 0 |
| 2 | B2-19 | U7206.8 | U7206.12 | XE73243717A04484132BF | F | ROUTED | Walk around | – | 0 |
| 2 | B2-20 | R4212.2 | U4246.5 | XF7FB450C5B7D9F2B2C1B | F → B | ROUTED | Walk around | reused the net's existing via | 0 |
| 2 | B2-21 | U7306.9 | R7326.2 | X6ADD434F9EB62A0584C4 | F | ROUTED | Shove | moved one AGND via | 0 |
| 2 | B2-22 | U4304.15 | track end (364.670,103.575) | X182E740853DD371730F0 | F → B | ROUTED | Shove | moved 3 vias | 0 |
| 2 | B2-23 | R7605.1 | U7602.15 | X239A3DB3DF5FFCB3513F | F → B | FAILED | Walk around + Shove | no B.Cu path to U7602.15 from the via point | – |
| 2 | B2-24 | R7427.1 | C7406.1 | XCE091C6E3F2AE27456C4 | F | ROUTED | Shove | – | 0 |
| 2 | B2-25 | RB4407.1 | U4447.2 | X4EBFE8DC59067C5E9B97 | F → B | FAILED | Walk around + Shove | B.Cu blocked by -12V/AGND vias; Shove ran into inner-layer tracks | – |
| 2 | B2-26 | RB4207.1 | U4247.2 | X6E270A29A97F75E31947 | F → B | ROUTED | Shove | moved a -12V via | 1 |
| 2 | B2-27 | U7202.15 | R7205.1 | X5D2EEDA2045AC3E70FB8 | F | FAILED | Walk around + Shove | an AGND F.Cu track blocks the path | – |
| 2 | B2-28 | U7402.15 | R7405.1 | XBA9A369952873891BD0F | B | ROUTED | Shove | moved 3 vias and some inner-layer tracks | 0 |
| 2 | B2-29 | U7306.12 | R7326.1 | XC342815AAABB88EF8DB3 | F | FAILED | Walk around + Shove | would have to cross the XEFF08 F.Cu track | – |
| 2 | B2-30 | U7303.15 | R7310.2 | X2AB0E286C4E0570EED48 | B | ROUTED | Walk around | – | 0 |
| 3 | B3-01 | via (405.95,106.0) | D4603.1 | -12V | via → B.Cu | FAILED | Walk around + Shove | no B.Cu path | – |
| 3 | B3-02 | track end (343.1,201.8) | track end (344.0,210.0) | AGND | In6.Cu → B.Cu | FAILED | Walk around + Shove | jack pad blocked | – |
| 3 | B3-03 | C4516.2 | track end (399.5,119.8) | AGND | B.Cu → In3.Cu | FAILED | Walk around + Shove | pad boxed in | – |
| 3 | B3-04 | J1508.T (PTH) | U7302.1 | XCA7657DFFDDEA47C9423 | PTH → B.Cu | FAILED | Walk around + Shove | U7302 pad 1 enclosed | – |
| 3 | B3-05 | track end (311.9,93.9) | track end (314.5,123.6) | X051EE90A8E9FA28DD365 | F.Cu → B.Cu | FAILED | Walk around + Shove | B.Cu blocked over 30 mm | – |
| 3 | B3-06 | via (291.495,147.0) | R5206.1 | +5V | via → F.Cu | FAILED | Walk around + Shove | blocked in both modes | – |
| 3 | B3-07 | track end (318.2,93.1) | R4114.1 | +5V | In6.Cu → B.Cu | FAILED | Walk around + Shove | blocked in both modes | – |
| 3 | B3-08 | track end (350.1,179.5) | U7308.6 | +5V | In6.Cu → F.Cu | FAILED | Walk around + Shove | In6 path blocked; Shove stalled at a short stub | – |
| 3 | B3-09 | U7307.6 | U7308.6 | +5V | B.Cu → F.Cu | ROUTED | Shove | via in the pad; inner tracks shoved | 1 |
| 3 | B3-10 | track end (393.5,154.675) | track end (382.7,149.7) | +5V | F.Cu → In6.Cu | ROUTED | Shove | long F.Cu detour ending on the existing In6 via | 0 |
| 3 | B3-11 | track end (406.375,131.8375) | J1707.T (PTH) | X0A5FFD2BC327CC3B87ED | B.Cu → PTH | FAILED | Walk around + Shove | 40 mm run blocked | – |
| 3 | B3-12 | J1603.T (PTH) | U4404.1 | XEAA7B3602A3027B006EA | PTH → F.Cu | FAILED | Walk around + Shove | 16 mm run blocked | – |
| 3 | B3-13 | track end (390.75,149.525) | track end (410.25,123.775) | X7002CE1A010912D73885 | B.Cu | FAILED | Walk around + Shove | blocked (pcbnew stopped taking mouse moves mid-attempt) | – |
| 3 | B3-14 | track end (410.25,123.775) | track end (409.175,107.0) | X7002CE1A010912D73885 | B.Cu → F.Cu | ROUTED | Shove | Shove moved 4 escape vias by the QFN; duplicate stacked via removed | 1 |
| 3 | B3-15 | track end (380.35,148.175) | track end (377.445,154.79005) | XBA9A369952873891BD0F | F.Cu → B.Cu | FAILED | Walk around + Shove | blocked by QFN | – |
| 3 | B3-16 | J1809.T (PTH) | track end (395.955,143.81) | XC9F137962F6ED70309E3 | PTH → F.Cu | FAILED | Walk around + Shove | 52 mm run blocked | – |
| 3 | B3-17 | J1608.T (PTH) | U7402.1 | X39ABAC15DF7213CDF7C1 | PTH → B.Cu | FAILED | Walk around + Shove | blocked in both modes | – |
| 3 | B3-18 | track end (410.2,168.2875) | track end (411.025,149.2875) | X67A5B6E02FA33495DE9E | F.Cu → B.Cu | FAILED | Walk around + Shove | 19 mm run on the right edge blocked | – |
| 3 | B3-19 | track end (392.175,107.0) | track end (399.0,111.275) | X30F80CB6FDA544E31346 | F.Cu → B.Cu | FAILED | Walk around + Shove | F end boxed in | – |
| 3 | B3-20 | track end (392.175,107.0) | track end (369.075,78.25) | X30F80CB6FDA544E31346 | F.Cu → B.Cu | FAILED | Walk around + Shove | far end boxed in | – |
| 4 | B4-01 | D4407.1 | track end (382.0,113.575) | X01CDFB4E7B3869F0CE61 | B.Cu | FAILED | Walk around + Shove | 18.7 mm run across the jack columns; router laid no track | – |
| 4 | B4-02 | track end (412.35,168.425) | via (410.982,147.082) | XFFED210A6C30CBD7325F | B.Cu → via | FAILED | Walk around + Shove | 21.4 mm run across the jack columns; router laid no track | – |
| 4 | B4-03 | track end (291.125,135.0) | track end (398.2,96.95) | X3D7CF082942698C676AF | F.Cu → B.Cu | FAILED | Walk around + Shove | 113.6 mm run across the jack columns; router laid no track | – |
| 4 | B4-04 | J1204.T (PTH) | U8405.1 | X3F46AC77F9918D83949D | PTH → B.Cu | FAILED | Walk around + Shove | 44.3 mm run across the jack columns; router laid no track | – |
| 4 | B4-05 | J1103.T (PTH) | U8304.1 | X1995E4938E1D61389DBB | PTH → F.Cu | FAILED | Walk around + Shove | 28.9 mm run across the jack columns; router laid no track | – |
| 4 | B4-06 | J1810.T (PTH) | track end (411.025,152.213) | X028C2BA905DDCA5D2ADB | PTH → B.Cu | FAILED | Walk around + Shove | 58.2 mm run across the jack columns; router laid no track | – |
| 4 | B4-07 | J1208.T (PTH) | via (291.756,141.143) | XB802BB1AFD8AA50C92C0 | PTH → via | FAILED | Walk around + Shove | 41.9 mm run across the jack columns; router laid no track | – |
| 4 | B4-08 | track end (292.25,145.125) | track end (314.125,177.5) | XB6B3721B1D3C60F78457 | F.Cu → B.Cu | FAILED | Walk around + Shove | 39.1 mm run across the jack columns; router laid no track | – |
| 4 | B4-09 | track end (314.125,177.5) | U5204.16 | XB6B3721B1D3C60F78457 | B.Cu | FAILED | Walk around + Shove | U5204 pad 16: no via site next to the F-side QFN pad | – |
| 4 | B4-10 | track end (378.22,115.045) | track end (377.663,120.125) | X4EBFE8DC59067C5E9B97 | B.Cu → F.Cu | FAILED | Walk around + Shove | X4EBF pad escape boxed in | – |
| 4 | B4-11 | D1302.2 | track end (320.0,136.4) | XD2F0FF4101421C14744E | F.Cu → In6.Cu | FAILED | Walk around + Shove | 43.7 mm run across the jack columns; router laid no track | – |
| 4 | B4-12 | track end (311.875,122.562) | track end (321.025,149.27) | X2F5B823306974898D9F6 | F.Cu → B.Cu | FAILED | Walk around + Shove | 28.2 mm run across the jack columns; router laid no track | – |
| 4 | B4-13 | via (411.411,205.739) | track end (412.0,149.125) | X5B28C0D29FDDD6266AC1 | via → F.Cu | FAILED | Walk around + Shove | 56.6 mm run across the jack columns; router laid no track | – |
| 4 | B4-14 | J1602.T (PTH) | U4403.1 | XD14847F1A1881DEC0A65 | PTH → F.Cu | FAILED | Walk around + Shove | B path got close but no via site next to U4403 F-side QFN pad | – |
| 4 | B4-15 | J1102.T (PTH) | U8303.1 | XDBF357245A220030C0E4 | PTH → F.Cu | FAILED | Walk around + Shove | no via site next to U8303 QFN pad | – |
| 4 | B4-16 | track end (292.445,123.45) | U8302.16 | XCFB92733AF975AE666F0 | F.Cu → B.Cu | FAILED | Walk around + Shove | Shove reached U8302 pad 16 but ended on F.Cu with no via (unrouted 495→496); undone | – |
| 4 | B4-17 | track end (341.175,205.0) | track end (346.1,159.0) | XA0DEA185C6C238DDA7F2 | F.Cu → In6.Cu | FAILED | Walk around + Shove | 46.3 mm run across the jack columns; router laid no track | – |
| 4 | B4-18 | D1403.1 | via (347.025,95.45) | X1A82EE5942868BF9A96A | F.Cu → via | FAILED | Walk around + Shove | D1403 pad escape boxed in | – |
| 4 | B4-19 | D1403.1 | track end (336.0,137.9) | X1A82EE5942868BF9A96A | F.Cu → B.Cu | FAILED | Walk around + Shove | D1403 pad escape boxed in | – |
| 4 | B4-20 | U5202.15 | R5205.1 | X096EB2BB6C4582126081 | F.Cu | FAILED | Walk around + Shove | U5202 pad 15 escape boxed in | – |
| 5 | E001 | U8402.15 | R8405.1 | X1797BCAB44E8DAA4DE00 | F.Cu | FAILED | Walk around + Shove | U8402 QFN pad 15 escape (retry of batch 1 edge 2) | – |
| 5 | E002 | via (289.0,96.85) | D1102.2 | X20E951D88768ADB0E6E8 | via → F.Cu | ROUTED | Walk around | – | 0 |
| 5 | E003 | via (303.625,184.22) | U5203.15 | X42AB31B056A587431435 | via → B.Cu | ROUTED | Shove | – | 0 |
| 5 | E004 | track end (291.8,97.5) | D1102.1 | X69513A592205C9BBD9D1 | B.Cu → F.Cu | FAILED | Walk around + Shove | shove left an incomplete F-side stub; aborted | – |
| 5 | E005 | track end (349.4,96.2) | U4204.15 | XC447C3CD1E6E6C42C636 | In6.Cu → F.Cu | FAILED | Walk around + Shove | In6 track to U4204 pad 15: no route | – |
| 5 | E006 | U8403.15 | via (325.305,103.75) | X53BC41BA1A885E119B5E | F.Cu → via | ROUTED | Shove | two existing vias shoved | 0 |
| 5 | E007 | track end (398.75,114.5) | U4503.15 | X5C5796C8494F0AF25303 | B.Cu → F.Cu | FAILED | Walk around + Shove | U4503 pad 15 escape: no route | – |
| 5 | E008 | track end (328.475,146.075) | U8406.15 | X10DAB70D94A40175C4B0 | F.Cu | FAILED | Walk around + Shove | QFN pad 15 boxed in by pins 14/16 and AGND pour | – |
| 5 | E009 | track end (357.608,99.6) | track end (360.913,93.875) | XB890CF12B3417893A29A | B.Cu → F.Cu | FAILED | Walk around + Shove | F↔B track pair needs a via; no site | – |
| 5 | E010 | track end (365.5,163.7) | U7302.16 | XF03FD2ECA87430194DA9 | In2.Cu → B.Cu | FAILED | Walk around + Shove | In2 track to B pad: route search empty | – |
| 5 | E011 | track end (331.1,113.4) | D4107.1 | X6F832E65EA6B0A348C1F | B.Cu → F.Cu | FAILED | Walk around + Shove | stops at D4107 pad 1 with no via placed | – |
| 5 | E012 | track end (326.95,105.875) | U8403.16 | X5B649BA93422930DBFBB | F.Cu | FAILED | Walk around + Shove | U8403 pad 16 escape now occupied by E006 route | – |
| 5 | E013 | U4547.14 | track end (397.7,102.975) | XC2169AD9F73DF79633F1 | B.Cu | FAILED | Walk around + Shove | U4547 pad 14 B-to-B: failed both modes | – |
| 5 | E014 | U4403.15 | track end (376.6,121.6) | X794726368E92449E614D | F.Cu → In3.Cu | FAILED | Walk around + Shove | U4403 pad 15 to In3 track: no route | – |
| 5 | E015 | U4246.3 | track end (348.688,93.625) | X45525B9822C0268DD26A | B.Cu | FAILED | Walk around + Shove | U4246 pad 3: no route | – |
| 5 | E016 | U4404.15 | track end (372.15,99.5) | XAD553017BF8DE394516A | F.Cu → B.Cu | FAILED | Walk around + Shove | same net as E020; pad 15 escape blocked; aborted | – |
| 5 | E017 | track end (338.15,99.5) | U4204.16 | XCB13198F04996FF2B4BF | B.Cu → F.Cu | FAILED | Walk around + Shove | pad 16 at the same blocked spot as E016 | – |
| 5 | E018 | track end (372.1,157.1) | U7403.16 | XA722A4EC7F452FB17AC1 | In6.Cu → F.Cu | FAILED | Walk around + Shove | U7403 pad 16: aborted | – |
| 5 | E019 | U4104.16 | track end (317.0,97.4) | XAC410865A5DE0E116C3E | B.Cu → In3.Cu | FAILED | Walk around + Shove | U4104 pad 16 to In3: one quick attempt failed | – |
| 5 | E020 | track end (376.925,92.125) | U4404.15 | XAD553017BF8DE394516A | B.Cu → F.Cu | FAILED | Walk around + Shove | same net as E016; aborted | – |
| 6 | E021 | track end (368.0,122.0) | U4402.16 | X6646C674480F88E2960E | B.Cu | FAILED | not recorded | SOIC/QFN pad boxed in by neighbours | – |
| 6 | E022 | track end (405.3,145.0) | U7603.15 | XBDB95A30BA3F4BFD31BC | F.Cu | FAILED | not recorded | U7603 pad 15 escape blocked | – |
| 6 | E023 | track end (291.995,159.74) | via (286.25,152.75) | XE3E6E571CABACACF1B49 | B.Cu → via | ROUTED | not recorded | own segment later nudged 0.3 mm for clearance | 0 |
| 6 | E024 | via (339.077,106.802) | U4246.3 | X45525B9822C0268DD26A | via → B.Cu | FAILED | not recorded | same U4246 pad 3 that failed in E015 | – |
| 6 | E025 | track end (295.387,136.875) | U8314.3 | X6EA77A73C015875EACFB | F.Cu → B.Cu | FAILED | not recorded | SOIC/QFN pad boxed in by neighbours | – |
| 6 | E026 | U7509.5 | track end (396.9,198.6) | X8C35A836AF988046FF6E | B.Cu → F.Cu | FAILED | not recorded | SOIC/QFN pad boxed in by neighbours | – |
| 6 | E027 | track end (328.43,198.683) | U7109.5 | XB84D06156CC830BD8E3A | F.Cu → B.Cu | FAILED | not recorded | SOIC/QFN pad boxed in by neighbours | – |
| 6 | E028 | U7506.3 | track end (397.688,208.125) | X4FA43652D078D3E238FF | F.Cu | FAILED | not recorded | SOIC/QFN pad boxed in by neighbours | – |
| 6 | E029 | U7309.5 | track end (362.9,198.2) | X73B2519EBEC246C65607 | B.Cu → F.Cu | SKIPPED | – | same pad-escape pattern as E026/E027, just failed | – |
| 6 | E030 | via (380.25,168.15) | D1608.1 | XD530EC22A6F9A77BF12E | via → F.Cu | ROUTED | not recorded | – | 0 |
| 6 | E031 | D7103.2 | track end (316.7,180.4) | X91032BFFF8B0DB27166D | F.Cu → In2.Cu | FAILED | not recorded | SOIC/QFN pad boxed in by neighbours | – |
| 6 | E032 | U5213.5 | via (298.27,167.36) | XB1B3A0103F218310D268 | B.Cu → via | ROUTED | not recorded | – | 0 |
| 6 | E033 | U4246.2 | U4247.12 | X498DE6D8563260D00A21 | B.Cu | ROUTED | not recorded (shove moved an AGND via) | shoved AGND via later dragged clear (hole_to_hole) | 0 |
| 6 | E034 | U4446.2 | U4447.12 | XA485A04AF81D21F345C4 | B.Cu | ROUTED | not recorded | mirror of E033, 34 mm offset | 0 |
| 6 | E035 | track end (385.012,113.112) | U4446.5 | X7C6C3D961AB885E85EB8 | B.Cu | FAILED | not recorded | SOIC/QFN pad boxed in by neighbours | – |
| 6 | E036 | R7212.1 | track end (336.8,171.9) | XD94F3F2DA99605B7F202 | F.Cu → In6.Cu | FAILED | not recorded | gave up | – |
| 6 | E037 | via (372.15,108.53) | U4402.16 | X6646C674480F88E2960E | via → B.Cu | SKIPPED | – | same pad as E021, just failed | – |
| 6 | E038 | track end (346.7,180.2) | D1409.1 | X45A1C764D9DFB856929B | F.Cu | FAILED | not recorded | SOIC/QFN pad boxed in by neighbours | – |
| 6 | E039 | via (367.25,158.805) | U7403.15 | XF9382071EF8A10195FF4 | via → F.Cu | SKIPPED | – | QFN pad 15 next to pad 16 boxed in by E018 | – |
| 6 | E040 | D1409.2 | via (342.757,178.468) | XFA0270EBB537DA86D487 | F.Cu → via | FAILED | not recorded | SOIC/QFN pad boxed in by neighbours | – |
| 7 | E041 | track end (406.8,152.5) | U7603.16 | X0A18D4F4E7E6341EF9E0 | In6.Cu → F.Cu | FAILED | not recorded | transcript leaned toward skipping (pad 15 neighbour failed in E022); report lists it failed | – |
| 7 | E042 | U8317.14 | track end (292.7,114.3) | X0257BF44A829B219FC24 | B.Cu → In3.Cu | FAILED | not recorded | transcript unclear whether attempted; report lists it failed | – |
| 7 | E043 | via (308.125,108.1) | via (321.1,108.35) | X74C0381D4DE8DB6939B8 | via | FAILED | not recorded | pad boxed in or too dense to hand-route | – |
| 7 | E044 | D7108.2 | U7109.7 | X6B33772BC30314E16C07 | F.Cu → B.Cu | FAILED | not recorded | transcript says skipped; report lists it failed | – |
| 7 | E045 | D1509.2 | track end (357.4,176.1) | X4073DE4FA8B41F2B0330 | F.Cu → In3.Cu | SKIPPED | – | D1509 pad boxed in, same as neighbour | – |
| 7 | E046 | track end (409.88,112.945) | via (399.966,124.241) | X3718C406F3878E7AC0C7 | B.Cu → via | FAILED | not recorded | pad boxed in or too dense to hand-route | – |
| 7 | E047 | D1509.1 | via (373.2,191.2) | X9581FB93738EE6116E52 | F.Cu → via | FAILED | not recorded | pad boxed in or too dense to hand-route | – |
| 7 | E048 | track end (361.65,97.375) | U4302.15 | XABA9DBBD58A63AED3DD4 | B.Cu | FAILED | not recorded | pad boxed in or too dense to hand-route | – |
| 7 | E049 | via (340.713,162.362) | track end (343.725,177.5) | XFA0270EBB537DA86D487 | via → F.Cu | FAILED | not recorded | pad boxed in or too dense to hand-route | – |
| 7 | E050 | track end (312.387,172.35) | R7112.2 | X2BEAEDDC7F43DF21AC61 | F.Cu → B.Cu | ROUTED | not recorded | – | 1 |
| 7 | E051 | via (326.195,105.875) | R8418.1 | X5B649BA93422930DBFBB | via → F.Cu | FAILED | not recorded | pad boxed in or too dense to hand-route | – |
| 7 | E052 | track end (289.5,114.65) | track end (297.0,100.65) | X5979BA38AAA684147397 | B.Cu | FAILED | not recorded | pad boxed in or too dense to hand-route | – |
| 7 | E053 | U7203.15 | track end (321.125,162.675) | XADC79908442DCAE9C382 | B.Cu | SKIPPED | – | repeats a pad escape that had just failed | – |
| 7 | E054 | J1703.T (PTH) | U4504.1 | X3465EF35289769A01E0F | PTH → F.Cu | FAILED | not recorded | pad boxed in or too dense to hand-route | – |
| 7 | E055 | U4104.1 | J1303.T (PTH) | X24772BC467D72B9C9233 | B.Cu → PTH | FAILED | not recorded | pad boxed in or too dense to hand-route | – |
| 7 | E056 | track end (400.65,183.0) | U7506.3 | X4FA43652D078D3E238FF | B.Cu → F.Cu | SKIPPED | – | repeats a pad escape that had just failed | – |
| 7 | E057 | U4102.16 | track end (333.3,105.0) | X974D2BDA639993C1EA2D | B.Cu → In2.Cu | SKIPPED | – | U4102 QFN pin 16 pattern | – |
| 7 | E058 | U4447.14 | track end (378.975,92.5) | XAA208719A889AE7B7380 | B.Cu | ROUTED | not recorded | own segment later nudged 0.25 mm for clearance | 0 |
| 7 | E059 | R4608.2 | track end (411.125,116.562) | X6DE4B8CAB49CAEF04282 | F.Cu → B.Cu | FAILED | not recorded | transcript says skipped/untested; report lists it failed | – |
| 7 | E060 | via (366.25,129.75) | U4447.3 | X862B85B7365A480D1EC4 | via → B.Cu | FAILED | not recorded | pad boxed in or too dense to hand-route | – |
| 8 | E061 | track end (307.65,91.0) | R8438.1 | X93E0C7A3D557814C9868 | F.Cu | FAILED | not recorded | ~20 mm edge through dense QFN/SOIC columns, or pad boxed in | – |
| 8 | E062 | via (377.619,141.381) | U7403.15 | XF9382071EF8A10195FF4 | via → F.Cu | SKIPPED | – | QFN pad 15 pattern | – |
| 8 | E063 | R4608.1 | track end (409.88,113.595) | X2863A5F108C23B7AE967 | F.Cu → B.Cu | FAILED | not recorded | ~20 mm edge through dense QFN/SOIC columns, or pad boxed in | – |
| 8 | E064 | J1702.T (PTH) | U4503.1 | XD204E90DA7A75792A8FA | PTH → F.Cu | FAILED | not recorded | ~20 mm edge through dense QFN/SOIC columns, or pad boxed in | – |
| 8 | E065 | J1402.T (PTH) | U4203.1 | X94EC1B58A2514A69E3E2 | PTH → F.Cu | ROUTED | not recorded | – | 0 |
| 8 | E066 | J1302.T (PTH) | U4103.1 | XBAA482587D8B41681BC9 | PTH → F.Cu | FAILED | not recorded | ~20 mm edge through dense QFN/SOIC columns, or pad boxed in | – |
| 8 | E067 | track end (394.005,129.12) | J1803.T (PTH) | X336517393BDCD70FFEC2 | F.Cu → PTH | FAILED | not recorded | long dense-area edge; aborted | – |
| 8 | E068 | track end (290.3,174.75) | via (307.65,165.025) | X2E83B144A00B7355FEC6 | F.Cu → via | FAILED | not recorded | layer switch left no via and no route | – |
| 8 | E069 | track end (343.4,180.2) | U7209.7 | X2012F931B51EE3FD487B | F.Cu → B.Cu | FAILED | not recorded | ~20 mm edge through dense QFN/SOIC columns, or pad boxed in | – |
| 8 | E070 | via (323.775,133.175) | via (320.475,153.05) | X94FAB4314EC47063EA90 | via | FAILED | not recorded | ~20 mm edge through dense QFN/SOIC columns, or pad boxed in | – |
| 8 | E071 | track end (295.125,148.85) | via (302.97,167.36) | XF000B7BEC700117F17B0 | F.Cu → via | FAILED | not recorded | ~20 mm edge through dense QFN/SOIC columns, or pad boxed in | – |
| 8 | E072 | track end (318.8,94.9) | U4103.15 | X7EED8E562556FA5AC693 | In6.Cu → F.Cu | SKIPPED | – | QFN pad 15 pattern | – |
| 8 | E073 | U8417.3 | track end (315.725,125.725) | XCAC4B4296175F52A9D9E | B.Cu | FAILED | not recorded | ~20 mm edge through dense QFN/SOIC columns, or pad boxed in | – |
| 8 | E074 | track end (394.913,93.875) | track end (395.22,115.045) | X6D1BF2E8278B7A928806 | F.Cu → B.Cu | FAILED | not recorded | transcript says skipped; report lists it failed | – |
| 8 | E075 | track end (362.1,169.975) | D1509.1 | X9581FB93738EE6116E52 | F.Cu | FAILED | not recorded | ~20 mm edge through dense QFN/SOIC columns, or pad boxed in | – |
| 8 | E076 | via (297.0,99.85) | D1101.2 | X5979BA38AAA684147397 | via → F.Cu | FAILED | not recorded | ~20 mm edge through dense QFN/SOIC columns, or pad boxed in | – |
| 8 | E077 | track end (407.625,98.9) | track end (409.575,120.75) | X21CFD26DCF739FC63810 | B.Cu → F.Cu | ROUTED | not recorded | – | 1 |
| 8 | E078 | R7112.2 | via (327.78,197.595) | X2BEAEDDC7F43DF21AC61 | B.Cu → via | FAILED | not recorded | ~20 mm edge through dense QFN/SOIC columns, or pad boxed in | – |
| 8 | E079 | J1108.T (PTH) | U5204.1 | X7CECDABD050C672FAF40 | PTH → B.Cu | FAILED | not recorded | ~20 mm edge through dense QFN/SOIC columns, or pad boxed in | – |
| 8 | E080 | track end (307.025,113.19) | track end (313.025,91.675) | XBBD59402DD97868CDFB7 | B.Cu → F.Cu | FAILED | not recorded | ~20 mm edge through dense QFN/SOIC columns, or pad boxed in | – |
| 9 | E081 | track end (314.075,181.0) | track end (293.3,173.0) | X33B0DDE222762C8DD7CC | B.Cu | FAILED | not recorded | 20–29 mm edge through dense QFN/SOIC columns | – |
| 9 | E082 | track end (378.0,154.7) | D1608.2 | XCD54A7C4BBFA6215E278 | In3.Cu → F.Cu | FAILED | not recorded | transcript says set aside (needs via to In3); report lists it failed | – |
| 9 | E083 | U8418.1 | via (323.775,133.175) | X94FAB4314EC47063EA90 | B.Cu → via | FAILED | not recorded | 20–29 mm edge through dense QFN/SOIC columns | – |
| 9 | E084 | track end (412.025,159.7) | via (409.613,183.4) | XC722B8EFCACB04BD7BB7 | B.Cu → via | FAILED | not recorded | 20–29 mm edge through dense QFN/SOIC columns | – |
| 9 | E085 | J1501.T (PTH) | track end (351.6,108.975) | X22AC9BD76097EF7D8CF0 | PTH → B.Cu | FAILED | not recorded | 20–29 mm edge through dense QFN/SOIC columns | – |
| 9 | E086 | J1708.T (PTH) | U7502.1 | XE1A2FB8E8181850B3420 | PTH → F.Cu | FAILED | not recorded | 20–29 mm edge through dense QFN/SOIC columns | – |
| 9 | E087 | U7502.16 | track end (400.65,184.5) | X7A9492149F6CE339B4E1 | F.Cu → B.Cu | SKIPPED | – | U7502 QFN pad 15/16 pattern | – |
| 9 | E088 | track end (412.5,132.625) | track end (404.7,108.075) | X065AE94D97815DB4B9C4 | F.Cu → B.Cu | FAILED | not recorded | 20–29 mm edge through dense QFN/SOIC columns | – |
| 9 | E089 | U8304.15 | track end (287.0,92.25) | X3D4F0A12587CE969721E | F.Cu → B.Cu | SKIPPED | – | U8304 QFN pad 15 pattern | – |
| 9 | E090 | J1202.T (PTH) | U8403.1 | X9317FC4CD3F615874A59 | PTH → F.Cu | SKIPPED | – | QFN pin 1 pattern (like E086) | – |
| 9 | E091 | via (308.09,109.49) | track end (308.9,82.9) | XDEB8884D6EB1167C263D | via → In6.Cu | ROUTED | Shove, on In6.Cu | shove moved an AGND via; dangling In2 stub repaired | 0 |
| 9 | E092 | track end (389.337,107.05) | via (406.375,128.0) | X4657783CC2A17D62A5CC | B.Cu → via | FAILED | not recorded | In2 has no viable path | – |
| 9 | E093 | U4604.16 | track end (367.5,118.3) | X578DFDE256A661BD115C | F.Cu → In3.Cu | SKIPPED | – | U4604 QFN pad pattern | – |
| 9 | E094 | track end (325.788,83.25) | track end (312.332,107.15) | X0D91859D96F823A8AC49 | B.Cu | FAILED | not recorded | 20–29 mm edge through dense QFN/SOIC columns | – |
| 9 | E095 | U7402.16 | track end (379.95,183.375) | X1115019C1072C7182731 | B.Cu → F.Cu | SKIPPED | – | QFN pad 15/16 pattern | – |
| 9 | E096 | track end (409.413,117.875) | track end (406.025,89.96) | X40173F1EFBEE533643DB | F.Cu → B.Cu | FAILED | not recorded | 20–29 mm edge through dense QFN/SOIC columns | – |
| 9 | E097 | track end (402.5,107.0) | via (410.495,134.5) | X2F13D2752E29C14C1184 | In3.Cu → via | FAILED | not recorded | 20–29 mm edge through dense QFN/SOIC columns | – |
| 9 | E098 | track end (307.175,107.0) | track end (324.075,83.625) | XB7D47A04B28561009D3D | F.Cu → B.Cu | FAILED | not recorded | same dense region as E094 | – |
| 9 | E099 | D4107.1 | via (326.75,79.0) | X6F832E65EA6B0A348C1F | F.Cu → via | SKIPPED | – | not attempted: 29 mm in the same dense column as E094/E098 | – |
| 9 | E100 | J1203.T (PTH) | U8404.1 | X709B2897E7BF763D05B2 | PTH → F.Cu | SKIPPED | – | QFN pin 1 pattern (like E086) | – |
| 10 | E101 | track end (411.488,126.5) | via (401.055,98.5) | XB2995A1838A42AAD6881 | F.Cu → via | FAILED | not recorded | 30 mm edge; failed | – |
| 10 | E108 | via (399.625,154.5) | via (408.1,123.95) | XEAE35C0E4B1AE2519A8C | via | FAILED | not recorded | via-to-via on In6; failed | – |

## Not tried

E102–E107 and E109–E198 (96 edges, 30–150 mm long) were never attempted. They cross the dense QFN/SOIC columns
between the jack rows; the run stopped because batches 8–9 routed 3 of 40 and long Shove routes damaged other nets.

## Sources

Per-edge results come from the routing session's own batch reports and checklist, cross-checked against its edge
lists (`b3.txt`, `b4.txt`, `b5list.txt` in that session's scratchpad) and the saved snapshots in this folder.
Board and DRC numbers in the summary are recomputed from the snapshot files.
