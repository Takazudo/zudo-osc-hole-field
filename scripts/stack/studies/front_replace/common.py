"""DS-271/DS-273 front-board re-placement study (brief Revision 3): shared inputs, part sets and geometry.
Panel frame = board frame less (100, 50), as in the link checks and partition.json. Host python (venv with shapely,
numpy, scipy), repository root."""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/front_evict'))
import fe_common as F  # noqa: E402

BRIEF = 'circuit/orchestration/campaigns/osc-stack-20261114/mc04-front-replace-brief-20261130.md'
PARTITION = 'design/partition/partition.json'
EVIDENCE = 'scripts/stack/studies/mc04_c3_latch_heights/evidence.json'
RESITE = F.RESITE_IN          # link-resite-run2e.json (fixed input)
BOARDS = {'JL': ('boards/osc-jack-left', 'osc-jack-left', 'osc-jack-left'),
          'JR': ('boards/osc-jack-right', 'osc-jack-right', 'osc-jack-right')}
FIXED_SHA = {   # brief Revision 3, "Fixed inputs"
    F.LOCK: '297300b067fd646624b9e501791163fa2d60702862b61568753bf92e5b88dbe8',
    F.GATE: '793b7f1962a1c14855b11a36cba57f7544f20ac7c889b3d2e3135ab96be54c9d',
    F.RESITE_IN: '1bdd7248387c2bc2a4a424bb2ddad0e0b17fbe54b44e3b7b187a16d052269519',
    F.K_BOARD: 'c12c16161c26b7686b1bbc8baa32d5262c3a9cdd795ce68ebf8bf7b015e3f21f',
}
RESERVES = {'JL': ['future-output-protection', 'seam-rear-carrier', 'seam-front-lip', 'UNSELECTED-BULK-1', 'UNSELECTED-BULK-2',
                   'UNSELECTED-BULK-3'] + [f'POWER-JL-{i}' for i in range(1, 7)],
            'JR': ['future-output-protection', 'seam-rear-carrier', 'seam-front-lip', 'UNSELECTED-BULK-1', 'UNSELECTED-BULK-2',
                   'UNSELECTED-BULK-3'] + [f'POWER-JR-{i}' for i in range(1, 7)]}
STEP = 0.25            # screen grid (Revision 3)
OPEN_MM = 2.0          # morphological opening, square side (Revision 3)
EDGE = 0.30            # outline inset
TH_GROW = 0.20         # through-hole pad box growth
FRONT_LOCKED_GROW = 1.0  # locked front-face courtyards grown (Revision 3, N1)
NEED_FACTOR = 1.05     # DS-245 need plus 5 %
FRONT_MAX_H = 3.0      # face rule: front-face SMD height limit
STOP_FILL = 0.90


def sha(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def jload(p):
    return json.loads(Path(p).read_text())


def write(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, indent=1) + '\n')


def pkg(f):
    return f['fpid'].split(':')[-1]


def is_th(f):
    return any(p['th'] for p in f['pads'])


def movable(f):
    """Movable SMD part: not locked, no through-hole pad, not a test point, with a courtyard."""
    return not f['locked'] and not is_th(f) and not f['ref'].startswith('TP') and f['courtyard'] is not None


def is_gh(f):
    return pkg(f).startswith('JST_GH')


def board_id(b):
    return BOARDS[b][2]


def reserves(b):
    d = jload(ROOT / PARTITION)
    bd = next(x for x in d['boards'] if x['id'] == board_id(b))
    out = [r for r in bd['reserves'] if r['id'] in RESERVES[b]]
    assert sorted(r['id'] for r in out) == sorted(RESERVES[b]), 'a named reserve is missing'
    return out


def rect_panel(f):
    """Courtyard box of a footprint at its pose, panel frame, bare outline (line half-width removed)."""
    p = F.Part(f)
    r = p.rect()
    return None if r is None else F.grow(r, -F.LINE_HALF)
