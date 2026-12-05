"""Order-insensitive canonical form of one KiCad S-expression block (host Python, no pcbnew).

Atoms keep their positions; list children are compared as a multiset, recursively. Used by the plane step's footprint
guard (DS-328), where KiCad's save may reorder footprint children between processes. Unvalidated draft tooling."""
from __future__ import annotations


def _tokens(text: str):
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c in ' \t\r\n':
            i += 1
        elif c in '()':
            yield c
            i += 1
        elif c == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == '\\' else 1
            if j >= n:
                raise ValueError('unterminated string in S-expression')
            yield text[i:j + 1]
            i = j + 1
        else:
            j = i
            while j < n and text[j] not in ' \t\r\n()"':
                j += 1
            yield text[i:j]
            i = j


def canonical(text: str) -> str:
    """Return a whitespace- and child-order-insensitive string for one top-level S-expression."""
    stack: list[tuple[list[str], list[str]]] = []
    result = None
    for tok in _tokens(text):
        if result is not None:
            raise ValueError('more than one S-expression')
        if tok == '(':
            stack.append(([], []))
        elif tok == ')':
            if not stack:
                raise ValueError('unbalanced S-expression')
            atoms, lists = stack.pop()
            node = '(' + ' '.join(atoms + sorted(lists)) + ')'
            if stack:
                stack[-1][1].append(node)
            else:
                result = node
        else:
            if not stack:
                raise ValueError('atom outside an S-expression')
            stack[-1][0].append(tok)
    if result is None or stack:
        raise ValueError('incomplete S-expression')
    return result
