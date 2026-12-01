"""EL joint parts task, DS-301 (6): the CLT socket pad to its own NPTH, dimension by dimension against the retained
Samtec layout print, and the retained JLCPCB rigid PCB capability rows for NPTH to copper. Read only; no rule change.

Inputs are the retained files of the private resources repository, read with `git show` at a recorded commit (no
checkout change, no outward action): samtec/clt/clt-1xx-02-xx-d-recommended-pcb-layout-rev-j.pdf (SHA-256 55368daf...)
and distributor-captures/jlcpcb-web/zudo-led-block-a7-20261122/jlc-pcb-capabilities.html.gz (SHA-256 e968a533...).
Host python, repository root; pdftotext on the PATH.
Usage: clt_npth.py RESOURCES_REPO COMMIT OUT.json"""
import gzip
import hashlib
import html
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
PRINT = ('samtec/clt/clt-1xx-02-xx-d-recommended-pcb-layout-rev-j.pdf', '55368dafc562d29d1c0aaa02933cdeedc27fee0403cb53c40a9caecc1d05ab9f')
CAPTURE = ('distributor-captures/jlcpcb-web/zudo-led-block-a7-20261122/jlc-pcb-capabilities.html.gz',
           'e968a533fbf4aaadd2ac86f1db320a09eda3b1f86ed8fd20b95a42e81267a2bb')
FOOTPRINT = 'footprints/kicad/zudo-osc-hole-field.pretty/Samtec_CLT-104-02-xx-D-BE_2x04_P2.00mm_BottomEntry.kicad_mod'
ROWS = ['NPTH to Track', 'Via hole to Track', 'PTH to Track', 'NPTH pad annular ring', 'Hole Position Tolerance',
        'Inner layer via hole to copper clearance', 'Inner layer PTH pad hole to copper clearance', 'Pad to track clearance (1oz)']


def show(repo, commit, path):
    return subprocess.run(['git', '-C', repo, 'show', f'{commit}:{path}'], capture_output=True, check=True).stdout


def main(repo, commit, out):
    pdf, cap = show(repo, commit, PRINT[0]), show(repo, commit, CAPTURE[0])
    hashes = {PRINT[0]: hashlib.sha256(pdf).hexdigest(), CAPTURE[0]: hashlib.sha256(cap).hexdigest()}
    with tempfile.NamedTemporaryFile(suffix='.pdf') as f:
        f.write(pdf)
        f.flush()
        s1 = subprocess.run(['pdftotext', '-layout', '-f', '1', '-l', '1', f.name, '-'], capture_output=True, text=True).stdout
        s5 = subprocess.run(['pdftotext', '-layout', '-f', '5', '-l', '5', f.name, '-'], capture_output=True, text=True).stdout
    printed = {'sheet1_pad_width': '.035 0.89 (TYP)' in s1, 'sheet1_pad_length_1_91': '.075 1.91 (TYP)' in s1,
               'sheet1_outer_span_5_92': '.233 5.92' in s1, 'sheet1_ref_4_001': '.1575 4.001' in s1,
               'sheet5_pad_length_1_40': '.055±.001 1.40±0.03 (TYP)' in s5, 'sheet5_npth_0_86': '0.86' in s5 and '(NPTH)' in s5,
               'sheet5_hole_rows_2_000': '.0787 2.000' in s5, 'sheet5_same_as_fig1': 'SAME AS FIG 1, DIFFERENT AS SHOWN' in s5}
    # dimension by dimension (mm), all symmetric about the centreline
    outer_span, pad_len, pad_tol, hole_rows, hole_d, hole_tol_plus = 5.92, 1.40, 0.03, 2.000, 0.86, 0.05
    pad_centre = outer_span / 2 - pad_len / 2
    inner_edge = outer_span / 2 - pad_len
    hole_centre = hole_rows / 2
    gap_nom = inner_edge - hole_centre - hole_d / 2
    gap_min_print = (inner_edge - pad_tol) - hole_centre - (hole_d + hole_tol_plus) / 2
    fp = (ROOT / FOOTPRINT).read_text()
    pads = [(float(x), float(y), float(w), float(h)) for x, y, w, h in
            re.findall(r'\(pad "\d+" smd rect \(at ([\d.\-]+) ([\d.\-]+)\) \(size ([\d.]+) ([\d.]+)\)', fp)]
    npth = [(float(x), float(y), float(d)) for x, y, d in
            re.findall(r'\(pad "" np_thru_hole circle \(at ([\d.\-]+) ([\d.\-]+)\) \(size [\d.]+ [\d.]+\) \(drill ([\d.]+)\)', fp)]
    fp_gaps = sorted({round(abs(py) - ph / 2 - abs(hy) - d / 2, 4) for px, py, pw, ph in pads for hx, hy, d in npth
                      if abs(px - hx) < 1e-9 and py * hy > 0})
    # the alternative reading that keeps fig 1's 4.001 REF pad-centre spacing with the 1.40 pad
    alt_gap = (4.001 / 2 - pad_len / 2) - hole_centre - hole_d / 2
    text = gzip.decompress(cap).decode('utf-8', 'replace')
    text = re.sub(r'<script.*?</script>|<style.*?</style>', '', text, flags=re.S)
    lines = [ln.strip() for ln in html.unescape(re.sub(r'<[^>]+>', '\n', text)).splitlines() if ln.strip()]
    rows = {}
    for name in ROWS:
        for i, ln in enumerate(lines):
            if ln == name:
                rows[name] = lines[i + 1:i + 3]
                break
    res = {'test': 'DS-301 (6): CLT socket pad to its own NPTH; no rule change',
           'sources': {'resources_commit': commit, 'sha256': hashes,
                       'sha256_match_record': hashes[PRINT[0]] == PRINT[1] and hashes[CAPTURE[0]] == CAPTURE[1]},
           'printed_dimensions_found': printed,
           'dimensions_mm': {
               'outer_pad_edge_span': [outer_span, 'sheet 1 figure 1 .233 [5.92], carried to figure 5 ("same as fig 1, different as shown")'],
               'pad_length_across_row': [pad_len, 'sheet 5 figure 5 .055 +/- .001 [1.40 +/- 0.03] TYP'],
               'pad_width_along_row': [0.89, 'sheet 1 figure 1 .035 [0.89] TYP'],
               'pad_centre_from_centreline': [round(pad_centre, 4), 'DERIVED: 5.92/2 - 1.40/2'],
               'pad_inner_edge_from_centreline': [round(inner_edge, 4), 'DERIVED: 5.92/2 - 1.40'],
               'npth_row_spacing': [hole_rows, 'sheet 5 figure 5 .0787 [2.000]'],
               'npth_centre_from_centreline': [hole_centre, 'DERIVED: 2.000/2'],
               'npth_diameter': [hole_d, 'sheet 5 figure 5 dia .034 +.002/-.000 [0.86 +0.05/-0.00] (NPTH)'],
               'pad_edge_to_npth_edge_nominal': [round(gap_nom, 4), '1.56 - 1.00 - 0.43'],
               'pad_edge_to_npth_edge_at_print_tolerance': [round(gap_min_print, 4),
                                                            'pad length +0.03 (outer edge fixed), hole +0.05: 1.53 - 1.00 - 0.455'],
               'alternative_reading_4_001_ref_pad_centres': [round(alt_gap, 4),
                                                              'negative (pad over the hole), so the 5.92 outer-span reading is the one consistent with the figure']},
           'footprint': {'file': FOOTPRINT, 'pads': len(pads), 'npth': len(npth), 'pad_to_own_npth_edge_gaps_mm': fp_gaps,
                         'equals_print_nominal': fp_gaps == [round(gap_nom, 4)]},
           'fabricator_rows': {'capture': CAPTURE[0], 'rows': rows,
                               'npth_to_copper_minimum_mm': 0.2,
                               'npth_to_copper_basis': 'row "NPTH to Track" 0.2mm; row "NPTH pad annular ring" >= 0.45 mm '
                                                       '"to allow a 0.2 mm ring of copper to be removed around the hole"; '
                                                       'no row names NPTH to SMD pad',
                               'hole_position_tolerance': rows.get('Hole Position Tolerance'),
                               'pad_gap_meets_0_2': gap_nom >= 0.2},
           'board_rule': 'hole_clearance 0.25 mm on the EL board rules (DRC item kind hole_clearance)',
           'verdict': f'the 0.13 mm figure is confirmed against the print (nominal {gap_nom:.3f}, {gap_min_print:.3f} at the '
                      'print tolerances); it is under the retained fabricator NPTH-to-copper row of 0.2 mm and the 0.25 mm '
                      'board minimum; DS-301 (6) rules after the review; no rule or pad change here'}
    Path(out).write_text(json.dumps(res, indent=1, ensure_ascii=False) + '\n')
    print(res['verdict'], json.dumps(rows, ensure_ascii=False))


if __name__ == '__main__':
    main(*sys.argv[1:4])
