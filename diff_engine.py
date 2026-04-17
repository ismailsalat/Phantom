"""
diff_engine.py
Computes the minimal set of edits needed to transform existing_text -> new_text.
Returns a list of operations: ('keep', n), ('delete', n), ('insert', str)
These tell the typer engine exactly what to do without touching unchanged parts.
"""

import difflib


def compute_ops(existing: str, desired: str) -> list[tuple]:
    """
    Diff existing vs desired text and return a list of ops:
      ('keep',   n)    — move cursor right n characters (skip)
      ('delete', n)    — backspace n characters
      ('insert', text) — type this text
    """
    matcher = difflib.SequenceMatcher(None, existing, desired, autojunk=False)
    ops = []

    prev_a = 0  # cursor position in existing text

    for tag, a1, a2, b1, b2 in matcher.get_opcodes():
        if tag == 'equal':
            # Move cursor over the equal section (keep it)
            ops.append(('keep', a2 - a1))
        elif tag == 'replace':
            ops.append(('delete', a2 - a1))
            ops.append(('insert', desired[b1:b2]))
        elif tag == 'delete':
            ops.append(('delete', a2 - a1))
        elif tag == 'insert':
            ops.append(('insert', desired[b1:b2]))

    return ops


def ops_summary(ops: list[tuple]) -> str:
    """Human-readable summary of the ops list for debugging."""
    parts = []
    for op in ops:
        if op[0] == 'keep':
            parts.append(f"KEEP({op[1]})")
        elif op[0] == 'delete':
            parts.append(f"DEL({op[1]})")
        elif op[0] == 'insert':
            preview = op[1][:20].replace('\n', '↵')
            parts.append(f"INS('{preview}')")
    return " → ".join(parts)


if __name__ == "__main__":
    # Quick test
    old = "Hello world, this is a test sentence."
    new = "Hello world, this is a revised test sentence with more words."
    ops = compute_ops(old, new)
    print(ops_summary(ops))