"""DS-398 (2): read a study's inputs at the blobs it was recorded on, as DS-396 did for L07Choice.

A study record binds its inputs by SHA-256. When a later design step rewrites such an input, the record stays
historical evidence: its test reads the input from Git at the pinned blob, checks the recorded hash, and then
checks the recorded result. Nothing here rewrites a study result or reads the working copy of a pinned file.
"""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[3]


def pinned_bytes(blob, sha256, root=ROOT):
    """The bytes of a Git blob, refused unless they hash to the recorded SHA-256."""
    data = subprocess.check_output(['git', '-C', str(root), 'cat-file', 'blob', blob])
    got = hashlib.sha256(data).hexdigest()
    if got != sha256:
        raise AssertionError(f'pinned blob {blob} hashes to {got}, not the recorded {sha256}')
    return data


def tree_blobs(commit, directory, root=ROOT):
    """{path: blob} for every file under `directory` at `commit`."""
    out = subprocess.check_output(['git', '-C', str(root), 'ls-tree', '-r', commit, '--', directory], text=True)
    rows = {}
    for line in out.splitlines():
        meta, path = line.split('\t', 1)
        rows[path] = meta.split()[2]
    if not rows:
        raise AssertionError(f'{directory} is absent at {commit}')
    return rows


@contextmanager
def pinned_tree(files, root=ROOT, exact=()):
    """A temporary mirror of `root` in which each path of `files` is written from its pinned blob.

    `files` maps a repository-relative path to (blob, sha256); sha256 None means the blob id alone pins it
    (used for files listed from a pinned commit tree). Every other entry is a symbolic link to `root`, so the
    mirror reads the same tools and unpinned inputs. A directory named in `exact` holds only its pinned files,
    so a file added there later is not read. The mirror is removed on exit."""
    pinned = {str(Path(p)): v for p, v in files.items()}
    exact = {str(Path(d)) for d in exact}
    with tempfile.TemporaryDirectory(prefix='osc-pinned-inputs-') as tmp:
        base = Path(tmp)

        def write(rel):
            blob, sha256 = pinned[rel]
            data = (pinned_bytes(blob, sha256, root) if sha256 else
                    subprocess.check_output(['git', '-C', str(root), 'cat-file', 'blob', blob]))
            (base / rel).write_bytes(data)

        def mirror(rel):
            (base / rel).mkdir(parents=True, exist_ok=True)
            source = root / rel
            names = ({entry.name for entry in source.iterdir()} if source.is_dir() and rel not in exact else set())
            names |= {Path(p).relative_to(rel).parts[0] for p in pinned if Path(p).is_relative_to(rel) and p != rel}
            for name in sorted(names):
                path = str(Path(rel) / name)
                if path in pinned:
                    write(path)
                elif any(Path(p).is_relative_to(path) for p in pinned):
                    mirror(path)
                else:
                    os.symlink(source / name, base / path)

        names = {entry.name for entry in root.iterdir()} | {Path(p).parts[0] for p in pinned}
        for name in sorted(names):
            if name in pinned:
                write(name)
            elif any(Path(p).is_relative_to(name) for p in pinned):
                mirror(name)
            else:
                os.symlink(root / name, base / name)
        yield base
