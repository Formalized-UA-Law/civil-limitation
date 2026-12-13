#!/usr/bin/env python3
"""Check the limitation slice against the pinned corpus and skeleton.

Re-parses ``text.md``, compares the result with ``data/limitations.json`` and
``CivilLimitation/Generated.lean``, and checks the SHA-256 of ``source.htm``.
The numeric proofs are ``lake build``.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_limitations as limitations


def main() -> None:
    corpus = Path(sys.argv[1]) if len(sys.argv) > 1 else limitations.DEFAULT_CORPUS
    skeleton = Path(sys.argv[2]) if len(sys.argv) > 2 else limitations.DEFAULT_SKELETON
    fresh = limitations.build(corpus, skeleton)
    saved_path = limitations.ROOT / "data" / "limitations.json"
    saved = limitations.json.loads(saved_path.read_text(encoding="utf-8"))
    if fresh != saved:
        raise SystemExit("data/limitations.json does not match a fresh parse")
    generated_path = limitations.ROOT / "CivilLimitation" / "Generated.lean"
    if limitations.emit_lean(fresh) != generated_path.read_text(encoding="utf-8"):
        raise SystemExit("CivilLimitation/Generated.lean does not match a fresh parse")
    paths = list((limitations.ROOT / "CivilLimitation").rglob("*.lean"))
    paths.append(limitations.ROOT / "CivilLimitation.lean")
    for path in paths:
        text = path.read_text(encoding="utf-8")
        if re.search(r"\b(sorry|admit|native_decide)\b", text):
            raise SystemExit(f"sorry, admit, or native_decide in {path}")
    print("verify ok")
    print(fresh["corpusCommit"])
    print(fresh["counts"])


if __name__ == "__main__":
    main()
