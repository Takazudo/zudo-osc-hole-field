"""JR pilot 2 stage 0 item 6 and the Method row: SMD pins, FH12 link contacts and native open edges (oracle).

Usage: python3 s0_counts.py OUT.json BOARD [BOARD ...]
Per board, with one rule: SMD pins are pads with the SMD attribute (all, and those on a net); an FH12 link contact
is a numbered land of an FH12 footprint whose net is neither AGND nor unconnected-*; native open edges come from
scripts/pcbgen/ratsnest.py inspect(). Also each footprint's schematic sheet file, for the region blocks.
Unvalidated draft tooling.
"""
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
import pcbnew  # noqa: E402
from scripts.pcbgen.ratsnest import inspect  # noqa: E402


def count(path):
    b = pcbnew.LoadBoard(path)
    smd, smd_net, fh = 0, 0, []
    sheets = {}
    for fp in b.GetFootprints():
        sheets[fp.GetReference()] = fp.GetSheetfile()
        is_fh12 = 'FH12' in fp.GetFPIDAsString()
        for p in fp.Pads():
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
                smd += 1
                smd_net += p.GetNetCode() > 0
            n = p.GetNetname()
            if is_fh12 and p.GetNumber().isdigit() and n and n != 'AGND' and not n.startswith('unconnected-'):
                fh.append({'ref': fp.GetReference(), 'land': int(p.GetNumber()), 'net': n})
    r = inspect(Path(path))
    return {'board': path, 'board_sha256': hashlib.sha256(Path(path).read_bytes()).hexdigest(), 'smd_pins': smd, 'smd_pins_on_a_net': smd_net,
            'fh12_link_contacts': len(fh), 'fh12_link_contacts_by_ref': {k: sum(x['ref'] == k for x in fh) for k in sorted({x['ref'] for x in fh})},
            'native_unconnected_edges': r['native_unconnected_edges'], 'native_open_net_count': r['native_open_net_count'],
            'footprint_sheets': dict(sorted(sheets.items()))}


def main(out, *boards):
    res = {'rule': __doc__.split('\n\n')[1].replace('\n', ' '), 'boards': [count(b) for b in boards]}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps([{k: v for k, v in x.items() if k not in ('footprint_sheets', 'fh12_link_contacts_by_ref')} for x in res['boards']]))


if __name__ == '__main__':
    main(*sys.argv[1:])
