#!/usr/bin/env python3
"""Repair duplicate copper UUIDs on one board: drop exact copies, re-identify the rest (DS-320).

For each copper UUID that names more than one segment, via or arc, in file order:
- a later occurrence whose kind, layers, net and geometry equal an earlier occurrence of the same
  UUID is an exact copy and is removed;
- any other later occurrence keeps its copper and gets uuid5(NORMALIZATION_NAMESPACE, old_uuid\\0ordinal),
  where ordinal is its 0-based position among that UUID's occurrences in file order.
The first occurrence keeps its UUID. No other byte changes; a second run changes nothing. A duplicate
UUID referenced outside its own copper blocks (for example a group members list) refuses the repair.

Text only (never pcbnew). Writes the board only with --write; always prints or writes the plan.
Unvalidated draft tooling; it changes identities, not electrical intent.
"""
from __future__ import annotations
import argparse,collections,json,sys,uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from scripts.pcbgen.copper_identity import (NORMALIZATION_NAMESPACE,all_uuid_tokens,board_bytes,copper_objects,digest,
    duplicate_groups,load_board_text,refuse_foreign_references)
from scripts.pcbgen.uuid_tools import replace_spans


def repaired_uuid(old_uuid,ordinal):
    return str(uuid.uuid5(NORMALIZATION_NAMESPACE,f'{old_uuid}\0{ordinal}'))


def identity(occ):
    return (occ['kind'],tuple(occ['layers']),occ['net'],json.dumps(occ['geometry'],sort_keys=True))


def removal_span(text,start,end):
    """The block plus its own line indentation and trailing newline, so no blank line is left behind."""
    line=text.rfind('\n',0,start)+1
    if text[line:start].strip():line=start
    if text[end:end+1]=='\n':end+=1
    return line,end


def plan(text):
    groups=duplicate_groups(copper_objects(text))
    refuse_foreign_references(text,groups)
    taken=all_uuid_tokens(text);cases=[];edits=[]
    for g in groups:
        earlier=[identity(g['occurrences'][0])]
        for occ in g['occurrences'][1:]:
            row={'uuid':g['uuid'],'ordinal':occ['index'],'kind':occ['kind'],'net':occ['net'],'layers':occ['layers'],
                 'geometry':occ['geometry'],'block_sha256':occ['block_sha256']}
            if identity(occ) in earlier:
                edits.append((*removal_span(text,*occ['span']),''));row['action']='removed: exact copy of an earlier occurrence'
            else:
                new=repaired_uuid(g['uuid'],occ['index'])
                if taken.get(new):raise ValueError('repaired UUID collides with an existing token: '+new)
                taken[new]=1;edits.append((occ['uuid_span'][0],occ['uuid_span'][1],new))
                row.update(action='re-identified: shares only its UUID with an earlier occurrence',new_uuid=new)
                earlier.append(identity(occ))
            cases.append(row)
    return {'groups':[{'uuid':g['uuid'],'occurrences':[{k:o[k] for k in ('index','kind','net','layers','geometry','block_sha256')}
                                                       for o in g['occurrences']]} for g in groups],'cases':cases},replace_spans(text,edits)


def counts(text):
    c=collections.Counter()
    for o in copper_objects(text):
        c[f"{o['kind']} {'/'.join(o['layers'])}"]+=1
    return dict(sorted(c.items()))


def verify(before,after,report):
    """The output differs only by the planned removals and renames, and is itself free of duplicates."""
    old=collections.Counter(identity(o) for o in copper_objects(before))
    new_objects=copper_objects(after);new=collections.Counter(identity(o) for o in new_objects)
    removed=sum(1 for c in report['cases'] if c['action'].startswith('removed'))
    if old-new!=collections.Counter(identity(dict(c,index=c['ordinal'])) for c in report['cases'] if c['action'].startswith('removed')) or new-old:
        raise ValueError('repair changed copper beyond the planned exact-copy removals')
    if sum(old.values())-sum(new.values())!=removed:raise ValueError('object count does not match the planned removals')
    if duplicate_groups(new_objects):raise ValueError('repaired board still carries duplicate copper UUIDs')
    before_ids={o['uuid'] for o in copper_objects(before)}
    if {o['uuid'] for o in new_objects}-before_ids!={c['new_uuid'] for c in report['cases'] if 'new_uuid' in c}:
        raise ValueError('new UUID set differs from the planned re-identifications')


def repair(text):
    report,output=plan(text)
    verify(text,output,report)
    report.update(input_sha256=digest(text),output_sha256=digest(output),counts_before=counts(text),counts_after=counts(output),
                  derivation=f'uuid5({NORMALIZATION_NAMESPACE}, old_uuid\\0ordinal); ordinal is the 0-based file-order index within the UUID group')
    return report,output


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__.splitlines()[0]);p.add_argument('board',type=Path)
    p.add_argument('--write',action='store_true',help='rewrite the board in place');p.add_argument('--report',type=Path)
    a=p.parse_args(argv);text=load_board_text(a.board);report,output=repair(text);report['board']=str(a.board)
    if a.write and output!=text:a.board.write_bytes(board_bytes(output))
    body=json.dumps(report,indent=1,sort_keys=True)+'\n'
    if a.report:a.report.write_text(body)
    print(f"{a.board}: {len(report['groups'])} duplicate groups; "+', '.join(f"{n} {k}" for k,n in collections.Counter(c['action'].split(':')[0] for c in report['cases']).items())
          +('' if a.write else ' (dry run)'))
    return 0


if __name__=='__main__':sys.exit(main())
