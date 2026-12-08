#!/usr/bin/env python3
"""Reassemble a large OECD source file stored as .partNNN chunks."""

from __future__ import annotations

import re
import sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python scripts/join_parts.py PATH_TO_FILE.part001", file=sys.stderr)
        return 2

    first_part = Path(sys.argv[1])
    match = re.match(r"^(.*)\.part(\d{3,})$", first_part.name)
    if not match:
        raise SystemExit("Input must end in .part001 (or another numbered part).")

    basename, _ = match.groups()
    parts = sorted(
        first_part.parent.glob(f"{basename}.part*"),
        key=lambda path: int(re.search(r"\.part(\d+)$", path.name).group(1)),
    )
    if not parts:
        raise SystemExit("No matching parts found.")

    expected = list(range(1, len(parts) + 1))
    actual = [int(re.search(r"\.part(\d+)$", path.name).group(1)) for path in parts]
    if actual != expected:
        raise SystemExit(f"Parts are missing or out of order: found {actual}")

    output = first_part.parent / basename
    with output.open("wb") as destination:
        for part in parts:
            with part.open("rb") as source:
                while block := source.read(1024 * 1024):
                    destination.write(block)

    print(f"Reassembled {len(parts)} parts into {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
