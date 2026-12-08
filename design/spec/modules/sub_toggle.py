"""The SUB toggle core (DS-297 option (a); in FA scope by DS-354): a transform of the finished, TSSOP-split specification.

Tracked port of scripts/stack/studies/sub_toggle_variant/sub_core.py (FA stage 1b step 2); io_partition.split_tssop_instances
applies it. UNRESOLVED series lines of spec.json stay UNRESOLVED (MPN blank), as DS-354 requires.


transform(families, instances) acts on what design.spec.instrument.specification() returns, after finish() and
refine(), on the oscillator_tssop_o2 and oscillator_tssop_o4 families only. It patches and wraps nothing of design/spec;
it returns new Family objects with the parts of design/stack/sub-toggle/spec.json:

- parts.added_K: 17 parts per family, designators from the declared table DESIGNATORS (RB35..RB43, U19..U21,
  C54..C60 as ordinals; provisional until ST-11), each checked unused and of the family's own form;
- parts.added_P: the 2MS3T1B1M2QES toggle under the selector's reference (SW201, SW401), pins 3 PUL, 2 AGND, 1 -2;
- parts.changed: PULSE_CMP half B pins 5/6/7, PUL_SCALE IN+ (OPA4196IDR unit 4 pin 12), R_OCT_SER pin 1 to AGND;
- parts.removed: OCT_SELECTOR (SRBV160803);
- gating.schmitt_packing, unit by unit (SCHMITT_UNITS): the five spare sections of the SYNC SN74HC14DR take the
  first five sections of gating.schmitt_sections; the added SN74HC14DR takes the last two in units 1 and 2 and
  keeps units 3 to 6 spare (input AGND, output open, the project convention), unit 7 power.
The clock_node.pulse netlist (the rejected alternative) is not used.
"""
import json
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SPEC = ROOT / 'design/stack/sub-toggle/spec.json'
FAMILIES = {'oscillator_tssop_o2': 'O2', 'oscillator_tssop_o4': 'O4'}
LIB = 'zudo-osc-hole-field'
SUB_STATUS = 'SUB variant transform (brief D, DS-297); provisional until ST-11'

# Declared designator table (DS-297 (4)): ordinals per family; the reference is prefix + index*100 + ordinal.
DESIGNATORS = {
    'R_SUB_A_PULL': ('RB', 35), 'R_SUB_A_SER': ('RB', 36), 'R_SUB_B_PULL': ('RB', 37), 'R_SUB_B_SER': ('RB', 38),
    'R_SAW_PULL': ('RB', 39), 'R_SUB_TH_TOP': ('RB', 40), 'R_SUB_TH_BOT': ('RB', 41), 'R_SUB_TH_HYS': ('RB', 42),
    'R_SUB_ISO': ('RB', 43),
    'U_SUB_FF': ('U', 19), 'U_SUB_NAND': ('U', 20), 'U_SUB_SCHMITT1': ('U', 21),
    'C_SUB_A_DB': ('C', 54), 'C_SUB_B_DB': ('C', 55), 'C_DEC_SUB_FF': ('C', 56), 'C_DEC_SUB_NAND': ('C', 57),
    'C_DEC_SUB_SCHMITT': ('C', 58),
}
DECLARED_RANGES = {'RB': range(35, 44), 'U': range(19, 22), 'C': range(54, 61)}

SYNC_SCHMITT = 'gate_trigger_input_J_O1_1V_SYNC__U_INV'
# SN74HC14DR sections: unit -> (input pin, output pin), from the project symbol
HC14 = {1: ('1', '2'), 2: ('3', '4'), 3: ('5', '6'), 4: ('9', '8'), 5: ('11', '10'), 6: ('13', '12')}
# gating.schmitt_sections index -> (package, unit); five into the SYNC package's spare units, two into the added one
SCHMITT_UNITS = {0: ('SYNC', 2), 1: ('SYNC', 3), 2: ('SYNC', 4), 3: ('SYNC', 5), 4: ('SYNC', 6),
                 5: ('U_SUB_SCHMITT1', 1), 6: ('U_SUB_SCHMITT1', 2)}
HC74_UNITS = {1: ('1', '2', '3', '4', '5', '6'), 2: ('8', '9', '10', '11', '12', '13'), 3: ('7', '14')}
HC00_UNITS = {1: ('1', '2', '3'), 2: ('4', '5', '6'), 3: ('8', '9', '10'), 4: ('11', '12', '13'), 5: ('7', '14')}
MANUFACTURER = {'SN74HC74DR': 'Texas Instruments', 'SN74HC00DR': 'Texas Instruments', 'SN74HC14DR': 'Texas Instruments',
                'RC0603FR-0710KL': 'Yageo', 'RC0603FR-071KL': 'Yageo', 'RT0603BRD07100KL': 'Yageo',
                'GRM188R71H104KA93D': 'Murata', '2MS3T1B1M2QES': 'Dailywell'}
GLOBAL = {'+5V', 'AGND', '+12V', '-12V'}


class Stop(ValueError):
    pass


def spec():
    return json.loads(SPEC.read_text())


def key_of(k):
    return k.split(' ')[0]


def symbol_for(item):
    mpn = item['mpn']
    if mpn.startswith('UNRESOLVED'):
        return f'{LIB}:RT0603BRD07100KL', ''  # the series line's symbol, MPN carried blank as for R_PUL_PULL
    return f'{LIB}:{mpn}', mpn


def grid(n):
    """Schematic positions for the appended parts: two rows below the family's lowest row (y 713.74), 63.5 mm apart."""
    return 45.72 + 63.5 * (n % 16), 751.84 + 38.1 * (n // 16)


def check_table(family, instance_index):
    """Each declared designator unused, of the family's own form; returns the references."""
    used = {}
    for p in family.parts:
        used.setdefault((p.prefix, p.ordinal), p.key)
    prefixes = {p.prefix for p in family.parts}
    refs = {}
    for k, (pre, n) in DESIGNATORS.items():
        if pre not in prefixes or n not in DECLARED_RANGES[pre] or not 1 <= n <= 99:
            raise Stop(f'{k}: {pre}{n} is not of the family form or not in the declared table')
        if (pre, n) in used:
            raise Stop(f'{k}: {pre}{n} already used by {used[(pre, n)]}')
        refs[k] = f'{pre}{instance_index * 100 + n}'
    if len(set(refs.values())) != len(refs):
        raise Stop('declared designators collide')
    return refs


def new_parts(family, s, n0):
    """The added parts of parts.added_K and parts.added_P, appended after the existing ones."""
    out, n = [], n0
    added = {key_of(x['key']): x for x in s['parts']['added_K']}
    if set(added) != set(DESIGNATORS):
        raise Stop(f'parts.added_K keys differ from the declared table: {sorted(set(added) ^ set(DESIGNATORS))}')
    sections = s['gating']['schmitt_sections']

    def part(key, item, unit, pins, role, island='OSC_CORE:${SHEETNAME}', extra=None):
        nonlocal n
        pre, ordinal = DESIGNATORS[key]
        sym, mpn = symbol_for(item)
        x, y = grid(n)
        n += 1
        attrs = {'Role': f'oscillator:{role}', 'MPN': mpn, 'Manufacturer': MANUFACTURER.get(mpn, ''), 'LCSC': '',
                 'Island': island, 'PanelUid': '', 'BoardRegion': 'core', 'SubVariant': SUB_STATUS, **(extra or {})}
        value = item.get('value', mpn)
        return replace(family.parts[0], key=f'{key}.{unit}', symbol=sym, prefix=pre, ordinal=ordinal, unit=unit,
                       x=x, y=y, pins=pins, value=value, footprint=f'{LIB}:{"R0603" if pre == "RB" else item["footprint"]}',
                       rotation=0, attributes=attrs, panel_ref='', page=1, panel_refs={}, dnp=False, in_bom=True,
                       on_board=True, abstract=False)
    # flip-flop: divider.pins, units from the symbol
    fpins = s['divider']['pins']
    for u, pins in HC74_UNITS.items():
        out.append(part('U_SUB_FF', added['U_SUB_FF'], u, {p: fpins[p] for p in pins}, 'U_SUB_FF'))
    npins = s['gating']['nand_pins']
    for u, pins in HC00_UNITS.items():
        out.append(part('U_SUB_NAND', added['U_SUB_NAND'], u, {p: npins[p] for p in pins}, 'U_SUB_NAND'))
    # added SN74HC14DR, unit by unit
    for u in range(1, 7):
        idx = next((i for i, (pkg, uu) in SCHMITT_UNITS.items() if pkg == 'U_SUB_SCHMITT1' and uu == u), None)
        i, o = HC14[u]
        if idx is None:
            pins, role = {i: 'AGND', o: None}, 'unused grounded Schmitt'
        else:
            pins, role = {i: sections[idx]['in'], o: sections[idx]['out']}, f'U_SUB_SCHMITT1 ({sections[idx]["role"]})'
        out.append(part('U_SUB_SCHMITT1', added['U_SUB_SCHMITT1'], u, pins, role))
    out.append(part('U_SUB_SCHMITT1', added['U_SUB_SCHMITT1'], 7, {'7': 'AGND', '14': '+5V'}, 'U_SUB_SCHMITT1'))
    for k, item in added.items():
        if k.startswith('U_'):
            continue
        extra = {'Decouples': {'C_DEC_SUB_FF': 'U_SUB_FF', 'C_DEC_SUB_NAND': 'U_SUB_NAND',
                               'C_DEC_SUB_SCHMITT': 'U_SUB_SCHMITT1'}[k]} if k.startswith('C_DEC') else None
        out.append(part(k, item, 0, dict(item['pins']), k, extra=extra))
    return out, n


def toggle_part(family, s, selector, instance):
    item = s['parts']['added_P'][0]
    if item['pins'] != s['toggle']['pins']:
        raise Stop('parts.added_P and toggle.pins differ')
    return replace(selector, key='SUB_TOGGLE.0', symbol=f'{LIB}:{item["mpn"]}', prefix='SW', ordinal=selector.ordinal,
                   unit=0, pins=dict(item['pins']), value=item['mpn'], footprint=f'{LIB}:{item["footprint"]}',
                   attributes={'Role': 'oscillator:SUB_TOGGLE', 'MPN': item['mpn'], 'Manufacturer': 'Dailywell', 'LCSC': '',
                               'Island': 'IO_CONTROL:${SHEETNAME}', 'PanelUid': selector.attributes['PanelUid'],
                               'BoardRegion': 'control', 'SubVariant': SUB_STATUS},
                   panel_ref='', panel_refs={instance: selector.panel_refs[instance]})


def transform_family(family, instance):
    s = spec()
    refs = check_table(family, instance.index)
    parts = list(family.parts)
    by_key = {p.key: i for i, p in enumerate(parts)}
    sel = [i for i, p in enumerate(parts) if p.key.split('.')[0] == 'OCT_SELECTOR']
    if len(sel) != 1 or parts[sel[0]].value != 'SRBV160803':
        raise Stop(f'{family.name}: OCT_SELECTOR not found once')
    selector = parts[sel[0]]

    def change(key, pin, frm, to):
        i = by_key[key]
        p = parts[i]
        if p.pins.get(pin, '<absent>') != frm:
            raise Stop(f'{family.name} {key} pin {pin}: {p.pins.get(pin)!r}, spec.json says {frm!r}')
        parts[i] = replace(p, pins={**p.pins, pin: to}, attributes={**p.attributes, 'SubVariant': SUB_STATUS})
    # parts.changed
    pul_scale = [p.key for p in parts if p.attributes.get('Role') == 'oscillator:PUL_SCALE']
    if len(pul_scale) != 1:
        raise Stop(f'{family.name}: PUL_SCALE section not found once')
    pin_of = {('PULSE_CMP', '5'): ('PULSE_CMP.2', '5'), ('PULSE_CMP', '6'): ('PULSE_CMP.2', '6'),
              ('PULSE_CMP', '7'): ('PULSE_CMP.2', '7'), ('PUL_SCALE', 'IN+'): (pul_scale[0], '12'),
              ('R_OCT_SER', '1'): ('R_OCT_SER.0', '1')}
    for c in s['parts']['changed']:
        key, pin = pin_of[(c['part'].split(' ')[0], c['pin'])]
        change(key, pin, c['from'], c['to'])
    # gating.schmitt_packing: the five spare sections of the SYNC SN74HC14DR
    sections = s['gating']['schmitt_sections']
    for idx, (pkg, u) in SCHMITT_UNITS.items():
        if pkg != 'SYNC':
            continue
        key = f'{SYNC_SCHMITT}.{u}'
        i, o = HC14[u]
        p = parts[by_key[key]]
        if p.pins != {i: 'AGND', o: None} or p.attributes.get('Role') != 'oscillator:unused grounded Schmitt':
            raise Stop(f'{family.name} {key}: not a spare section ({p.pins})')
        parts[by_key[key]] = replace(p, pins={i: sections[idx]['in'], o: sections[idx]['out']},
                                     attributes={**p.attributes, 'Role': f'oscillator:SUB Schmitt ({sections[idx]["role"]})',
                                                 'Island': 'OSC_CORE:${SHEETNAME}', 'SubVariant': SUB_STATUS})
    # parts.removed: OCT_SELECTOR; parts.added_P: the toggle keeps its reference
    toggle = toggle_part(family, s, selector, instance.name)
    del parts[sel[0]]
    added, _ = new_parts(family, s, 0)
    parts += [toggle] + added
    # spec.json octave_input.reference_effect: OSC_OCT0..5 lose the O2/O4 selector branches, so a global net that no
    # pin of the transformed family uses is no longer declared by it.
    nets = {n for p in parts for n in p.pins.values() if n}
    return replace(family, parts=tuple(parts), global_nets=tuple(n for n in family.global_nets if n in nets)), refs


def transform(families, instances):
    """The hook for project_boards.project() and the SUB master: O2 and O4 families only, everything else unchanged."""
    by_family = {i.family: i for i in instances}
    out = []
    for f in families:
        if f.name in FAMILIES and f.name in by_family:
            inst = by_family[f.name]
            if inst.name != FAMILIES[f.name] or sum(i.family == f.name for i in instances) != 1:
                raise Stop(f'{f.name}: not the single family of {FAMILIES[f.name]}')
            f, _ = transform_family(f, inst)
        out.append(f)
    return tuple(out) if isinstance(families, tuple) else out, instances


def designator_table(families, instances):
    by_family = {i.family: i for i in instances}
    return {FAMILIES[f.name]: check_table(f, by_family[f.name].index) for f in families if f.name in FAMILIES}


def local(net, inst):
    return net if net is None or net in GLOBAL or net.startswith('OSC_') else f'/{inst}/{net}'


def declared_changes(families, instances):
    """The declared pin-level difference of the SUB master against the tracked master, from spec.json:
    {(ref, pin): (before, after)} with '<absent>' for a pin that does not exist on that side."""
    s = spec()
    by_family = {i.family: i for i in instances}
    fam = {f.name: f for f in families}
    from scripts.schgen.core import designator
    out = {}
    for fname, inst_name in FAMILIES.items():
        f, inst = fam[fname], by_family[fname]
        refs = check_table(f, inst.index)
        dref = {p.key: designator(p, inst) for p in f.parts}
        new, _ = new_parts(f, s, 0)
        for p in new:
            r = f'{DESIGNATORS[p.key.split(".")[0]][0]}{inst.index * 100 + DESIGNATORS[p.key.split(".")[0]][1]}'
            assert r == refs[p.key.split('.')[0]]
            for pin, net in p.pins.items():
                out[(r, pin)] = ('<absent>', local(net, inst_name))
        sel = next(p for p in f.parts if p.key == 'OCT_SELECTOR.0')
        sref = dref[sel.key]
        newpins = s['parts']['added_P'][0]['pins']
        for pin, net in sel.pins.items():
            out[(sref, pin)] = (local(net, inst_name), local(newpins[pin], inst_name) if pin in newpins else '<absent>')
        pul_scale = next(p.key for p in f.parts if p.attributes.get('Role') == 'oscillator:PUL_SCALE')
        pin_of = {('PULSE_CMP', '5'): ('PULSE_CMP.2', '5'), ('PULSE_CMP', '6'): ('PULSE_CMP.2', '6'),
                  ('PULSE_CMP', '7'): ('PULSE_CMP.2', '7'), ('PUL_SCALE', 'IN+'): (pul_scale, '12'),
                  ('R_OCT_SER', '1'): ('R_OCT_SER.0', '1')}
        for c in s['parts']['changed']:
            key, pin = pin_of[(c['part'].split(' ')[0], c['pin'])]
            out[(dref[key], pin)] = (local(c['from'], inst_name), local(c['to'], inst_name))
        for idx, (pkg, u) in SCHMITT_UNITS.items():
            if pkg != 'SYNC':
                continue
            i, o = HC14[u]
            r = dref[f'{SYNC_SCHMITT}.{u}']
            sec = s['gating']['schmitt_sections'][idx]
            out[(r, i)] = ('AGND', local(sec['in'], inst_name))
            out[(r, o)] = (None, local(sec['out'], inst_name))
    return out
