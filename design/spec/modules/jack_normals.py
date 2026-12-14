"""Addendum 11 T2 (DS-356, DS-357): the tip-normal contact (TN) of the 22 S3 jack inputs is tied to AGND.

These inputs cross a flat link to K as panel ties (`panel_tie_input`). With no plug, TN holds the jack line at AGND, so
an unpatched input is not an open 100 kOhm victim on the link. Every other jack keeps TN unconnected
(electrical-standard.json `signals.jack_switch_contacts`, with this list as its exception).
The WQP518MA TN mapping stays UNSOURCED in its owner bundle; a release gate asks for it to be verified as normally
closed to tip before any order. Unvalidated draft; nothing is adopted.
"""
from dataclasses import replace

DECISION = 'DS-356, DS-357 (Addendum 10), DS-381 (Addendum 11 T2)'
GROUNDED_TN = (
    'J:E3.SIG', 'J:E3.RISE', 'J:E3.FALL',
    'J:E5.SIG', 'J:E5.RISE', 'J:E5.FALL',
    'J:E6.SIG', 'J:E6.RISE', 'J:E6.FALL',
    'J:M4A.1', 'J:M4A.2', 'J:M4A.3', 'J:M4A.4', 'J:M4A.ATTEN',
    'J:M4B.1', 'J:M4B.2', 'J:M4B.3', 'J:M4B.4', 'J:M4B.ATTEN',
    'J:W1.IN', 'J:W1.FOLD', 'J:W1.BIAS',
)
TN_NET = 'AGND'


def ground_tip_normals(families, instances, uids=GROUNDED_TN):
    """Tie TN to AGND on the listed jacks. Each listed jack is found exactly once, in a family that only its own
    instance renders (the K block relocation gives each S3 instance its own family), with TN unconnected and its tip
    on a `_TIP` net; otherwise the build fails."""
    families, instances = tuple(families), tuple(instances)
    users = {}
    for inst in instances:
        users.setdefault(inst.family, []).append(inst.name)
    by_inst = {i.name: i for i in instances}
    byname = {f.name: f for f in families}
    changed = {}
    for uid in uids:
        name = uid.split(':', 1)[1].split('.', 1)[0]
        if name not in by_inst:
            raise ValueError(f'grounded TN {uid}: unknown instance {name}')
        fam_name = by_inst[name].family
        if users[fam_name] != [name]:
            raise ValueError(f'grounded TN {uid}: family {fam_name} is shared by {users[fam_name]}')
        fam = changed.get(fam_name, byname[fam_name])
        hits = [i for i, p in enumerate(fam.parts)
                if 'TN' in p.pins and p.attributes.get('PanelUid', '').replace('${SHEETNAME}', name) == uid]
        if len(hits) != 1:
            raise ValueError(f'grounded TN {uid}: {len(hits)} jacks found in {fam_name}')
        part = fam.parts[hits[0]]
        if part.pins['TN'] is not None or not str(part.pins.get('T', '')).endswith('_TIP'):
            raise ValueError(f'grounded TN {uid}: TN is {part.pins["TN"]!r}, tip {part.pins.get("T")!r}')
        parts = list(fam.parts)
        parts[hits[0]] = replace(part, pins={**part.pins, 'TN': TN_NET})
        changed[fam_name] = replace(fam, parts=tuple(parts))
    return tuple(changed.get(f.name, f) for f in families), instances
