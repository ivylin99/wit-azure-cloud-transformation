"""Copy design-system/tokens.css into each app, or verify the copies match.

Each Flask app is deployed on its own, so each needs its own copy of the
tokens. This script keeps the copies identical to the single source file.

    python scripts/sync_design_tokens.py          # write copies
    python scripts/sync_design_tokens.py --check  # exit 1 if any copy differs
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "design-system" / "tokens.css"
COPIES = [
    ROOT / "information-app" / "static" / "css" / "tokens.css",
    ROOT / "registration-app" / "static" / "css" / "tokens.css",
]


def main(check: bool) -> int:
    source = SOURCE.read_bytes()
    stale = [p for p in COPIES if not p.exists() or p.read_bytes() != source]
    if check:
        for path in stale:
            print(f"Out of date: {path.relative_to(ROOT)}")
        if stale:
            print("Run: python scripts/sync_design_tokens.py")
        else:
            print("Design tokens in sync.")
        return 1 if stale else 0
    for path in stale:
        path.write_bytes(source)
        print(f"Updated: {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(check="--check" in sys.argv[1:]))
