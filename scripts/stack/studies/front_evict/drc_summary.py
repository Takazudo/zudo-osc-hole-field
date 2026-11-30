"""DS-269: deterministic summary of a native KiCad DRC report. On a board with copper, KiCad 10.0.6 names a different
one of the touching items in some copper violations from run to run, so the raw report is kept beside the run folder
(OUT_DIR.raw/) and only this summary is compared: violation counts per type, every courtyard violation with its
footprints, the schematic-parity items and the unconnected count. Host python. Usage: drc_summary.py RAW.json OUT.json"""
import collections
import json
import re
import sys
from pathlib import Path


def main(raw, out):
    d = json.loads(Path(raw).read_text())
    court = sorted(sorted(re.sub(r'^Footprint (\S+).*', r'\1', i['description']) for i in v['items'])
                   for v in d['violations'] if v['type'].startswith('courtyard'))
    res = {'kicad_version': d.get('kicad_version'), 'source': d.get('source'),
           'violations_by_type': dict(sorted(collections.Counter(v['type'] for v in d['violations']).items())),
           'courtyard_violations': court, 'schematic_parity_items': len(d.get('schematic_parity', [])),
           'schematic_parity_types': dict(sorted(collections.Counter(v['type'] for v in d.get('schematic_parity', [])).items())),
           'unconnected_items': len(d.get('unconnected_items', []))}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')


if __name__ == '__main__':
    main(*sys.argv[1:3])
