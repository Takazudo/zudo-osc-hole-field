"""FH12 source task, stage 3 (DS-285, DS-286): connectors on a copy of one candidate board. Runs in the pinned
KiCad oracle (scripts/kicad/run.sh python3), repository root.

- Every JST GH header (footprint JST_GH*) is removed; nothing else is removed, moved or re-netted.
- Each FH12 part of the variant netlist on this board is placed at its link site on B.Cu: the courtyard box of the
  re-site record (DS-269 record, else link-resite-run2e.json, else link-gate.json), with its cable entry toward the
  slot at the front end and back toward the slot on K; pad nets from the variant netlist.
- The joint placeholders are not in the board netlist and get nothing.
- Symbol fields of existing footprints that differ from the variant netlist are set to it (each listed); nothing
  else about them changes.
Board frame = panel frame + (100, 50) mm on every board.

Usage: place_s3.py BOARD_IN BOARD_OUT BOARD_KEY VARIANT_NETLIST LINK_GATE_VARIANT OUT.json [RESITE_DS269.json]
       place_s3.py --poses BOARD POSES.json PADS.json"""
import json
import math
import os
import re
import sys
import uuid
from pathlib import Path

import pcbnew

ROOT = Path(__file__).resolve().parents[4]
LIB = str(ROOT / 'footprints/kicad/zudo-osc-hole-field.pretty')
OFF = (100.0, 50.0)
MM = 1e6


def netlist(path):
    s = Path(path).read_text()
    comps = {}
    for m in re.finditer(r'\(comp\s+\(ref\s+"([^"]+)"\)\s+\(value\s+"([^"]*)"\)\s+\(footprint\s+"([^"]*)"\)', s):
        block = s[m.end():s.find('(libsource', m.end())]
        fields = {k: v for k, v in re.findall(r'\(field\s+\(name\s+"([^"]+)"\)\s*(?:"([^"]*)")?\s*\)', block)}
        comps[m[1]] = {'value': m[2], 'footprint': m[3], 'fields': fields}
    nodes = {}
    start = s.find('(nets')
    for chunk in re.split(r'\n\s*\(net\s*\n', s[start:])[1:]:
        name = re.search(r'\(name\s+"([^"]*)"\)', chunk)[1]
        for r, pin in re.findall(r'\(node\s+\(ref\s+"([^"]+)"\)\s+\(pin\s+"([^"]+)"\)', chunk):
            nodes.setdefault(r, {})[pin] = name
    return comps, nodes


def pose(fp):
    p = fp.GetPosition()
    return [round(p.x / MM, 6), round(p.y / MM, 6), round(fp.GetOrientationDegrees(), 6), fp.GetLayerName()]


def unit(d):
    return {'+x': (1, 0), '-x': (-1, 0), '+y': (0, 1), '-y': (0, -1)}[d]


def pads_xy(fp):
    return {p.GetNumber(): (p.GetPosition().x / MM, p.GetPosition().y / MM) for p in fp.Pads()}


def frame(fp):
    """Cable-entry unit vector and courtyard centre from the pads: metal tabs (local y +1.4) lie toward the entry,
    contacts (local y -1.85) toward the leads; the courtyard centre is at local y +0.3."""
    xy = pads_xy(fp)
    sig = [v for k, v in xy.items() if k.isdigit()]
    mp = [xy['MP1'], xy['MP2']]
    s = (sum(v[0] for v in sig) / len(sig), sum(v[1] for v in sig) / len(sig))
    m = ((mp[0][0] + mp[1][0]) / 2, (mp[0][1] + mp[1][1]) / 2)
    e = (m[0] - s[0], m[1] - s[1])
    n = math.hypot(*e)
    e = (e[0] / n, e[1] / n)
    return e, (m[0] - 1.1 * e[0], m[1] - 1.1 * e[1])


def fresh_uuids(fp, key, lid, end):
    """The copy of a library footprint keeps the library's UUIDs for itself and every child. Give the footprint and
    each field, pad, graphic and zone a name-based UUID from board, link, end and child index, so that each placed part
    is unique on the board and two runs give the same board."""
    items = [fp] + list(fp.GetFields()) + list(fp.Pads()) + list(fp.GraphicalItems()) + list(fp.Zones())
    for i, item in enumerate(items):
        item.SetUuid(pcbnew.KIID(str(uuid.uuid5(uuid.NAMESPACE_URL, f'zudo-osc-hole-field/fh12-stage3/{key}/{lid}/{end}/{i}'))))


def main(board_in, board_out, key, net_path, gate_path, out, resite=None):
    # new KIIDs come from a seeded generator, so that two runs give the same board (KiCad orders saved items by KIID)
    pcbnew.KIID.SeedGenerator(sum(key.encode()) + 285)
    # the library is read before the board: FootprintLoad fails once a board is loaded in this oracle
    proto = {f'Hirose_FH12-{n}S-0.5SH_Horizontal': pcbnew.FootprintLoad(LIB, f'Hirose_FH12-{n}S-0.5SH_Horizontal')
             for n in (8, 14, 26, 40)}
    board = pcbnew.LoadBoard(board_in)
    before = {fp.GetReference(): pose(fp) for fp in board.GetFootprints()}
    gh_fp = [fp for fp in board.GetFootprints() if fp.GetFPID().GetLibItemName().wx_str().startswith('JST_GH')]
    gh = sorted(fp.GetReference() for fp in gh_fp)
    gh_detail = sorted(({'ref': fp.GetReference(), 'footprint': fp.GetFPID().GetLibItemName().wx_str(),
                         'origin_field': fp.GetFieldText('FootprintOriginMm') if fp.HasField('FootprintOriginMm') else None,
                         'origin_panel': [round(fp.GetPosition().x / MM - OFF[0], 4), round(fp.GetPosition().y / MM - OFF[1], 4)]}
                        for fp in gh_fp), key=lambda d: d['ref'])
    comps, nodes = netlist(net_path)
    gate = {l['id']: l for l in json.loads(Path(gate_path).read_text())['links']}
    rec = {l['id']: l for l in json.loads((ROOT / 'design/stack/geometry/links/link-gate.json').read_text())['links']}
    rec.update({l['id']: l for l in json.loads((ROOT / 'scripts/stack/studies/mc04_k_replace/link-resite-run2e.json').read_text())['links']})
    src = {i: 'run2e' for i in rec if i in {l['id'] for l in json.loads((ROOT / 'scripts/stack/studies/mc04_k_replace/link-resite-run2e.json').read_text())['links']}}
    if resite:
        for l in json.loads(Path(resite).read_text())['links']:
            rec[l['id']] = l
            src[l['id']] = 'DS-269'
    placed, problems = [], []
    for lid, g in sorted(gate.items()):
        for end, ref in (('front', g['front_ref']), ('K', g['K_ref'])):
            if ref not in comps:
                continue
            board_key = 'K' if end == 'K' else g['front_board']
            if board_key != key:
                problems.append(f'{ref}: on the {key} netlist but its link end is on {board_key}')
                continue
            c = comps[ref]
            lib, name = c['footprint'].split(':')
            fp = pcbnew.FOOTPRINT(proto[name])
            fp.SetFPID(pcbnew.LIB_ID(lib, name))
            fp.SetReference(ref)
            fp.SetValue(c['value'])
            for k, v in c['fields'].items():
                if k != 'Footprint':
                    fp.SetField(k, v)
                    fp.GetField(k).SetVisible(False)
            fresh_uuids(fp, key, lid, end)
            board.Add(fp)
            fp.SetPosition(pcbnew.VECTOR2I(0, 0))
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
            entry = g['cable_entry'][end]
            want = unit(entry)
            for a in (0, 90, 180, 270):
                fp.SetOrientationDegrees(a)
                e, _ = frame(fp)
                if abs(e[0] - want[0]) < 1e-6 and abs(e[1] - want[1]) < 1e-6:
                    break
            else:
                problems.append(f'{ref}: no orientation gives cable entry {entry}')
                continue
            r = rec[lid]
            box = r['geometry']['front_connector' if end == 'front' else 'K_connector']
            cx, cy = (box[0] + box[2]) / 2 + OFF[0], (box[1] + box[3]) / 2 + OFF[1]
            _, ctr = frame(fp)
            fp.SetPosition(pcbnew.VECTOR2I(round((cx - ctr[0]) * MM), round((cy - ctr[1]) * MM)))
            for p in fp.Pads():
                net = nodes.get(ref, {}).get(p.GetNumber())
                if net is None:
                    continue
                ni = board.FindNet(net)
                if ni is None:
                    ni = pcbnew.NETINFO_ITEM(board, net)
                    board.Add(ni)
                p.SetNet(ni)
            if fp.GetLayerName() != 'B.Cu':
                problems.append(f'{ref}: not on B.Cu')
            xy = pads_xy(fp)
            placed.append({'ref': ref, 'link': lid, 'end': end, 'site_from': src.get(lid, 'link-gate'), 'cable_entry': entry,
                           'site_box_panel': box, 'pose': pose(fp),
                           'pad1_panel': [round(xy['1'][0] - OFF[0], 4), round(xy['1'][1] - OFF[1], 4)],
                           'nets_assigned': sum(1 for p in fp.Pads() if p.GetNetname())})
    # symbol fields of existing footprints follow the variant schematic (as KiCad's update from schematic does); the
    # variant paginates the interface sheets differently, so rail test points change their Block label only
    synced = []
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref in gh or ref in {p['ref'] for p in placed} or ref not in comps:
            continue
        for k, v in sorted(comps[ref]['fields'].items()):
            if k in ('Footprint', 'Datasheet', 'Description') or not fp.HasField(k) or fp.GetFieldText(k) == v:
                continue
            synced.append({'ref': ref, 'field': k, 'board': fp.GetFieldText(k), 'variant': v})
            fp.GetField(k).SetText(v)
    # removed last: in this oracle a board.Remove() leaves later pcbnew proxies untyped (Pads() becomes a SwigPyObject)
    for fp in list(board.GetFootprints()):
        if fp.GetReference() in gh:
            board.Remove(fp)
    missing = sorted(r for r in comps if re.fullmatch(r'J7\d{5}', r) and r not in {p['ref'] for p in placed})
    pcbnew.SaveBoard(board_out, board)
    res = {'board_key': key, 'board_in': board_in, 'footprints_before': len(before), 'gh_removed': gh, 'gh_removed_detail': gh_detail,
           'fh12_placed': placed, 'fh12_missing': missing, 'fields_synced': synced, 'problems': problems, 'poses_before': before}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(f'{key}: removed {len(gh)} GH, placed {len(placed)} FH12, fields synced {len(synced)}, problems {len(problems)}')


def poses(board_path, out, pads_out):
    """Footprint poses of a saved board, read in a fresh oracle process (s3_check compares them with poses_before), and
    the pads of every FH12 part: number, position and net (for the board-level pin check in s3_check)."""
    board = pcbnew.LoadBoard(board_path)
    fps = list(board.GetFootprints())
    Path(out).write_text(json.dumps({fp.GetReference(): pose(fp) for fp in fps}, indent=0, sort_keys=True) + '\n')
    pads = {fp.GetReference(): {p.GetNumber(): [round(p.GetPosition().x / MM, 6), round(p.GetPosition().y / MM, 6),
                                                p.GetNetname()] for p in fp.Pads()}
            for fp in fps if re.fullmatch(r'J7\d{5}', fp.GetReference())}
    Path(pads_out).write_text(json.dumps(pads, indent=0, sort_keys=True) + '\n')


if __name__ == '__main__':
    if sys.argv[1] == '--poses':
        poses(*sys.argv[2:5])
    else:
        main(*sys.argv[1:8])
    # skip interpreter teardown: after board.Remove() the oracle can crash while freeing the removed footprints
    sys.stdout.flush()
    os._exit(0)
