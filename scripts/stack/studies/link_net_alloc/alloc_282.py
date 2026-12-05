"""DS-282 (c) step 1, DS-248 (d): a candidate net allocation for the flat links from the current netlists, with no
change to any connector size, count or site. link-gate.json is read, not rewritten.

Netlists: the schematic netlists of JL, JR, P, K (osc-core), O1, O3 and O5 exported by the pinned oracle (kicad-cli sch
export netlist), names read through project_boards' canon. They are cross-checked against the pad nets of the board
files the links meet (JL, JR, P candidates and K run 2h); where a net ends must agree, or the run STOPs.
A net crosses joint F-K when it is on F and on K (rails and AGND excluded); it crosses JL-P via K when it is on JL and on
P and not on K. Positions:
  - a link-gate signal whose net still crosses its joint keeps its position;
  - a link-gate signal whose net no longer crosses becomes a labelled spare. Its label names where the net now ends: on K
    only, or on another front board whose own links already hold it (that position is named);
  - the SUB_SEL_A/B planning placeholders become labelled spares (DS-248 d);
  - a crossing net with no position takes a free position on its own board's links where the DS-62 order (rule a8)
    still holds, or the run STOPs.
JL-P nets are listed as K pass-through pairs: the position on the JL link, the position on the P link, and the distance
between the two K connector centres (re-site record DS-269 where it holds the link, otherwise link-gate.json).
Checks: each crossing net has exactly one position per joint and no position holds two nets; rule a8 gives no
diagnostic that link-gate.json does not already give for that link; the DA-03 c6 coupling ratio of every changed link
stays at or below 1.0; sizes, counts and sites equal link-gate.json and link-resite-run2e.json.
DS-284 revision (mode el-pass-through): the EL pass-through through P (DS-14, DS-17, DS-28, DS-39) is kept. The nets on
both EL (osc-stage-optical) and K keep their link-gate positions on the P links, marked "P pass-through, waiting for
source"; only the SUB_SEL placeholders become spares. Each EL pass-through net must hold exactly one P position.
Their class is "on K and on EL, carried through P": they are checked against the EL and K netlist ends and the
stack-candidate.json P-K-E1..E6 and EL-P-E1..E6 pin maps, not against P's own netlist (recheck N4).
Host python, repository root. Usage: alloc_282.py NETLIST_DIR K_PCB JL_PCB JR_PCB P_PCB RESITE_DS269.json OUT_DIR [ds282|el-pass-through]"""
import copy
import hashlib
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'scripts/stack/geometry'))
sys.path.insert(0, str(ROOT / 'scripts/stack/link_electrical'))
sys.path.insert(0, str(ROOT))
import links_gate as lg  # noqa: E402
import link_ratios as lr  # noqa: E402
import link_electrical as le  # noqa: E402
import ds62_table as d62  # noqa: E402
from scripts.schgen.project_boards import project, interface_family  # noqa: E402

GATE = 'design/stack/geometry/links/link-gate.json'
RESITE_RUN2E = 'scripts/stack/studies/mc04_k_replace/link-resite-run2e.json'
RAILS = {'AGND', '+12V', '-12V', '+5V', '+12V_IN', '-12V_IN', '+5V_IN'}
SPARE = re.compile(r'SUB_SEL_[AB] \(planning\)$')
FRONTS = ('JL', 'JR', 'P', 'O1', 'O3', 'O5')
STACK = 'design/stack/geometry/stack-candidate.json'
NET_RE = re.compile(r'\(net\s+\(code "\d+"\)\s+\(name "([^"]*)"\)')


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def centre(r):
    return ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)


def main(netdir, k_pcb, jl_pcb, jr_pcb, p_pcb, resite_ds269, out_dir, mode='ds282'):
    assert mode in ('ds282', 'el-pass-through'), mode
    netdir, out_dir = Path(netdir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    part, _sf, _si, _s2i, _fam, _inst, canon = project()
    for b in (*FRONTS, 'K'):
        interface_family(b, part, canon)

    def name(t):
        return canon.get(t, t)
    nl = (*FRONTS, 'K') + (('EL',) if mode == 'el-pass-through' else ())
    S = {b: {name(n) for n in NET_RE.findall((netdir / f'{b}.net').read_text())} for b in nl}
    PT = (S['EL'] & S['K']) - RAILS if mode == 'el-pass-through' else set()
    PT_LABEL = 'P pass-through (EL to K via P, DS-14), waiting for source'

    def pad_nets(pcb):
        txt = Path(pcb).read_text()
        out = set()
        for m in re.finditer(r'\(pad "[^"]*".*?\(net (?:\d+ )?"([^"]*)"\)', txt, re.S):
            out.add(name(m.group(1)))
        return out
    PCB = {'K': pad_nets(k_pcb), 'JL': pad_nets(jl_pcb), 'JR': pad_nets(jr_pcb), 'P': pad_nets(p_pcb)}
    target = {f: (S[f] & S['K']) - RAILS for f in FRONTS}
    target['JL-P'] = (S['JL'] & S['P']) - RAILS - S['K']
    cross_pcb = {f: (PCB[f] & PCB['K']) - RAILS for f in ('JL', 'JR', 'P')}
    cross_pcb['JL-P'] = (PCB['JL'] & PCB['P']) - RAILS - PCB['K']
    disagree = {k: sorted(target[k] ^ cross_pcb[k]) for k in cross_pcb if target[k] ^ cross_pcb[k]}
    stop = [f'netlists disagree on {k}: {v[:6]}' for k, v in disagree.items()]

    gate = json.loads((ROOT / GATE).read_text())
    r2e = {l['id']: l for l in json.loads((ROOT / RESITE_RUN2E).read_text())['links']}
    r269 = {l['id']: l for l in json.loads(Path(resite_ds269).read_text())['links']}
    inp = lg.load_inputs()
    order = list(inp['gopts']['adapters']['order'])
    rules = inp['class_rules']['rules'] if isinstance(inp['class_rules'], dict) else inp['class_rules']
    kinds = lg.partition_kinds(inp['partition'])
    placed = [l for l in gate['links'] if l.get('placed')]

    def key_of(l):
        return 'JL-P' if l['joint'] == 'JL-P via K' else l['front_board']
    held = {}
    for l in placed:
        for p in l['positions']:
            if p['kind'] == 'signal':
                held.setdefault((key_of(l), l['front_board'], p['net']), []).append((l['id'], p['pos']))

    def where(n):
        on = [f for f in (*FRONTS, *(('EL',) if 'EL' in S else ())) if n in S[f]]
        if not on:
            return 'ends on K only in the current netlists'
        hold = [f'{f} ({held[(f, f, n)][0][0]} position {held[(f, f, n)][0][1]})' for f in on if (f, f, n) in held]
        return 'ends on K and ' + ', '.join(on) + ('; carried on ' + ', '.join(hold) if hold else '')
    links, changes = [], []
    for l in placed:
        k = key_of(l)
        ps = []
        for p in l['positions']:
            q = dict(p)
            if p['kind'] == 'signal':
                if SPARE.search(p['net']):
                    q = {'pos': p['pos'], 'kind': 'spare', 'label': 'spare: ' + p['net'].replace(' (planning)', ''),
                         'reason': 'planning placeholder (DS-248 d)'}
                    changes.append({'link': l['id'], 'pos': p['pos'], 'was': p['net'], 'now': q['label'], 'reason': q['reason']})
                elif l['front_board'] == 'P' and l['joint'] == 'P-K' and p['net'] in PT:
                    q = dict(p, pass_through=PT_LABEL)
                    changes.append({'link': l['id'], 'pos': p['pos'], 'was': p['net'], 'now': p['net'] + ': ' + PT_LABEL,
                                    'reason': 'EL pass-through through P kept (DS-284); the net ' + where(p['net'])})
                elif p['net'] not in target[k]:
                    q = {'pos': p['pos'], 'kind': 'spare', 'label': 'spare: was ' + p['net'],
                         'reason': f"not on the current {l['front_board']} netlist; the net {where(p['net'])}"}
                    changes.append({'link': l['id'], 'pos': p['pos'], 'was': p['net'], 'now': q['label'], 'reason': q['reason']})
            ps.append(q)
        links.append({'id': l['id'], 'joint': l['joint'], 'front_board': l['front_board'], 'size': l['size'], 'circuits': l['circuits'],
                      'cable': l['cable'], 'cable_length_mm': l['cable_length_mm'], 'positions': ps})
    # crossing nets without a position: give a free position on their own board's links, or STOP
    added = []
    for k in sorted(target):
        sides = ('JL', 'P') if k == 'JL-P' else (k,)
        for side in sides:
            mine = [x for x in links if key_of(x) == k and x['front_board'] == side]
            have = {p['net'] for x in mine for p in x['positions'] if p['kind'] == 'signal'}
            for n in sorted(target[k] - have):
                try:
                    c = lg.classify(n, kinds, rules)
                except ValueError:
                    c = 'UNCLASSIFIED'
                ok = False
                for x in sorted(mine, key=lambda x: x['id']):
                    for p in x['positions']:
                        if p['kind'] not in ('unused', 'spare'):
                            continue
                        trial = [dict(q) for q in x['positions']]
                        trial[p['pos'] - 1] = {'pos': p['pos'], 'kind': 'signal', 'net': n, 'class': c, 'site': 'netlist'}
                        if c != 'UNCLASSIFIED' and not lg.allocation_errors(
                                [q if q['kind'] != 'spare' else {'pos': q['pos'], 'kind': 'unused'} for q in trial], adapter_order=order):
                            x['positions'] = trial
                            added.append({'link': x['id'], 'pos': p['pos'], 'net': n, 'class': c})
                            ok = True
                            break
                    if ok:
                        break
                if not ok:
                    stop.append(f'{n} ({c}) has no free position on the {side} links')
    # checks
    as_unused = lambda ps: [q if q['kind'] != 'spare' else {'pos': q['pos'], 'kind': 'unused'} for q in ps]  # noqa: E731
    gate_by = {l['id']: l for l in placed}
    a8 = {}
    for x in links:
        before = set(lg.allocation_errors(gate_by[x['id']]['positions'], adapter_order=order))
        after = set(lg.allocation_errors(as_unused(x['positions']), adapter_order=order))
        if before or after:
            a8[x['id']] = {'link_gate': sorted(before), 'candidate': sorted(after), 'new': sorted(after - before)}
    one_position = []
    for k in target:
        for side in (('JL', 'P') if k == 'JL-P' else (k,)):
            nets = [p['net'] for x in links if key_of(x) == k and x['front_board'] == side for p in x['positions'] if p['kind'] == 'signal']
            dup = sorted({n for n in nets if nets.count(n) > 1})
            extra = sorted(set(nets) - target[k] - (PT if side == 'P' and k == 'P' else set()))
            missing = sorted(target[k] - set(nets))
            one_position.append({'joint': k, 'side': side, 'crossing_nets': len(target[k]), 'positions_held': len(nets),
                                 'duplicates': dup, 'not_crossing': extra, 'missing': missing})
    if PT:
        nets = [p['net'] for x in links if x['front_board'] == 'P' and x['joint'] == 'P-K' for p in x['positions']
                if p['kind'] == 'signal' and p.get('pass_through')]
        one_position.append({'joint': 'EL via P', 'side': 'P', 'crossing_nets': len(PT), 'positions_held': len(nets),
                             'duplicates': sorted({n for n in nets if nets.count(n) > 1}), 'not_crossing': sorted(set(nets) - PT),
                             'missing': sorted(PT - set(nets))})
    through_p = None
    if PT:
        # class "on K and on EL, carried through P": checked against the netlist ends (EL and K) and the stack record's
        # P-K-E1..E6 and EL-P-E1..E6 pin maps, never against P's own netlist (recheck N4)
        pairs_sc = json.loads((ROOT / STACK).read_text())['candidate']['pairs']
        pm = {q['id']: [n for n in q['pin_map'] if n not in RAILS] for q in pairs_sc if re.fullmatch(r'(P-K|EL-P)-E[1-6]', q['id'])}
        held_pt = {p['net'] for x in links if x['front_board'] == 'P' and x['joint'] == 'P-K' for p in x['positions']
                   if p['kind'] == 'signal' and p.get('pass_through')}
        pk = {n for k, v in pm.items() if k.startswith('P-K') for n in v}
        elp = {n for k, v in pm.items() if k.startswith('EL-P') for n in v}
        through_p = {'class': 'on K and on EL, carried through P', 'reference': [STACK + ' pairs P-K-E1..E6 and EL-P-E1..E6', 'schematic netlists EL and K'],
                     'sites': len(pm), 'nets_on_EL_and_K_netlists': len(PT), 'nets_on_P_netlist': sorted(PT & S['P']),
                     'P_K_pin_map_nets': len(pk), 'EL_P_pin_map_nets': len(elp), 'positions_held_nets': len(held_pt),
                     'pin_map_P_K_equal_netlist': pk == PT, 'pin_map_EL_P_equal_netlist': elp == PT, 'held_equal_netlist': held_pt == PT,
                     'per_site': {k: {'pin_map_signals': v, 'all_on_EL_and_K': set(v) <= PT} for k, v in sorted(pm.items())}}
        if not (pk == PT == elp == held_pt and len(pm) == 12):
            stop.append('through-P class disagrees with the P-K-E / EL-P pin maps or the EL and K netlists')
    einp = le.load_inputs(ROOT / 'design/stack/link-electrical/inputs.json')
    base = d62.build(einp)['baseline']
    changed_ids = sorted({c['link'] for c in changes} | {a['link'] for a in added})
    ratios = {}
    for i in changed_ids:
        x = next(y for y in links if y['id'] == i)
        row = lr.link_row(einp, dict(x, positions=as_unused(x['positions']), grounds=0, unused=0), base)
        row0 = lr.link_row(einp, gate_by[i], base)
        ratios[i] = {'link_gate': row0['ratio'], 'candidate': row['ratio'], 'pass': row['ratio'] is None or row['ratio'] <= 1.0}
    sites = []
    for x in links:
        g = gate_by[x['id']]
        geo = (r2e.get(x['id']) or g)['geometry']
        sites.append({'id': x['id'], 'size': x['size'], 'size_equal_gate': x['size'] == g['size'] and x['circuits'] == g['circuits'],
                      'K_connector': geo['K_connector'], 'front_connector': geo['front_connector'],
                      'site_from': 'link-resite-run2e.json' if x['id'] in r2e else 'link-gate.json'})
    k_site = {}
    for x in links:
        rs = r269.get(x['id'])
        k_site[x['id']] = centre(((rs or gate_by[x['id']])['geometry'])['K_connector'])
    pairs = []
    jl_links = [x for x in links if key_of(x) == 'JL-P' and x['front_board'] == 'JL']
    p_links = [x for x in links if key_of(x) == 'JL-P' and x['front_board'] == 'P']
    for n in sorted(target['JL-P']):
        a = next((x['id'], p['pos']) for x in jl_links for p in x['positions'] if p['kind'] == 'signal' and p['net'] == n)
        b = next((x['id'], p['pos']) for x in p_links for p in x['positions'] if p['kind'] == 'signal' and p['net'] == n)
        pairs.append({'net': n, 'JL_link': a[0], 'JL_position': a[1], 'P_link': b[0], 'P_position': b[1],
                      'K_site_JL': [round(v, 3) for v in k_site[a[0]]], 'K_site_P': [round(v, 3) for v in k_site[b[0]]],
                      'K_site_distance_mm': round(math.dist(k_site[a[0]], k_site[b[0]]), 3),
                      'status': 'waiting for K pass-through source (FH12 source task)'})
    el_pt = [{'net': p['net'], 'link': x['id'], 'pos': p['pos'], 'status': PT_LABEL} for x in links for p in x['positions']
             if p['kind'] == 'signal' and p.get('pass_through')]
    res = {
        'schema_version': 1, 'decision': 'DS-282 (c) step 1, DS-248 (d)' + ('; revised under DS-284 (EL pass-through through P kept)' if PT else ''),
        'status': 'CANDIDATE net allocation; link-gate.json is not rewritten (that happens with the FH12 source task); sizes, counts '
                  'and sites unchanged; unvalidated drafts; limits ASSUMED; nothing adopted',
        'rule': __doc__.split('Host python')[0].strip(),
        'provenance': {'generator': 'scripts/stack/studies/link_net_alloc/alloc_282.py',
                       'link_gate_sha256': sha(ROOT / GATE), 'resite_run2e_sha256': sha(ROOT / RESITE_RUN2E),
                       'resite_ds269_sha256': sha(resite_ds269),
                       'netlists_sha256': {b: sha(netdir / f'{b}.net') for b in nl},
                       **({'stack_candidate_sha256': sha(ROOT / STACK)} if PT else {}),
                       'board_files_sha256': {'K': sha(k_pcb), 'JL': sha(jl_pcb), 'JR': sha(jr_pcb), 'P': sha(p_pcb)}},
        'stop': stop,
        'netlist_check': {'rule': 'crossing sets from the schematic netlists equal those from the pad nets of the board files',
                          'disagreements': disagree,
                          'board_file_nets_without_pads': {b: len({name(n) for n in re.findall(r'\(net (?:\d+ )?"([^"]+)"\)', Path(p).read_text())
                                                                   if not n.startswith('unconnected-')} - PCB[b])
                                                           for b, p in (('JL', jl_pcb), ('JR', jr_pcb), ('P', p_pcb))}},
        'summary': {'changed_positions': len(changes), 'spares': sum(1 for x in links for p in x['positions'] if p['kind'] == 'spare'),
                    'el_pass_through_positions': len(el_pt), 'added': len(added),
                    'crossing_nets': {k: len(v) for k, v in sorted(target.items())},
                    'links': len(links), 'sizes_equal_gate': all(s['size_equal_gate'] for s in sites),
                    'a8_new_diagnostics': sorted(i for i, v in a8.items() if v['new']),
                    'ratios_above_1': sorted(i for i, v in ratios.items() if not v['pass']),
                    'one_position_failures': [x for x in one_position if x['duplicates'] or x['not_crossing'] or x['missing']]},
        'changes': changes, 'added': added, 'one_position': one_position, 'a8': a8, 'ratios': ratios,
        'pass_through_pairs': pairs, **({'el_pass_through_via_P': el_pt, 'through_P_check': through_p} if PT else {}), 'sites': sites, 'links': links}
    (out_dir / 'link-net-allocation-candidate.json').write_text(json.dumps(res, indent=1) + '\n')
    g2 = copy.deepcopy(gate)
    by = {x['id']: x for x in links}
    for l in g2['links']:
        if l['id'] in by:
            l['positions'] = [q if q['kind'] != 'spare' else {'pos': q['pos'], 'kind': 'unused', 'label': q['label']} for q in by[l['id']]['positions']]
    (out_dir / 'link-gate-with-allocation.json').write_text(json.dumps(g2, indent=1) + '\n')
    print('STOP' if stop else 'no stop', stop[:10])
    print(json.dumps(res['summary'], indent=1))


if __name__ == '__main__':
    main(*sys.argv[1:9])
