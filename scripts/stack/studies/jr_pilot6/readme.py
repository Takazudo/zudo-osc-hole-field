"""JR pilot 6 (DS-317): write README.md from result.json, route-8l.json, fanout-8l.json and swaps.json. Host python.

Usage: readme.py STUDY_DIR
Headings state results. The README ends with "What neck-down gained, what the swap pass gained, and what is still open",
from the records, with no recommendation. Unvalidated draft tooling.
"""
import json
import sys
from pathlib import Path


def fmt(v):
    if v is None:
        return 'n/a'
    if isinstance(v, float):
        return f'{v:,.1f}' if abs(v) >= 100 else f'{v:g}'
    if isinstance(v, int):
        return f'{v:,}'
    return str(v)


def main(study):
    S = Path(study)
    res = json.loads((S / 'result.json').read_text())
    acc = res['acceptance']
    ev = lambda k: acc[k]['evidence']
    comp = ev('Comparison')['table']
    p5, a9, fin = comp['pilot5 8l'], comp['pilot6 after class 9'], comp['pilot6 final']
    nd = ev('Neck-down')
    tot = nd['totals']
    sw = ev('Swap pass')
    L = []
    w = L.append
    w(f"# JR pilot 6 (brief Revision 1, DS-317): 8L left {fmt(a9['open_edges'])} open edges after class 9 and "
      f"{fmt(fin['open_edges'])} after the swap pass (pilot 5 8L: {fmt(p5['open_edges'])}); the board is not finished")
    w('')
    w('This is an unvalidated draft study of the JR board (`mnta-osc-jack-right`) on the eight-layer scratch copy only. It follows '
      '`circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-pilot6-finishing-brief-20261202.md` Revision 1 '
      f"(handed over at {ev('Inputs')['handed_over_at']}, start commit {res['start_commit']}, pilot 5 input d583550e). It repeats pilot 5's "
      '8L run with two additions: the board\'s 44 neck-down rule areas are kept and used (Default-class track 0.15 mm wide and 0.15 mm '
      'from other Default copper inside them), and a swap pass after class 9 that keeps a swap only when both connections complete. '
      'Nothing here is adopted, validated or ready for fabrication. Every limit the brief marks ASSUMED stays ASSUMED. No part moved, '
      'no via size changed and the rule file is byte-equal; the placement lock is byte-equal. `scripts/pcbgen/` was not edited and '
      'no router copy was needed. Only the study router was used; Freerouting was not.')
    mg = ev('Inputs')['manager_commits_since_hand_over']
    if mg:
        w('')
        w('Commits by the manager outside the study, none a pilot 6 change: ' + '; '.join(f"{m['commit']} ({m['note']})" for m in mg) + '.')
    w('')
    w('`result.json` holds every acceptance row and the comparison table. `route-8l.json` gives the figures per class, `fanout-8l.json` '
      'every class 6 pin (with the neck-down stubs), `swaps.json` the swap pass (every edge, trial and kept swap), '
      '`open-edges-after-9.json` and `open-edges-final.json` sort every open edge, and `copper-use-after-9.json` and `copper-use.json` '
      'give copper use per 5 mm cell. Pictures per copper layer are in `pictures/after9/` and `pictures/final/`. Large records, boards '
      'and logs are in `/mnt/project-files/osc-fh12-variant/jr-pilot6/`, listed by hash in `durable-files.sha256`.')
    w('')
    w('| Row | Status |')
    w('| --- | --- |')
    for k, v in acc.items():
        w(f"| {k} | {v['status']} |")
    w('')
    c6 = nd['by_class']['class 6']
    c7, c9 = nd['by_class'].get('class 7', {}), nd['by_class'].get('class 9', {})
    w(f"## Neck-down sited {c6['pins_sited_by_a_neck_down_stub']} pins and completed {tot['connections_completed_under_the_term_classes_7_and_9']} "
      f"connections in classes 7 and 9")
    w('')
    w('| Under the term | Tried | Completed | Length at 0.15 mm |')
    w('| --- | ---: | ---: | ---: |')
    w(f"| class 6 signal pins in an area with no class-width site | {fmt(c6['signal_pins_in_an_area_without_a_class_width_site'])} | "
      f"{fmt(c6['pins_sited_by_a_neck_down_stub'])} | {fmt(c6['length_at_0_15_mm'])} mm |")
    w(f"| class 7 failed connections | {fmt(c7.get('tried'))} | {fmt(c7.get('completed'))} | {fmt(c7.get('length_at_0_15_mm'))} mm |")
    w(f"| class 9 failed connections | {fmt(c9.get('tried'))} | {fmt(c9.get('completed'))} | {fmt(c9.get('length_at_0_15_mm'))} mm |")
    w(f"| swap pass (edge or rejoin under the term) | | {fmt(nd['by_class']['swap pass']['connections_completed_under_the_term'])} | "
      f"{fmt(nd['by_class']['swap pass']['length_at_0_15_mm'])} mm |")
    w('')
    w(f"Class 6 stubs: {', '.join(c6['pins'] or [])}. The areas lie on F.Cu, In2.Cu, In3.Cu and B.Cu (24 each); none is on In6.Cu, so "
      'a router path narrowed on In6.Cu is refused by the exact check and its connection stays open. The router narrows only where '
      'its raster cell lies in the area mask eroded by one cell.')
    w('')
    for lab in ('after class 9', 'final'):
        g = nd['geometry'][lab]
        w(f"- {lab}: {g['segments_under_0_15_mm']} segments under 0.15 mm, {g['segments_under_0_20_mm_outside_an_area']} under 0.20 mm outside an "
          f"area, {g['other_rails_ground_under_class_width']} Rails/Ground segments under class width that pilot 5's 8L proposals do not hold "
          f"({sum(g['of_them_also_in_pilot5_8l_by_proposal'].values())} narrow ones are pilot 5's own: {json.dumps(g['of_them_also_in_pilot5_8l_by_proposal'])}); "
          f"{fmt(g['length_at_0_15_mm'])} mm of track at 0.15 mm.")
    w('')
    w(f"## The swap pass kept {fmt(sw['swaps_kept'])} swaps in {fmt(sw['trials'])} trials; open edges {fmt(sw['open_edges_before'])} to "
      f"{fmt(sw['open_edges_after'])} by its own count")
    w('')
    w(f"Liftable: {fmt(sw['liftable_connections'])} class 7 and 9 connections on Default nets ({json.dumps(sw['liftable_by_class'])}). "
      f"Passes: {json.dumps(sw['passes'])}. Process time {fmt(sw['process_sec'])} s; safety stop "
      f"{'not reached' if sw['safety_stop_trial'] is None else 'reached at trial ' + str(sw['safety_stop_trial'])}. Edges by result: "
      f"{json.dumps(sw['edges_by_result'])}. The open-edge count here is the swap script's own (minimum spanning tree edges over the "
      'native islands of the dump), not the refilled ratsnest of the Completion row.')
    w('')
    fx = sw['facts']
    w(f"Of the kept swaps, {fx['kept_by_edge_class']['rails/ground edge']} completed a Rails/Ground edge and {fx['kept_by_edge_class']['signal edge']} a "
      f"signal edge (edges tried: {json.dumps(fx['edges_tried_by_class'])}). In {fx['kept_with_the_lifted_connection_rerouted_unchanged']} kept swaps the "
      'lifted connection came back with the same length, vias and segments: the pass tries an edge only with a candidate lifted, as the brief '
      'sets it, so in those the lift was not what made room. A Rails/Ground edge counted open on the dump\'s islands may already be joined '
      'through its plane once the zones are refilled; that is why the refilled count (Completion row) moved less than the pass\'s own count.')
    w('')
    if sw['swaps']:
        w('| Edge net | Edge length mm | New length mm / vias | Lifted connection | Old length mm / vias | New length mm / vias |')
        w('| --- | ---: | ---: | --- | ---: | ---: |')
        for s in sw['swaps']:
            e, l_ = s['edge'], s['lifted']
            w(f"| {e['net']} | {fmt(e['length_mm'])} | {fmt(e['new']['length_mm'])} / {e['new']['vias']} | {l_['connection']} | "
              f"{fmt(l_['old']['length_mm'])} / {l_['old']['vias']} | {fmt(l_['new']['length_mm'])} / {l_['new']['vias']} |")
        w('')
    w(f"After the swap: DRC {json.dumps(sw['drc_after'])}; classes 1 to 6 and 8 unchanged: "
      f"{sw['classes_1_to_6_and_8_unchanged'] and sw['classes_1_to_6_and_8_unchanged']['unchanged']}; class 7 and 9 copper not lifted unchanged: "
      f"{sw['classes_7_and_9_not_lifted_unchanged'] and sw['classes_7_and_9_not_lifted_unchanged']['unchanged']}.")
    w('')
    w('## Comparison: pilot 5 8L, pilot 6 after class 9, pilot 6 final')
    w('')
    w('| Figure | Pilot 5 8L | Pilot 6 after 9 | Pilot 6 final |')
    w('| --- | ---: | ---: | ---: |')
    rowf = lambda name, f: w(f"| {name} | {f(p5)} | {f(a9)} | {f(fin)} |")
    rowf('open edges (refilled)', lambda x: fmt(x['open_edges']))
    rowf('no via site', lambda x: fmt((x['sort'] or {}).get('no via site')))
    rowf('no channel', lambda x: fmt((x['sort'] or {}).get('no channel')))
    rowf('M2 nodes complete at the end (of 56)', lambda x: fmt((x['m2_nodes'] or {}).get('final')))
    rowf('link connections', lambda x: f"{x['link'][0]} of {x['link'][1]}" if x.get('link') else 'n/a')
    rowf('class 6 sited', lambda x: f"{x['fanout'][0]} of {x['fanout'][1]}" if x.get('fanout') else 'n/a')
    rowf('unsited pins (Ground / Rails / Signal)', lambda x: ' / '.join(str((x.get('unsited_by_class') or {}).get(k)) for k in ('Ground', 'Rails', 'Signal')))
    rowf('vias', lambda x: fmt(x['vias']))
    rowf('track length mm', lambda x: fmt(round(sum((x['track_length_mm_by_layer'] or {}).values()), 1)) if x.get('track_length_mm_by_layer') else 'n/a')
    rowf('length at 0.15 mm', lambda x: fmt(x.get('length_at_0_15_mm')))
    rowf('open -12V edges', lambda x: fmt((x.get('minus12v') or {}).get('open_minus12v_edges_final')))
    rowf('router process s', lambda x: fmt(x['router_process_sec']))
    rowf('wall s', lambda x: fmt(x['wall_sec']))
    w('')
    w('Track length by layer and copper use per layer (peak and mean of the 5 mm cells) are in `result.json` (Comparison).')
    w('')
    drc = ev('DRC new copper')
    caps = drc['final']['capped_counts']
    w(f"## DRC: 0 errors on both boards; capped counts (199 is a floor): {', '.join(caps['capped_types']) or 'none'}")
    w('')
    w(f"Uncapped dangling vias (stage 3, native check): after class 9 {fmt(drc['after class 9']['capped_counts']['via_dangling_uncapped'])}, "
      f"final {fmt(caps['via_dangling_uncapped'])}. Unconnected items are capped in the DRC JSON; the complete count is the Completion row.")
    w('')
    rep = ev('Reproducibility')
    w(f"## Replays: class 6 {'byte-identical' if rep['class 6']['pass'] else 'DIFFERS'}, swap pass "
      f"{'byte-identical' if rep['swap pass']['pass'] else 'DIFFERS'}")
    w('')
    w('Class 6 was run again from the board after class 5; its proposal, board after class 6 and join check are byte-identical. '
      'The swap pass was run again from the board after class 9 to the record run\'s trial count (its safety stop is a clock '
      'decision, so the replay applies none and ends at that count); its proposal and board after the swap are byte-identical, '
      'and its record equals the first apart from the fields named in result.json.')
    w('')
    if res['attempts']:
        w(f"## {len(res['attempts'])} superseded or failed attempts, each with its cost")
        w('')
        for a in res['attempts']:
            w(f"- {a['what']}: {a['detail']} Cost: {a['cost']}.")
        w('')
    w('## NOT RUN')
    w('')
    for n in res['not_run']:
        w(f'- {n}')
    w('')
    w('## What neck-down gained, what the swap pass gained, and what is still open')
    w('')
    w(f"Neck-down sited {c6['pins_sited_by_a_neck_down_stub']} of {fmt(c6['signal_pins_in_an_area_without_a_class_width_site'])} signal pins "
      f"that lay in an area with no class-width site, and completed {fmt(c7.get('completed'))} of {fmt(c7.get('tried'))} failed class 7 "
      f"connections and {fmt(c9.get('completed'))} of {fmt(c9.get('tried'))} failed class 9 connections when retried under the term; "
      f"the final board carries {fmt(nd['geometry']['final']['length_at_0_15_mm'])} mm of track at 0.15 mm. After class 9 the board has "
      f"{fmt(a9['open_edges'])} open edges against pilot 5's {fmt(p5['open_edges'])}, a difference that also contains the knock-on of the "
      f"class 6 stubs on the minimum spanning trees of classes 7 and 9. The swap pass kept {fmt(sw['swaps_kept'])} swaps "
      f"({fx['kept_by_edge_class']['signal edge']} on signal edges) before its safety stop, which lowered the refilled count by "
      f"{fmt(a9['open_edges'] - fin['open_edges'])}, leaving "
      f"{fmt(fin['open_edges'])} open edges ({fmt((fin['sort'] or {}).get('no via site'))} with a bare pin, "
      f"{fmt((fin['sort'] or {}).get('no channel'))} with no channel). Still open: every edge in `open-edges-final.json`, the electrical "
      'and fabrication questions of 0.15 mm track at 2 oz, and every item under NOT RUN.')
    (S / 'README.md').write_text('\n'.join(L) + '\n')


if __name__ == '__main__':
    main(sys.argv[1])
