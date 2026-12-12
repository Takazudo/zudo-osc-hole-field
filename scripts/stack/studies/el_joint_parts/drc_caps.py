"""DS-303 (1): name the DRC counts that stop at the report cap, in the C and D result records, and state the CLT socket
pad-to-own-NPTH count by geometry beside the count the capped report lists.

KiCad's JSON DRC report lists at most 199 items of one type, and at most 499 for clearance and for unconnected items
(observed on these boards). A recorded count equal to its cap is a lower bound: a row that says "no new item" of that
type rests on the listed sample. Each record gets `drc_caps_DS303`; the EL records also get the socket pad count from the
footprint geometry of the cut EL copy (.circuit-cache/eljcut-osc-stage-optical). Host python, repository root.
Usage: drc_caps.py   (rewrites the four records in place; nothing else changes in them)"""
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CAP = 199
RECORDS = ['scripts/stack/studies/el_joint_parts/result-stage4.json',
           'scripts/stack/studies/el_joint_parts/result-ds301-cut.json',
           'scripts/stack/studies/el_joint_parts/result-ds301-clt-npth.json',
           'scripts/stack/studies/sub_toggle_variant/result-stage3.json']
EL_BOARD = '.circuit-cache/eljcut-osc-stage-optical/osc-stage-optical.kicad_pcb'
SOCKET = 'Samtec_CLT-104-02-xx-D-BE_2x04_P2.00mm_BottomEntry'
BOARD_HOLE_CLEARANCE = 0.25
LISTED_BY_REPORT = 28     # result-stage4.json el_hole_items_by_kind.hole_clearance, socket pad to its own NPTH


def cap_of(key):
    return 499 if key == 'clearance' or key.startswith('unconnected') else CAP


def is_count(v):
    return isinstance(v, int) and not isinstance(v, bool)


def capped(o, path=''):
    out = []
    if isinstance(o, dict):
        for k, v in o.items():
            p = f'{path}/{k}'
            if k == 'drc_caps_DS303':
                continue
            if is_count(v) and v == cap_of(k):
                out.append([p, v])
            elif isinstance(v, list) and len(v) == 2 and all(is_count(x) for x in v) and cap_of(k) in v:
                out.append([p, v])
            else:
                out += capped(v, p)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            out += capped(v, f'{path}[{i}]')
    return out


def socket_pairs():
    """Pad-to-own-NPTH edge gaps under the board hole clearance, footprint frame, every CLT socket on the cut EL copy."""
    text = (ROOT / EL_BOARD).read_text()
    starts = [m.start() for m in re.finditer(rf'\(footprint "[^"]*{SOCKET}"', text)]
    refs, pairs = [], 0
    for s in starts:
        depth, i = 0, s
        while True:
            c = text[i]
            depth += c == '('
            depth -= c == ')'
            i += 1
            if depth == 0:
                break
        fp = text[s:i]
        refs.append(re.search(r'\(property "Reference" "([^"]+)"', fp)[1])
        at = [tuple(map(float, re.search(r'\(at ([\d.\-]+) ([\d.\-]+)', b).group(1, 2))) + (float(sz[1]), float(sz[2]))
              for b in re.findall(r'\(pad "\d+" smd rect.*?\(size [\d.]+ [\d.]+\)', fp, flags=re.S)
              for sz in [re.search(r'\(size ([\d.]+) ([\d.]+)\)', b)]]
        holes = [tuple(map(float, re.search(r'\(at ([\d.\-]+) ([\d.\-]+)', b).group(1, 2))) + (float(re.search(r'\(drill ([\d.]+)', b)[1]),)
                 for b in re.findall(r'\(pad "" np_thru_hole circle.*?\(drill [\d.]+', fp, flags=re.S)]
        for px, py, w, h in at:
            for hx, hy, d in holes:
                if abs(px - hx) < 1e-6 and py * hy > 0:
                    gap = abs(py) - h / 2 - abs(hy) - d / 2
                    pairs += gap < BOARD_HOLE_CLEARANCE - 1e-9 and math.isfinite(gap)
    return sorted(refs), pairs


def main():
    refs, pairs = socket_pairs()
    socket = {'by_geometry': pairs, 'listed_by_capped_report': LISTED_BY_REPORT, 'sockets': refs,
              'basis': f'pad to its own NPTH edge under {BOARD_HOLE_CLEARANCE} mm on every {SOCKET} of {EL_BOARD}; '
                       'the hole_clearance type stops at 199, so the report lists 28 of them',
              'statement': f'the socket pad-to-own-NPTH count is {pairs} by geometry; {LISTED_BY_REPORT} are listed by the '
                           'capped report'}
    for r in RECORDS:
        p = ROOT / r
        rec = json.loads(p.read_text())
        rec.pop('drc_caps_DS303', None)
        rec['drc_caps_DS303'] = {
            'cap_rule': f'KiCad JSON DRC report: at most {CAP} items per type, 499 for clearance and for '
                        'unconnected items; a count equal to its cap is a lower bound, and a row that says no new item of '
                        'that type rests on the listed sample',
            'capped_counts': capped(rec)}
        if 'el_joint_parts' in r:
            rec['drc_caps_DS303']['socket_pad_to_own_npth'] = socket
        p.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + '\n')
        print(r, len(rec['drc_caps_DS303']['capped_counts']))
    print(socket['statement'])


if __name__ == '__main__':
    main()
