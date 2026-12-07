"""Repository-level tests: tooling scripts and production-server integration tests.

Run from the repository root:  pytest tests
(Each app's own unit tests are run from that app's folder.)
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# The scripts are standalone files, not an installed package: make them importable.
sys.path.insert(0, str(ROOT / "scripts"))
