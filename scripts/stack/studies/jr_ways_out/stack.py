"""JR pilot 4 (brief Revision 1, DS-313): the layer roles of the branch, from the environment variable JR4_STACK.

6l (default): pilot 3's six layers, unchanged for classes 1 to 6 (signals F.Cu, In2.Cu, In3.Cu, B.Cu; AGND plane In1.Cu,
-12V fill In3.Cu, +12V plane In4.Cu). From class 7 the In3.Cu fill is no connection: no router class uses it as a plane,
no fill guard protects it, and -12V is routed as tracks.
8l: the scratch eight-layer copy (s8_make.py): signals F.Cu, In2.Cu, In3.Cu, In6.Cu, B.Cu; AGND plane In1.Cu, -12V plane
In4.Cu, +12V plane In5.Cu; link nets try In2.Cu, then In3.Cu, then In6.Cu, then the outer layers.
Unvalidated draft tooling.
"""
import os

def roles(stack):
    """The layer roles of one branch, as a dict (oracle scripts pick the branch from the board's copper count)."""
    assert stack in ('6l', '8l', '10l'), stack
    if stack == '6l':
        CU = ['F.Cu', 'In1.Cu', 'In2.Cu', 'In3.Cu', 'In4.Cu', 'B.Cu']
        SIGNAL_LAYERS = ['F.Cu', 'In2.Cu', 'In3.Cu', 'B.Cu']
        INNER = ['In2.Cu', 'In3.Cu']
        PLANE = {'+12V': 'In4.Cu', '-12V': 'In3.Cu', 'AGND': 'In1.Cu'}          # classes 1 to 6, as pilot 3
        ROUTER_PLANES = {'AGND': 'In1.Cu', '+12V': 'In4.Cu'}                    # classes 7 to 9: the In3.Cu fill is no connection
        PLANE_LAYERS = ['In1.Cu', 'In4.Cu']
        M12_LAYER = 'In3.Cu'
        LINK_COST = {'F.Cu': 3.0, 'In1.Cu': 1.0, 'In2.Cu': 1.0, 'In3.Cu': 1.5, 'In4.Cu': 1.0, 'B.Cu': 3.0}
        FILL_GUARD = None
        M12_TARGET = 'In3.Cu fill'
        P12_TARGET = 'In4.Cu plane'
    else:
        CU = ['F.Cu', 'In1.Cu', 'In2.Cu', 'In3.Cu', 'In4.Cu', 'In5.Cu', 'In6.Cu', 'B.Cu']
        SIGNAL_LAYERS = ['F.Cu', 'In2.Cu', 'In3.Cu', 'In6.Cu', 'B.Cu']
        INNER = ['In2.Cu', 'In3.Cu', 'In6.Cu']
        PLANE = {'+12V': 'In5.Cu', '-12V': 'In4.Cu', 'AGND': 'In1.Cu'}
        ROUTER_PLANES = dict(PLANE)
        PLANE_LAYERS = ['In1.Cu', 'In4.Cu', 'In5.Cu']
        M12_LAYER = 'In4.Cu'
        LINK_COST = {'F.Cu': 3.0, 'In1.Cu': 1.0, 'In2.Cu': 1.0, 'In3.Cu': 1.5, 'In4.Cu': 1.0, 'In5.Cu': 1.0, 'In6.Cu': 2.0, 'B.Cu': 3.0}
        FILL_GUARD = None
        M12_TARGET = 'In4.Cu plane'
        P12_TARGET = 'In5.Cu plane'
    if stack == '10l':   # DS-342: two signal layers added after In6.Cu; planes as 8l
        CU = ['F.Cu', 'In1.Cu', 'In2.Cu', 'In3.Cu', 'In4.Cu', 'In5.Cu', 'In6.Cu', 'In7.Cu', 'In8.Cu', 'B.Cu']
        SIGNAL_LAYERS = ['F.Cu', 'In2.Cu', 'In3.Cu', 'In6.Cu', 'In7.Cu', 'In8.Cu', 'B.Cu']
        INNER = ['In2.Cu', 'In3.Cu', 'In6.Cu', 'In7.Cu', 'In8.Cu']
        LINK_COST = {**LINK_COST, 'In7.Cu': 2.0, 'In8.Cu': 2.0}
    return {k: v for k, v in locals().items() if k.isupper()}


STACK = os.environ.get('JR4_STACK', '6l')
globals().update(roles(STACK))
