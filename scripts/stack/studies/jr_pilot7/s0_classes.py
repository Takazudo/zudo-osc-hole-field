"""JR pilot 7 stage 0 item 5: the copper classes of the common start. Host python.

Usage: s0_classes.py DUMP.json STAGE2_DIR PRO.kicad_pro OUT.json
STAGE2_DIR holds pilot 6's class 1 to 9 proposals and pilot 6b's swap proposal (prop-s-swap.json, with removed_uuids).
Kept: every item of classes 1 to 6 and 8. Free: the Default-class copper of classes 7 and 9 (not lifted by the swap pass)
and of the swap pass. The Rails and Ground copper of classes 7 and 9 and of the swap pass is not Default-class copper,
so it is not free; it is counted as kept (never changed). Writes STAGE2_DIR/prop-79-not-lifted.json (classes 7 and 9
copper the swap pass did not lift) and checks that every track and via of the board is in exactly one proposal.
Unvalidated draft tooling.
"""
import json
import sys
from collections import Counter
from pathlib import Path


def main(dump_p, s2, pro_p, out_p):
    s2 = Path(s2)
    d = json.loads(Path(dump_p).read_text())
    pro = json.loads(Path(pro_p).read_text())['net_settings']
    pat = {x['pattern']: x['netclass'] for x in pro.get('netclass_patterns') or []}
    ncls = lambda n: pat.get(n, 'Default')
    board = {t['uuid']: ('segment', t['net']) for t in d['tracks']} | {v['uuid']: ('via', v['net']) for v in d['vias']}
    swap = json.loads((s2 / 'prop-s-swap.json').read_text())
    gone = set(swap['removed_uuids'])
    rows79 = [r for f in ('prop-7-link.json', 'prop-9-rest.json') for r in json.loads((s2 / f).read_text())['copper'] if r['uuid'] not in gone]
    (s2 / 'prop-79-not-lifted.json').write_text(json.dumps({'status': 'classes 7 and 9 copper not lifted by the swap pass', 'copper': rows79}) + '\n')
    src = {}
    for f in sorted(s2.glob('prop-[1-6]-*.json')) + sorted(s2.glob('prop-8-*.json')):
        for r in json.loads(f.read_text())['copper']:
            src.setdefault(r['uuid'], []).append(('kept', f.name))
    for r in rows79:
        src.setdefault(r['uuid'], []).append(('free' if ncls(r['net']) == 'Default' else 'kept', 'prop-79-not-lifted.json'))
    for r in swap['copper']:
        src.setdefault(r['uuid'], []).append(('free' if ncls(r['net']) == 'Default' else 'kept', 'prop-s-swap.json'))
    multi = [u for u, v in src.items() if len(v) > 1]
    not_on_board = [u for u in src if u not in board]
    unclassed = [u for u in board if u not in src]
    by = Counter()
    for u, v in src.items():
        if u in board:
            by[(v[0][0], v[0][1], board[u][0], ncls(board[u][1]))] += 1
    tab = {}
    for (k, f, kind, c), n in sorted(by.items()):
        tab.setdefault(k, {}).setdefault(f, {}).setdefault(c, {})[kind] = n
    out = {'rule': __doc__.split('\n\n', 2)[1].strip(), 'board_sha256': d['board_sha256'], 'board_items': len(board),
           'kept_items': sum(1 for u, v in src.items() if u in board and v[0][0] == 'kept'),
           'free_items': sum(1 for u, v in src.items() if u in board and v[0][0] == 'free'),
           'by_class_proposal_net_class': tab, 'items_in_two_proposals': multi, 'proposal_items_not_on_board': not_on_board,
           'board_items_in_no_proposal': unclassed,
           'every_item_classed_once': not multi and not not_on_board and not unclassed}
    Path(out_p).write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps({k: out[k] for k in ('board_items', 'kept_items', 'free_items', 'every_item_classed_once')}),
          'multi', len(multi), 'not on board', len(not_on_board), 'unclassed', len(unclassed))
    return 0 if out['every_item_classed_once'] else 1


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:5]))
