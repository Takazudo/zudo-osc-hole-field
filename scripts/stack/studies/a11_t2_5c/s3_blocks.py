"""Addendum 11 T2 (5c, DS-381; Addendum 4 source path, DS-346): the S3 blocks of design/partition/k-block-relocation.json.

The S3 set is every non-panel jack-region part of M4A, M4B, E5, E6, E3 and W1 (DS-344: 357 parts). Each part joins one
block, one block per IC package (io_partition.relocate_instances):
- an IC is its own block; a bypass capacitor joins the IC it decouples;
- any other part joins the IC nearest to it over signal nets (rails excluded) through other S3 parts, ties broken by
  the lower IC reference;
- the parts already on K in an MC04-S7 block count as that block's IC for the distance (an E3 isolation resistor
  driven by U4347 joins the U4347 block);
- a clip LED anode resistor, which meets only the panel LED and a rail, joins the block of its clip comparator
  (role clip_detector:UP).
The S3 blocks carry `panel_tie: true` and no `k_poses`: until T5 their parts sit at sync staging on K (Addendum 11 T2).
Usage (repository root): python3 scripts/stack/studies/a11_t2_5c/s3_blocks.py [--check]
Unvalidated draft tooling; nothing is adopted.
"""
import collections
import heapq
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts/checks'))

RELOCATION = ROOT / 'design/partition/k-block-relocation.json'
S3 = ('M4A', 'M4B', 'E5', 'E6', 'E3', 'W1')
RAILS = {'+12V', '-12V', '+5V', 'AGND'}
EXPECTED_PARTS = 357
KINDS = ['panel_tie_input', 'panel_tie_output', 'panel_tie_clip_pair', 'panel_tie_led_pair']
CLIP_COMPARATOR_ROLE = 'clip_detector:UP'


def s3_parts(packages):
    return {r: p for r, p in packages.items()
            if p['instance'] in S3 and p['regions'] == ['jack'] and not p['panel_uid']}


def assign(moved, nets, units, existing):
    """{part: ic} for every moved part. `existing` maps a part already on K (an MC04-S7 block member) to its block IC;
    those parts are sources too, at the distance of their own block IC."""
    nodes = set(moved) | set(existing)
    adj = collections.defaultdict(set)
    for n, rows in nets.items():
        if n in RAILS:
            continue
        refs = {m['ref'] for m in rows if m['ref'] in nodes}
        for a in refs:
            adj[a] |= refs - {a}
    ics = sorted(r for r in moved if r.startswith('U'))
    out = {ic: ic for ic in ics}
    for r, p in moved.items():
        if p.get('decouples_ref'):
            if p['decouples_ref'] not in moved:
                raise ValueError(f'{r}: decouples {p["decouples_ref"]}, which is not moved')
            out[r] = p['decouples_ref']
    best = {ic: (0, ic) for ic in ics}
    best.update({r: (0, ic) for r, ic in existing.items()})
    heap = [(d, ic, r) for r, (d, ic) in best.items()]
    heapq.heapify(heap)
    while heap:
        d, ic, r = heapq.heappop(heap)
        if best.get(r) != (d, ic):
            continue
        for nb in sorted(adj[r]):
            if nb in out or nb in existing:
                continue
            if (d + 1, ic) < best.get(nb, (10 ** 9, '')):
                best[nb] = (d + 1, ic)
                heapq.heappush(heap, (d + 1, ic, nb))
    for r in moved:
        if r not in out and r in best:
            out[r] = best[r][1]
    roles = {}
    for u in units:
        roles.setdefault(u['ref'], u['role'])
    for r in sorted(set(moved) - set(out)):
        if roles.get(r) == 'clip_detector:R_LED':
            inst = moved[r]['instance']
            comp = sorted(x for x, p in moved.items() if p['instance'] == inst and roles.get(x) == CLIP_COMPARATOR_ROLE)
            if len(comp) == 1:
                out[r] = comp[0]
                continue
        raise ValueError(f'{r}: no block')
    return out


def build():
    import io_partition60 as ip
    from design.spec.modules.io_partition import base_family
    fam, inst = ip.specification()
    packages, nets, _s, units = ip.source_data(fam, inst)
    moved = s3_parts(packages)
    if len(moved) != EXPECTED_PARTS:
        raise ValueError(f'S3 set has {len(moved)} parts, not {EXPECTED_PARTS}')
    data = json.loads(RELOCATION.read_text())
    old = [b for b in data['blocks'] if not b.get('panel_tie')]
    existing = {r: b['ic'] for b in old for r in b['members']}
    which = assign(moved, nets, units, existing)
    keys = collections.defaultdict(set)
    roles = {}
    for u in units:
        keys[u['ref']].add(u['key'])
        roles.setdefault(u['ref'], u['role'])
    family = {i.name: base_family(i.family) for i in inst}
    blocks = []
    extended = collections.defaultdict(dict)
    for r, ic in which.items():
        if ic in existing and ic not in moved:
            extended[ic][r] = sorted(keys[r])
    for ic in sorted({ic for ic in which.values() if ic in moved}):
        members = {r: sorted(keys[r]) for r, x in sorted(which.items()) if x == ic}
        stems = {k.rsplit('.', 1)[0] for k in members[ic]}
        if len(stems) != 1:
            raise ValueError(f'{ic}: package keys {sorted(stems)}')
        p = moved[ic]
        blocks.append({'instance': p['instance'], 'family': family[p['instance']], 'ic': ic, 'package_key': stems.pop(),
                       'from_board': 'JR', 'function': roles[ic].split(':')[0].replace('_', ' '),
                       'keep_front_net_fragments': [], 'panel_tie': True, 'members': members})
    out_old = []
    for b in old:
        if b['ic'] in extended:
            b = {**b, 'members': dict(sorted({**b['members'], **extended[b['ic']]}.items())),
                 'keep_front_net_fragments': [f for f in b['keep_front_net_fragments'] if f != 'ISO_MID']}
            b['staged_members'] = sorted(extended[b['ic']])
        out_old.append(b)
    data = {**data, 'panel_tie_kinds': KINDS, 'blocks': out_old + blocks}
    return data, which


def main(argv):
    data, which = build()
    text = json.dumps(data, indent=1) + '\n'
    if argv == ['--check']:
        if RELOCATION.read_text() != text:
            raise SystemExit('S3 blocks drift')
        print('S3 blocks current')
        return
    RELOCATION.write_text(text)
    print(len([b for b in data['blocks'] if b.get('panel_tie')]), 'S3 blocks;', len(which), 'parts')


if __name__ == '__main__':
    main(sys.argv[1:])
