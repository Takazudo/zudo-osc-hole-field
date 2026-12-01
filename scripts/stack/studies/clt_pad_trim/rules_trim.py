"""CLT socket pad shortening (DS-308), stage 3 rule step: write the scoped hole_clearance rule into the rebuilt EL copies.
Host python, repository root. Manager clarification of the brief (stage 0 accepted, 4c7271ff): EL had no rule file and
no variant rule step, so this step creates <board>.kicad_dru holding only this rule; the .kicad_pro (board
min_hole_clearance 0.25 mm for every other pair) is not touched. The condition is the one stage 1 proved (probe.json).
Refuses to overwrite an existing rule file.
Usage: rules_trim.py BOARD_DIR [BOARD_DIR ...]"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
PROBE = ROOT / 'scripts/stack/studies/clt_pad_trim/probe.json'
NAME = 'osc-stage-optical'
COMMENT = ('# DS-308 (owner decision, option B): project deviation from Samtec layout rev J fig 5; CLT socket pads shortened '
           '0.07 mm on the NPTH side, pad to own NPTH 0.20 mm nominal. Only a socket pad against an NPTH of its own '
           'footprint instance; the 0.25 mm board minimum stands for every other pair. Condition proved by '
           'scripts/stack/studies/clt_pad_trim/probe.json')


def text():
    cond = json.loads(PROBE.read_text())['chosen']
    assert cond == "A.Type == 'Pad' && B.Type == 'Pad' && A.Parent == B.Parent && A.memberOfFootprint('J60?01')", cond
    return ('(version 1)\n' + COMMENT + '\n'
            f'(rule "clt socket pad to own npth" (condition "{cond}") (constraint hole_clearance (min 0.2mm)))\n')


def main(dirs):
    t = text()
    for d in dirs:
        p = Path(d) / f'{NAME}.kicad_dru'
        if p.exists():
            raise SystemExit(f'STOP: {p} exists')
        p.write_text(t)
        print(p)


if __name__ == '__main__':
    main(sys.argv[1:])
