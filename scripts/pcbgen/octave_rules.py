"""Pure parts of the octave adapter gate (DS-386, T11): the active adapters of the flat-link family, their footprint
inventory and the only custom rules an adapter may carry. Read by scripts/pcbgen/check_octave.py."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
LINK_FAMILY=ROOT/'design/partition/link-family.json'
# DS-386 (T11): footprint inventory per adapter. Old value 3 (the switch and the two GH headers J900114/J900116),
# new value 2 (the switch and one FH12 flat-link connector); reason: the flat-link family (DS-353, DS-376) replaced
# each adapter's two GH headers with one FH12 part.
FOOTPRINTS={'osc-octave-1':('J702001','SW101'),'osc-octave-3':('J702101','SW301'),'osc-octave-5':('J702201','SW501')}
# DS-290: the two FH12 land rules, by name, scope (J7?????) and value.
DECLARED_RULES=(
    ('fh12 same-footprint lands',"A.Type == 'Pad' && B.Type == 'Pad' && A.Reference == B.Reference && A.memberOfFootprint('J7?????')",'clearance','0.20mm'),
    ('fh12 land to track',"A.Type == 'Pad' && A.memberOfFootprint('J7?????') && (B.Type == 'Track' || B.Type == 'Arc')",'clearance','0.20mm'),
)
# DS-388 step B: the FH12 escape neck-down, scoped to the board's rule area pcbgen:<board>:fh12-neckdown (each J7?????
# courtyard grown 0.5 mm, ASSUMED): Default-class tracks enclosed by it may be 0.15 mm, every other track keeps 0.20 mm.
ESCAPE_AREA='pcbgen:{board}:fh12-neckdown'
ESCAPE_RULES=(
    ('fh12 escape neck-down width',"(A.Type == 'Track' || A.Type == 'Arc') && A.NetClass == 'Default' && A.enclosedByArea('"+ESCAPE_AREA+"')",'track_width','0.15mm'),
    ('track width outside fh12 escape',"(A.Type == 'Track' || A.Type == 'Arc') && !(A.NetClass == 'Default' && A.enclosedByArea('"+ESCAPE_AREA+"'))",'track_width','0.20mm'),
)


def active_boards(path=LINK_FAMILY):
    """The octave adapters of the flat-link family: O1 to O5 less the retired boards of link-family.json."""
    retired=json.loads(Path(path).read_text())['projection']['retired_boards']
    return [f'osc-octave-{i}' for i in range(1,6) if f'O{i}' not in retired]


def declared_rules(bid):
    """The only custom rules adapter `bid` may carry, in order: the DS-290 land rules, then the DS-388 escape rules."""
    return [(name,cond.replace('{board}',bid),kind,value) for name,cond,kind,value in DECLARED_RULES+ESCAPE_RULES]


def declared_rule_lines(bid):
    return [f'(rule "{name}" (condition "{cond}") (constraint {kind} (min {value})))' for name,cond,kind,value in declared_rules(bid)]


def verify_rules(text,bid):
    """The custom rule file holds `(version 1)` and exactly the declared rules, in order; comments aside."""
    lines=[l.strip() for l in text.splitlines() if l.strip() and not l.strip().startswith('#')]
    if not lines or lines[0]!='(version 1)':raise ValueError('custom rules: version line differs')
    if lines[1:]!=declared_rule_lines(bid):raise ValueError('undeclared or changed custom rules')
    return [name for name,_,_,_ in declared_rules(bid)]
