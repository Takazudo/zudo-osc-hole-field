"""FH12 source brief Revision 2, stage 0 (read only): every GH harness in design/partition/partition.json with an end on
K, its signal nets, its K header reference, whether K run 2h holds that reference or any JST GH footprint, and
whether a link of the same front board (or, for EL, the P pass-through) in the allocation candidate carries each net.
Prints a Markdown summary and appendix table.
Host python, repository root. Usage: stage0_gh_on_k.py K_RUN2H.kicad_pcb ALLOCATION_CANDIDATE.json"""
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]


def main(k_pcb, alloc):
    p = json.loads((ROOT / 'design/partition/partition.json').read_text())
    conn = {c['id']: c for c in p['connectors']}
    k = Path(k_pcb).read_text()
    refs = set(re.findall(r'\(property "Reference" "([^"]+)"', k))
    gh_fp = sum(1 for f in re.findall(r'\(footprint "([^"]+)"', k) if 'GH' in f.upper() or 'JST' in f.upper())
    a = json.loads(Path(alloc).read_text())
    carried = collections.defaultdict(list)
    for x in a['links']:
        for q in x['positions']:
            if q['kind'] == 'signal':
                # an EL net rides the P links as the P pass-through; every other net rides a link of its own front board
                carried[('EL' if q.get('pass_through') else x['front_board'], q['net'])].append(f"{x['id']}.{q['pos']}")
    rows, fam = [], collections.Counter()
    uncarried = []
    for h in p['harnesses']:
        if 'K' not in h['boards']:
            continue
        other = next(b for b in h['boards'] if b != 'K')
        fam[other] += 1
        kh = next(conn[i] for i in h['header_ids'] if conn[i]['board'] == 'K')
        nets = [s['net'] for s in h['signals']]
        rails = sorted({n for n in kh['pin_map'].values() if n in ('+12V', '-12V', '+5V')})
        miss = [n for n in nets if not carried.get((other, n))]
        uncarried += [(h['id'], n) for n in miss]
        rows.append((h['id'], other, kh['pcb_reference'], kh['contacts'], nets, rails, kh['pcb_reference'] in refs, miss))
    print(f'harnesses with an end on K: {len(rows)} of {len(p["harnesses"])}; by other board: {dict(sorted(fam.items()))}')
    print(f'signal nets on them: {sum(len(r[4]) for r in rows)}; K header references present on K run 2h: '
          f'{sum(r[6] for r in rows)}; JST GH footprints on K run 2h: {gh_fp}')
    print(f'harness signal nets with no link position for that board in the allocation candidate: {len(uncarried)} {uncarried}')
    print()
    print('| Harness | Other board | K header | Contacts | Signal nets | Rails | On K run 2h |')
    print('| --- | --- | --- | --- | --- | --- | --- |')
    for i, o, ref, n, nets, rails, here, _ in rows:
        print(f"| {i} | {o} | {ref} | {n} | {', '.join(nets)} | {', '.join(rails) or 'none'} | {'yes' if here else 'no'} |")


if __name__ == '__main__':
    main(*sys.argv[1:3])
