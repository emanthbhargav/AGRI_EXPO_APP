"""DS18B20 1-Wire temperature probe on GPIO5 (3-wire, 4.7k pull-up).

Custom bit-banged 1-Wire driver so the firmware does not depend on the
optional ``onewire`` module being present in a particular MicroPython build.
Reads use the 12-bit conversion and verify the Dallas/Maxim CRC8.
"""

import time

from machine import Pin


def crc8(data):
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x01:
                crc = (crc >> 1) ^ 0x8C
            else:
                crc >>= 1
    return crc & 0xFF


class OneWire:
    def __init__(self, pin_no):
        self.pin = Pin(pin_no)

    def _release(self):
        self.pin.init(Pin.IN)

    def _drive_low(self):
        self.pin.init(Pin.OUT, value=0)

    def reset(self):
        self._drive_low()
        time.sleep_us(480)
        self._release()
        time.sleep_us(70)
        present = self.pin.value() == 0
        time.sleep_us(410)
        return present

    def write_bit(self, bit):
        self._drive_low()
        if bit:
            time.sleep_us(6)
            self._release()
            time.sleep_us(64)
        else:
            time.sleep_us(60)
            self._release()
            time.sleep_us(10)

    def read_bit(self):
        self._drive_low()
        time.sleep_us(6)
        self._release()
        time.sleep_us(9)
        value = self.pin.value()
        time.sleep_us(55)
        return 1 if value else 0

    def write_byte(self, byte):
        for index in range(8):
            self.write_bit((byte >> index) & 0x01)

    def read_byte(self):
        value = 0
        for index in range(8):
            if self.read_bit():
                value |= (1 << index)
        return value


class Ds18b20Sensor:
    def __init__(self, pin_no=5):
        self.bus = OneWire(pin_no)
        self.present = False
        self.rom = None

    def _select(self):
        if self.rom is None:
            self.bus.write_byte(0xCC)  # skip ROM (single device)
        else:
            self.bus.write_byte(0x55)
            for byte in self.rom:
                self.bus.write_byte(byte)

    def scan(self):
        if not self.bus.reset():
            self.present = False
            self.rom = None
            return False
        self.bus.write_byte(0x33)  # read ROM
        rom = [self.bus.read_byte() for _ in range(8)]
        if crc8(rom[:7]) != rom[7] or rom[0] != 0x28:
            self.present = False
            self.rom = None
            return False
        self.rom = rom
        self.present = True
        return True

    def start_conversion(self):
        """Issue a 12-bit conversion (caller waits 750 ms before reading)."""
        if not self.bus.reset():
            self.present = False
            return False
        self.bus.write_byte(0xCC)
        self.bus.write_byte(0x44)
        return True

    def read_temperature(self):
        """Read scratchpad and return ``{'temp_c', 'valid'}``."""
        try:
            if not self.bus.reset():
                self.present = False
                return {"temp_c": None, "valid": False}
            self.bus.write_byte(0xCC)
            self.bus.write_byte(0xBE)
            scratch = [self.bus.read_byte() for _ in range(9)]
            if crc8(scratch[:8]) != scratch[8]:
                return {"temp_c": None, "valid": False}
            raw = scratch[0] | (scratch[1] << 8)
            if raw & 0x8000:
                raw -= 0x10000
            temp_c = raw / 16.0
            if temp_c < -5.0 or temp_c > 50.0:
                return {"temp_c": None, "valid": False}
            return {"temp_c": round(temp_c, 2), "valid": True}
        except Exception:
            return {"temp_c": None, "valid": False}
