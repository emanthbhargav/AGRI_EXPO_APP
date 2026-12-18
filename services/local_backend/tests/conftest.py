"""Shared pytest setup for the local backend tests.

Adds ``services/local_backend`` (for ``farmloop_local_backend``) and
``scripts/`` (for ``local_db``/``seed_h0`` helpers) to ``sys.path`` so the
tests run from the repository root with:

    python -m pytest services/local_backend/tests -q
"""

from __future__ import annotations

import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TESTS_DIR.parent
REPO_ROOT = BACKEND_DIR.parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"

for _path in (BACKEND_DIR, SCRIPTS_DIR):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
