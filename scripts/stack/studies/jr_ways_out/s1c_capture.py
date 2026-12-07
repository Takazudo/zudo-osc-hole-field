"""JR ways out (DS-342) stage 1c: option 3 (10 layers at 2 oz), what the fabricator capture states. Host python, desk only.

Usage: s1c_capture.py CAPTURE.zip OUT.json
CAPTURE.zip is the owner's save of the JLCPCB rigid PCB capabilities page (circuit-dev-resources
distributor-captures/jlcpcb-web/zudo-osc-hole-field-pcb-capabilities-20261201/, archive sha256 abbf2c1e...). The archive
and main page hashes are checked; the page text (scripts and styles removed, cells joined) is searched for each row label
and the row text up to the next label is quoted. Nothing else is read; no contact, no quote. Unvalidated draft tooling.
"""
import hashlib
import html
import json
import re
import sys
import zipfile
from pathlib import Path

ARCHIVE = 'abbf2c1e99547294cbdac0ddf2817495741b7e57c6fbfceff9310c5fa3521f55'
MAIN = 'PCB Manufacturing & Assembly Capabilities - JLCPCB.html'
MAIN_SHA = 'dd1c1999962631f40303100913a76e5ce677448083b07609d5e471dafa8d6242'
ROWS = [('layer count', 'Layer count', 'Controlled Impedance'),
        ('thickness', '| Thickness\n', 'Thickness Tolerance\n(Thickness≥1.0mm)'),
        ('thickness tolerance', 'Thickness Tolerance\n(Thickness≥1.0mm)', 'Thickness Tolerance\n(Thickness<1.0mm)'),
        ('outer copper', 'Finished Outer Layer Copper', 'Finished Inner Layer Copper'),
        ('inner copper', 'Finished Inner Layer Copper', 'Soldermask\n'),
        ('track and space at 2 oz', 'Min. track width and spacing (2 oz)', 'Min. track width and spacing (2.5 oz)'),
        ('drill', '| Drill Diameter', 'Hole size Tolerance'),
        ('via', 'Min. Via hole size/diameter', 'Min. Non-plated holes'),
        ('PTH annular ring', 'PTH annular ring', 'NPTH pad annular ring'),
        ('inner via hole to copper', 'Inner layer via hole to copper clearance', 'Inner layer PTH pad hole to copper clearance'),
        ('inner PTH hole to copper', 'Inner layer PTH pad hole to copper clearance', 'Pad to track clearance (1oz)'),
        ('soldermask bridge', 'Soldermask bridge', 'Plugged vias'),
        ('via in pad', 'JLCPCB Via-in-Pad Process', 'Solder mask dielectric constant'),
        ('HDI and buried vias', '| HDI', 'For more details, please refer to HDI PCB capabilities FAQ'),
        ('FAQ: layers and stack-up review', 'What is the maximum number of layers', 'Yes, JLCPCB offers impedance control'),
        ('FAQ: thickness', 'Board thickness is primarily determined', 'We recommend specifying the desired finished thickness')]
NOT_STATED = [
    'a 10-layer stack-up (core and prepreg thicknesses, copper per layer) and whether it is built at 1.6 mm with 2 oz outer and inner copper',
    'the smallest finished thickness offered for 10 layers, and for 10 layers with 2 oz inner copper',
    'the drill aspect ratio limit (hole size against board thickness), hence the smallest through via for a thicker 10-layer board',
    'whether the 2 oz track and space row (multilayer 0.15/0.15 mm) holds on inner layers at 2 oz',
    'the 10-layer price and lead time (a quote, not asked)',
    'whether the default via-in-pad fill (6 layers and above) applies to 0.6/0.3 mm vias at 2 oz and its assembly effect']


def main(zp, out_p):
    zb = Path(zp).read_bytes()
    assert hashlib.sha256(zb).hexdigest() == ARCHIVE, 'archive hash'
    with zipfile.ZipFile(zp) as z:
        raw = z.read(MAIN)
    assert hashlib.sha256(raw).hexdigest() == MAIN_SHA, 'main page hash'
    t = raw.decode('utf-8', 'ignore')
    t = re.sub(r'<script.*?</script>|<style.*?</style>', '', t, flags=re.S)
    t = re.sub(r'<(td|th)[^>]*>', ' | ', t)
    t = re.sub(r'</tr>|<br\s*/?>|</p>|</li>|</h\d>|</div>', '\n', t)
    t = html.unescape(re.sub(r'<[^>]+>', '', t))
    t = '\n'.join(l.strip() for l in t.splitlines() if l.strip())
    rows = {}
    for k, a, b in ROWS:
        i = t.find(a)
        j = t.find(b, i + len(a)) if i >= 0 else -1
        rows[k] = ' '.join(t[i:j].split()) if i >= 0 and j > i else None
    out = {'status': 'UNVALIDATED DRAFT', 'rule': __doc__, 'archive_sha256': ARCHIVE, 'main_html_sha256': MAIN_SHA,
           'nature': 'published fabricator capability page; a capability observation, not a quote, design review or acceptance',
           'rows': rows, 'missing_rows': [k for k, v in rows.items() if not v], 'not_stated_owner_questions': NOT_STATED}
    Path(out_p).write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n')
    for k, v in rows.items():
        print(k, '::', (v or 'MISSING')[:230])
    sys.exit(1 if out['missing_rows'] else 0)


if __name__ == '__main__':
    main(*sys.argv[1:3])
