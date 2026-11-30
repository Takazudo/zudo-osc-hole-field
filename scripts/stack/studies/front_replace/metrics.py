"""Metrics of a JL or JR layout for the front-board re-placement (brief Revision 3), one tool for today's board and for
every candidate: M1 and M2 (front_evict/metrics_front.py measure, unchanged), ratsnest (the same per-net minimum
spanning trees over pad centres), and M3.

  M1  each bypass rail pad within 3.0 mm of the IC pad on that net (io-partition decouples_ref), same face
  M2  amplifier inverting-input pads: every other pad on the net within 5.0 mm of the amplifier pin, same face
  M3  reported goal (not a gate): resistors, capacitors, diodes and transistors (reference R, C, D or Q; ICs are not
      counted) with a pad on a signal net that also reaches a jack pin; ground and supply nets are left out and every
      excluded jack net is listed by name. Distance: pad centre to the nearest jack pin centre on that net, in plan,
      either face; a part with several qualifying pads takes its smallest distance. Met: 10 mm or less. Goal 50 %.
      Movable parts are the figure; fixed parts (the panel LEDs) are reported beside it.
Host python. Usage: metrics.py BOARD EXTRACT.json OUT.json"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import metrics_front as MF  # noqa: E402

F = C.F
M3_MM = 10.0
M3_GOAL = 0.50


def m3(fps):
    jacks = [f for f in fps if C.pkg(f).startswith('Jack_')]
    jack_pins = {}
    for f in jacks:
        for p in f['pads']:
            if p['net']:
                jack_pins.setdefault(p['net'], []).append((f['ref'], p['num'], tuple(p['wxy'])))
    excluded = sorted(n for n in jack_pins if not F.sig(n))
    rows = []
    for f in fps:
        r = f['ref']
        if not r[:1] in ('R', 'C', 'D', 'Q') or C.pkg(f).startswith('Jack_'):
            continue
        best = None
        for p in f['pads']:
            n = p['net']
            if not F.sig(n) or n not in jack_pins:
                continue
            for jr, jn, jxy in jack_pins[n]:
                dd = math.dist(p['wxy'], jxy)
                if best is None or dd < best[0]:
                    best = (dd, p['num'], n, jr, jn)
        if best is None:
            continue
        rows.append({'ref': r, 'movable': C.movable(f), 'face': 'rear' if f['back'] else 'front', 'distance_mm': round(best[0], 3),
                     'pad': best[1], 'net': best[2], 'jack': best[3], 'jack_pin': best[4], 'met': best[0] <= M3_MM + 1e-9})
    mv = [x for x in rows if x['movable']]
    fx = [x for x in rows if not x['movable']]
    return {'counted_movable': len(mv), 'met_movable': sum(x['met'] for x in mv),
            'fraction_movable': round(sum(x['met'] for x in mv) / len(mv), 4) if mv else None,
            'counted_fixed': len(fx), 'met_fixed': sum(x['met'] for x in fx),
            'fraction_all': round(sum(x['met'] for x in rows) / len(rows), 4) if rows else None,
            'goal': M3_GOAL, 'threshold_mm': M3_MM, 'jacks': len(jacks), 'jack_signal_nets': len(jack_pins) - len(excluded),
            'excluded_jack_nets': excluded, 'excluded_net_rule': {'ground': list(F.GROUND), 'supply': list(F.RAILS),
                                                                  'also': 'nets named unconnected-...'},
            'parts': sorted(rows, key=lambda x: x['ref'])}


def main(board, extract, out):
    fps = [f for f in C.jload(extract)['footprints'] if f['ref']]
    io = F.load_io()
    m1, m2, sig_mm, rail_mm = MF.measure(fps, io)
    res = {'board': board, 'extract': Path(extract).name, 'rule': __doc__.split('Host python')[0].strip(),
           'M1': {'pairs': len(m1), 'met': sum(x['met'] for x in m1), 'missed': sorted(x['cap'] for x in m1 if not x['met']), 'rows': m1},
           'M2': {'pads': len(m2), 'met': sum(x['met'] for x in m2),
                  'fraction': round(sum(x['met'] for x in m2) / len(m2), 4) if m2 else None, 'rows': m2},
           'M3': m3(fps),
           'ratsnest': {'signals_mm': sig_mm, 'rails_and_ground_mm': rail_mm}}
    C.write(out, res)
    print(board, 'M1', res['M1']['met'], '/', res['M1']['pairs'], 'M2', res['M2']['met'], '/', res['M2']['pads'],
          'M3', res['M3']['met_movable'], '/', res['M3']['counted_movable'], res['M3']['fraction_movable'], 'ratsnest', sig_mm)


if __name__ == '__main__':
    main(*sys.argv[1:4])
