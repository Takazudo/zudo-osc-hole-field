"""DS-328: give the -12V In4.Cu and +12V In5.Cu plane zones of a converted board the generator's UUIDs.

Usage: python3 reidentify_planes.py BOARD_IN BOARD_OUT RECORD.json   (repository root; no oracle needed)
The board id comes from the zone names (pcbgen:<board>:pour:<name>:<layer>). For each of the two zones the UUID is set
to scripts.pcbgen.uuid_tools.stable_uuid(board, 'pour', '<name>:<layer>') and every occurrence of the old UUID in the
file is replaced; nothing else is written. A zone that already carries the generator UUID is left as it is. Refuses
(exit 1) when a zone is missing or not unique, when the new UUID already occurs in the file, or when the output
differs from the input anywhere but those UUID strings. Unvalidated draft tooling."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen.uuid_tools import UUID_RE, stable_uuid, top_level_spans  # noqa: E402

PLANES = ('-12V_plane:In4.Cu', '+12V_plane:In5.Cu')


def main(src, dst, rec):
    text = Path(src).read_text()
    zones = {}
    for a, b in top_level_spans(text):
        block = text[a:b]
        if block.startswith('(zone'):
            m = re.search(r'\(name "pcbgen:([^:"]+):pour:([^"]+)"\)', block)
            if m and m[2] in PLANES:
                if m[2] in zones:
                    raise SystemExit(f'STOP: {m[2]} is not unique')
                zones[m[2]] = (m[1], UUID_RE.search(block)[1])
    if set(zones) != set(PLANES):
        raise SystemExit(f'STOP: plane zones missing: {sorted(set(PLANES) - set(zones))}')
    boards = {v[0] for v in zones.values()}
    if len(boards) != 1:
        raise SystemExit(f'STOP: zone names name several boards {boards}')
    board = boards.pop()
    out, rows = text, []
    for name in PLANES:
        old = zones[name][1]; new = stable_uuid(board, 'pour', name)
        row = {'zone': f'pcbgen:{board}:pour:{name}', 'old_uuid': old, 'new_uuid': new, 'occurrences_replaced': 0}
        if old != new:
            if new in out:
                raise SystemExit(f'STOP: {new} already occurs in the board')
            row['occurrences_replaced'] = out.count(old)
            out = out.replace(old, new)
        rows.append(row)
    a, b = text.split('\n'), out.split('\n')
    changed = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
    olds = {r['old_uuid']: r['new_uuid'] for r in rows}
    if len(a) != len(b) or any(re.sub('|'.join(map(re.escape, olds)) or '^$', lambda m: olds[m[0]], a[i]) != b[i] for i in changed):
        raise SystemExit('STOP: the output differs beyond the two UUIDs')
    Path(dst).write_text(out)
    record = {'board': board, 'source': str(src), 'output': str(dst), 'zones': rows, 'lines_changed': len(changed),
              'changed_lines': [[i + 1, a[i].strip(), b[i].strip()] for i in changed]}
    Path(rec).write_text(json.dumps(record, indent=1) + '\n')
    print(json.dumps({'board': board, 'lines_changed': len(changed), 'zones': [[r['zone'], r['old_uuid'][:8], r['new_uuid'][:8]] for r in rows]}))


if __name__ == '__main__':
    main(*sys.argv[1:4])
