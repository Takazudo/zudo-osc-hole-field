"""Variant rebuild on eight layers (DS-325): text diff of a converted board against its six-layer reference, classed.
Usage: compare_text.py REF_BOARD NEW_BOARD OUT.json
Each changed line (GNU diff) is placed in its top-level item (a line starting with one tab and '(') of its file:
- layer_table: inside the '(layers' block;
- named_zones: inside a zone whose name ends with a plane name the conversion changes (+12V_plane:In4.Cu/In5.Cu,
  -12V_plane:In3.Cu/In4.Cu);
- property_font_thickness (DS-326 save-normalisation class): an added line, exactly five tabs and '(thickness 0.15)',
  right after '(size ...)' in the '(effects (font ...))' of a hidden user property of a footprint (not Reference,
  Value, Footprint, Datasheet or Description). KiCad 10.0.6 writes it on every save of these copies: a plain load and
  save of each reference adds the same lines (resave_proof.py), and the oracle reads every field's thickness as equal;
- other: anything else.
Unvalidated draft tooling."""
import bisect
import json
import re
import subprocess
import sys

SYSTEM_FIELDS = ('Reference', 'Value', 'Footprint', 'Datasheet', 'Description')
PLANES = ('+12V_plane:In4.Cu', '+12V_plane:In5.Cu', '-12V_plane:In3.Cu', '-12V_plane:In4.Cu')


def blocks(path):
    lines = open(path, encoding='utf-8').read().split('\n')
    starts = [i for i, l in enumerate(lines) if l.startswith('\t(')]
    return lines, starts


def owner(lines, starts, n):
    k = bisect.bisect_right(starts, n) - 1
    s = starts[k] if k >= 0 else 0
    head = lines[s].strip()
    name = None
    if head.startswith('(zone'):
        e = starts[k + 1] if k + 1 < len(starts) else len(lines)
        for l in lines[s:e]:
            m = re.match(r'\s*\(name "([^"]*)"\)', l)
            if m:
                name = m.group(1)
                break
    return s, head, name


def classify(lines, starts, n, text, added=True):
    s, head, name = owner(lines, starts, n)
    if head.startswith('(layers'):
        return 'layer_table', head
    if head.startswith('(zone') and name and name.endswith(PLANES):
        return 'named_zones', name
    # DS-328 review note 2: the class covers added lines only; a removed thickness line is 'other'
    if added and head.startswith('(footprint') and text == '\t\t\t\t\t(thickness 0.15)':
        j = n
        while j > s and not lines[j].startswith('\t\t('):
            j -= 1
        e = j + 1
        while e < len(lines) and not lines[e].startswith('\t\t('):
            e += 1
        prop = re.match(r'\t\t\(property "([^"]*)"', lines[j])
        body = lines[j:e]
        # DS-326 save-normalisation class: the line sits in the (effects (font ...)) of a hidden user property, right
        # after the font size; anything else stays 'other'
        if (prop and prop.group(1) not in SYSTEM_FIELDS and '\t\t\t(hide yes)' in body
                and lines[n - 1].startswith('\t\t\t\t\t(size ') and lines[n - 2] == '\t\t\t\t(font'
                and lines[n - 3] == '\t\t\t(effects'):
            return 'property_font_thickness', lines[j].strip()[:60]
    return 'other', f'{head[:60]} {name or ""}'.strip()


def main(ref_p, new_p, out_p):
    a, sa = blocks(ref_p)
    b, sb = blocks(new_p)
    d = subprocess.run(['diff', ref_p, new_p], capture_output=True, text=True).stdout.split('\n')
    cls = {'layer_table': [], 'named_zones': [], 'property_font_thickness': [], 'other': []}
    for h in d:
        m = re.match(r'^(\d+)(?:,(\d+))?([acd])(\d+)(?:,(\d+))?$', h)
        if not m:
            continue
        a1, a2, op, b1, b2 = int(m.group(1)), int(m.group(2) or m.group(1)), m.group(3), int(m.group(4)), int(m.group(5) or m.group(4))
        if op in 'cd':
            for n in range(a1, a2 + 1):
                c, where = classify(a, sa, n - 1, a[n - 1], added=False)
                cls[c].append(['-', n, a[n - 1].strip()[:100], where])
        if op in 'ca':
            for n in range(b1, b2 + 1):
                c, where = classify(b, sb, n - 1, b[n - 1])
                cls[c].append(['+', n, b[n - 1].strip()[:100], where])
    summary = {k: len(v) for k, v in cls.items()}
    res = {'reference': ref_p, 'new': new_p, 'changed_lines': summary,
           'layer_table': cls['layer_table'], 'named_zones': cls['named_zones'], 'other': cls['other'][:200],
           'property_font_thickness': {'lines': len(cls['property_font_thickness']),
                                       'properties': sorted({x[3] for x in cls['property_font_thickness']})}}
    open(out_p, 'w').write(json.dumps(res, indent=1) + '\n')
    print(json.dumps(summary))
    sys.exit(0 if not cls['other'] else 1)


if __name__ == '__main__':
    main(*sys.argv[1:4])
