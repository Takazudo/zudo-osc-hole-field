"""Via-site census (DS-311): README.md from census.json and the board records. Host python.
Usage: readme.py STUDY_DIR PINS_DIR. Unvalidated draft tooling.
"""
import json
import sys
from pathlib import Path

ORDER = ['jr', 'jl', 'k', 'p', 'el']
TITLE = {'jr': 'JR', 'jl': 'JL', 'k': 'K', 'p': 'P', 'el': 'EL'}
R = ['1.0', '2.0', '3.0']


def pct(a, b):
    return f'{100 * a / b:.0f} %' if b else 'n/a'


def main(d, pins):
    d, pins = Path(d), Path(pins)
    c = json.loads((d / 'census.json').read_text())
    st0 = json.loads((d / 'stage0.json').read_text())
    recs = {b: json.loads((pins / f'{b}.json').read_text()) for b in ORDER}
    L = ['# Via-site census on JR, JL, K, P and EL (DS-311)', '',
         'Brief: `circuit/orchestration/campaigns/osc-stack-20261114/mc04-via-site-census-brief-20261201.md`, Revision 1 (DS-311).',
         '',
         f"- Start commit `{c['start_commit']}`, after the regeneration commits. The brief is at `21534ed1`.",
         '- Every board here is an unvalidated draft. Nothing is adopted, limits are ASSUMED, and #318 stays HOLD.',
         '- No copper was added to any candidate, no part moved, and no placement is proposed.',
         '- Records:',
         '  - `stage0.json`: the copies and how the legality applies to each;',
         '  - `census.json`: all boards, the acceptance rows and the JR cross-check;',
         '  - `<board>.json`, the per-pin rows: kept out of the repository, in `/mnt/project-files/osc-fh12-variant/via-census/` '
         '(with `SHA256SUMS`) and in the cache; `per-pin-records.sha256` lists them with their hashes;',
         '  - `<board>.svgz`: one picture per board.', '']
    fails = [r['row'] for r in c['acceptance'] if not r['pass']]
    L += [f"## {'Every acceptance row passes; the run exits 0' if not fails else 'Acceptance failed: ' + ', '.join(fails)}", '',
          '| Row | Result |', '| --- | --- |']
    for r in c['acceptance']:
        L.append(f"| {r['row']} | {'PASS' if r['pass'] else 'FAIL'} |")
    share = {b: c['boards'][b]['greedy']['2.0'] / max(1, c['boards'][b]['set_pins']) for b in ORDER}
    lo = sorted(ORDER, key=lambda b: share[b])
    L += ['', f"## {TITLE[lo[0]]} and {TITLE[lo[1]]} have the lowest share of pins with a greedy site at 2.0 mm "
              f"({100 * share[lo[0]]:.0f} % and {100 * share[lo[1]]:.0f} %); JR, JL and K reach {100 * min(share[b] for b in ('jr', 'jl', 'k')):.0f} % or more", '',
          '| Board | Pins in set | Free 1 / 2 / 3 mm | Greedy 1 / 2 / 3 mm | Stacked pairs (different net) |', '| --- | --- | --- | --- | --- |']
    for b in ORDER:
        h = c['boards'][b]
        L.append(f"| {TITLE[b]} | {h['set_pins']} | {' / '.join(str(h['free'][r]) for r in R)} | {' / '.join(str(h['greedy'][r]) for r in R)} | "
                 f"{h['stacked_pairs']} ({h['stacked_pairs_different_net']}) |")
    L += ['', '- Free: each pin alone on the copy as stored. Greedy: pins by reference, then pad, each placed via and stub kept.',
          '- The set is every SMD pad at an edge end of the complete native ratsnest, refilled in memory.', '']
    for b in sorted(ORDER, key=lambda b: -(recs[b]['totals']['no_greedy_2.0'] / max(1, recs[b]['totals']['pins']))):
        r = recs[b]
        t = r['totals']
        n = t['pins']
        miss2 = n - t['greedy_2.0']
        L += [f"## {TITLE[b]}: {miss2} of {n} pins ({pct(miss2, n)}) have no greedy site at 2.0 mm; {n - t['free_2.0']} have no site even alone", '']
        L.append(f"- Copy: `{st0['boards'][b]['hash_line']}`.")
        cn = r['counts']
        L.append(f"- Counts: {cn['smd_pins']} SMD pins; {cn['native_open_edges']} native open edges; footprints per face "
                 f"{', '.join(f'{k} {v}' for k, v in cn['footprints_per_face'].items())}; board area {cn['board_area_mm2'] / 100:.1f} cm²; "
                 f"{cn['set_pins_per_cm2']} set pins per cm².")
        L.append(f"- Greedy at 1.0 mm: {t['greedy_1.0']} of {n} ({pct(t['greedy_1.0'], n)}); free at 1.0 mm: {t['free_1.0']}.")
        reasons = r['greedy_not_placed_by_reason']['2.0']
        if reasons:
            L.append('- No greedy site at 2.0 mm, by main reason: ' + '; '.join(f'{k} {v}' for k, v in reasons.items()) + '.')
        if cn['copper_on_board']['tracks']:
            L.append(f"- The copy carries {cn['copper_on_board']['tracks']} tracks and {cn['copper_on_board']['vias']} vias of earlier copper; "
                     'they are obstacles here as stored.')
        if not r['minus12v_fill_term']['applies']:
            L.append('- No -12V fill on this board: a -12V pin takes a stub-end via (see stage 0).')
        if cn['set_pins_with_degenerate_axis']:
            L.append(f"- {cn['set_pins_with_degenerate_axis']} set pins are on one-pad parts: the copied legality gives them no direction, "
                     'so they never get a site.')
        L.append(f"- Stacked pairs: {r['stacked_pairs']['count']}, {r['stacked_pairs']['different_net']} on different nets, "
                 f"{r['stacked_pairs']['with_a_set_pin']} with a pin of the set.")
        fn = r['far_node_pads']
        L.append(f"- Far node pads (>10 mm): {fn['far_pads']} of {fn['node_pads']} inverting-node pads on {fn['nodes']} nodes."
                 if fn['status'] == 'RUN' else f"- Far node pads: NOT RUN; {fn['reason']}.")
        L += ['', 'Regions, worst first (share of pins with no greedy site at 2.0 mm):', '',
              '| Region | Pins | No greedy site 2.0 mm | Share | Free 2.0 mm | Set pins per cm² |', '| --- | --- | --- | --- | --- | --- |']
        for x in r['regions']['rows_worst_first'][:8]:
            L.append(f"| {x['region']} | {x['pins']} | {x['no_greedy_2.0']} | {100 * x['no_greedy_2.0_share']:.0f} % | {x['free_2.0']} | {x['set_pins_per_cm2']} |")
        rest = len(r['regions']['rows_worst_first']) - 8
        if rest > 0:
            L.append(f'| {rest} more in the per-pin record `{b}.json` | | | | | |')
        wc = r['cells']['worst_15_by_no_greedy_2.0'][:3]
        L += ['', 'Worst 5 mm cells: ' + '; '.join(f"x {x['cell_mm'][0]:.0f}, y {x['cell_mm'][1]:.0f}: {x['no_greedy_2.0']} of {x['pins']}" for x in wc) + '.', '']
    x = c['jr_cross_check']
    L += [f"## JR cross-check: {x['census']['greedy_at_1.0']} of {x['census']['set_size']} here against the pilot's "
          f"{x['pilot']['placed_at_1.0']} of {x['pilot']['set_size']}; the pilot counted after its stage 2 copper", '',
          x['cause'], '',
          f"- Pins in both sets: {x['pins_in_both_sets']}. Placed in both {x['common_pins']['placed_in_both']}, census only "
          f"{x['common_pins']['census_only']}, pilot only {x['common_pins']['pilot_only']}, neither {x['common_pins']['neither']}.",
          f"- Pilot pins not in the census set: {len(x['pilot_pins_not_in_census_set'])}.", '']
    L += ['## Stage 0: five copies named, each equal to its hash line; one legality term has no object on K, P and EL', '',
          st0['legality_application'], '']
    for b in ORDER:
        s = st0['boards'][b]
        alt = '; '.join(f"`{a['copy']}`: {a['why_not']}" for a in s['alternatives']) or 'none'
        L.append(f"- {TITLE[b]}: `{s['durable_folder']}`. Alternatives: {alt}.")
    L += ['', '## NOT RUN', '']
    L += [f'- {n}' for n in c['not_run']]
    L += ['', '## How to reproduce', '', 'From the repository root:', '',
          '1. Seed `.circuit-cache/via-census-<board>/` from the durable folders named in `stage0.json`.',
          '2. `bash scripts/stack/studies/via_site_census/run_census.sh .circuit-cache/via-census-run/r2/out .circuit-cache/via-census-run/r2/out .circuit-cache/via-census-run/r2`',
          '3. `bash scripts/stack/studies/via_site_census/run_census.sh scripts/stack/studies/via_site_census .circuit-cache/via-census-run/rec/pins .circuit-cache/via-census-run/rec`',
          '4. Copy `.circuit-cache/via-census-run/rec/pins/*.json` to `/mnt/project-files/osc-fh12-variant/via-census/` and write its `SHA256SUMS`.',
          '5. `python3 scripts/stack/studies/via_site_census/stage0.py .circuit-cache/via-census-run/rec/inputs-before.json .circuit-cache/via-census-run/rec '
          f"{c['start_commit']} scripts/stack/studies/via_site_census/stage0.json`",
          '6. `python3 scripts/stack/studies/via_site_census/aggregate.py scripts/stack/studies/via_site_census .circuit-cache/via-census-run/rec/pins '
          '/mnt/project-files/osc-fh12-variant/via-census .circuit-cache/via-census-run/r2/out '
          '.circuit-cache/via-census-run/rec/inputs-before.json .circuit-cache/via-census-run/rec/inputs-after.json '
          f"{c['start_commit']} scripts/stack/studies/jr_pilot2/prefan.json`",
          '7. `python3 scripts/stack/studies/via_site_census/readme.py scripts/stack/studies/via_site_census .circuit-cache/via-census-run/rec/pins`', '']
    (d / 'README.md').write_text('\n'.join(L))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
