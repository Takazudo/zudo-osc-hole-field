"""DS-282 (c): the DS-249 link check (mc04_k_replace/link_check_ds249.py, unchanged) on K run 2h with the three front
candidates and the DS-269 re-site record, reading the link positions from a copy of link-gate.json that carries the
candidate allocation (spares as unused positions). Host python, repository root.
DS-284: a net whose gate-copy position carries `pass_through` (the EL pass-through through P) keeps its net-only finding,
relabelled "P pass-through, waiting for source"; the gate path in the output is written relative to the repository root.
Usage: link_check_alloc.py GATE_COPY.json JL_FILE JR_FILE P_FILE RESITE OUT.json"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'front_evict'))
import fe_common as F  # noqa: E402

l9 = F.l9


def main(gate, jl, jr, p, resite, out):
    l9.lc.GATE = str(Path(gate).resolve())
    l9.lc.K_FILE = F.K_BOARD
    l9.lc.RESITE = resite
    l9.lc.FRONT.update({'JL': jl, 'JR': jr, 'P': p})
    l9.CANDIDATE = 'K run 2h with the DS-282 JL, JR and P candidates and the DS-282 candidate net allocation'
    l9.main(out)
    root = Path(__file__).resolve().parents[4]
    g = json.loads(Path(gate).read_text())
    pt = {l['id']: {q['net']: q['pass_through'] for q in l['positions'] if q.get('pass_through')} for l in g['links']}
    r = json.loads(Path(out).read_text())
    if str(r.get('inputs', {}).get('gate', '')).startswith(str(root)):
        r['inputs']['gate'] = str(Path(r['inputs']['gate']).relative_to(root))
    waiting = []
    for x in r['links']:
        causes = x.get('nets', {}).get('causes', {})
        hit = [n for n in causes if n in pt.get(x['id'], {})]
        for n in hit:
            causes[n] = pt[x['id']][n] + ' (net on EL and K, not on the current P board)'
        if hit:
            waiting.append(x['id'])
    if waiting:
        r['summary']['p_pass_through_waiting_for_source'] = waiting
    Path(out).write_text(json.dumps(r, indent=1) + '\n')


if __name__ == '__main__':
    main(*sys.argv[1:7])
