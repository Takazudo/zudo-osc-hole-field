"""JR relief analysis (DS-314), measure 6: quote the fabricator rows that bear on a via size from the retained capture.
Host python; reads the capture archive (a file extracted from circuit-dev-resources at the pinned commit by the caller),
never writes it.

Usage: fab_rows.py CAPTURE.zip OUT.json
The archive must have the SHA-256 of its hash-list line, and its main page the SHA-256 recorded in the FH12 owner bundle.
The page's text is taken as the browser shows it (scripts and styles dropped, one line per table cell or block) and
each named row is quoted with the lines that follow it on the page. A row the page does not hold is stated as absent.
Unvalidated draft tooling.
"""
import hashlib
import html
import io
import json
import re
import sys
import zipfile
from pathlib import Path

REPO = 'circuit-dev-resources'
COMMIT = '17ed3589e2955ae5944c8549afa7de36f4c3b9b8'
DIR = 'distributor-captures/jlcpcb-web/zudo-osc-hole-field-pcb-capabilities-20261201'
ZIP = 'jlcpcb-pcb-capabilities-owner-browser-save-20261201.zip'
ZIP_SHA = 'abbf2c1e99547294cbdac0ddf2817495741b7e57c6fbfceff9310c5fa3521f55'
HASH_LIST_SHA = '75140a077a1bcefd7cd1b41036683cb5e2b15c16d6a0fd97179984bdc2ac6024'
MAIN = 'PCB Manufacturing & Assembly Capabilities - JLCPCB.html'
MAIN_SHA = 'dd1c1999962631f40303100913a76e5ce677448083b07609d5e471dafa8d6242'
# row label: lines quoted after it (as the page lays them out)
ROWS = [('Min. Via hole size/diameter', 8), ('Via Hole-to-Hole Spacing', 1), ('Average Hole Plating Thickness', 1),
        ('Hole Position Tolerance', 1), ('PTH annular ring', 7), ('Inner layer via hole to copper clearance', 1),
        ('Via hole to Track', 1), ('Min. track width and spacing (2 oz)', 3)]
ABSENT = [('a via annular-ring minimum', r'(?i)via.{0,20}annular|annular.{0,20}\bvia')]


def main(zip_p, out_p):
    raw = Path(zip_p).read_bytes()
    if hashlib.sha256(raw).hexdigest() != ZIP_SHA:
        raise SystemExit('STOP: capture archive differs from its hash line')
    z = zipfile.ZipFile(io.BytesIO(raw))
    page = z.read(MAIN)
    if hashlib.sha256(page).hexdigest() != MAIN_SHA:
        raise SystemExit('STOP: capture page differs from its recorded hash')
    t = page.decode('utf-8', errors='replace')
    t = re.sub(r'<script.*?</script>|<style.*?</style>', '', t, flags=re.S)
    t = re.sub(r'<(td|th|tr|p|li|div|h[1-6]|br)[^>]*>', '\n', t)
    t = html.unescape(re.sub(r'<[^>]+>', '', t))
    lines = [ln.strip() for ln in t.split('\n') if ln.strip()]
    rows = []
    for label, n in ROWS:
        idx = [i for i, ln in enumerate(lines) if ln == label]
        if not idx:
            rows.append({'row': label, 'present': False})
            continue
        i = idx[0]
        rows.append({'row': label, 'present': True, 'page_text_line': i, 'quote': lines[i + 1:i + 1 + n]})
    absent = [{'row': what, 'present': any(re.search(rx, ln) for ln in lines),
               'lines_naming_annular': [ln for ln in lines if 'annular' in ln.lower()]} for what, rx in ABSENT]
    out = {'source': {'repository': REPO, 'commit': COMMIT, 'path': f'{DIR}/{ZIP}', 'sha256': ZIP_SHA,
                      'hash_list': f'{DIR}/SHA256SUMS', 'hash_list_sha256': HASH_LIST_SHA, 'page': MAIN, 'page_sha256': MAIN_SHA,
                      'captured': '2026-12-01', 'status': 'owner browser save; planning basis (DS-310), not a fabricator review'},
           'text_rule': 'scripts and styles dropped; a line break at each table cell, row, paragraph, list item, block or heading; '
                        'tags removed; entities decoded; blank lines dropped',
           'rows': rows, 'absent_checks': absent}
    Path(out_p).write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n')
    print('rows', sum(r['present'] for r in rows), 'of', len(rows), 'absent checks', [(a['row'], a['present']) for a in absent])


if __name__ == '__main__':
    main(*sys.argv[1:3])
