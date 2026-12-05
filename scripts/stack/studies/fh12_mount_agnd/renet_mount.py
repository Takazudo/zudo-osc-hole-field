"""FH12 mounting pads to AGND (DS-304), stage 2: oracle tool (scripts/kicad/run.sh python3), repository root.

renet_mount.py BOARD_IN BOARD_OUT VARIANT_NETLIST OUT.json
  The MP1 and MP2 pads of every FH12 part (J7?????) take their net from the variant netlist, by a text edit of their
  pad net lines. No other pad, field or item is changed, nothing is moved, and zones are not refilled. Every other pad
  whose board net differs from the netlist is listed (expected none).
renet_mount.py --state BOARD OUT.json
  Exact connectivity state: the ratsnest unconnected count (not capped as the DRC report is), and for each FH12
  mounting pad its net and whether it shares a connected cluster with any other item (track, via, zone fill, pad).
renet_mount.py --refill BOARD_IN BOARD_OUT
  Every zone refilled (scratch copies only)."""
import json
import os
import re
import sys
from pathlib import Path

import pcbnew

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/fh12_variant'))
from place_s3 import netlist  # noqa: E402

FH12 = re.compile(r'J7\d{5}')
MOUNT = ('MP1', 'MP2')


def pad_nets(board):
    return {(fp.GetReference(), p.GetNumber(), i): p.GetNetname()
            for fp in board.GetFootprints() for i, p in enumerate(fp.Pads())}


def renet(board_in, board_out, net_path, out):
    """A text edit of the saved board: only the (net "...") line inside each MP1/MP2 pad of a J7????? footprint is
    rewritten (KiCad 10 boards name the net on the pad; there is no net table), so the new board differs from its base
    in those lines alone; a pcbnew save would also rewrite text defaults and item order. The oracle then loads both
    boards and compares every pad."""
    _, nodes = netlist(net_path)
    lines = Path(board_in).read_text().split('\n')
    ref, pad, changed, absent = None, None, [], []
    for i, ln in enumerate(lines):
        if ln.startswith('\t(footprint '):
            ref, pad = None, None
        m = re.match(r'^\t\t\(property "Reference" "([^"]*)"', ln)
        if m:
            ref = m[1]
        m = re.match(r'^\t\t\(pad "([^"]*)"', ln)
        if m:
            pad = m[1]
        if ln == '\t\t)':
            pad = None
        m = re.match(r'^(\t\t\t)\(net "([^"]*)"\)$', ln)
        if m and pad in MOUNT and ref and FH12.fullmatch(ref):
            want = nodes.get(ref, {}).get(pad)
            if want is None:
                absent.append(f'{ref}.{pad}')
            elif want != m[2]:
                changed.append({'ref': ref, 'pad': pad, 'from': m[2], 'to': want, 'line': i + 1})
                lines[i] = f'{m[1]}(net "{want}")'
    Path(board_out).write_text('\n'.join(lines))
    a, b = pcbnew.LoadBoard(board_in), pcbnew.LoadBoard(board_out)
    na, nb = pad_nets(a), pad_nets(b)
    moved = {(c['ref'], c['pad']) for c in changed}
    differ = sorted(f'{k[0]}.{k[1]}: {na.get(k)} -> {nb.get(k)}' for k in set(na) | set(nb)
                    if na.get(k) != nb.get(k) and (k[0], k[1]) not in moved)
    not_applied = sorted(f'{c["ref"]}.{c["pad"]}' for c in changed
                         if any(nb.get(k) != c['to'] for k in nb if (k[0], k[1]) == (c['ref'], c['pad'])))
    other = [{'ref': r, 'pad': p_, 'board': n, 'netlist': nodes[r][p_]} for (r, p_, _), n in sorted(nb.items())
             if nodes.get(r, {}).get(p_) is not None and nodes[r][p_] != n]
    res = {'board_in': board_in, 'netlist': net_path, 'method': 'text edit of the pad net lines; pcbnew load check',
           'mounting_pads_renetted': changed, 'nets_created': [],
           'mounting_pads_absent_from_netlist': absent, 'loaded_pads_differing_from_base_outside_the_edit': differ,
           'edit_not_seen_on_load': not_applied, 'other_pads_differing_from_netlist': other,
           'footprints': [len(a.GetFootprints()), len(b.GetFootprints())]}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(f'{board_out}: mounting pads re-netted {len(changed)}, absent {len(absent)}, other differing {len(other)}, '
          f'load differences outside the edit {len(differ)}')


def state(board_path, out):
    board = pcbnew.LoadBoard(board_path)
    conn = board.GetConnectivity()
    conn.RecalculateRatsnest()
    pads = {}
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if not FH12.fullmatch(ref):
            continue
        for p in fp.Pads():
            if p.GetNumber() in MOUNT:
                items = [i for i in conn.GetConnectedItems(p) if i.m_Uuid.AsString() != p.m_Uuid.AsString()]
                pads[f'{ref}.{p.GetNumber()}'] = {'net': p.GetNetname(), 'connected_items': len(items),
                                                  'connected_kinds': sorted({i.GetClass() for i in items})}
    res = {'board': board_path, 'unconnected': conn.GetUnconnectedCount(False), 'zones': len(board.Zones()),
           'mounting_pads': pads}
    Path(out).write_text(json.dumps(res, indent=1, sort_keys=True) + '\n')
    print(f'{board_path}: unconnected {res["unconnected"]}, mounting pads {len(pads)}')


def refill(board_in, board_out):
    board = pcbnew.LoadBoard(board_in)
    zones = board.Zones()
    pcbnew.ZONE_FILLER(board).Fill(zones)
    pcbnew.SaveBoard(board_out, board)
    print(f'{board_in}: {len(zones)} zones refilled')


if __name__ == '__main__':
    if sys.argv[1] == '--state':
        state(*sys.argv[2:4])
    elif sys.argv[1] == '--refill':
        refill(*sys.argv[2:4])
    else:
        renet(*sys.argv[1:5])
    sys.stdout.flush()
    os._exit(0)
