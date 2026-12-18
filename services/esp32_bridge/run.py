#!/usr/bin/env python3
"""Run the ESP32 serial bridge from the repository root or any directory."""
from __future__ import annotations

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from farmloop_esp32_bridge.__main__ import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
