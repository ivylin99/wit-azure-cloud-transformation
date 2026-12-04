"""Copy the shared design-system files into each app, or verify the copies match.

Each Flask app is deployed on its own, so each needs its own copy of the
design tokens and shared components. This script keeps every copy identical
to the single source files in design-system/.

    python scripts/sync_design_tokens.py          # write copies
    python scripts/sync_design_tokens.py --check  # exit 1 if any copy differs
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE_DIR = ROOT / "design-system"
SHARED_FILES = ("tokens.css", "components.css")
APPS = ("information-app", "registration-app")


def stale_copies() -> list[tuple[Path, bytes]]:
    stale = []
    for name in SHARED_FILES:
        source = (SOURCE_DIR / name).read_bytes()
        for app in APPS:
            copy = ROOT / app / "static" / "css" / name
            if not copy.exists() or copy.read_bytes() != source:
                stale.append((copy, source))
    return stale


def main(check: bool) -> int:
    stale = stale_copies()
    if check:
        for path, _ in stale:
            print(f"Out of date: {path.relative_to(ROOT)}")
        if stale:
            print("Run: python scripts/sync_design_tokens.py")
        else:
            print("Design system files in sync.")
        return 1 if stale else 0
    for path, source in stale:
        path.write_bytes(source)
        print(f"Updated: {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(check="--check" in sys.argv[1:]))
