"""Apply the candidate K poses to a copy of K under the pinned oracle (pcbnew), with no copper.

Usage (oracle): python3 apply_k.py BOARD POSES.json AREA_PLAN.json LINK_RESITE.json OUT.kicad_pcb
- removes every track, via and zone (Ruling 4) and the GH harness headers with their K-SERVICE holes (Ruling 3);
- replaces Edge.Cuts with the candidate outline (cut-out at the JL corner);
- moves K-SUP-1, sets each pose (flipping a part that changes face);
- draws the area plan, the reservations, the cut-out and the PD20 envelope on user layers for the pictures.
"""
import json
import sys

import pcbnew

TX, TY = 100.0, 50.0


def V(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))


def seg(board, layer, a, b, width=0.15):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(V(*a))
    s.SetEnd(V(*b))
    s.SetLayer(layer)
    s.SetWidth(pcbnew.FromMM(width))
    board.Add(s)


def rect(board, layer, r, width=0.2):
    x0, y0, x1, y1 = [v for v in r]
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    for a, b in zip(pts, pts[1:]):
        seg(board, layer, (a[0] + TX, a[1] + TY), (b[0] + TX, b[1] + TY), width)


def text(board, layer, xy, s, size=2.0, mirror=False):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetPosition(V(xy[0] + TX, xy[1] + TY))
    t.SetLayer(layer)
    t.SetTextSize(V(size, size))
    t.SetTextThickness(pcbnew.FromMM(size * 0.15))
    t.SetMirrored(mirror)
    board.Add(t)


COPPER_HEADS = ('(segment', '(via', '(arc', '(zone')


def strip_copper(path):
    # Ruling 4: all copper goes. pcbnew RemoveAll segfaults on this board, so the
    # saved file's top-level track/via/arc/zone s-expressions are dropped instead.
    text = open(path).read()
    out, i, n, depth, removed = [], 0, len(text), 0, {}
    start = 0
    while i < n:
        c = text[i]
        if c == '"':
            j = i + 1
            while text[j] != '"':
                j += 2 if text[j] == '\\' else 1
            i = j + 1
            continue
        if c == '(':
            if depth == 1:
                head = next((h for h in COPPER_HEADS if text.startswith(h, i) and text[i + len(h)] in ' \n\t('), None)
                if head:
                    k, d = i, 0
                    while True:
                        ch = text[k]
                        if ch == '"':
                            k += 1
                            while text[k] != '"':
                                k += 2 if text[k] == '\\' else 1
                        elif ch == '(':
                            d += 1
                        elif ch == ')':
                            d -= 1
                            if d == 0:
                                break
                        k += 1
                    ls = max(start, text.rfind('\n', start, i) + 1)
                    out.append(text[start:ls])
                    e = k + 1
                    if text[e:e + 1] == '\n':
                        e += 1
                    start = i = e
                    removed[head] = removed.get(head, 0) + 1
                    continue
            depth += 1
        elif c == ')':
            depth -= 1
        i += 1
    out.append(text[start:])
    open(path, 'w').write(''.join(out))
    return removed


UUID_NS = __import__('uuid').UUID('5b1f6a3e-6d2c-5e0a-9d61-2f0c8a4b7e11')   # fixed namespace for the items added here (DS-254)


def stable_uuids(board_path, out_path):
    """pcbnew gives every added item a random UUID; replace each UUID that the input board does not hold with uuid5 of a
    fixed namespace and the item's identity (its order among the added items and the lines that open it), so that a
    re-run writes the same file. UUIDs of the input board stay as they are; a collision stops the run."""
    import re
    import uuid
    pat = re.compile(r'\(uuid "([0-9a-fA-F-]{36})"\)')
    old = set(pat.findall(open(board_path).read()))
    lines = open(out_path).read().split('\n')
    seen, n = set(), 0
    for i, ln in enumerate(lines):
        m = pat.search(ln)
        if not m or m.group(1) in old:
            continue
        ctx = '\n'.join(x.strip() for x in lines[max(0, i - 3):i] if not pat.search(x))
        new = str(uuid.uuid5(UUID_NS, f'{n}|{ctx}'))
        if new in old or new in seen:
            raise SystemExit(f'STOP: derived UUID {new} collides')
        seen.add(new)
        lines[i] = ln[:m.start(1)] + new + ln[m.end(1):]
        n += 1
    open(out_path, 'w').write('\n'.join(lines))
    return n


def main(board_path, poses_path, plan_path, resite_path, out_path):
    board = pcbnew.LoadBoard(board_path)
    P = json.load(open(poses_path))
    plan = json.load(open(plan_path))
    resite = json.load(open(resite_path))
    refs = [fp.GetReference() for fp in board.GetFootprints()]
    print('step', 'edge = [d for d', flush=True)
    edge = [d for d in board.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
    for d in edge:
        board.RemoveNative(d)
    print('step', 'drop = set(', flush=True)
    drop = set(P['dropped_headers']) | set(P['dropped_service_holes'])
    removed = []
    for ref in refs:
        if ref in drop:
            board.RemoveNative(board.FindFootprintByReference(ref))
            removed.append(ref)
    print('step', "out = plan['outline'", flush=True)
    out = plan['outline'] + [plan['outline'][0]]
    for a, b in zip(out, out[1:]):
        seg(board, pcbnew.Edge_Cuts, (a[0] + TX, a[1] + TY), (b[0] + TX, b[1] + TY), 0.1)
    print('step', "ks = P['k_sup_1']", flush=True)
    ks = P['k_sup_1']
    moved = 0
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref == 'MH_K-SUP-1':
            fp.SetPosition(V(ks['new'][0] + TX, ks['new'][1] + TY))
            continue
        if ref not in P['poses']:
            continue
        x, y, a, back = P['poses'][ref]
        locked = fp.IsLocked()
        fp.SetLocked(False)
        if back != (fp.GetLayer() == pcbnew.B_Cu):
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
            # a flipped KiCad footprint at angle 0 holds its pads at (x, -y) of the front ones; the
            # placement model mirrors x instead, which is the same shape turned by 180 degrees
            a = (a + 180.0) % 360.0
        fp.SetOrientationDegrees(a)
        fp.SetPosition(V(x, y))
        fp.SetLocked(locked and ref not in {u['ref'] for u in P['unlocked']})
        moved += 1
    print('step', 'U1, U2, U3, U4', flush=True)
    U1, U2, U3, U4 = pcbnew.User_1, pcbnew.User_2, pcbnew.User_3, pcbnew.User_4
    # the cut-out, B20 and the PD20 envelope with leg bases (panel frame), on User.4
    rect(board, U4, plan['cut_out'], 0.3)
    b20 = plan['b20_to_panel']
    rect(board, U4, b20['B20_outline_panel'], 0.25)
    rect(board, U4, b20['envelope_with_leg_bases_panel'], 0.25)
    text(board, U4, tuple(b20.get('label_at', (30, 50))), b20.get('label', 'PD20 cut-out (B20 seen from its back)'), 3.0)
    text(board, U4, (b20['usb_opening_panel'][0] + 4, b20['usb_opening_panel'][1]), 'USB-C', 2.0)
    for n, key in (('J6', 'J6_origin_panel'), ('J7', 'J7_origin_panel')):
        text(board, U4, (b20[key][0] + 4, b20[key][1]), n, 2.0)
    # reservations on User.3
    for face in ('F', 'B'):
        for kind, rid, bb in plan['reservations'][face]:
            if kind.startswith('link') or kind.startswith('power') or kind.startswith('rail') or kind.startswith('fixing'):
                rect(board, U3, bb, 0.1)
    for e in resite['power_entry']:
        text(board, U3, ((e['rect'][0] + e['rect'][2]) / 2, (e['rect'][1] + e['rect'][3]) / 2), e['id'], 2.0)
    r = plan['rail_protection_reserve']['rect']
    text(board, U3, ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2), 'rail-protection reserve', 2.5)
    # area plan: User.1 front functions, User.2 rear functions; block rectangles thinner
    for fa in plan['functions']:
        if not fa.get('rect'):
            continue
        lay = U1 if fa['face'] == 'F' else U2
        rect(board, lay, fa['rect'], 0.35)
        text(board, lay, (fa['rect'][0] + 3, fa['rect'][1] + 2.5), fa['function'], 2.2, mirror=fa['face'] == 'B')
    for b in plan.get('block_rects', []):
        lay = U1 if b['face'] == 'F' else U2
        rect(board, lay, b['rect'], 0.08)
    board.Save(out_path)
    removed = strip_copper(out_path)
    print('copper removed', removed, flush=True)
    print('stable uuids', stable_uuids(board_path, out_path), flush=True)
    print(json.dumps({'removed': len(removed), 'posed': moved, 'tracks': len(board.GetTracks()), 'zones': board.GetAreaCount()}))


if __name__ == '__main__':
    main(*sys.argv[1:6])
