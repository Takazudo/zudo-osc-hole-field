"""DS-248 (d): regenerate the flat-link net allocation from the current board netlists.

For each front board F the nets to carry are the nets present on both F and the K candidate (rails and AGND excluded);
the JL-P pass-through links carry the nets present on both JL and P. Positions of nets that still cross on that board
stay; positions of nets that no longer cross on that board are freed; the SUB_SEL_A/B planning positions become
labelled spares; each newly crossing net takes a free position on one of its own board's links where the DS-62 order
(rule a8, links_gate.allocation_errors) still holds. A net with no such position is listed under no_free_position.
The link sites, sizes and geometry of link-gate.json are unchanged; this writes a separate allocation record.
Run from the repository root: python3 scripts/stack/geometry/link_net_allocation.py [--check]"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/stack/geometry'))
sys.path.insert(0, str(ROOT))
import links_gate as lg  # noqa: E402
import link_inputs  # noqa: E402
from scripts.schgen.project_boards import project, interface_family  # noqa: E402

GATE = 'design/stack/geometry/links/link-gate.json'
OUT = 'design/stack/geometry/links/link-net-allocation.json'
K_FILE = '.circuit-cache/mc04-k-replace/run2c/fixed/board/k-candidate.kicad_pcb'
FRONT = {'JL': 'boards/osc-jack-left/osc-jack-left.kicad_pcb', 'JR': 'boards/osc-jack-right/osc-jack-right.kicad_pcb',
         'P': 'boards/osc-control/osc-control-routed-draft.kicad_pcb', 'O1': 'boards/osc-octave-1/osc-octave-1.kicad_pcb',
         'O3': 'boards/osc-octave-3/osc-octave-3.kicad_pcb', 'O5': 'boards/osc-octave-5/osc-octave-5.kicad_pcb'}
RAILS = {'AGND', '+12V', '-12V', '+5V', '+12V_IN', '-12V_IN', '+5V_IN'}
SPARE = re.compile(r'SUB_SEL_[AB] \(planning\)$')


def sha(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def nets(path):
    return {n for n in re.findall(r'\(net "([^"]+)"\)', (ROOT / path).read_text()) if not n.startswith('unconnected-')}


# FA stage 1a (DS-350): the K nets are read from a tracked extract of K_FILE, pinned by that board's SHA-256.
K_NETS = 'design/stack/geometry/links/k-allocation-nets.json'


def k_nets():
    """(nets, sha256) of K_FILE as recorded in K_NETS."""
    doc = json.loads((ROOT / K_NETS).read_text())
    if doc.get('source', {}).get('path') != K_FILE:
        raise SystemExit(f'{K_NETS} is not an extract of {K_FILE}')
    return set(doc['nets']), doc['source']['sha256']


def write_k_nets(board):
    """Write K_NETS from a copy of K_FILE whose SHA-256 the caller has in hand."""
    doc = {'schema_version': 1, 'status': 'net names of the K allocation board (FA stage 1a, DS-350); unvalidated draft',
           'source': {'path': K_FILE, 'sha256': hashlib.sha256(Path(board).read_bytes()).hexdigest()},
           'nets': sorted({n for n in re.findall(r'\(net "([^"]+)"\)', Path(board).read_text()) if not n.startswith('unconnected-')})}
    (ROOT / K_NETS).write_text(json.dumps(doc, indent=1) + '\n')


def missing_inputs(root=None):
    return link_inputs.missing([GATE, K_NETS, *FRONT.values(), *link_inputs.LINKS_GATE_INPUTS], root or ROOT)


def main():
    if sys.argv[1:2] == ['--extract-k-nets']:
        return write_k_nets(sys.argv[2])
    missing = missing_inputs()
    if missing:
        raise SystemExit('link net allocation: missing input ' + ', '.join(missing)
                         + (f' ({K_NETS} is the tracked net extract of {K_FILE})' if K_NETS in missing else ''))
    check = sys.argv[1:] == ['--check']
    gate = json.loads((ROOT / GATE).read_text())
    k_path = K_FILE
    part, _sf, _si, _s2i, _fam, _inst, canon = project()
    for b in ('JL', 'JR', 'P', 'O1', 'O3', 'O5', 'K'):
        interface_family(b, part, canon)
    name = lambda t: canon.get(t, t)  # noqa: E731
    inp = lg.load_inputs()
    rules = inp['class_rules']['rules'] if isinstance(inp['class_rules'], dict) else inp['class_rules']
    kinds = lg.partition_kinds(inp['partition'])
    order = list(inp['gopts']['adapters']['order'])

    def cls(n):
        try:
            return lg.classify(n, kinds, rules)
        except ValueError:
            return 'UNCLASSIFIED'

    K, k_sha = k_nets()
    F = {b: nets(p) for b, p in FRONT.items()}
    target = {b: sorted(name(t) for t in (F[b] & K) - RAILS) for b in FRONT}
    target['JL-P'] = sorted(name(t) for t in (F['JL'] & F['P']) - RAILS - K)
    groups = {}
    for l in gate['links']:
        if not l.get('placed'):
            continue
        key = 'JL-P' if l['joint'] == 'JL-P via K' else l['front_board']
        groups.setdefault(key, []).append(l)
    out_links, boards, stop = [], {}, []
    for key in ('JL', 'JR', 'P', 'O1', 'O3', 'O5', 'JL-P'):
        T = set(target[key])
        ls = groups.get(key, [])
        if key == 'JL-P':      # each pass-through net uses one link on JL and one on P
            sides = {'JL': [l for l in ls if l['front_board'] == 'JL'], 'P': [l for l in ls if l['front_board'] == 'P']}
        else:
            sides = {key: ls}
        rep = {'target': len(T), 'kept': [], 'freed': [], 'added': [], 'spares': [], 'no_free_position': []}
        for side, sl in sides.items():
            pos = {l['id']: [dict(p) for p in l['positions']] for l in sl}
            held = set()
            for lid, ps in pos.items():
                for p in ps:
                    if p['kind'] != 'signal':
                        continue
                    if SPARE.search(p['net']):
                        rep['spares'].append({'link': lid, 'pos': p['pos'], 'label': 'spare: ' + p['net'].replace(' (planning)', '')})
                        ps[p['pos'] - 1] = {'pos': p['pos'], 'kind': 'spare', 'label': p['net'].replace(' (planning)', '')}
                    elif p['net'] in T:
                        rep['kept'].append(p['net']); held.add(p['net'])
                    else:
                        rep['freed'].append({'link': lid, 'pos': p['pos'], 'net': p['net']})
                        ps[p['pos'] - 1] = {'pos': p['pos'], 'kind': 'unused'}
            for n in sorted(T - held, key=lambda n: (cls(n), n)):
                c = cls(n)
                placed = False
                for lid in sorted(pos, key=lambda i: -sum(1 for p in pos[i] if p['kind'] == 'unused')):
                    ps = pos[lid]
                    for p in ps:
                        if p['kind'] != 'unused':
                            continue
                        trial = [dict(q) for q in ps]
                        trial[p['pos'] - 1] = {'pos': p['pos'], 'kind': 'signal', 'net': n, 'class': c, 'site': 'netlist'}
                        if c != 'UNCLASSIFIED' and not lg.allocation_errors(trial, adapter_order=order):
                            pos[lid] = trial
                            rep['added'].append({'link': lid, 'pos': p['pos'], 'net': n, 'class': c})
                            placed = True
                            break
                    if placed:
                        break
                if not placed:
                    rep['no_free_position'].append({'net': n, 'class': c, 'board': side})
                    stop.append(f'{n} ({c}) has no free position on the {side} links')
            for l in sl:
                ps = pos[l['id']]
                errs = lg.allocation_errors([p if p['kind'] != 'spare' else {'pos': p['pos'], 'kind': 'unused'} for p in ps], adapter_order=order)
                out_links.append({'id': l['id'], 'joint': l['joint'], 'front_board': l['front_board'], 'size': l['size'],
                                  'signals': sum(1 for p in ps if p['kind'] == 'signal'), 'positions': ps,
                                  'allocation_errors_a8': errs})
        rep['kept'] = len(rep['kept'])
        boards[key] = rep
    res = {
        'schema_version': 1,
        'status': 'DERIVED net allocation for the flat links from the current board netlists (DS-248 d); link sites and sizes from link-gate.json unchanged; unvalidated drafts; K pass-through nets for JL-P are not yet in K\'s schematic source (FH12 source task)',
        'provenance': {'generator': 'scripts/stack/geometry/link_net_allocation.py', 'input_sha256': {p: k_sha if p == k_path else sha(p) for p in [GATE, k_path, *FRONT.values()]},
                       'K_netlist': k_path, 'names': 'project_boards.net_token canon (board files store hashed tokens)'},
        'rules': {'carry': 'nets on both the front board and K, rails and AGND excluded; JL-P: nets on both JL and P and not on K',
                  'order': 'DS-62 with DS-77 to DS-79 (links_gate.allocation_errors rule a8); unused positions count as grounds',
                  'spares': 'SUB_SEL_A/B planning positions become labelled spares (DS-248 d)',
                  'stop': 'a net with no free position on its own board links (DS-248)'},
        'summary': {k: {'target': v['target'], 'kept': v['kept'], 'freed': len(v['freed']), 'added': len(v['added']), 'spares': len(v['spares']),
                        'no_free_position': len(v['no_free_position'])} for k, v in boards.items()},
        'stop': stop,
        'flags': {'unused_pin_nets_crossing': sorted({x['net'] for v in boards.values() for x in v['added'] if 'UNUSED' in x['net']}),
                  'note': 'an unused op-amp pin net present on both boards is carried as found; whether it should cross at all is a schematic question'},
        'nets_check': {'rule': 'every signal of a link is on its front board and on K (JL-P links: on JL and P, not on K, pending the K pass-through)',
                       'failing_links': sorted({l['id'] for l in out_links for p in l['positions'] if p['kind'] == 'signal'
                                                and not (p['net'] in target['JL-P'] if l['joint'] == 'JL-P via K' else p['net'] in target[l['front_board']])})},
        'links_with_allocation_errors': [l['id'] for l in out_links if l['allocation_errors_a8']],
        'boards': boards, 'links': out_links,
    }
    text = json.dumps(res, indent=1) + '\n'
    if check:
        if (ROOT / OUT).read_text() != text:
            raise SystemExit(f'drift: {OUT}')
        print('link net allocation current')
        return
    (ROOT / OUT).write_text(text)
    print(json.dumps(res['summary'], indent=1))
    print('STOP' if stop else 'no stop', len(stop))
    for s in stop[:40]:
        print(' ', s)
    print('allocation errors:', res['links_with_allocation_errors'])


if __name__ == '__main__':
    main()
