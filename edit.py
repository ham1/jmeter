#!/usr/bin/env python3
"""Source edits for incremental-build timing. Run from the repository root.
edit.py add FILE NAME     declare a new public function NAME returning 0 (changes the ABI)
edit.py body FILE NAME N  make NAME return N (changes a method body only)"""
import re, sys
from pathlib import Path

mode, path, name = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
text = path.read_text()
kotlin = path.suffix == ".kt"
if mode == "add":
    assert name not in text
    if kotlin:
        text = text.rstrip("\n") + f"\n\npublic fun {name}(): Int = 0\n"
    else:
        end = text.rindex("}")
        text = text[:end] + f"\n    public static int {name}() {{ return 0; }}\n" + text[end:]
else:
    pattern = rf"(fun {name}\(\): Int = )\d+" if kotlin else rf"(int {name}\(\) \{{ return )\d+"
    text, count = re.subn(pattern, rf"\g<1>{sys.argv[4]}", text)
    assert count == 1, count
path.write_text(text)
