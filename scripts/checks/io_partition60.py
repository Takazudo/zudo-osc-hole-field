#!/usr/bin/env python3
"""Fail-closed source/package/net boundary and courtyard necessary-condition audit."""
from __future__ import annotations
import argparse
from collections import defaultdict, Counter
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from design.spec.instrument import specification
from design.spec.cells._builder import load_symbol
from design.spec.modules.io_partition import AMP_MAPS
from scripts.schgen.core import designator, parse, tokens, children
from scripts.schgen.verify_netlist import verify
from scripts.checks.prepartition54 import canonical_netlist_sha256

OUT = ROOT/'design/reports/io-partition.json'
RAILS = {'+12V','-12V','+5V','AGND'}


def power_requirements(contract, supply):
    """Read current requirements, keeping delivery minima separate from limits.

    The architecture producer owns load accounting and transient derivation.
    This projection is metadata, not a fresh source-capacity qualification.
    """
    if supply['contract'] != contract:
        raise ValueError('supply architecture report does not match authored contract')
    req = contract['source_requirement']
    selected = supply['selected_requirement']
    rails = RAILS - {'AGND'}
    def positive_map(values, name):
        if set(values) != rails or any(isinstance(v, bool) or not isinstance(v, (int, float))
                                      or not math.isfinite(v) or v <= 0 for v in values.values()):
            raise ValueError(f'invalid {name} rail requirements')
        return values
    continuous = positive_map(selected['minimum_continuous_mA'], 'continuous')
    transient = positive_map(selected['minimum_transient_mA'], 'transient')
    maximum = positive_map(req['maximum_delivered_current_mA'], 'maximum delivered')
    capacitance = positive_map(req['nominal_capacitance_ceiling_uF'], 'capacitance')
    if continuous != req['minimum_continuous_current_mA']:
        raise ValueError('supply continuous requirement disagrees with authored contract')
    if any(not continuous[r] <= transient[r] < maximum[r] for r in rails):
        raise ValueError('invalid continuous/transient/maximum delivery ordering')
    return_mA = sum(maximum.values())
    recorded_return = selected['worst_single_return_contact_A']
    if (isinstance(recorded_return, bool) or not isinstance(recorded_return, (int, float))
            or not math.isfinite(recorded_return)
            or not math.isclose(recorded_return * 1000, return_mA, rel_tol=0, abs_tol=1e-9)):
        raise ValueError('supply return requirement disagrees with delivered-current sum')
    rows = {r: {'current_mA': {
        'whole_domain_transient_requirement': transient[r],
        'whole_domain_maximum_delivered_current': maximum[r],
        'status': 'Minimum delivery and maximum interface limit are distinct requirements; not capacity or a per-contact allocation'},
        'capacitance_F': capacitance[r] / 1e6} for r in rails}
    rows['AGND'] = {'current_mA': {
        'whole_domain_maximum_return_magnitude': return_mA,
        'sum_of_rail_transient_minima': sum(transient.values()),
        'status': 'Conservative sum of maximum delivered rail magnitudes; transient-minima sum is not the return limit. No equal contact sharing or fault qualification'},
        'capacitance_F': None}
    return rows


def repacking_metadata(packages, units):
    extra_refs=sorted({u['ref'] for u in units if u['key'].startswith('IO_EXTRA_')})
    return {
        'current_repacking_added_packages':{'packages':[{'ref':r,'mpn':packages[r]['mpn']} for r in extra_refs],
            'scope':'Current IO_EXTRA source-marked packages, including later oscillator fanout repacking. Not an independent increment to add to the current ledger.'},
        'historical_issue60_increment':{'merge':'f6d2d6112d780a565cedafaea81b5644f46c3c24','package_counts':{'OPA4196IDR':4,'OPA4197IPWR':2},'planning_quiescent_delta_mA':{'+12V':16,'-12V':16,'+5V':0},'bypass_delta_uF':{'+12V':.6,'-12V':.6,'+5V':0},'basis':'Original issue60 checkpoint only: four OPA4196IDR at 1mA/rail and two OPA4197IPWR at 6mA/rail, full-temperature quiescent only. This is not the load of the current source-marked package list. Generated current worksheets, rail ledger and supply architecture are the current load authority.'},
        'power_requirement_sources':['design/power/supply-architecture-input.json','design/power/supply-architecture.json']}


@lru_cache(None)
def courtyard(footprint):
    path=ROOT/'footprints/kicad/zudo-osc-hole-field.pretty'/(footprint.split(':')[-1]+'.kicad_mod')
    tree,_=parse(tokens(path.read_text()))
    points=[]
    for node in tree:
        if not isinstance(node,list) or not node or node[0] not in ('fp_line','fp_rect','fp_poly'):continue
        layers=children(node,'layer')
        if not layers or layers[0][1] not in ('F.CrtYd','B.CrtYd'):continue
        for tag in ('start','end'):
            points.extend((float(p[1]),float(p[2])) for p in children(node,tag))
        for pts in children(node,'pts'):
            points.extend((float(p[1]),float(p[2])) for p in children(pts,'xy'))
    if not points:raise ValueError(f'missing linear courtyard: {path}')
    xs,ys=zip(*points);w=max(xs)-min(xs);h=max(ys)-min(ys)
    return {'width_mm':round(w,6),'height_mm':round(h,6),'area_mm2':round(w*h,6),
            'footprint_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'through_hole':bool(children(tree,'attr') and 'through_hole' in children(tree,'attr')[0])}


def reverse_jack_pad_area():
    """Disjoint opposite-face pad copper is an additional area lower bound."""
    path=ROOT/'footprints/kicad/zudo-osc-hole-field.pretty/Jack_3.5mm_QingPu_WQP518MA.kicad_mod'
    tree,_=parse(tokens(path.read_text()));pads=[]
    for p in children(tree,'pad'):
        if p[2]!='thru_hole':continue
        w,h=map(float,children(p,'size')[0][1:3]);x,y=map(float,children(p,'at')[0][1:3])
        if p[3]=='circle':area=math.pi*w*h/4
        elif p[3]=='rect':area=w*h
        elif p[3]=='oval':area=min(w,h)*(max(w,h)-min(w,h))+math.pi*min(w,h)**2/4
        else:raise ValueError('unsupported jack through-hole pad shape')
        pads.append((x,y,w,h,area))
    boxes=[];area=0
    for row in json.loads((ROOT/'design/grid/placements.lock.json').read_text())['placements']:
        if not row['uid'].startswith('J:'):continue
        if row['rot_deg']!=0:raise ValueError('unexpected jack rotation')
        for x,y,w,h,a in pads:
            x+=row['x_mm'];y+=row['y_mm'];box=(x-w/2,y-h/2,x+w/2,y+h/2)
            if any(box[0]<b[2] and b[0]<box[2] and box[1]<b[3] and b[1]<box[3] for b in boxes):raise ValueError('opposite jack pad areas overlap')
            boxes.append(box);area+=a
    return area


def source_data(families=None, instances=None):
    if families is None:families,instances=specification()
    byname={f.name:f for f in families};packages={};nets=defaultdict(list);sensitive=set();units=[]
    for inst in instances:
        f=byname[inst.family]
        stem_refs={p.key.rsplit('.',1)[0]:designator(p,inst) for p in f.parts}
        def netname(n):return n if n in f.global_nets else f'/{inst.name}/{n}'
        sensitive.update(netname(n) for n in f.sensitive_nets)
        for p in f.parts:
            if p.symbol.startswith('Fixture:') or p.abstract:continue
            ref=designator(p,inst)
            uid=p.attributes.get('PanelUid','').replace('${SHEETNAME}',inst.name)
            reg=p.attributes.get('BoardRegion','core')
            if reg=='selector':reg='selector_rear' if inst.name in ('O2','O4') else 'selector_front'
            island=p.attributes.get('Island','').replace('${SHEETNAME}',inst.name)
            q=packages.setdefault(ref,{'ref':ref,'instance':inst.name,'family':f.name,'mpn':p.attributes.get('MPN',''),
                    'symbol':p.symbol.split(':')[-1],'footprint':p.footprint,'dnp':p.dnp,
                    'panel_uid':uid,'decouples_ref':stem_refs.get(p.attributes.get('Decouples')),'units':[],'regions':set(),'islands':set(),
                    'courtyard':courtyard(p.footprint)})
            q['units'].append(p.unit);q['regions'].add(reg);q['islands'].add(island)
            units.append({'ref':ref,'unit':p.unit,'region':reg,'key':p.key,'role':p.attributes.get('Role',''),
                          'logical_key':p.attributes.get('LogicalCellKey') or p.key,
                          'pins':{k:netname(n) if n is not None else None for k,n in p.pins.items()}})
            library=load_symbol(p.symbol.split(':')[-1]);pin_types={v.number:v.electrical for v in library.units[p.unit]}
            for pin,n in p.pins.items():
                if n is not None:
                    nets[netname(n)].append({'ref':ref,'unit':p.unit,'pin':pin,'region':reg,'island':island,
                                           'role':p.attributes.get('Role',''),'type':pin_types[pin], 'uid':uid})
            if p.symbol.endswith(('OPA4196IDR','OPA4197IPWR','OPA4197IDR')) and p.unit in range(1,5):
                output,minus,_=AMP_MAPS[p.unit-1]
                if p.pins[minus] != p.pins[output]:sensitive.add(netname(p.pins[minus]))
    for p in packages.values():
        p['regions']=sorted(p['regions']);p['islands']=sorted(p['islands'])
    return packages,nets,sensitive,units


def assignment_errors(packages, assignments):
    errors=[];seen=Counter(row['ref'] for row in assignments)
    for ref in sorted(set(packages)|set(seen)):
        if seen[ref]!=1:errors.append(f'assignment count {ref}: {seen[ref]} (expected 1)')
        if ref not in packages:errors.append(f'unknown assigned package {ref}')
    for row in assignments:
        if row['ref'] in packages and packages[row['ref']]['regions'] != [row['region']]:
            errors.append(f"split/swapped package region {row['ref']}: source {packages[row['ref']]['regions']}, assigned {row['region']}")
    return errors


# MC04-S7 Revision 3 (circuit/orchestration/campaigns/osc-stack-20261114/mc04-s7-k-block-move-native-brief-20261121.md):
# a magnitude-indicator LED bridge net may cross one board boundary when the unit's op-amp, all four bridge diodes and
# its R_SENSE share one region and only the panel LED is in the other, and the op-amp is OPA4196IDR. Evidence:
# MC04-S4 case 5, design/reports/spice/input-buffer-vendor.json (sha256
# 12a0de40445d5156ccab2d583b45baa14f8b0420935ae57ca7a2f3d391654c9b): OPA4196 indicator loop 53.8 deg at 7.2 pF and
# 48.1 deg at 15 pF added; stage 1b screen scripts/stack/studies/mc04_s1b_indicator_loops/result.json (sha256
# 4058446308c49e1b044cf933eb788706c43782492fa7968ac12c6ed06574840c), which fails OPA4197 indicator units (30.9 deg),
# so they do not qualify. Every condition is read from the partition, not from the net name.
INDICATOR_BRIDGE_KIND = 'indicator_led_bridge_one_span'
INDICATOR_BRIDGE_MPN = 'OPA4196IDR'


def _ref_pins(nets):
    out = defaultdict(dict)
    for net, rows in nets.items():
        for m in rows:
            out[m['ref']][m['pin']] = net
    return out


def indicator_bridge_one_span(name, members, nets, regions, mpn, require_mpn=True):
    """None when `name` is a qualifying one-span OPA4196 indicator LED bridge net, else the failed condition.
    require_mpn=False drops the OPA4196 condition, for the panel-tie LED pair of DS-346 only."""
    led = [m for m in members if m['role'] == 'magnitude_indicator:LED']
    diodes = [m for m in members if m['role'].startswith('magnitude_indicator:D')]
    if len({m['ref'] for m in led}) != 1 or not diodes or len(led) + len(diodes) != len(members):
        return 'not the LED_A/LED_K node of a magnitude_indicator unit'
    if not all(m.get('uid') for m in led):
        return 'the LED is not a panel part (no panel UID)'
    pins = _ref_pins(nets)
    # the bridge diodes on this node lead to the unit's DRIVE (op-amp output) and SENSE (op-amp input) nets
    far = {n for d in diodes for pin, n in pins[d['ref']].items() if n != name}
    amps = {(m['ref'], m['unit']) for n in far for m in nets.get(n, ()) if m['role'] == 'magnitude_indicator:A'}
    if len(amps) != 1:
        return 'not the LED_A/LED_K node of a magnitude_indicator unit'
    amp_ref, amp_unit = next(iter(amps))
    unit_nets = {n for n in far if any(m['ref'] == amp_ref and m['unit'] == amp_unit for m in nets.get(n, ()))}
    if len(unit_nets) != 2:
        return 'not the LED_A/LED_K node of a magnitude_indicator unit'
    led_ref = led[0]['ref']
    led_nets = set(pins[led_ref].values())
    bridge = {m['ref'] for n in unit_nets for m in nets[n] if m['role'].startswith('magnitude_indicator:D')
              and set(pins[m['ref']].values()) - unit_nets <= led_nets}
    sense = {m['ref'] for n in unit_nets for m in nets[n] if m['role'] == 'magnitude_indicator:R_SENSE'}
    if len(bridge) != 4 or len(sense) != 1:
        return 'not a complete four-diode bridge with one R_SENSE'
    if require_mpn and mpn.get(amp_ref) != INDICATOR_BRIDGE_MPN:
        return f'indicator op-amp {amp_ref} is {mpn.get(amp_ref)}, not {INDICATOR_BRIDGE_MPN}'
    side = {regions.get(r) for r in bridge | sense | {amp_ref}}
    if len(side) != 1:
        return 'the op-amp, bridge diodes and R_SENSE are not in one region'
    if regions.get(led_ref) in side:
        return 'the panel LED is not in the other region'
    # front boards meet only at K, so one span means one end on K (core) and the other on a front region
    if len({m['region'] for m in members}) != 2 or 'core' not in side | {regions.get(led_ref)}:
        return 'the net crosses more than one board boundary'
    return None


# DS-346 (brief Addendum 4, 5c): panel-tie crossings of the S3 move. A kind is admitted only when it is listed in
# `panel_tie_kinds` of design/partition/k-block-relocation.json and every member belongs to an instance whose blocks
# are marked `panel_tie`; the panel part stays on a front board and the rest of the net is on K (core). Nothing is
# listed or marked yet, so these kinds match no net. Every other `_TIP` net stays forbidden.
PANEL_TIE_KINDS = ('panel_tie_input', 'panel_tie_output', 'panel_tie_clip_pair', 'panel_tie_led_pair')
# pin 1 of TMUX7412FRRPR is S1 (symbols/src/TMUX7412FRRPR.kicad_sym)
TIE_INPUT_SWITCH = {'TMUX7412FRRPR': {'1'}}
# the last 499 ohm isolation resistor of an output cell, jack-side pin
TIE_OUTPUT_RESISTOR = {('general_output:R_ISO_B', '2'): {'RC1210FR-07499RL'}}
CLIP_COMPARATOR = {'clip_detector:UN', 'clip_detector:UP'}
CLIP_COMPARATOR_MPN = 'LM393BIDR'
RELOCATION_FILE = ROOT/'design/partition/k-block-relocation.json'


def panel_ties(path=RELOCATION_FILE):
    """{'kinds': admitted kinds, 'instances': instances with panel-tie blocks} from the relocation file."""
    if not Path(path).exists():
        return {'kinds': frozenset(), 'instances': frozenset()}
    data = json.loads(Path(path).read_text())
    kinds = frozenset(data.get('panel_tie_kinds', ()))
    if kinds - set(PANEL_TIE_KINDS):
        raise ValueError(f'unknown panel_tie_kinds: {sorted(kinds - set(PANEL_TIE_KINDS))}')
    blocks = data.get('blocks', [])
    marks = [b.get('panel_tie', False) for b in blocks]
    if any(not isinstance(m, bool) for m in marks):
        raise ValueError('panel_tie must be true or false')
    return {'kinds': kinds, 'instances': frozenset(b['instance'] for b in blocks if b.get('panel_tie'))}


def _tie_sides(members, regions, ties, instance_of):
    """(panel members on a front board, core members), or None when the net is not a panel-tie candidate."""
    if not ties or not ties['kinds'] or instance_of is None:
        return None
    if any(instance_of.get(m['ref']) not in ties['instances'] for m in members):
        return None
    panel = [m for m in members if m.get('uid') and regions.get(m['ref']) not in (None, 'core', 'MISSING')]
    core = [m for m in members if regions.get(m['ref']) == 'core']
    if not panel or len(panel) + len(core) != len(members) or not core:
        return None
    return panel, core


def _clip_net_role(net, led_ref, nets, regions, mpn):
    """'cathode' (LED + comparator outputs on K), 'anode' (LED + anode resistor on K) or None."""
    rows = nets.get(net, ())
    others = [m for m in rows if m['ref'] != led_ref]
    if not others or any(regions.get(m['ref']) != 'core' for m in others):
        return None
    if all(m['role'] in CLIP_COMPARATOR and mpn.get(m['ref']) == CLIP_COMPARATOR_MPN for m in others):
        return 'cathode'
    if len(others) == 1 and others[0]['role'] == 'clip_detector:R_LED':
        return 'anode'
    return None


def panel_tie_kind(name, members, nets, regions, mpn, ties, instance_of):
    """The admitted panel-tie kind of one crossing net, or None."""
    sides = _tie_sides(members, regions, ties, instance_of)
    if sides is None:
        return None
    panel, core = sides
    kinds = ties['kinds']
    if name.endswith('_TIP'):
        if len(panel) != 1 or panel[0]['pin'] != 'T' or len(core) != 1:
            return None
        c = core[0]
        if 'panel_tie_input' in kinds and c['pin'] in TIE_INPUT_SWITCH.get(mpn.get(c['ref']), ()):
            return 'panel_tie_input'
        if 'panel_tie_output' in kinds and mpn.get(c['ref']) in TIE_OUTPUT_RESISTOR.get((c['role'], c['pin']), ()):
            return 'panel_tie_output'
        return None
    if len(panel) != 1 or nets is None:
        return None
    led = panel[0]
    pins = _ref_pins(nets)
    led_nets = set(pins[led['ref']].values())
    if 'panel_tie_clip_pair' in kinds and led['role'] == 'clip_detector:LED' and len(led_nets) == 2:
        if sorted(_clip_net_role(n, led['ref'], nets, regions, mpn) or '' for n in led_nets) == ['anode', 'cathode']:
            return 'panel_tie_clip_pair'
    if 'panel_tie_led_pair' in kinds and led['role'] == 'magnitude_indicator:LED' and len(led_nets) == 2:
        # the bridge check reads each member's region: pass the assigned region, not the source row's (DS-351 item 4)
        assigned = {n: [{**m, 'region': regions.get(m['ref'], 'MISSING')} for m in nets[n]] for n in led_nets}
        if all(indicator_bridge_one_span(n, assigned[n], nets, regions, mpn, require_mpn=False) is None
               and all(regions.get(m['ref']) == 'core' for m in nets[n] if m['ref'] != led['ref']) for n in led_nets):
            return 'panel_tie_led_pair'
    return None


def crossing_kind(name, members, sensitive, nets=None, regions=None, mpn=None, ties=None, instance_of=None):
    if name in sensitive:return None,'sensitive storage, summing or feedback node'
    if ties and regions is not None and mpn is not None:
        # A net the existing one-span indicator bridge rule admits keeps that kind (review of 5a, nit 7).
        bridge=(nets is not None and any(m['role']=='magnitude_indicator:LED' for m in members)
                and indicator_bridge_one_span(name,members,nets,regions,mpn) is None)
        tie=None if bridge else panel_tie_kind(name,members,nets,regions,mpn,ties,instance_of)
        if tie:return tie,None
    if name.endswith('_TIP'):return None,'raw/exposed jack TIP'
    if name in RAILS:return 'power/return',None
    # Only real driven outputs qualify; passive output symbol types on jacks and
    # switches cannot make an unconditioned net a buffered signal.
    drivers=[m for m in members if m['type']=='output' and m['ref'].startswith('U')]
    if drivers:
        return 'conditioned logic' if all(m['role'].startswith(('switch_button_input:','gate_trigger_input:')) or 'LOGIC_' in m['role'] for m in drivers) else 'buffered signal/reference',None
    # remote_buffer post-resistor output is locally sensed via R_FB. This exact
    # cell is the standard's conditioned internal harness source.
    if any(m['role']=='remote_buffer:R_ISO' and m['pin']=='2' for m in members):return 'compensated remote buffer',None
    if any(m['role']=='internal_selector_buffer:R_ISO_B' and m['pin']=='2' for m in members):
        return 'isolated internal selector buffer',None
    # #62 exact compensated outputs: trace the isolator input to the actual
    # local amplifier output, rather than accepting a net-name convention.
    for m in members:
        if m['role'] not in ('oscillator:R_LOCAL_REF5_ISO','oscillator:R_LOCAL_REFN5_ISO') or m['pin']!='2' or nets is None:continue
        expected=m['role'].replace(':R_',':').removesuffix('_ISO')
        upstream=[ms for ms in nets.values() if any(q['ref']==m['ref'] and q['pin']=='1' for q in ms)]
        if len(upstream)==1 and any(q['type']=='output' and q['ref'].startswith('U') and q['role']==expected for q in upstream[0]):
            return 'compensated oscillator reference',None
    # A remote wiper is allowed only for the declared standard control cells;
    # a selector or signal switch requires source tracing, not a broad waiver.
    if any(m['uid'].startswith('C:') and m['pin']=='2' and m['role'].split(':')[0] in ('dc_control_source','bipolar_attenuverter','level_attenuator') for m in members):return 'wiper to high impedance receiver',None
    switched = {'oscillator:OCT_SELECTOR': {'1','10'}, 'oscillator:RANGE': {'2'},
                'oscillator:SYNC_SELECT': {'1','3'}}
    for member in members:
        if member['pin'] not in switched.get(member['role'],set()) or nets is None:continue
        source_pins={'oscillator:OCT_SELECTOR':set('234567'), 'oscillator:RANGE':{'1','3'}, 'oscillator:SYNC_SELECT':{'2'}}[member['role']]
        sources=[(n,ms) for n,ms in nets.items() if any(m['ref']==member['ref'] and m['pin'] in source_pins for m in ms)]
        if sources and all(n=='AGND' or any(m['type']=='output' and m['ref'].startswith('U') for m in ms) for n,ms in sources):
            return 'selected buffered reference/conditioned logic',None
    # DS-354 (spec.json toggle, joint): a SUB toggle throw (pin 1 or 3, common pin 2 on AGND) crosses to its K pull-up
    # to +5 V and debounce series resistor, and to nothing else.
    sub = [m for m in members if m['role'] == 'oscillator:SUB_TOGGLE']
    if len(sub) == 1 and sub[0]['pin'] in ('1', '3') and nets is not None and regions is not None:
        common = [n for n, ms in nets.items() if any(m['ref'] == sub[0]['ref'] and m['pin'] == '2' for m in ms)]
        rest = sorted(m['role'] for m in members if m is not sub[0])
        pull = [m for m in members if m['role'].endswith('_PULL') and m['pin'] == '2']
        pulled = pull and any(n == '+5V' for n, ms in nets.items() if any(q['ref'] == pull[0]['ref'] and q['pin'] == '1' for q in ms))
        if common == ['AGND'] and len(rest) == 2 and rest[0].startswith('oscillator:R_SUB_') and rest[0].endswith('_PULL') \
                and rest[1].startswith('oscillator:R_SUB_') and rest[1].endswith('_SER') and pulled \
                and all(regions.get(m['ref']) == 'core' for m in members if m is not sub[0]):
            return 'SUB toggle contact to pull-up', None
    if nets is not None and regions is not None and mpn is not None and any(m['role'] == 'magnitude_indicator:LED' for m in members):
        why = indicator_bridge_one_span(name, members, nets, regions, mpn)
        if why is None:
            return INDICATOR_BRIDGE_KIND, None
        return None, 'magnitude-indicator LED bridge net: ' + why
    return None,'no supported buffered/conditioned crossing source'


def build(families=None, instances=None, assignments=None, capacities=None, *, supply_contract=None, supply_report=None,
          ties=None):
    if supply_contract is None:
        supply_contract = json.loads((ROOT/'design/power/supply-architecture-input.json').read_text())
    if supply_report is None:
        supply_report = json.loads((ROOT/'design/power/supply-architecture.json').read_text())
    power = power_requirements(supply_contract, supply_report)
    if ties is None:
        ties = panel_ties()
    packages,nets,sensitive,units=source_data(families,instances)
    if assignments is None:assignments=[{'ref':r,'region':p['regions'][0]} for r,p in sorted(packages.items())]
    errors=assignment_errors(packages,assignments)
    for p in packages.values():
        expected={unit for unit,pins in load_symbol(p['symbol']).units.items() if pins}
        if set(p['units'])!=expected or len(p['units'])!=len(set(p['units'])):
            errors.append(f"package unit coverage {p['ref']}: {p['units']} != {sorted(expected)}")
        if not set(p['regions']) <= {'jack','control','core','selector_front','selector_rear','stage_optical'}:
            errors.append(f"unknown source region {p['ref']}: {p['regions']}")
    regions={r['ref']:r['region'] for r in assignments}
    crossings=[];forbidden=[];local=[]
    for name,rows in sorted(nets.items()):
        members=[{**m,'region':regions.get(m['ref'],'MISSING')} for m in rows]
        boards=sorted({m['region'] for m in members})
        if len(boards)<2:
            if name in sensitive or name.endswith('_TIP'):local.append({'net':name,'region':boards[0],'refs':sorted({m['ref'] for m in members})})
            continue
        kind,reason=crossing_kind(name,members,sensitive,nets,regions,{r:p['mpn'] for r,p in packages.items()},
                                  ties=ties,instance_of={r:p['instance'] for r,p in packages.items()})
        row={'net':name,'regions':boards,'kind':kind,'members':members}
        if reason:
            row['reason']=reason;forbidden.append(row)
        else:
            driver_members=[m for m in members if m['type']=='output' and m['ref'].startswith('U')]
            if not driver_members:
                driver_members=[m for m in members if (m['role']=='remote_buffer:R_ISO' or m['role']=='internal_selector_buffer:R_ISO_B' or m['role'] in ('oscillator:R_LOCAL_REF5_ISO','oscillator:R_LOCAL_REFN5_ISO')) and m['pin']=='2'
                                or m['uid'].startswith('C:') and (m['pin']=='2' or m['role']=='oscillator:OCT_SELECTOR' and m['pin'] in ('1','10')
                                or m['role']=='oscillator:SYNC_SELECT' and m['pin'] in ('1','3'))]
            if not driver_members and kind in PANEL_TIE_KINDS:
                # input: the jack drives K; output, clip and LED pairs: the parts on K drive the panel part
                driver_members=[m for m in members if (regions.get(m['ref'])=='core')==(kind!='panel_tie_input')]
            if not driver_members and kind=='SUB toggle contact to pull-up':
                # the K pull-up to +5 V sources the line; the toggle throw only sinks it to AGND
                driver_members=[m for m in members if m['role'].endswith('_PULL') and m['pin']=='2']
            if not driver_members and kind==INDICATOR_BRIDGE_KIND:
                # the bridge end (op-amp, diodes, R_SENSE) sources the LED current; its diodes are the source nodes
                driver_members=[m for m in members if m['role'].startswith('magnitude_indicator:D')]
            drivers=sorted({m['region'] for m in driver_members})
            row.update(direction={'drivers':drivers, 'receivers':sorted(set(boards)-set(drivers)),
                                  'source_nodes':[{'ref':m['ref'],'pin':m['pin']} for m in driver_members]},
                       voltage_V={'minimum':-12,'maximum':12,'basis':'OSC-ES-1 analog operating rails; nominal signal typically +/-5 V, ENV 0..8 V; not a fault qualification'},
                       current_mA={'design_limit':2,'status':'OSC-ES-1 signal-driver planning limit; connector fanout/load sum to be checked in #35'},
                       capacitance_F={'maximum':1e-9,'basis':'OSC-ES-1 remote_controls design envelope, physical stability NOT RUN'},
                       max_harness_length_m=.3, adjacent_return='AGND')
            if kind=='power/return':
                voltage={'+12V':12,'-12V':-12,'+5V':5,'AGND':0}[name]
                row.update(direction={'source':'EXT conditional boundary/star','receivers':boards}, voltage_V={'nominal':voltage,'status':'conditional regulated rail'},current_mA=power[name]['current_mA'],capacitance_F={'whole_domain_nominal_ceiling':power[name]['capacitance_F'],'initial_bulk_per_powered_board':4.7e-6 if name!='AGND' else None,'status':'board count and fitted/bulk totals are owned by the current partition report'})
            crossings.append(row)
    # An island may contain multiple independent package sections, but cannot
    # straddle boards. DNP parts count for ownership, not fitted area.
    islands=defaultdict(lambda:{'regions':set(),'refs':set(),'panel_uids':set()})
    for p in packages.values():
        for island in p['islands']:
            if not island:continue
            key=p['instance']+'/'+island
            islands[key]['regions'].add(regions.get(p['ref'],'MISSING'));islands[key]['refs'].add(p['ref'])
            if p['panel_uid']:islands[key]['panel_uids'].add(p['panel_uid'])
    island_rows=[]
    for key,v in sorted(islands.items()):
        row={'island_id':key,**{k:sorted(x) for k,x in v.items()}}
        if len(v['regions'])!=1:errors.append(f'split island {key}: {sorted(v["regions"])}')
        row['local_nets']=[name for name,ms in nets.items() if any(m['ref'] in v['refs'] for m in ms) and len({regions.get(m['ref']) for m in ms})==1]
        row['allowed_crossing_nets']=[x['net'] for x in crossings if any(m['ref'] in v['refs'] for m in x['members'])]
        island_rows.append(row)
    capacities=capacities or {'jack':{'width_mm':306,'height_mm':140,'faces':2}}
    area=[]
    for reg in sorted(set(regions.values())):
        parts=[p for r,p in packages.items() if regions.get(r)==reg and not p['dnp']]
        used=sum(p['courtyard']['area_mm2'] for p in parts)
        through=sum(p['courtyard']['area_mm2'] for p in parts if p['courtyard']['through_hole'])
        opposite=reverse_jack_pad_area() if reg=='jack' else 0
        occupied=used+opposite
        capacity=capacities.get(reg)
        gross=capacity['width_mm']*capacity['height_mm']*capacity['faces'] if capacity else None
        area.append({'region':reg,'packages':len(parts),'courtyard_sum_mm2':round(used,3),
                     'through_hole_courtyard_mm2':round(through,3),'proposal':capacity,
                     'opposite_jack_pad_area_mm2':round(opposite,6),'occupied_lower_bound_mm2':round(occupied,6),
                     'gross_face_area_mm2':gross,'gross_residual_mm2':round(gross-occupied,3) if gross else None,
                     'usable_area_mm2':None,'status':'FAIL' if gross is not None and occupied>gross else 'NECESSARY AREA BOUND ONLY' if gross else 'OPEN: dimensions required',
                     'unbooked':'connectors, supports, routing, through-hole reverse-face exclusions, protection #59 and real usable-region geometry'})
    errors.extend(f"area lower bound exceeds gross faces: {r['region']}" for r in area if r['status']=='FAIL')
    lock=json.loads((ROOT/'design/grid/placements.lock.json').read_text())['placements']
    fixed_digest=hashlib.sha256(json.dumps(sorted((p['uid'],p['x_mm'],p['y_mm']) for p in lock),separators=(',',':')).encode()).hexdigest()
    if fixed_digest!='8354aed4a72bf5357e1ccfb4da7c3234f139ba19f75a49d825d733c30a6da843':errors.append('fixed R21 UID/XY digest changed')
    return {'schema_version':1,'fixed_uid_xy_sha256':fixed_digest,'source_cut_accepted':not(errors or forbidden),
            **repacking_metadata(packages, units),
            'status':'BLOCKED' if errors or forbidden else 'DRAFT ELECTRICAL CUT; FIT/CONNECTOR LOADS OPEN',
            'module_count':len({p['instance'] for p in packages.values()}-{'POWER','OCTAVE_REF'}),
            'fixed_uid_count':len({p['panel_uid'] for p in packages.values() if p['panel_uid']}),
            'source_domain':'EXT conditional requirement only; #59 protection OPEN; #55/#57 physical fit NOT RUN',
            'errors':errors,'forbidden_crossings':forbidden,'allowed_crossings':crossings,'local_raw_sensitive_nets':local,
            'package_assignments':assignments,'physical_packages':list(packages.values()),'package_units':units,'islands':island_rows,
            'area_lower_bounds':area,'complete_cut_accepted':False,
            'limits':'Courtyard sums are necessary area bounds only. Open current/voltage receiver contracts, connector pin counts, geometry and physical fit prevent acceptance of the final #35 physical partition.'}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--netlist',type=Path,required=True);parser.add_argument('--check',action='store_true');parser.add_argument('--require-cut',action='store_true');args=parser.parse_args()
    families,instances=specification();diff=verify(families,instances,args.netlist.read_text())
    if diff:raise SystemExit('\n'.join(diff))
    report=build(families,instances)
    from design.spec.modules.check_oscillator_reference import build as reference_fanout
    fanout=reference_fanout()
    report['oscillator_reference_fanout']={'report':'design/reports/oscillator-reference-fanout.json','increment_over_issue60':fanout['increment_over_issue60'],'status':fanout['status']}
    local={row['net']:row for row in fanout['local_outputs_per_oscillator']}
    master={row['net']:row for row in fanout['master_sources']}
    for crossing in report['allowed_crossings']:
        net=crossing['net'];bits=net.strip('/').split('/')
        if len(bits)==2 and bits[0] in ('O1','O2','O3','O4','O5') and bits[1] in local:
            row=local[bits[1]]
            crossing['current_mA'].update(normal_powered_output_bound=row['maximum_mA'],panel_connector_branch_bound=row['connector_branch_mA'],status='Conditional #62 powered load bound; physical harness loss and partial-power #59 OPEN')
        elif net in master:
            crossing['current_mA'].update(normal_powered_output_bound=master[net]['maximum_mA'],per_oscillator_input_bias_bound=master[net]['connector_input_bias_mA_per_oscillator'],status='Conditional #62 source load bound; partial-power #59 OPEN')
    report['native_netlist']={'oracle':'KiCad 10.0.6 via scripts/kicad/run.sh','sha256':canonical_netlist_sha256(args.netlist),'parity':'PASS'}
    # One physical/package/net record per line keeps this large machine
    # manifest reviewable without repeating hundreds of thousands of indent lines.
    fields=[]
    for key,value in report.items():
        if isinstance(value,list):
            body='[\n'+',\n'.join('    '+json.dumps(row,ensure_ascii=False) for row in value)+'\n  ]'
        else:body=json.dumps(value,ensure_ascii=False)
        fields.append('  '+json.dumps(key)+': '+body)
    text='{\n'+',\n'.join(fields)+'\n}\n'
    if args.check:
        if OUT.read_text()!=text:raise SystemExit('I/O boundary report drift')
    else:OUT.write_text(text)
    print(f"{report['status']}: {len(report['physical_packages'])} physical package rows; {len(report['allowed_crossings'])} candidate crossings; {len(report['forbidden_crossings'])} forbidden crossings; {len(report['errors'])} assignment/island errors")
    for row in report['area_lower_bounds']:print(row['region'],row['courtyard_sum_mm2'],row['status'])
    if args.require_cut and not report['source_cut_accepted']:raise SystemExit(1)

if __name__=='__main__':main()
