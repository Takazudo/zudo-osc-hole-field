#!/usr/bin/env python3
"""DS-320 step 3: refresh sha256 pins of named sources in hand-authored stack records that have no generator.

For each record and source id given, replaces the stored sha256 of that source with the current sha256 of its
path, as a byte-exact substitution of the one hash string; no other byte changes. Unvalidated draft tooling.
  refresh_pins.py <record.json> <source-id>...
"""
import hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[4]


def main(record,*ids):
    path=ROOT/record;text=path.read_text();sources=json.loads(text)['sources']
    for sid in ids:
        src=sources[sid];old=src['sha256'];new=hashlib.sha256((ROOT/src['path']).read_bytes()).hexdigest()
        if old==new:continue
        needle=f'"sha256": "{old}"'
        if text.count(needle)!=1:raise SystemExit(f'{record} {sid}: pin {old[:12]} is not unique in the file')
        text=text.replace(needle,f'"sha256": "{new}"');print(f'{record} {sid}: {old[:12]} -> {new[:12]}')
    path.write_text(text)


if __name__=='__main__':main(*sys.argv[1:])
