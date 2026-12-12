"""JR ways out (DS-343, brief Addendum 1) stage 3, step 1 plan: what the scratch board loses and what each FH12 land
carries. Host python, desk only.

Usage: s3m_plan.py OUT_PLAN.json   (repository root)
Inputs: s1a-census.json (set S3: its instances and the locked panel hardware that stays), s1d-ties.json (the 75 ties,
their board nets, and every link position after the move, the added 40-way link included) and the C4 trial's stage 0
record (the board net of every present link land).
Removed parts: every footprint whose schematic sheet file names an S3 instance, except the locked hardware and the FH12
connectors (generator sheet files: <block>_<INSTANCE>_JR.kicad_sch). Land nets: a signal position takes its net (a tie's
board net, or the present link net it keeps); a ground or unused position takes AGND (DS-77). The added connector takes
the reference J702001 (the next in the J70xx01 series of the seven links) and the link name JR-K-JR-L08.
The plan's own checks: 357 parts removed, 63 locked parts kept, every tie net on exactly one land, every land of the
present links that held a freed link net now AGND or a tie. Unvalidated draft tooling.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
T = ROOT / '.circuit-cache/jr-relief-cap/trial/D/jr-L2'
NEW_REF, NEW_LINK = 'J702001', 'JR-K-JR-L08'


def main(out_p):
    s1a = json.loads((HERE / 's1a-census.json').read_text())
    s1d = json.loads((HERE / 's1d-ties.json').read_text())
    st0 = json.loads((T / 'stage0.json').read_text())
    s3 = s1a['sets']['S3']
    insts, locked = s3['instances'], set(s3['locked_refs'])
    pat = re.compile(r'_([A-Z0-9]+)_JR\.kicad_sch$')
    inst_of = {r: (pat.search(sh).group(1) if pat.search(sh) else None) for r, sh in st0['footprint_sheets'].items()}
    in_set = sorted(r for r, i in inst_of.items() if i in insts)
    removed = sorted(r for r in in_set if r not in locked and not r.startswith('J70'))
    kept_locked = sorted(r for r in in_set if r in locked)
    src2net = {}
    for c in st0['item6_fh12']['connectors']:
        for l in c['land_nets']:
            src2net.setdefault(l['source_net'], l['net'])
    ties = {r['source']: r['net'] for r in s1d['rows']}
    src2net.update(ties)
    ref_of = {c['link']: c['ref'] for c in st0['item6_fh12']['connectors']}
    conns, tie_lands, problems = {}, {}, []
    before = {c['ref']: {str(l['land']): l['net'] for l in c['land_nets']} for c in st0['item6_fh12']['connectors']}
    for lk in s1d['links_after']:
        lid = lk['id'].replace(' (added)', '')
        ref = ref_of.get(lid, NEW_REF if lid == NEW_LINK else None)
        if ref is None:
            problems.append(f'unknown link {lk["id"]}')
            continue
        pads = {}
        for pos, kind, cls, src in lk['positions']:
            if kind == 'signal':
                net = src2net.get(src)
                if net is None:
                    problems.append(f'{ref}.{pos}: no board net for {src}')
                pads[str(pos)] = net
                if src in ties:
                    tie_lands.setdefault(src, []).append(f'{ref}.{pos}')
            else:
                pads[str(pos)] = 'AGND'
        conns[ref] = {'link': lid, 'added': ref == NEW_REF, 'pads': pads,
                      'changed_lands': sorted((p for p in pads if before.get(ref, {}).get(p) != pads[p]), key=int)}
    for src in ties:
        if len(tie_lands.get(src, [])) != 1:
            problems.append(f'tie {src} on {len(tie_lands.get(src, []))} lands')
    freed = {t['net'] for n in insts for t in s1a['per_instance_nets'][n]['becoming_local']}
    for ref, pads in before.items():
        for p, net in pads.items():
            if net in freed and conns[ref]['pads'][p] not in ('AGND',) and conns[ref]['pads'][p] not in set(ties.values()):
                problems.append(f'{ref}.{p}: freed link net kept')
    led_hw = sorted({h for r in s1d['rows'] if r['kind'] == 'LED' and r['source'] in tie_lands
                     and tie_lands[r['source']][0].startswith(NEW_REF + '.') for h in r['hardware']})
    plan = {'status': 'UNVALIDATED DRAFT; scratch study plan, not a proposal',
            'rule': __doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(),
            'set': 'S3', 'instances': insts, 'removed_refs': removed, 'kept_locked_refs': kept_locked,
            'connectors': conns, 'new_ref': NEW_REF, 'new_link': NEW_LINK, 'tie_lands': tie_lands,
            'tie_nets': sorted(set(ties.values())), 'freed_link_nets': sorted(freed),
            'new_connector_tie_hardware_pads': led_hw,
            'counts': {'removed': len(removed), 'kept_locked': len(kept_locked), 'ties': len(ties), 'freed': len(freed),
                       'changed_lands_present_links': sum(len(c['changed_lands']) for c in conns.values() if not c['added'])},
            'problems': problems, 'stop': bool(problems) or len(removed) != 357 or len(kept_locked) != 63}
    Path(out_p).write_text(json.dumps(plan, indent=1) + '\n')
    print(json.dumps({'counts': plan['counts'], 'problems': problems[:10], 'led_hw': led_hw, 'stop': plan['stop']}))
    sys.exit(1 if plan['stop'] else 0)


if __name__ == '__main__':
    main(sys.argv[1])
