#!/usr/bin/env python3
"""Farm Loop H0 device simulator entry point.

Usage:
    python tools/simulator/farmloop_sim.py            # interactive CLI
    python tools/simulator/farmloop_sim.py --help

See tools/simulator/README.md and docs/handoffs/AGENT-A3.md.
"""
from __future__ import annotations

import os
import sys

# Allow running directly as a script from any working directory.
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from simcore.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
