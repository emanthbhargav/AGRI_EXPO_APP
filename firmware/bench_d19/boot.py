"""Bench boot for single 12V motor on D19 (active-LOW relay board).

LOW energises the relay -> motor ON. HIGH releases the relay -> motor OFF.
Drive D19 HIGH as early as possible on every reset so the motor is OFF
before main.py starts.
"""
from machine import Pin

Pin(19, Pin.OUT, value=1)
