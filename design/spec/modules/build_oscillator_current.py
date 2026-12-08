"""Count captured oscillator packages; retain unknown total-current bounds."""
from collections import Counter
import json
from .oscillator import ROOT, family, octave_family, INSTANCES
from .io_partition import base_family, instance_family
BUDGET=json.loads((ROOT/'design/standard/rail-budget-preliminary.json').read_text())
LOADS={x['id']:x for x in BUDGET['loads']}
RAILS=('+12V','-12V','+5V')


# FA stage 1b (DS-354): +5 V rows for the SUB logic packages (U_SUB_*), taken only from the owner bundles' facts.
SUB_QUIESCENT={'SN74HC74DR':('ti-sn74hc74dr','fact-flipflop-quiescent-table-max'),'SN74HC14DR':('ti-sn74hc14dr','fact-schmitt-quiescent-table-max')}
SUB_UNRESOLVED={'SN74HC00DR':('ti-sn74hc00dr','fact-nand-electrical-limits')}


def bundle_fact(component,fact_id):
    facts=json.loads((ROOT/'.claude/skills'/f'component-{component}'/'facts.json').read_text())['facts']
    fact=next((x for x in facts if x['fact_id']==fact_id),None)
    if fact is None:raise ValueError(f'{component}: {fact_id} not retained')
    return fact


def sub_rows(f,typ,upper,rows):
    """Quiescent rows for the SUB packages with a retained ICC maximum; everything else on them stays unquantified."""
    packages={p.key.rsplit('.',1)[0]:p.symbol.split(':')[-1] for p in f.parts if p.prefix=='U' and p.key.startswith('U_SUB_')}
    count=Counter(packages.values());open_loads=[]
    for symbol in sorted(count):
        n=count[symbol]
        if symbol in SUB_QUIESCENT:
            component,fact_id=SUB_QUIESCENT[symbol];fact=bundle_fact(component,fact_id)
            if fact['unit']!='A' or fact['class']!='GUARANTEED_ELECTRICAL':raise ValueError(f'{fact_id}: not a retained current maximum')
            ma=round(fact['value']*1e3,6);unit={'+12V':0,'-12V':0,'+5V':ma}
            typ['+5V']+=n*ma;upper['+5V']+=n*ma
            rows.append({'symbol':f'{symbol} (SUB)','whole_packages':n,'typical_unit_mA':unit,'planning_unit_mA':dict(unit),
                         'source':f'component-{component} {fact_id}: ICC maximum, {fact["conditions"]} No typical retained; the maximum fills both columns. Quiescent only.'})
            open_loads.append(f'{symbol} (SUB, {n} package{"s" if n>1 else ""}) switching current on +5 V: UNRESOLVED - no retained figure in component-{component}')
        elif symbol in SUB_UNRESOLVED:
            component,fact_id=SUB_UNRESOLVED[symbol];bundle_fact(component,fact_id)
            open_loads.append(f'{symbol} (SUB, {n} package{"s" if n>1 else ""}) quiescent and switching current on +5 V: UNRESOLVED - component-{component} retains no ICC figure ({fact_id} UNSOURCED)')
        else:raise ValueError(f'SUB package without a worksheet rule: {symbol}')
    if count:open_loads.append('SUB contact pull-up, threshold-divider and logic-input currents on +5 V: UNRESOLVED - some SUB resistor values are open (DS-354)')
    return open_loads


def sheet(f, copies):
    packages={p.key.rsplit('.',1)[0]:p.symbol.split(':')[-1] for p in f.parts if p.prefix=='U'}
    count=Counter(packages.values());typ=dict.fromkeys(RAILS,0.0);upper=typ.copy();rows=[]
    for symbol,load_id in [('OPA4196IDR','opamp_audio'),('OPA4197IPWR','opamp_precision'),('OPA4197IDR','opamp_precision'),('ADG5412FBRUZ','fault_switches'),('TMUX7412FRRPR','fault_switches_tmux7412f'),('TMUX6112PWR','switches_tmux6112'),('LM393BIDR','comparators')]:
        n=count[symbol]
        if not n:continue
        a=LOADS[load_id]['typical_unit_mA'].copy();z=LOADS[load_id]['planning_unit_mA'].copy()
        if symbol=='LM393BIDR':a['-12V']=z['-12V']=0
        for r in RAILS:typ[r]+=n*a[r];upper[r]+=n*z[r]
        rows.append({'symbol':symbol,'whole_packages':n,'typical_unit_mA':a,'planning_unit_mA':z,'source':'OSC-ES-1 preliminary load '+load_id})
    if base_family(f.name)=='oscillator':
        # Core's negative load is sourced by a local op-amp from the -12 V rail.
        extras=[('AS3340D core',1,(5,8,0),(6.5,10,0),'ALFA v7 p4 +15 V typical table for positive current; negative current 8/10 mA remains a planning allowance at buffered -5 V, not a manufacturer maximum.'),('Four 10 kohm jack loads',4,(.05,.05,0),(.5,.5,0),'OSC-ES-1 output-load envelope, not short-circuit demand.'),('Internal resistive/reference/shaper load reserve',1,(5,5,0),(12,12,0),'Includes sine tail, feedback and 10 kohm audio pots; conservative estimate pending operating-point measurement.'),('5 V conditioning reserve',1,(0,0,3),(0,0,6),'HC14, comparator pullups and ADG enables; estimate, not a guaranteed maximum.')]
    else:extras=[('Shared reference and distribution reserve',1,(3,3,0),(8,8,0),'REF5050 and buffered tap/control loads; charged once for all five channels, excludes amplifier Iq above.')]
    if base_family(f.name)=='oscillator':
        # Add explicit fanout load without claiming savings from prior reserves.
        name,n,a,z,why=extras[2]
        extras[2]=(name,n,(a[0]+5,a[1]+5,a[2]),(z[0]+5,z[1]+5,z[2]),why+' Issue #62 adds 5 mA per analog rail for bounded local reference output current; no credit against the original reserve.')
    for name,n,a,z,why in extras:
        ad=dict(zip(RAILS,a));zd=dict(zip(RAILS,z))
        for r in RAILS:typ[r]+=n*ad[r];upper[r]+=n*zd[r]
        rows.append({'load':name,'quantity':n,'typical_unit_mA':ad,'planning_unit_mA':zd,'basis':why})
    # Appended after the existing rows so their worksheet load ids (instance:index) keep their meaning.
    unquantified=sub_rows(f,typ,upper,rows)
    return {'family':f.name,'instances':copies,'fitted_IC_packages_per_instance':dict(sorted(count.items())),'breakdown':rows,'planning_typical_mA_per_instance':{r:round(typ[r],6) for r in RAILS},'planning_upper_mA_per_instance':{r:round(upper[r],6) for r in RAILS},'guaranteed_maximum_mA_per_instance':{r:None for r in RAILS},'maximum_status':'NOT ESTABLISHED - core conditions differ, dynamic/temperature/fault load bounds unqualified','startup_capacitors_nF_per_instance':100*sum(p.key.startswith('C_DEC_') for p in f.parts),**({'unquantified':unquantified} if unquantified else {})}


def build():
    groups={}
    for name in INSTANCES:
        g=instance_family(family(),name);groups.setdefault(g.name,(g,[]))[1].append(name)
    rows=[*(sheet(g,names) for g,names in groups.values()),sheet(octave_family(),['OCTAVE_REF'])]
    total={r:round(sum(len(x['instances'])*x['planning_upper_mA_per_instance'][r] for x in rows),6) for r in RAILS}
    return {'schema_version':1,'status':'Unvalidated planning worksheet; not measured or guaranteed maximum','module':'oscillator','authority':'PROPOSAL (planning, owner-delegated)','sheets':rows,'planning_upper_total_mA':total,'shared_reference_count':1,'note':'Actual source-derived whole packages replace the original nine-section estimate. Unused amplifier channels consume Iq. Core VEE current is charged to -12 V through its buffer, not double-counted on a fictional -5 V supply. Complete rail closure remains #33/#34.'}


def main(check=False):
    path=ROOT/'design/reports/current/oscillator.json';body=json.dumps(build(),indent=2)+'\n'
    if check:assert path.read_text()==body,'oscillator current report drift'
    else:path.write_text(body)
    print('Oscillator current report current:',build()['planning_upper_total_mA'])
if __name__=='__main__':
    import sys
    main('--check' in sys.argv)
