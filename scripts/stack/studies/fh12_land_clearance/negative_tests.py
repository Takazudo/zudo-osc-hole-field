"""FH12 land clearance stage 2 (DS-287, brief Revision 2, DS-290, DS-291): one test item on a scratch copy of a stage 3 board.
Runs in the pinned KiCad oracle (scripts/kicad/run.sh python3), repository root. Reads SRC, writes OUT (a scratch copy;
the stage 3 copies are never written). Every test item is placed 0.20 mm from a land of FOOTPRINT; the record of what
was placed goes to OUT_JSON (track_019 alone is placed 0.19 mm away).

Tests (net classes: the test item is on AGND, class Ground 0.25 mm; the land is on a Default-class net):
  via            AGND through via 0.6/0.3, 0.20 mm beyond the land's outer end            (rule must not cover it)
  zone           AGND zone on the land's layer, filled to its outline, 0.20 mm beyond it   (rule must not cover it)
  track_outside  AGND track 0.20 mm wide whose centreline lies outside the courtyard, its
                 copper edge 0.20 mm beyond the land's outer end      (rule 2 covers it, DS-291 stated effect)
  track_019      as track_outside, copper edge 0.19 mm beyond the land's outer end        (still reported)
  two_fh12       a copy of FOOTPRINT (reference J799998) beside it, its pad 1 0.20 mm from
                 the last contact land of FOOTPRINT                                       (rule must not cover it)
  track_inside   AGND track 0.20 mm wide wholly inside the courtyard, 0.20 mm beyond the
                 land's inner end                                                         (rule 2 covers it)
  escape         a 0.30 mm track on a land's own axis from the land out through the
                 courtyard edge, the neighbour land on AGND 0.20 mm away                  (rule 2 covers it)
Usage: negative_tests.py SRC OUT OUT_JSON TEST FOOTPRINT [isolate]"""
import json
import os
import sys

import pcbnew

MM = 1e6
GAP = 0.20


def iu(v):
    return int(round(v * MM))


def bbox(o):
    b = o.GetBoundingBox()
    return [b.GetLeft() / MM, b.GetTop() / MM, b.GetRight() / MM, b.GetBottom() / MM]


def main(src, out, out_json, test, ref, isolate=''):
    board = pcbnew.LoadBoard(src)
    removed = []
    fp = board.FindFootprintByReference(ref)
    layer = fp.GetLayer()
    cy = fp.GetCourtyard(pcbnew.B_CrtYd if layer == pcbnew.B_Cu else pcbnew.F_CrtYd).BBox()
    cyb = [cy.GetLeft() / MM, cy.GetTop() / MM, cy.GetRight() / MM, cy.GetBottom() / MM]
    pads = {p.GetNumber(): p for p in fp.Pads()}
    nums = sorted(int(n) for n in pads if n.isdigit())
    agnd = board.FindNet('AGND')
    b1 = bbox(pads['1'])
    long_y = (b1[3] - b1[1]) > (b1[2] - b1[0])
    ax = 1 if long_y else 0
    # outer end: the land end nearer the courtyard edge on the long axis
    d_lo, d_hi = b1[ax] - cyb[ax], cyb[2 + ax] - b1[2 + ax]
    s = -1 if d_lo < d_hi else 1

    def pick(cond):
        for n in nums:
            if cond(n):
                return n
        raise SystemExit(f'no land fits test {test}')

    def cls(n):
        return pads[str(n)].GetNetClassName()
    rec = {'test': test, 'footprint': ref, 'courtyard': cyb, 'other_fh12_removed': len(removed)}
    if test == 'escape':
        n = pick(lambda n: cls(n) == 'Default' and str(n + 1) in pads and pads[str(n + 1)].GetNetname() == 'AGND')
    elif test == 'two_fh12':
        n = nums[-1]
    else:
        n = pick(lambda n: cls(n) == 'Default')
    land = pads[str(n)]
    lb = bbox(land)
    c = [(lb[0] + lb[2]) / 2, (lb[1] + lb[3]) / 2]
    outer = lb[2 + ax] if s > 0 else lb[ax]
    inner = lb[ax] if s > 0 else lb[2 + ax]

    def pt(along, lateral):
        return pcbnew.VECTOR2I(iu(lateral), iu(along)) if long_y else pcbnew.VECTOR2I(iu(along), iu(lateral))
    lat_c = c[1 - ax]
    rec.update({'land': n, 'land_net': land.GetNetname(), 'land_class': cls(n), 'land_bbox': lb,
                'outer_end': outer, 'courtyard_margin_mm': round(min(d_lo, d_hi), 4)})
    if test == 'via':
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pt(outer + s * (GAP + 0.3), lat_c))
        v.SetWidth(iu(0.6))
        v.SetDrill(iu(0.3))
        v.SetNet(agnd)
        board.Add(v)
        rec['item'] = {'kind': 'via', 'diameter': 0.6, 'centre_from_land_end_mm': GAP + 0.3}
    elif test == 'zone':
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(agnd)
        z.SetLocalClearance(0)   # the class clearance (Ground 0.25 mm) governs, not the 0.5 mm default of a new zone
        a0, a1 = outer + s * GAP, outer + s * (GAP + 1.0)
        poly = pcbnew.SHAPE_POLY_SET()
        poly.NewOutline()
        for along, lat in ((a0, lat_c - 0.15), (a1, lat_c - 0.15), (a1, lat_c + 0.15), (a0, lat_c + 0.15)):
            p = pt(along, lat)
            poly.Append(p.x, p.y)
        z.Outline().RemoveAllContours()
        z.Outline().Append(poly)
        z.SetFilledPolysList(layer, poly)
        z.SetIsFilled(True)
        z.SetNeedRefill(False)
        board.Add(z)
        rec['item'] = {'kind': 'zone', 'filled_to_outline': True, 'near_edge_from_land_end_mm': GAP}
    elif test in ('track_outside', 'track_inside', 'track_019'):
        t = pcbnew.PCB_TRACK(board)
        w = 0.20
        g = 0.19 if test == 'track_019' else GAP
        along = (outer + s * (g + w / 2)) if test != 'track_inside' else (inner - s * (g + w / 2))
        t.SetStart(pt(along, lat_c - 0.05))
        t.SetEnd(pt(along, lat_c + 0.05))
        t.SetWidth(iu(w))
        t.SetLayer(layer)
        t.SetNet(agnd)
        board.Add(t)
        edge = cyb[2 + ax] if s > 0 else cyb[ax]
        rec['item'] = {'kind': 'track', 'width': w, 'centreline_along': along,
                       'centreline_outside_courtyard_mm': round(s * (along - edge), 4),
                       'copper_from_land_mm': g}
    elif test == 'escape':
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(pt(c[ax], lat_c))
        edge = cyb[2 + ax] if s > 0 else cyb[ax]
        t.SetEnd(pt(edge + s * 1.0, lat_c))
        t.SetWidth(iu(0.30))
        t.SetLayer(layer)
        t.SetNet(land.GetNet())
        board.Add(t)
        rec['item'] = {'kind': 'track', 'width': 0.30, 'net': land.GetNetname(), 'neighbour': n + 1,
                       'neighbour_net': pads[str(n + 1)].GetNetname(), 'leaves_courtyard_by_mm': 1.0}
    elif test == 'two_fh12':
        # Duplicate() gives a separate footprint with its own fields and new UUIDs (the copy constructor shares the
        # reference field with the original)
        dup = fp.Duplicate(False).Cast()
        dup.SetReference('J799998')
        if fp.GetReference() != ref:
            raise SystemExit('the original reference changed')
        pitch = abs(bbox(pads[str(nums[1])])[1 - ax] - bbox(pads[str(nums[0])])[1 - ax])
        last = bbox(pads[str(nums[-1])])
        first = bbox(pads[str(nums[0])])
        span = last[1 - ax] - first[1 - ax]
        shift = span + (pitch if span > 0 else -pitch)
        d = pcbnew.VECTOR2I(iu(shift), 0) if long_y else pcbnew.VECTOR2I(0, iu(shift))
        dup.Move(d)
        board.Add(dup)
        rec['item'] = {'kind': 'footprint copy', 'reference': 'J799998', 'shift_mm': round(shift, 4),
                       'pair': [f'{ref} pad {nums[-1]}', 'J799998 pad 1'],
                       'nets': [pads[str(nums[-1])].GetNetname(), pads['1'].GetNetname()]}
    else:
        raise SystemExit(f'unknown test {test}')
    if isolate == 'isolate':
        # scratch only: the native report lists at most 499 items of a type, so the other FH12 footprints are taken
        # off (last, after the test item is placed) to keep the test item from being cut from the list
        for f in list(board.GetFootprints()):
            r = f.GetReference()
            if r not in (ref, 'J799998') and r.startswith('J7') and len(r) == 7:
                removed.append(r)
                board.Remove(f)
        rec['other_fh12_removed'] = len(removed)
    pcbnew.SaveBoard(out, board)
    with open(out_json, 'w') as f:
        json.dump(rec, f, indent=1, sort_keys=True)
    print(json.dumps(rec, sort_keys=True))


if __name__ == '__main__':
    main(*sys.argv[1:7])
    sys.stdout.flush()
    os._exit(0)
