"""JR pilot 7 branch A, DS-333 (brief addendum 1): remove from an exported DSN the structure keep-out entries that
correspond to the board's neck-down areas, and only those.

Host python. An entry corresponds when it is a structure-level keep-out whose layer is one of a neck-down area's layers
and whose polygon equals that area's polygon (same vertex count, same cyclic vertex order in either direction, every
vertex within TOL_MM after the DSN transform x/1000, -y/1000; the DSN repeats the first vertex to close the ring).
Neck-down areas are the board's rule areas that disallow nothing (a_keepouts.py group allows_everything).
Expected: 176 entries removed (44 areas x 4 layers), 114 kept; any other count, or a neck-down area/layer with no
matching entry or with two, is a STOP (exit 1, DSN left unfiltered).
The unfiltered DSN is kept beside the filtered one as UNFILTERED; the record lists every removed entry (layer, area
UUID, DSN line) and both hashes.
Usage: a_dsnfilter.py INPUT.dsn BOARD.kicad_pcb UNFILTERED_COPY.dsn RECORD.json
Unvalidated draft tooling.
"""
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen.uuid_tools import top_level_spans  # noqa: E402

TOL_MM = 0.0015
EXPECTED_REMOVED, EXPECTED_KEPT = 176, 114
FLAGS = ('tracks', 'vias', 'pads', 'copperpour', 'footprints')
ENTRY_RE = re.compile(r'^    \((keepout|wire_keepout|via_keepout) "[^"]*" \(polygon (\S+) \S+', re.M)


def neckdown_areas(board_p):
    text = Path(board_p).read_text()
    out = []
    for a, b in top_level_spans(text):
        blk = text[a:b]
        if not blk.startswith('(zone') or '(keepout' not in blk:
            continue
        keep = re.search(r'\(keepout(.*?)\n\t\t\)', blk, re.S)[1]
        if any(re.search(r'\(' + f + r' not_allowed\)', keep) for f in FLAGS):
            continue
        lay = re.search(r'\(layers? ((?:"[^"]+"\s*)+)\)', blk)[1]
        pts = [(float(x), float(y)) for x, y in re.findall(r'\(xy ([-\d.]+) ([-\d.]+)\)', blk)]
        out.append({'uuid': re.search(r'\(uuid "([^"]+)"\)', blk)[1], 'name': (re.search(r'\(name "([^"]*)"\)', blk) or [None, ''])[1],
                    'layers': re.findall(r'"([^"]+)"', lay), 'points': pts})
    return out


def entry_end(text, start):
    depth = 0
    for i in range(start, len(text)):
        c = text[i]
        if c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
            if depth == 0:
                end = i + 1
                return end + 1 if text[end:end + 1] == '\n' else end
    raise ValueError('unbalanced DSN entry')


def ring_equal(p, q):
    if len(p) != len(q):
        return False
    n = len(p)
    close = lambda a, b: abs(a[0] - b[0]) <= TOL_MM and abs(a[1] - b[1]) <= TOL_MM  # noqa: E731
    for seq in (q, q[::-1]):
        for s in range(n):
            if all(close(p[i], seq[(i + s) % n]) for i in range(n)):
                return True
    return False


def main(dsn_p, board_p, unf_p, rec_p):
    dsn_p, unf_p = Path(dsn_p), Path(unf_p)
    raw = dsn_p.read_bytes()
    text = raw.decode()
    s0, s1 = text.index('(structure'), text.index('(placement')
    areas = neckdown_areas(board_p)
    entries = []
    for m in ENTRY_RE.finditer(text, s0, s1):
        a, b = m.start(), entry_end(text, m.start())
        body = text[a:b]
        nums = re.search(r'\(polygon \S+ \S+((?:\s+-?\d+(?:\.\d+)?)+)', body)[1].split()
        pts = [(float(nums[i]) / 1000, -float(nums[i + 1]) / 1000) for i in range(0, len(nums), 2)]
        if len(pts) > 1 and pts[0] == pts[-1]:
            pts = pts[:-1]
        entries.append({'kind': m[1], 'layer': m[2], 'start': a, 'end': b, 'points': pts, 'line': text.count('\n', 0, a) + 1})
    removed, hits = [], {}
    for e in entries:
        if e['kind'] != 'keepout':
            continue
        for ar in areas:
            if e['layer'] in ar['layers'] and ring_equal(e['points'], ar['points']):
                removed.append(e)
                hits.setdefault(ar['uuid'] + '|' + e['layer'], []).append(e['line'])
                e['area'] = ar['uuid']
                break
    kept = len(entries) - len(removed)
    missing = [ar['uuid'] + '|' + l for ar in areas for l in ar['layers'] if ar['uuid'] + '|' + l not in hits]
    doubled = {k: v for k, v in hits.items() if len(v) > 1}
    stop = len(removed) != EXPECTED_REMOVED or kept != EXPECTED_KEPT or bool(missing) or bool(doubled)
    rec = {'status': 'UNVALIDATED DRAFT', 'rule': __doc__.split('\n\n', 1)[0], 'tolerance_mm': TOL_MM,
           'board': str(board_p), 'neckdown_areas': len(areas), 'neckdown_area_layers': sum(len(a['layers']) for a in areas),
           'structure_entries': len(entries), 'removed': len(removed), 'kept': kept,
           'expected': {'removed': EXPECTED_REMOVED, 'kept': EXPECTED_KEPT},
           'area_layers_without_entry': missing, 'area_layers_with_two_entries': doubled, 'stop': stop,
           'unfiltered_dsn': str(unf_p), 'unfiltered_sha256': hashlib.sha256(raw).hexdigest(),
           'removed_entries': [{'line': e['line'], 'layer': e['layer'], 'area_uuid': e['area'],
                                'bbox': [min(p[0] for p in e['points']), min(p[1] for p in e['points']),
                                         max(p[0] for p in e['points']), max(p[1] for p in e['points'])]} for e in removed]}
    shutil.copyfile(dsn_p, unf_p)
    if not stop:
        out = text
        for e in sorted(removed, key=lambda e: e['start'], reverse=True):
            out = out[:e['start']] + out[e['end']:]
        dsn_p.write_text(out)
        rec['filtered_dsn'] = str(dsn_p)
        rec['filtered_sha256'] = hashlib.sha256(dsn_p.read_bytes()).hexdigest()
        rec['bytes_removed'] = len(raw) - len(out.encode())
    else:
        rec['filtered_dsn'] = None
    Path(rec_p).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps({k: rec[k] for k in ('neckdown_areas', 'structure_entries', 'removed', 'kept', 'stop')}))
    return 1 if stop else 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:5]))
