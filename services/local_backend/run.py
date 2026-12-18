#!/usr/bin/env python
"""Convenience launcher usable from any working directory.

    python services/local_backend/run.py --port 54321 --static-dir app/build/web

Equivalent to ``python -m farmloop_local_backend`` with
``PYTHONPATH=services/local_backend``.
"""

from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from farmloop_local_backend.__main__ import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
