"""K link slots (DS-339 part B) step B2: the files that own K's outline, and the edit the 62 slots need. Desk only:
nothing here edits a definition, generator or board.

Usage: b2_owner.py OUT.json   (repository root; host python)
Checks, in the files themselves: design/boards/osc-core.json (outline, corner_radius_mm, mounting_holes, keepouts, and
that no field holds inner cut-outs), scripts/pcbgen/definition.py (the fields it reads), scripts/pcbgen/sync.py (Edge.Cuts
drawn from definition.outline only, stable ids (board, 'outline', i); mounting holes from definition.mounting_holes),
scripts/pcbgen/geometry.py outline_segments (one closed loop), and the study writer of the candidate's outline
(scripts/stack/studies/mc04_k_replace/apply_k.py). Lists the edit, by file, that B1 and DS-256 call for; returns for a
ruling. Unvalidated draft tooling.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
F = {'definition': 'design/boards/osc-core.json', 'loader': 'scripts/pcbgen/definition.py', 'generator': 'scripts/pcbgen/sync.py',
     'outline_geometry': 'scripts/pcbgen/geometry.py', 'study_writer': 'scripts/stack/studies/mc04_k_replace/apply_k.py'}


def sha(p):
    return hashlib.sha256((ROOT / p).read_bytes()).hexdigest()


def lines(p, pat):
    return [i + 1 for i, ln in enumerate((ROOT / p).read_text().splitlines()) if re.search(pat, ln)]


def main(out):
    d = json.loads((ROOT / F['definition']).read_text())
    b1 = json.loads((HERE / 'b1-census.json').read_text())
    loader = (ROOT / F['loader']).read_text()
    req = sorted(re.search(r"required=\{([^}]*)\}", loader).group(1).replace("'", '').split(','))
    facts = {
        'definition_fields': sorted(d),
        'definition_outline': d['outline'], 'corner_radius_mm': d['corner_radius_mm'],
        'definition_has_inner_cutout_field': any(k in d for k in ('slots', 'cutouts', 'inner_outlines', 'holes_outline')),
        'loader_required_fields': req,
        'loader_reads_inner_cutouts': bool(re.search(r"slots|cutout", loader)),
        'mounting_holes': {'total': len(d['mounting_holes']),
                           'K-SERVICE': sum(1 for h in d['mounting_holes'] if h['id'].startswith('K-SERVICE')),
                           'K-SUP': sum(1 for h in d['mounting_holes'] if h['id'].startswith('K-SUP'))},
        'generator_edge_cuts_lines': lines(F['generator'], r"outline_segments\(definition\.outline|stable_uuid\(board_id,'outline'|Edge_Cuts"),
        'generator_mounting_hole_lines': lines(F['generator'], r"mounting_holes"),
        'outline_segments_lines': lines(F['outline_geometry'], r"def outline_segments|strictly convex"),
        'study_writer_lines': lines(F['study_writer'], r"Edge.Cuts|Edge_Cuts|plan\['outline'\]"),
        'candidate_outline': b1['candidate']['outline_panel'],
        'candidate_cut_out_vs_definition': b1['candidate']['cut_out_vs_definition'],
    }
    s = b1['summary']
    sl = {r['link']: r for r in b1['slots']}
    keep = sorted(k for k, r in sl.items() if r['keepouts_met'])
    dho = sorted(k for k, r in sl.items() if any(not h['in_candidate'] for h in r['holes_within_0p2']))
    edge = sorted(k for k, r in sl.items() if 'edge' in r['conflicts'])
    edits = [
        {'file': F['definition'], 'field': 'outline',
         'edit': 'DS-256 cut-out x 4 to 98, y 8 to 118.5: outline becomes ' + json.dumps(facts['candidate_outline']) +
                 ' (equal to the run 2h candidate Edge.Cuts); adopted only with the DS-256 height sources, per DS-256',
         'needs_ruling': 'DS-256 says the frame and height sources change only at adoption; whether the slot edit waits for it'},
        {'file': F['definition'], 'field': 'new field for inner cut-outs (name to be ruled, for example "slots")',
         'edit': f"{s['slots']} entries: link id, rectangle in the panel frame (b0-slots.json, link-gate.json with the run 2e "
                 'resites), corner radius, source and hash of link-gate.json',
         'needs_ruling': 'corner radius: the JLCPCB capture does not support sharp rectangular slots and states no tool '
                         'diameter; full round ends r = 0.75 mm on the 1.5 mm width (obround) is one option (ASSUMED)'},
        {'file': F['loader'], 'field': 'BoardDefinition',
         'edit': 'read and check the new field: each cut-out inside the outline, at least the ruled web from the outline '
                 'and from every other cut-out, no overlap with a mounting hole or keep-out it may not meet'},
        {'file': F['generator'], 'field': 'Edge.Cuts block after outline_segments',
         'edit': 'draw each cut-out as its own closed Edge.Cuts loop (lines and arcs) with stable ids (board_id, '
                 '"slot", link id, i), and remove managed slot ids that are no longer in the definition, as is done for '
                 'the outline ids'},
        {'file': F['outline_geometry'], 'field': 'outline_segments',
         'edit': 'none needed for the outer loop at corner_radius_mm 0; a rounded-rectangle helper for the cut-outs '
                 '(the convexity check holds for a rectangle)'},
        {'file': F['definition'], 'field': 'mounting_holes',
         'edit': f"drop the {facts['mounting_holes']['K-SERVICE']} K-SERVICE holes and re-site K-SUP-1 as the run 2h "
                 f"candidate did (mc04 Ruling 3, DS-256); {len(dho)} slots lie within 0.2 mm of a K-SERVICE hole the "
                 'candidate no longer has: ' + ', '.join(dho),
         'needs_ruling': 'part of the K candidate adoption, not of the slot edit alone'},
        {'file': F['definition'], 'field': 'keepouts',
         'edit': f"{len(keep)} slots cut the B.Cu keep-out future-rail-and-octave-protection (x 180 to 256, y 220 to 290): "
                 + ', '.join(keep),
         'needs_ruling': 'allow through cuts in that keep-out, or shrink it, or re-site the links'},
        {'file': 'design/stack/geometry/links/link-gate.json (record; not the outline owner)', 'field': 'JL-K-JL-L05 slot',
         'edit': f"slot x 98.38 to 99.88 leaves {sl['JL-K-JL-L05']['edge_mm']} mm of board to the DS-256 cut-out edge x 98 over "
                 '21.5 mm (under the 2.0 mm web; copper clearance 0.2 mm on both sides leaves no copper)',
         'needs_ruling': 'move the slot to x 100 or more, or open it into the cut-out as a notch'},
    ]
    res = {'status': 'UNVALIDATED DRAFT; desk record, no edit made', 'rule': __doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(),
           'owners': {'specification': F['definition'], 'loader': F['loader'], 'generator': F['generator'],
                      'outline_geometry': F['outline_geometry'],
                      'candidate_outline_writer_study_only': F['study_writer']},
           'hashes': {k: sha(v) for k, v in F.items()}, 'facts': facts,
           'finding': ('K\'s outline is owned by design/boards/osc-core.json "outline" (with corner_radius_mm), drawn by '
                       'scripts/pcbgen/sync.py through scripts/pcbgen/geometry.py outline_segments as one closed loop. The '
                       'definition format has no field for inner cut-outs, so the 62 slots need a new definition field, a '
                       'loader check and a generator block; the definition also still lacks the DS-256 cut-out the run 2h '
                       'candidate carries (written by the study script apply_k.py, not by the generator).'),
           'edits_needed': edits, 'returns_for_ruling': True}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({'owners': res['owners'], 'facts_flags': {k: facts[k] for k in ('definition_has_inner_cutout_field', 'loader_reads_inner_cutouts', 'corner_radius_mm')},
                      'keepout': len(keep), 'definition_hole': len(dho), 'edge': edge}))


if __name__ == '__main__':
    main(sys.argv[1])
