"""Reject stale clean DRC, changed physical pads, weakened project rules and undeclared or changed custom rules."""
import json
import shutil
import sys
import tempfile
from pathlib import Path
import pcbnew
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from scripts.pcbgen.check_octave import check,active_boards

bid='osc-octave-1';source=ROOT/'boards'/bid
for retired in ('osc-octave-2','osc-octave-4'):
    if retired in active_boards():raise AssertionError('retired adapter still active: '+retired)
    try:check(retired)
    except ValueError as error:print('Expected rejection',retired,str(error))
    else:raise AssertionError('accepted retired '+retired)
CASES=('none','short-with-clean-report','changed-drill','ignored-short','extra-assignment','shifted-outline','extra-cutout','zone-clearance',
       'third-rule','changed-rule-value','changed-rule-severity','changed-escape-width','changed-outside-width','grown-escape-area')
# DS-394: the FH12 pin-7 AGND guard exists on O5 only; it must be present there and exactly where its source puts it.
GUARD_CASES=('none','moved-agnd-guard','missing-agnd-guard')
for bid,case in [('osc-octave-1',c) for c in CASES]+[('osc-octave-5',c) for c in GUARD_CASES]:
    source=ROOT/'boards'/bid;switch={'osc-octave-1':'SW101','osc-octave-5':'SW501'}[bid]
    with tempfile.TemporaryDirectory(prefix='octave-gate-',dir=ROOT/'.circuit-cache') as temporary:
        folder=Path(temporary);shutil.copytree(source,folder,dirs_exist_ok=True,ignore=shutil.ignore_patterns('routing-work','*.kicad_prl'))
        pcb=folder/(bid+'.kicad_pcb');project=folder/(bid+'.kicad_pro')
        board=pcbnew.LoadBoard(str(pcb));fps={p.GetReference():p for p in board.GetFootprints()}
        print('Native FPID:',repr(fps[switch].GetFPID().GetLibItemName()),str(fps[switch].GetFPID().GetLibNickname())+':'+str(fps[switch].GetFPID().GetLibItemName()))
        if case=='short-with-clean-report':
            pads={p.GetNumber():p for p in fps['SW101'].Pads()}
            track=pcbnew.PCB_TRACK(board);track.SetStart(pads['2'].GetPosition());track.SetEnd(pads['3'].GetPosition());track.SetWidth(pcbnew.FromMM(.2));track.SetLayer(pcbnew.F_Cu);track.SetNetCode(pads['2'].GetNetCode());board.Add(track);pcbnew.SaveBoard(str(pcb),board)
        elif case=='changed-drill':
            pad=next(p for p in fps['SW101'].Pads() if p.GetNumber()=='2');pad.SetDrillSize(pcbnew.VECTOR2I(pcbnew.FromMM(.8),pcbnew.FromMM(.8)));pcbnew.SaveBoard(str(pcb),board)
        elif case=='shifted-outline':
            for item in board.GetDrawings():
                if item.GetLayer()==pcbnew.Edge_Cuts:item.Move(pcbnew.VECTOR2I(pcbnew.FromMM(.01),0))
            pcbnew.SaveBoard(str(pcb),board)
        elif case=='extra-cutout':
            item=pcbnew.PCB_SHAPE(board);item.SetLayer(pcbnew.Edge_Cuts);item.SetShape(pcbnew.SHAPE_T_CIRCLE)
            item.SetCenter(pcbnew.VECTOR2I(pcbnew.FromMM(114.5),pcbnew.FromMM(222.5)));item.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(115),pcbnew.FromMM(222.5)));item.SetWidth(pcbnew.FromMM(.05));board.Add(item);pcbnew.SaveBoard(str(pcb),board)
        elif case=='zone-clearance':
            next(z for z in board.Zones() if not z.GetIsRuleArea()).SetLocalClearance(pcbnew.FromMM(.01));pcbnew.SaveBoard(str(pcb),board)
        elif case in ('moved-agnd-guard','missing-agnd-guard'):
            zone=next(z for z in board.Zones() if z.GetZoneName()=='pcbgen:'+bid+':fh12-agnd-guard')
            if case=='moved-agnd-guard':zone.Move(pcbnew.VECTOR2I(pcbnew.FromMM(.1),0))
            else:board.Remove(zone)
            pcbnew.SaveBoard(str(pcb),board)
        elif case=='grown-escape-area':
            # DS-388: the escape area is the courtyard grown 0.5 mm; a larger area must reject.
            zone=next(z for z in board.Zones() if z.GetZoneName()=='pcbgen:'+bid+':fh12-neckdown')
            outline=zone.Outline()
            for i in range(outline.TotalVertices()):
                v=outline.CVertex(i);outline.SetVertex(i,pcbnew.VECTOR2I(v.x+(pcbnew.FromMM(.1) if i in (1,2) else 0),v.y))
            pcbnew.SaveBoard(str(pcb),board)
        elif case in ('third-rule','changed-rule-value','changed-rule-severity','changed-escape-width','changed-outside-width'):
            dru=folder/(bid+'.kicad_dru');text=dru.read_text()
            def edit(name,old,new):
                lines=text.splitlines(keepends=True)
                return ''.join(l.replace(old,new) if l.startswith('(rule "'+name+'"') else l for l in lines)
            if case=='third-rule':
                text=text.replace('# END generated rules','(rule "extra" (condition "A.memberOfFootprint(\'J7?????\')") (constraint clearance (min 0.10mm)))\n# END generated rules')
            elif case=='changed-rule-value':
                text=edit('fh12 land to track','(min 0.20mm)','(min 0.15mm)')
            elif case=='changed-rule-severity':
                text=edit('fh12 land to track','(min 0.20mm)))','(min 0.20mm)) (severity ignore))')
            elif case=='changed-escape-width':
                text=edit('fh12 escape neck-down width','(min 0.15mm)','(min 0.10mm)')
            else:
                text=edit('track width outside fh12 escape','(min 0.20mm)','(min 0.15mm)')
            if text==dru.read_text():raise AssertionError('mutation did not apply: '+case)
            dru.write_text(text)
        elif case in ('ignored-short','extra-assignment'):
            data=json.loads(project.read_bytes())
            if case=='ignored-short':data['board']['design_settings']['rule_severities']['shorting_items']='ignore'
            else:data['net_settings']['netclass_assignments']={'AGND':'Default'}
            project.write_text(json.dumps(data))
        before=pcb.read_bytes()
        if case=='none':check(bid,folder)
        else:
            try:check(bid,folder)
            except ValueError as error:print('Expected rejection',case,str(error))
            else:raise AssertionError('accepted '+case)
        assert pcb.read_bytes()==before,'check mutated PCB'
print(f'PASS: {len(CASES)+len(GUARD_CASES)} native octave gate controls and 2 retired adapters; stale DRC, rule/physical drift, undeclared custom rules and a moved or missing AGND guard reject')
