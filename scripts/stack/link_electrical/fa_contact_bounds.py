"""FA step 4c (DS-359, DS-360): flat-link contact bounds on FA's link record (paper only).

  python3 scripts/stack/link_electrical/fa_contact_bounds.py           write design/stack/link-electrical/fa-contact-bounds.json
  python3 scripts/stack/link_electrical/fa_contact_bounds.py --check   exit 1 if the retained file differs

1. Branch return current (JL, JR, P): the link-electrical ground-current bound (worst_ground_contact) with the ground
   contacts that FA's links actually carry per branch, for the three post cases, against the FH12 contact rating at
   70 % (all contacts carrying current). FH12 mounting tabs are not counted, which raises the bound.
2. All links open: the power-post joint design's single AGND post at the whole branch return (power_posts.py).
3. Each O-K link and each EL-to-P joint: a single-contact bound. The board's worst-case supply per rail and its return
   sum go on one contact of the net (the fewest possible); a signal contact carries its io-partition design limit;
   the AGND contact of an O-K link carries the sum of that link's signal limits. FH12 against 0.5 A at 70 %; CLT-104
   and TW-04 against their owner-bundle figures, which hold for two pins powered only.
Nothing here is measured. Every board is an unvalidated draft.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT), str(HERE), str(ROOT / 'scripts/stack/power_posts')]
import link_electrical as le  # noqa: E402
import power_posts as pp  # noqa: E402
from scripts.partition import flat_links as fl  # noqa: E402

OUT = ROOT / 'design/stack/link-electrical/fa-contact-bounds.json'
FAMILY = 'design/partition/link-family.json'
IO = 'design/reports/io-partition.json'
PARTITION = 'design/partition/partition.json'
FH12_FACT = ('hirose-fh12-0-5sh', 'fact-fh12-40s-rating')
JOINT_FACTS = {'EL': ('samtec-clt-104-02-l-d-be-k-tr', 'fact-clt-104-be-rating'),
               'P': ('samtec-tw-04-02-l-d-170-sm-p-tr', 'fact-tw-04-170-rating')}
FH12_A = 0.5
FH12_ALL_FACTOR = 0.7   # FH12 catalogue Note: 70 % when all contacts carry current
PITCH = 'pitch_0_5'
RAILS = ('+12V', '-12V', '+5V')


def read(rel):
    return json.loads((ROOT / rel).read_text())


def fact_path(component):
    return f'.claude/skills/component-{component}/facts.json'


def inputs(root=ROOT):
    """Every tracked file build() reads, derived from the module constants (freshness records)."""
    alloc = json.loads((root / FAMILY).read_text())['projection']['allocation']
    rel = lambda p: str(Path(p).resolve().relative_to(ROOT))
    return sorted({FAMILY, IO, PARTITION, fact_path(FH12_FACT[0]), *(fact_path(c) for c, _ in JOINT_FACTS.values()),
                   rel(le.INPUTS), rel(pp.DESIGN), rel(le.__file__), rel(pp.__file__), rel(__file__),
                   *fl.inputs(alloc)})


def fact(component, fact_id):
    facts = read(fact_path(component))['facts']
    f = next((x for x in facts if x['fact_id'] == fact_id), None)
    if f is None:
        raise ValueError(f'{component}: {fact_id} not retained')
    return f


def amps(text):
    return float(text.split(' A')[0])


def build():
    family = read(FAMILY)
    alloc_path = family['projection']['allocation']
    variant, _, _, _ = fl.build_with_joint(alloc_path)
    alloc = {x['id']: x for x in read(alloc_path)['links']}
    io = {p['net']: p for p in read(IO)['allowed_crossings']}
    power = read(PARTITION)['power']
    if '70 %' not in fact(*FH12_FACT)['value'] or '0.5 A' not in fact(*FH12_FACT)['value']:
        raise ValueError('FH12 rating fact differs from 0.5 A at 70 %')
    fh12_limit = FH12_A * FH12_ALL_FACTOR
    inp, d = le.load_inputs(), pp.load()
    grounds, signals = {}, {}
    for link in variant['links']:
        x = alloc[link['id']]
        b = link['front_board']
        grounds[b] = grounds.get(b, 0) + sum(p['kind'] == 'ground' for p in x['positions'])
        signals[b] = signals.get(b, 0) + sum(p['kind'] == 'signal' for p in x['positions'])
    branch = []
    for b in inp['ground_current']['branches']:
        for case, posts in inp['ground_current']['posts_cases'].items():
            i = le.worst_ground_contact(inp, PITCH, b, grounds[b], posts, d)
            branch.append({'branch': b, 'case': case, 'posts': posts, 'link_ground_contacts': grounds[b],
                           'worst_contact_A': round(i, 4), 'limit_A': fh12_limit, 'within': i <= fh12_limit})
    single_post = {b: {k: round(val, 4) for k, val in pp.single_post_4p6(d, pp.branch_gap(b, d)).items()}
                   for b in ('JL', 'JR', 'P')}

    def limit_mA(net):
        row = io.get(net)
        if row is None:
            return None
        c = row['current_mA']
        return c.get('panel_connector_branch_bound', c['design_limit'])
    contacts = []
    for link in variant['links']:
        if not link['front_board'].startswith('O'):
            continue
        x = alloc[link['id']]
        sig = [p['net'] for p in x['positions'] if p['kind'] == 'signal']
        lims = {n: limit_mA(n) for n in sig}
        missing = sorted(n for n, v in lims.items() if v is None)
        rows = [{'contact': 'signal', 'net': n, 'bound_A': lims[n] / 1000} for n in sig if lims[n] is not None]
        rows.append({'contact': 'AGND (one contact carries every signal return of the link)', 'net': 'AGND',
                     'bound_A': None if missing else sum(lims.values()) / 1000})
        worst = max(r['bound_A'] or 0 for r in rows)
        contacts.append({'id': link['id'], 'kind': 'FH12 O-K link', 'board': link['front_board'],
                         'rail_ledger_supply_A': 0.0,
                         'rail_ledger_basis': 'the board holds only its selector switch; no rail-ledger load sits on it',
                         'rows': rows, 'worst_contact_A': worst, 'limit_A': fh12_limit,
                         'status': ('NOT RUN for flat links: no io-partition limit for ' + ', '.join(missing)) if missing
                         else ('WITHIN' if worst <= fh12_limit else 'OVER')})
    # DS-364 (e): the four SUB toggle nets ride P-K-P-L08 (DS-358); each signal contact and the AGND contact of the link
    # get the same single-contact bound as an O-K link, against the FH12 limit.
    for link in variant['links']:
        x = alloc[link['id']]
        sub = [p['net'] for p in x['positions'] if p['kind'] == 'signal' and 'SUB_SEL' in p['net']]
        if not sub:
            continue
        sig = [p['net'] for p in x['positions'] if p['kind'] == 'signal']
        lims = {n: limit_mA(n) for n in sig}
        missing = sorted(n for n, v in lims.items() if v is None)
        rows = [{'contact': 'signal', 'net': n, 'bound_A': lims[n] / 1000} for n in sub if lims[n] is not None]
        rows.append({'contact': 'AGND (one contact carries every signal return of the link)', 'net': 'AGND',
                     'bound_A': None if missing else sum(lims.values()) / 1000})
        worst = max(r['bound_A'] or 0 for r in rows)
        contacts.append({'id': link['id'], 'kind': 'FH12 P-K link with the SUB toggle nets', 'board': link['front_board'],
                         'rows': rows, 'worst_contact_A': worst, 'limit_A': fh12_limit,
                         'status': ('NOT RUN for flat links: no io-partition limit for ' + ', '.join(missing)) if missing
                         else ('WITHIN' if worst <= fh12_limit else 'OVER')})
    el = power['EL_rail_current_contract_mA']
    ret = power['EL_return_sum_bound_mA']
    joint_rating = {b: (f := fact(*JOINT_FACTS[b]), amps(f['value']['current_per_pin']), f['conditions']) for b in JOINT_FACTS}
    for site in variant['joint']:
        rows = []
        nets = sorted(set(site['pin_map'].values()))
        sig = {n: limit_mA(n) for n in nets if n not in RAILS and n != 'AGND'}
        sig_missing = any(v is None for v in sig.values())
        for n in nets:
            if n in RAILS:
                rows.append({'contact': 'rail; the whole EL rail on this one contact', 'net': n, 'bound_A': el[n] / 1000})
            elif n == 'AGND':
                rows.append({'contact': 'return; the EL return sum plus the site\'s own signal returns on one contact',
                             'net': n, 'bound_A': None if sig_missing else round((ret + sum(sig.values())) / 1000, 6)})
            else:
                rows.append({'contact': 'signal', 'net': n, 'bound_A': None if sig[n] is None else sig[n] / 1000})
        worst = max(r['bound_A'] or 0 for r in rows)
        missing = [r['net'] for r in rows if r['bound_A'] is None]
        for b, (f, a, cond) in joint_rating.items():
            contacts.append({'id': f'{site["id"]}:{b}', 'kind': f'{f["record_id"]} joint part', 'board': b,
                             'rail_ledger_supply_A': {r: el[r] / 1000 for r in RAILS},
                             'rail_ledger_basis': 'partition.json power.EL_rail_current_contract_mA (above the ledger-derived '
                                                  'EL_source_derived_bounds_mA) and EL_return_sum_bound_mA',
                             'rows': rows, 'worst_contact_A': worst, 'limit_A': a, 'limit_condition': cond,
                             'status': ('NOT RUN for flat links: no io-partition limit for ' + ', '.join(missing)) if missing
                             else ('WITHIN the two-pins-powered figure' if worst <= a else 'OVER'),
                             'release_gate': 'all-contacts derating of the joint part is not retained in its bundle; '
                                             'temperature rise with every contact powered is a bench item before any order'})
    wb = max(branch, key=lambda r: r['worst_contact_A'])
    ok = [c for c in contacts if c['kind'] == 'FH12 O-K link']
    jt = [c for c in contacts if c['kind'] not in ('FH12 O-K link', 'FH12 P-K link with the SUB toggle nets')]
    sub = [c for c in contacts if c['kind'] == 'FH12 P-K link with the SUB toggle nets']
    summary = {'branch_return_worst': {k: wb[k] for k in ('branch', 'case', 'worst_contact_A', 'limit_A')},
               'O_K_link_worst_contact_A': max(c['worst_contact_A'] for c in ok),
               'EL_P_joint_worst_contact_A': max(c['worst_contact_A'] for c in jt),
               'EL_P_joint_limits_A': {c['board']: c['limit_A'] for c in jt},
               'SUB_P_K_link_worst_contact_A': {c['id']: c['worst_contact_A'] for c in sub}}
    over = [c['id'] for c in contacts if c['status'] == 'OVER'] + \
        [f"{r['branch']} {r['case']}" for r in branch if not r['within']]
    return {'task': 'FA step 4c (DS-359, DS-360): flat-link contact bounds on the FA link record',
            'status': 'paper bound; unvalidated draft; nothing measured; #318 HOLD',
            'link_record': {'builder': 'scripts/partition/flat_links.py build_with_joint()', 'allocation': alloc_path,
                            'allocation_sha256': fl.sha(alloc_path)},
            'fh12_rating': {'fact': '/'.join(FH12_FACT), 'per_contact_A': FH12_A, 'all_contacts_factor': FH12_ALL_FACTOR,
                            'limit_used_A': fh12_limit},
            'branch_return': {'method': 'link_electrical.worst_ground_contact with FA ground counts; mounting tabs not counted',
                              'pitch': PITCH, 'rows': branch},
            'all_links_open': {'method': 'power_posts.single_post_4p6: one AGND post at the whole branch return',
                               'single_return_A': pp.v(d, 'single_return_A'), 'rows': single_post,
                               'statement': 'the posts are sized on paper for the full 4.6 A branch return on one post '
                                            '(design/stack/power-posts README); no maker states a post current rating, '
                                            'and the temperature rise at 4.6 A stays a bench item (#65)'},
            'single_contact': contacts, 'summary': summary, 'over_limit': over,
            'not_run': ['coupled share at field positions (not required, DS-360)',
                        'flat-link loom, mechanical and drawing analyses (DS-359)']}


def text():
    return json.dumps(build(), indent=1) + '\n'


def main():
    t = text()
    if '--check' in sys.argv[1:]:
        if not OUT.exists() or OUT.read_text() != t:
            print('fa-contact-bounds.json differs from a fresh run')
            return 1
        return 0
    OUT.write_text(t)
    r = json.loads(t)
    print('over limit:', r['over_limit'] or 'none')
    return 1 if r['over_limit'] else 0


if __name__ == '__main__':
    sys.exit(main())
