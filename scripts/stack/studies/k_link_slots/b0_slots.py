"""K link slots (DS-339 part B) step B0: the 62 slots of link-gate.json against the FH12 variant's K connectors.

Usage: b0_slots.py OUT.json   (repository root; host python)
Reads design/stack/geometry/links/link-gate.json (every link entry; the placed ones carry a slot) with the re-sites of
scripts/stack/studies/mc04_k_replace/link-resite-run2e.json (the geometry the run 2h candidate and the preview use), and
the K copies of the FH12 variant: eight-layer/boards/v8-osc-core and mount-agnd/boards/mnta-osc-core (no v8r2 K copy
exists; v8r2 revised JR and JL only), each checked against its hash list line. Per placed link: the slot rectangle and
size in the panel frame, its K connector rectangle, and per variant copy the FH12 footprint with LinkId = the link and
LinkEnd = K: reference, side, cable entry, courtyard box in the panel frame (KiCad - (100, 50)) and its largest corner
difference from the record's K connector rectangle. Match: same side (B.Cu), and every corner within 0.05 mm.
Also lists the link entries that are not placed and why. Unvalidated draft tooling.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'project/osc-hole-field/instrument-preview'))
from kicad_pcb import read_board, rot  # noqa: E402

V = Path('/mnt/project-files/osc-fh12-variant/')
COPIES = {'v8-osc-core': (V / 'eight-layer/boards/v8-osc-core/osc-core.kicad_pcb', V / 'eight-layer/eight-layer-boards.sha256', 'v8-osc-core/osc-core.kicad_pcb'),
          'mnta-osc-core': (V / 'mount-agnd/boards/mnta-osc-core/osc-core.kicad_pcb', V / 'mount-agnd/mount-agnd-boards.sha256', 'mnta-osc-core/osc-core.kicad_pcb')}
OFF = (100.0, 50.0)
TOL = 0.05


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def box(fp):
    b = fp.court or fp.fab or fp.padbox
    pts = [rot(x, y, fp.rot) for x in (b[0], b[2]) for y in (b[1], b[3])]
    return [round(min(p[0] for p in pts) + fp.x - OFF[0], 3), round(min(p[1] for p in pts) + fp.y - OFF[1], 3),
            round(max(p[0] for p in pts) + fp.x - OFF[0], 3), round(max(p[1] for p in pts) + fp.y - OFF[1], 3)]


def main(out):
    gate = json.loads((ROOT / 'design/stack/geometry/links/link-gate.json').read_text())
    resite = {l['id']: l['geometry'] for l in json.loads((ROOT / 'scripts/stack/studies/mc04_k_replace/link-resite-run2e.json').read_text())['links']}
    copies, k_fh12 = {}, {}
    for name, (p, lst, line) in COPIES.items():
        want = next(ln.split()[0] for ln in lst.read_text().splitlines() if ln.endswith('  ' + line))
        h = sha(p)
        copies[name] = {'path': str(p), 'sha256': h, 'hash_list': str(lst), 'equal_to_hash_list': h == want}
        b = read_board(p)
        k_fh12[name] = {fp.props.get('LinkId'): fp for fp in b.footprints
                        if 'FH12' in fp.lib and fp.props.get('LinkEnd') == 'K'}
        copies[name]['fh12_footprints'] = sum(1 for fp in b.footprints if 'FH12' in fp.lib)
        copies[name]['fh12_k_end'] = len(k_fh12[name])
    rows, mism = [], []
    for l in gate['links']:
        if not l['placed']:
            continue
        g = resite.get(l['id'], l['geometry'])
        s = g['slot']
        r = {'link': l['id'], 'joint': l['joint'], 'size': l['size'], 'resited_run2e': l['id'] in resite, 'slot': s,
             'slot_w_mm': round(s[2] - s[0], 3), 'slot_h_mm': round(s[3] - s[1], 3), 'K_connector': g['K_connector'], 'variants': {}}
        for name in COPIES:
            fp = k_fh12[name].get(l['id'])
            if fp is None:
                r['variants'][name] = {'found': False, 'match': False}
                continue
            bx = box(fp)
            d = max(abs(a - c) for a, c in zip(bx, g['K_connector']))
            ok = fp.side == 'B.Cu' and d <= TOL
            r['variants'][name] = {'found': True, 'ref': fp.props.get('Reference'), 'side': fp.side, 'cable_entry': fp.props.get('CableEntry'),
                                   'box': bx, 'max_corner_diff_mm': round(d, 4), 'match': ok}
        if not all(v['match'] for v in r['variants'].values()):
            mism.append(l['id'])
        rows.append(r)
    unplaced = [{'link': l['id'], 'joint': l['joint'], 'gone': l.get('gone'), 'placed_before_consolidation': l.get('placed_before_consolidation', False),
                 'riders_out': len(l.get('riders_out', []))} for l in gate['links'] if not l['placed']]
    res = {'status': 'UNVALIDATED DRAFT', 'rule': __doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(), 'copies': copies,
           'link_entries': len(gate['links']), 'placed': len(rows), 'not_placed': unplaced,
           'why_72_entries': (f"link-gate.json keeps every link the search created: {len(gate['links'])} entries, {len(rows)} placed. "
                              f"{sum(1 for u in unplaced if u['gone'] == 'dissolved (consolidation)')} were placed and then dissolved by the "
                              f"consolidation pass (links_before {gate['consolidation']['links_before']}, links_after {gate['consolidation']['links_after']}; "
                              'their signals rode out on other links), and '
                              f"{sum(1 for u in unplaced if u['gone'] == 'riders (way 1)')} were never placed because their signals went as riders "
                              "on other links ('riders (way 1)'). The summary block counts only the 62 placed links."),
           'all_match': not mism, 'mismatched_links': mism, 'slots': rows,
           'slot_sizes': sorted({(r['slot_w_mm'], r['slot_h_mm']) for r in rows})}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({'entries': res['link_entries'], 'placed': len(rows), 'copies': {k: (v['equal_to_hash_list'], v['fh12_k_end']) for k, v in copies.items()},
                      'mismatched': mism, 'sizes': res['slot_sizes']}))
    sys.exit(0 if not mism else 1)


if __name__ == '__main__':
    main(sys.argv[1])
