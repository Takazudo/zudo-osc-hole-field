"""JR ways out (DS-342) stage 1b: option 2 (a larger JR), what lies beyond each JR edge. Host python, desk only.

Usage: s1b_edges.py OUT.json   (repository root)
Reads design/partition/partition-input.json (board outlines and planes, JR reserves, jack split carrier and cross members,
enclosure), design/panel/panel-params.json (panel size, front clip border) and the placement lock (panel hardware centres).
Panel frame, mm, y down. JR occupies z -10 (F face) to -11.6 (B face). For each edge it lists the neighbours that the
records state: boards (with their planes), carrier members, panel edge and clip border, enclosure wall, supports and panel
hardware centres within 20 mm. The gain is the strip from the edge to the first stated in-plane obstruction, over the edge
length (gross, no routing or assembly figure); a strip limited only by PROPOSAL items is stated as conditional.
Unvalidated draft tooling.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main(out_p):
    pi = json.loads((ROOT / 'design/partition/partition-input.json').read_text())
    pp = json.loads((ROOT / 'design/panel/panel-params.json').read_text())
    lock = json.loads((ROOT / 'design/grid/placements.lock.json').read_text())['placements']
    jr = pi['boards']['JR']
    x0, y0 = jr['outline'][0]
    x1, y1 = jr['outline'][2]
    W, H, CLIP = pp['width_mm'], pp['height_mm'], 3.0
    car = pi['jack_split']['carrier']
    boards = {k: (b['outline'], b['face_z_mm'], b['thickness_mm']) for k, b in pi['boards'].items() if k != 'JR'}

    def bbox(o):
        xs, ys = [p[0] for p in o], [p[1] for p in o]
        return min(xs), min(ys), max(xs), max(ys)

    def hw(cond):
        return [{'ref': p['ref'], 'kind': p['kind'], 'xy': [p['x_mm'], p['y_mm']]} for p in lock if cond(p['x_mm'], p['y_mm'])]
    nb = {k: {'bbox': bbox(o), 'z': [z, round(z - t, 2)]} for k, (o, z, t) in boards.items()}
    edges = {
        'left (x 177.5)': {
            'neighbours': [
                {'item': 'JL board (same plane, z -10)', 'distance_mm': round(x0 - nb['JL']['bbox'][2], 2)},
                {'item': 'jack split carrier front lip x 175.2 to 178.8, z -10 to -9.5 (PROPOSAL #65)', 'distance_mm': 0.0, 'overlaps_edge': True},
                {'item': 'jack split carrier rear cradle x 172 to 182, z -13.6 to -11.6 (PROPOSAL #65)', 'distance_mm': 0.0, 'overlaps_edge': True},
                {'item': 'JR reserves seam-rear-carrier and seam-front-lip on the edge', 'distance_mm': 0.0}],
            'gain_mm2': 0, 'statement': 'none: JL lies 1.0 mm beyond the edge in the same plane (seam gap of the jack split)'},
        'right (x 314)': {
            'neighbours': [
                {'item': 'panel front clip border (perimeter 0 to 3 mm, PROPOSAL #65)', 'distance_mm': round(W - CLIP - x1, 2)},
                {'item': 'panel edge', 'distance_mm': round(W - x1, 2)},
                {'item': 'enclosure internal wall (PROPOSAL, no selected case)', 'distance_mm': round(pi['enclosure']['internal_xy_mm'][2] - x1, 2)},
                {'item': 'P and EL right edges (other planes) at x 317', 'distance_mm': round(nb['P']['bbox'][2] - x1, 2)},
                {'item': 'JR M2 supports at x 311.5 (stay inside)', 'distance_mm': -2.5}],
            'panel_hardware_within_20mm': hw(lambda x, y: x1 < x <= x1 + 20 and y0 <= y <= y1),
            'gain_mm2': {'to_clip_border': round((W - CLIP - x1) * (y1 - y0), 1), 'to_x_317_as_P_and_EL': round((317 - x1) * (y1 - y0), 1)},
            'statement': '1.0 mm x 144 mm (144 mm2) inside the clip border; 3.0 mm (432 mm2) to x 317 as P and EL, conditional on the clip layout (#65)'},
        'top (y 20)': {
            'neighbours': [
                {'item': 'carrier rear cross member y 17 to 19, z -13.6 to -11.6, behind the B face (PROPOSAL #65)', 'distance_mm': round(y0 - 19, 2)},
                {'item': 'panel front clip border (y 0 to 3, PROPOSAL #65)', 'distance_mm': round(y0 - CLIP, 2)},
                {'item': 'panel edge', 'distance_mm': y0},
                {'item': 'enclosure internal wall (PROPOSAL)', 'distance_mm': round(y0 - pi['enclosure']['internal_xy_mm'][1], 2)},
                {'item': 'K (z -100, not in this plane) spans y 8 up', 'distance_mm': None}],
            'panel_hardware_within_20mm': hw(lambda x, y: x0 <= x <= x1 and y0 - 20 <= y < y0),
            'no_board_in_plane': [k for k, v in nb.items() if v['bbox'][1] < y0 and v['bbox'][0] < x1 and v['bbox'][2] > x0 and v['z'][0] >= -11.8 and v['z'][1] <= -9.5] or 'none',
            'gain_mm2': {'to_clip_border_y_3': round((y0 - CLIP) * (x1 - x0), 1), 'B_face_parts_excluded_over_cross_member_y_17_19': round(2 * (x1 - x0), 1)},
            'statement': ('no stated in-plane obstruction between y 3 and y 20: up to 17 mm x 136.5 mm (2,320.5 mm2) gross; the carrier cross member '
                          'at y 17 to 19 lies against the B face, so that 2 mm strip takes no B-side part; conditional on the carrier and clip '
                          'layout (#65), which are PROPOSALs')},
        'bottom (y 164)': {
            'neighbours': [
                {'item': 'carrier rear cross member y 165 to 167, z -13.6 to -11.6, behind the B face (PROPOSAL #65)', 'distance_mm': 1.0},
                {'item': 'EL x 210 to 317 from y 164, z -4.2 to -4.6 (in front of the F face, 5.4 mm clear)', 'distance_mm': round(nb['EL']['bbox'][1] - y1, 2)},
                {'item': 'P from y 176 (z -11.8 to -13.4; its F face 0.2 mm behind the JR B face)', 'distance_mm': round(176 - y1, 2)},
                {'item': 'panel hardware row at y 185 (pots and switches on P)', 'distance_mm': round(185 - y1, 2)}],
            'jr_reserves_at_edge': [r['id'] for r in jr['reserves'] if r['rect'][3] >= 160],
            'panel_hardware_within_20mm': hw(lambda x, y: x0 <= x <= x1 and y1 < y <= y1 + 20),
            'gain_mm2': {'to_y_176': round((176 - y1) * (x1 - x0), 1), 'B_face_parts_excluded_over_cross_member_y_165_167': round(2 * (x1 - x0), 1)},
            'statement': ('up to 12 mm x 136.5 mm (1,638 mm2) gross to P\'s edge at y 176; P sits 0.2 mm behind the JR plane, so no '
                          'overlap; EL covers x 210 to 314 in front (F-side parts at most 5.4 mm tall there); the cross member at y 165 to 167 '
                          'takes the B side of a 2 mm strip; P hardware bodies near y 176 are NOT RUN; conditional on #65')}}
    out = {'status': 'UNVALIDATED DRAFT', 'rule': __doc__, 'jr_outline': jr['outline'], 'jr_plane_z_mm': [-10, -11.6],
           'inputs': {p: sha(ROOT / p) for p in ('design/partition/partition-input.json', 'design/panel/panel-params.json', 'design/grid/placements.lock.json')},
           'edges': edges,
           'total_gross_mm2_if_every_conditional_strip_holds': round(edges['right (x 314)']['gain_mm2']['to_x_317_as_P_and_EL'] + edges['top (y 20)']['gain_mm2']['to_clip_border_y_3']
                                                                     + edges['bottom (y 164)']['gain_mm2']['to_y_176'], 1),
           'jr_area_now_mm2': (x1 - x0) * (y1 - y0)}
    Path(out_p).write_text(json.dumps(out, indent=1) + '\n')
    for k, v in edges.items():
        print(k, v['gain_mm2'], v.get('panel_hardware_within_20mm', '')[:3] if v.get('panel_hardware_within_20mm') else '')
    print(out['total_gross_mm2_if_every_conditional_strip_holds'], out['jr_area_now_mm2'])


if __name__ == '__main__':
    main(sys.argv[1])
