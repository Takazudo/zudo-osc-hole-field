"""Record every input of the front-board re-placement study (brief Revision 3) with its SHA-256, and check the four
fixed inputs against the brief's hashes (a mismatch stops the run). Host python. Usage: inputs.py OUT.json"""
import glob
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

F = C.F


def main(out):
    bad = {p: C.sha(p) for p, h in C.FIXED_SHA.items() if C.sha(p) != h}
    if bad:
        raise SystemExit(f'fixed input hash mismatch: {bad}')
    files = [*C.FIXED_SHA, C.BRIEF, C.PARTITION, C.EVIDENCE, F.IO]
    for b, (d, pcb, _) in C.BOARDS.items():
        files += [f'{d}/{pcb}.kicad_pcb', f'{d}/{pcb}.kicad_sch']
    files += ['scripts/stack/studies/mc04_k_replace/extract_k.py', 'scripts/stack/studies/front_evict/extract_rule_areas.py',
              'scripts/stack/studies/front_evict/fe_common.py', 'scripts/stack/studies/front_evict/metrics_front.py']
    for p in sorted(glob.glob(str(C.ROOT / '.claude/skills/component-*/manifest.json'))):
        files.append(str(Path(p).relative_to(C.ROOT)))
        fp = Path(p).parent / 'facts.json'
        if fp.exists():
            files.append(str(fp.relative_to(C.ROOT)))
    C.write(out, {'brief': C.BRIEF, 'revision': 3, 'fixed_inputs_checked': sorted(C.FIXED_SHA),
                  'files': [{'path': p, 'sha256': C.sha(p)} for p in files]})


if __name__ == '__main__':
    main(sys.argv[1])
