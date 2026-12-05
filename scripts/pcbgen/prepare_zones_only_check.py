"""Regression check for DS-326 (oracle): the plane step writes and normalises only its zones.

Run by scripts/pcbgen/test_prepare_zones_only.sh through scripts/kicad/run.sh; needs pcbnew, so it is not a host
unittest. Fixture: the tracked eight-layer osc-jack-right board with (a) the two first non-pad child UUIDs of one
generator-owned footprint swapped, the order in which the FH12 variant chain saves such children, and (b) its three
plane zones removed. Asserts that the fixture would be rewritten by the footprint normalisation (so it reproduces the
K refusal), that prepare() adds AGND In1.Cu, -12V In4.Cu and +12V In5.Cu, and that every footprint block, in order,
is byte-identical to the fixture. A second case (DS-328) moves one footprint in memory before the save and asserts that
the guard refuses it before the write-back. Unvalidated draft tooling."""
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import pcbnew  # noqa: E402
import scripts.pcbgen.prepare_source_planes as psp  # noqa: E402
from scripts.pcbgen.prepare_source_planes import prepare  # noqa: E402
from scripts.pcbgen.uuid_tools import REF_RE, UUID_RE, normalize, stable_uuid, top_level_spans  # noqa: E402

BOARD = 'osc-jack-right'
PLANES = ('agnd_plane:In1.Cu', '-12V_plane:In4.Cu', '+12V_plane:In5.Cu')


def footprints(text):
    return [text[a:b] for a, b in top_level_spans(text) if text[a:b].startswith('(footprint')]


def fixture(text):
    edits, swapped = [], None
    for a, b in top_level_spans(text):
        block = text[a:b]
        if swapped is None and block.startswith('(footprint'):
            ref = REF_RE.search(block)[1]
            ids = list(UUID_RE.finditer(block))
            if ids and ids[0][1] == stable_uuid(BOARD, 'footprint:' + ref, 'root'):
                pads = {m.start() for m in ids if re.match(r'\(pad\s', block[block.rfind('\n\t\t(', 0, m.start()) + 3:])}
                kids = [m for m in ids[1:] if m.start() not in pads][:2]
                if len(kids) == 2:
                    x, y = kids
                    new = block[:x.start(1)] + y[1] + block[x.end(1):y.start(1)] + x[1] + block[y.end(1):]
                    edits.append((a, b, new)); swapped = ref
        elif block.startswith('(zone') and any(f':pour:{p}"' in block for p in PLANES):
            edits.append((a, b, ''))
    for a, b, new in sorted(edits, reverse=True):
        text = text[:a] + new + text[b:]
    assert swapped, 'no owned footprint with two child UUIDs'
    return text, swapped


def guard_refuses_moved_footprint(fix, ref):
    original = psp.apply_classes

    def mutate(board, routing):
        original(board, routing)
        fp = board.FindFootprintByReference(ref)
        fp.SetPosition(fp.GetPosition() + pcbnew.VECTOR2I(pcbnew.FromMM(0.1), 0))

    psp.apply_classes = mutate
    try:
        with tempfile.TemporaryDirectory(prefix='prepare-guard-', dir=ROOT / '.circuit-cache') as d:
            d = Path(d)
            (d / 'fixture.kicad_pcb').write_text(fix)
            try:
                prepare(BOARD, d / 'fixture.kicad_pcb', d / 'out.kicad_pcb', d / 'receipt.json')
            except ValueError as e:
                assert str(e) == f'owned-plane regeneration changed footprint {ref}', f'unexpected refusal: {e}'
                assert not (d / 'receipt.json').exists(), 'receipt written despite the refusal'
                return ref
    finally:
        psp.apply_classes = original
    raise AssertionError('the guard accepted a footprint moved in memory')


def main():
    src = (ROOT / f'boards/{BOARD}/{BOARD}.kicad_pcb').read_text()
    fix, ref = fixture(src)
    assert not any(f':pour:{p}"' in fix for p in PLANES), 'plane zones still in the fixture'
    owned = {REF_RE.search(f)[1] for f in footprints(fix) if UUID_RE.search(f)[1] == stable_uuid(BOARD, 'footprint:' + REF_RE.search(f)[1], 'root')}
    old = normalize(fix, BOARD, owned, {}, False)
    assert [f for f in footprints(old) if REF_RE.search(f)[1] == ref] != [f for f in footprints(fix) if REF_RE.search(f)[1] == ref], \
        'the fixture does not reproduce the footprint rewrite of the earlier normalisation'
    with tempfile.TemporaryDirectory(prefix='prepare-zones-only-', dir=ROOT / '.circuit-cache') as d:
        d = Path(d)
        (d / 'fixture.kicad_pcb').write_text(fix)
        prepare(BOARD, d / 'fixture.kicad_pcb', d / 'out.kicad_pcb', d / 'receipt.json')
        out = (d / 'out.kicad_pcb').read_text()
    assert footprints(out) == footprints(fix), 'a footprint line changed'
    for p in PLANES:
        assert f'(name "pcbgen:{BOARD}:pour:{p}")' in out, f'plane {p} not added'
    moved = guard_refuses_moved_footprint(fix, ref)
    print(f'PASS: guard refused footprint {moved} moved in memory before the save')
    print(f'PASS: planes added ({", ".join(PLANES)}); {len(footprints(fix))} footprints byte-identical; swapped children of {ref}')


if __name__ == '__main__':
    main()
