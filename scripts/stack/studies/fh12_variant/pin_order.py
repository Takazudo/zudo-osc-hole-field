"""FH12 source task (DS-285), generator side: how each contact at the front end of a flat link meets a contact at
the K end.

Rule (DERIVED on UNSOURCED figures, ASSUMED cable path):
- the footprints put contact No. 1 at -x with the cable entry at +y (bundle fact fact-fh12-<n>s-contact-no1);
- both connectors sit on a rear face (front board B.Cu, K B.Cu; DS-61), so both are seen mirrored from the panel;
- the front connector's cable entry faces the link direction, the K connector's faces back toward the slot;
- a same-side cable on the Z path through the slot keeps each conductor's place across the width (LX drawing A1).
The K connector is the front connector turned 180 degrees on the same face, so front contact p meets K contact n + 1 - p.
The allocation position number is the front contact number.
"""

SIDE = {'front': 'B.Cu', 'K': 'B.Cu'}
STATUS = 'DERIVED on UNSOURCED figures (FH12 catalogue and LX drawing, LCSC-hosted copies); cable path ASSUMED (DS-61)'


def opposite(direction):
    return ('-' if direction[0] == '+' else '+') + direction[1]


def k_contact(front_contact, circuits):
    return circuits + 1 - front_contact


def link_order(circuits, direction):
    """Front contact -> K contact, with the end records the variant attaches to each connector."""
    return {'front_entry': direction, 'K_entry': opposite(direction), 'faces': dict(SIDE), 'status': STATUS,
            'pin_order': {str(p): str(k_contact(p, circuits)) for p in range(1, circuits + 1)}}
