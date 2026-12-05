#!/usr/bin/env python3
"""Refresh named sha256 pins in hand-authored records that have no generator (DS-320 step 3, DS-322 step 7).

  refresh_pins.py <pin-list.json> [--check]

The pin list is the only input: each entry names one record, one pin and the reason the cited content is
unaffected. There is no mode that refreshes every pin of a record. For each entry the tool
- requires the stored value to equal the entry's `old_sha256` (or the current hash, when already refreshed);
- for an entry with `cited_lines`, requires the cited lines of the source at `old_commit` and at the working
  tree to be identical text, and rewrites the locator from `old_locator` to `new_locator`;
- replaces only that hash string (and that locator string), each of which must occur once in the record.
--check reports what would change and writes nothing. Unvalidated draft tooling.
"""
import hashlib,json,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[4]


def lines(text,spec):
    rows=text.splitlines()
    return [rows[n-1] for a,b in spec for n in range(a,b+1)]


def lookup(data,pin):
    """`sources.S-P35` reads data['sources']['S-P35']['sha256']; `board_sha256.<path>` reads data['board_sha256'][path]."""
    head,key=pin.split('.',1)
    return data[head][key]['sha256'] if head=='sources' else data[head][key]


def apply(entry,check):
    path=ROOT/entry['record'];text=path.read_text();data=json.loads(text)
    src=ROOT/entry['source'];new=hashlib.sha256(src.read_bytes()).hexdigest();stored=lookup(data,entry['pin'])
    if stored not in (entry['old_sha256'],new):raise SystemExit(f"{entry['record']} {entry['pin']}: stored {stored[:12]} is neither the listed old pin nor current")
    if 'cited_lines' in entry:
        c=entry['cited_lines'];old=subprocess.check_output(['git','show',f"{c['old_commit']}:{entry['source']}"],cwd=ROOT).decode()
        if hashlib.sha256(old.encode()).hexdigest()!=entry['old_sha256']:raise SystemExit(f"{entry['pin']}: old_commit does not hold the old pin")
        before,after=lines(old,c['old']),lines(src.read_text(),c['new'])
        if before!=after:raise SystemExit(f"{entry['pin']}: cited content changed, not only moved")
    edits=[]
    if stored!=new:edits.append((stored,new))
    if 'cited_lines' in entry and data['sources'][entry['pin'].split('.',1)[1]].get('locator')!=entry['new_locator']:
        edits.append((entry['old_locator'],entry['new_locator']))
    for a,b in edits:
        if text.count(f'"{a}"')!=1:raise SystemExit(f"{entry['record']} {entry['pin']}: {a[:24]} is not unique in the record")
        text=text.replace(f'"{a}"',f'"{b}"')
    print(f"{entry['record']} {entry['pin']}: "+('; '.join(f'{a[:16]} -> {b[:16]}' for a,b in edits) or 'current'))
    if edits and not check:path.write_text(text)


PLACEHOLDERS={'todo','tbd','n/a','na','none','refresh','refreshed','update','updated','unchanged','same','ok','-'}


def reason_error(entry):
    """A reason must say what changed in the source: not a placeholder, and naming the source file or a commit."""
    r=(entry.get('reason') or '').strip()
    if not r:return 'every pin needs a reason'
    if r.lower().rstrip('.') in PLACEHOLDERS or len(r)<40:return f'reason {r!r} is a placeholder, not the source change'
    if Path(entry['source']).name not in r and not re.search(r'\b[0-9a-f]{7,40}\b',r):
        return f"reason must name the source change ({Path(entry['source']).name} or the commit that changed it)"
    return None


def main(argv):
    if not argv or argv[0].startswith('-'):raise SystemExit(__doc__)
    for entry in json.loads((ROOT/argv[0]).read_text())['pins']:
        if (err:=reason_error(entry)):raise SystemExit(f"{entry['pin']}: {err}")
        apply(entry,'--check' in argv)


if __name__=='__main__':main(sys.argv[1:])
