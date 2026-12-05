"""JR relaxed-guard relief study (DS-337) stage 4: one picture per run, the base against the run's scratch board.

Usage: run_picture.py BASE_PROOF_DIR RUN_PROOF_DIR BASE_TRIAL_DIR RUN_TRIAL_DIR LABEL OUT.svgz   (host python)
The whole board at the run's positions: pads (grey front, green-grey back), regions dashed; moved parts' courtyards
in orange at their new place with a thin orange line from the base centre; the base's unsited class 6 pins as red
circles (at base positions) and the run's as blue crosses (at run positions). Uses pictures.py's drawing helpers and
the class 6 record's Default-class pins with no via site (proof.py's unsited signal pins). Gzipped SVG with a fixed header time (byte-stable). Figures are unsited pins, not open
connections. Unvalidated draft tooling.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pictures as PI  # noqa: E402
import proof as P  # noqa: E402


def signal_unsited(t):
    rec = json.loads((Path(t) / 'route/stage2/rec-6-fanout.json').read_text())
    return [(p['pin'], tuple(p.get('xy') or [])) for p in rec['pins'] if p.get('sited') is False and 'skipped' not in p and p['class'] == 'Default']


def main(base_d, run_d, base_t, run_t, label, out_p):
    B0, Bx = P.board('jr', base_d), P.board('jr', run_d)
    dump = json.loads((Path(run_d) / 'oracle.json').read_text())
    pos = {f"{q['ref']}.{q['pad']}": (q['xy'][0] / 1e6, q['xy'][1] / 1e6) for q in dump['pads']}
    pos0 = {f"{r}.{q['pad']}": q['c'] for r, p in B0.parts.items() for q in p['pads']}
    moved = sorted((r for r in B0.parts if Bx.parts[r]['xy'] != B0.parts[r]['xy'] or Bx.parts[r]['side'] != B0.parts[r]['side']), key=PI.L.natural)
    ub, ua = signal_unsited(base_t), signal_unsited(run_t)
    xs = [v for e in dump['edges'] for v in (e[0] / 1e6, e[2] / 1e6)]
    ys = [v for e in dump['edges'] for v in (e[1] / 1e6, e[3] / 1e6)]
    x0, y0, x1, y1 = min(xs) - 2, min(ys) - 2, max(xs) + 2, max(ys) + 10
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{(x1 - x0) * 6:.0f}" height="{(y1 - y0) * 6:.0f}" viewBox="{x0:.3f} {y0:.3f} {x1 - x0:.3f} {y1 - y0:.3f}">',
         f'<rect x="{x0:.3f}" y="{y0:.3f}" width="{x1 - x0:.3f}" height="{y1 - y0:.3f}" fill="#fff"/>']
    for e in dump['edges']:
        o.append(f'<line x1="{e[0] / 1e6:.3f}" y1="{e[1] / 1e6:.3f}" x2="{e[2] / 1e6:.3f}" y2="{e[3] / 1e6:.3f}" stroke="#000" stroke-width="0.2"/>')
    for inst, rg in sorted(Bx.regions.items()):
        for side, g in sorted(rg.items()):
            o.append(f'<path d="{PI.poly_path(g)}" fill="none" stroke="{"#2a6fdb" if side == "F.Cu" else "#8a2be2"}" stroke-width="0.1" stroke-dasharray="0.8 0.5"/>')
    for r, p in sorted(Bx.parts.items()):
        for q in p['pads']:
            if q['g'] is not None:
                o.append(f'<path d="{PI.poly_path(q["g"])}" fill="{"#ccc" if "F.Cu" in q["layers"] else "#b0c4b0"}"/>')
    for r in moved:
        a, b = B0.parts[r]['xy'], Bx.parts[r]['xy']
        o.append(f'<line x1="{a[0]:.3f}" y1="{a[1]:.3f}" x2="{b[0]:.3f}" y2="{b[1]:.3f}" stroke="#e07b00" stroke-width="0.08"/>')
        for side, g in sorted(Bx.parts[r]['cy'].items()):
            o.append(f'<path d="{PI.poly_path(g)}" fill="none" stroke="#e07b00" stroke-width="0.15"/>')
    for pin, xy in ub:
        c = pos0.get(pin) or xy
        o.append(f'<circle cx="{c[0]:.3f}" cy="{c[1]:.3f}" r="0.5" fill="none" stroke="#d62728" stroke-width="0.15"/>')
    for pin, xy in ua:
        c = pos.get(pin) or xy
        o.append(f'<path d="M{c[0] - 0.4:.3f},{c[1] - 0.4:.3f} L{c[0] + 0.4:.3f},{c[1] + 0.4:.3f} M{c[0] - 0.4:.3f},{c[1] + 0.4:.3f} '
                 f'L{c[0] + 0.4:.3f},{c[1] - 0.4:.3f}" stroke="#1f5fbf" stroke-width="0.15"/>')
    o.append(f'<text x="{x0 + 1:.3f}" y="{y1 - 5:.3f}" font-size="2" font-family="sans-serif">{label}: {len(moved)} parts moved (orange); '
             f'unsited signal pins {len(ub)} on the base (red circles) and {len(ua)} on this run (blue crosses)</text>')
    o.append(f'<text x="{x0 + 1:.3f}" y="{y1 - 2.6:.3f}" font-size="1.4" font-family="sans-serif">Unsited pins are class 6 pins with no via site, '
             f'not open connections; the two counts are on different connection sets. Pads at this run\'s positions; dashed: regions.</text>')
    o.append(f'<text x="{x0 + 1:.3f}" y="{y1 - 0.8:.3f}" font-size="1.4" font-family="sans-serif">Scratch, not a candidate. Unvalidated draft.</text>')
    o.append('</svg>\n')
    Path(out_p).parent.mkdir(parents=True, exist_ok=True)
    Path(out_p).write_bytes(PI.gz('\n'.join(o)))
    print(json.dumps({'label': label, 'moved': len(moved), 'unsited_base': len(ub), 'unsited_run': len(ua)}))


if __name__ == '__main__':
    main(*sys.argv[1:7])
