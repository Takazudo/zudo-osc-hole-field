"""Pure parts of the stage-optical gate (DS-392 (2)): the only custom rules EL may carry and its CLT socket areas.
Read by scripts/pcbgen/check_stage_optical.py."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
BOARD_ID='osc-stage-optical'
SOCKET_AREA='pcbgen:{board}:socket-neckdown'
# DS-308: CLT socket pad to its own NPTH.
NPTH_RULES=(
    ('clt socket pad to own npth',"A.Type == 'Pad' && B.Type == 'Pad' && A.Parent == B.Parent && A.memberOfFootprint('J60?01')",'hole_clearance','0.2mm'),
)
# DS-392 (2) a1: Default-class tracks enclosed by a socket area (each J60?01 courtyard grown 0.5 mm, ASSUMED) may be
# 0.15 mm, every other track keeps 0.20 mm; Rails and Ground never neck. a2: Default-to-Default clearance 0.15 mm
# between items both enclosed by a socket area.
SOCKET_RULES=(
    ('socket neck-down width',"(A.Type == 'Track' || A.Type == 'Arc') && A.NetClass == 'Default' && A.enclosedByArea('"+SOCKET_AREA+"')",'track_width','0.15mm'),
    ('track width outside socket areas',"(A.Type == 'Track' || A.Type == 'Arc') && !(A.NetClass == 'Default' && A.enclosedByArea('"+SOCKET_AREA+"'))",'track_width','0.20mm'),
    ('socket default-to-default clearance',"A.NetClass == 'Default' && B.NetClass == 'Default' && A.enclosedByArea('"+SOCKET_AREA+"') && B.enclosedByArea('"+SOCKET_AREA+"')",'clearance','0.15mm'),
)


def declared_rules(bid=BOARD_ID):
    # DS-403: the socket rules apply only while neckdown-areas.json el_socket_neckdown lists the board.
    rules=NPTH_RULES+(SOCKET_RULES if bid in socket_spec()['boards'] else ())
    return [(name,cond.replace('{board}',bid),kind,value) for name,cond,kind,value in rules]


def declared_rule_lines(bid=BOARD_ID):
    return [f'(rule "{name}" (condition "{cond}") (constraint {kind} (min {value})))' for name,cond,kind,value in declared_rules(bid)]


def verify_rules(text,bid=BOARD_ID):
    """The custom rule file holds `(version 1)` and exactly the declared rules, in order; comments aside."""
    lines=[l.strip() for l in text.splitlines() if l.strip() and not l.strip().startswith('#')]
    if not lines or lines[0]!='(version 1)':raise ValueError('custom rules: version line differs')
    if lines[1:]!=declared_rule_lines(bid):raise ValueError('undeclared or changed custom rules')
    return [name for name,_,_,_ in declared_rules(bid)]


def socket_spec():
    return json.loads((ROOT/'design/partition/neckdown-areas.json').read_text())['el_socket_neckdown']
