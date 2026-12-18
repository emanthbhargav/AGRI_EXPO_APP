"""Runs on every reset before main.py. Keep minimal: no Wi-Fi, no delays.

Assert the direct relay driver inputs K1-K5 LOW as early as possible so
pumps and mist stay off even before main.py finishes importing. The aerator
relay K7 (MCP23017 GPA1) is held de-energised by its 10k pulldown -> NC
contact closed -> aerator ON until the expander is initialised with OLAT=0.
"""
import gc

try:
    from agrisync.hal.board import safe_boot_direct_pins
    safe_boot_direct_pins()
except Exception:
    pass

gc.collect()
