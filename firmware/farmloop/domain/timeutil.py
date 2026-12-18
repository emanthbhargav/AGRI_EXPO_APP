"""Small, dependency-free UTC/local-day helpers.

MicroPython has no ``datetime`` module, so the civil-date algorithms are
implemented directly.  All functions are pure and CPython-testable.
"""

import math

from .constants import TZ_OFFSET_SECONDS


def days_from_civil(year, month, day):
    """Days since 1970-01-01 (Howard Hinnant's algorithm)."""
    year = int(year)
    month = int(month)
    day = int(day)
    y = year - (1 if month <= 2 else 0)
    era = (y if y >= 0 else y - 399) // 400
    yoe = y - era * 400
    doy = (153 * (month + (-3 if month > 2 else 9)) + 2) // 5 + day - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


def civil_from_days(days):
    """Inverse of :func:`days_from_civil`; returns ``(year, month, day)``."""
    z = int(days) + 719468
    era = (z if z >= 0 else z - 146096) // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    year = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    day = doy - (153 * mp + 2) // 5 + 1
    month = mp + (3 if mp < 10 else -9)
    if month <= 2:
        year += 1
    return year, month, day


def _split_iso(text):
    value = text.strip()
    if not value:
        raise ValueError("empty timestamp")
    if value.endswith("Z") or value.endswith("z"):
        value = value[:-1]
        offset = 0
    else:
        offset = 0
        # Accept +HH:MM / -HH:MM after the time component.
        for sign in ("+", "-"):
            marker = value.rfind(sign)
            if marker > 10:
                tail = value[marker + 1:]
                if ":" in tail and tail.replace(":", "").isdigit():
                    hours, minutes = tail.split(":", 1)
                    offset = int(hours) * 3600 + int(minutes) * 60
                    if sign == "-":
                        offset = -offset
                    value = value[:marker]
                break
    if "." in value:
        value = value.split(".", 1)[0]
    if "T" in value:
        date_part, time_part = value.split("T", 1)
    else:
        date_part, time_part = value.split(" ", 1)
    y, m, d = date_part.split("-")
    pieces = time_part.split(":")
    hour = int(pieces[0])
    minute = int(pieces[1]) if len(pieces) > 1 else 0
    second = int(pieces[2]) if len(pieces) > 2 else 0
    seconds = (
        days_from_civil(int(y), int(m), int(d)) * 86400
        + hour * 3600
        + minute * 60
        + second
        - offset
    )
    return seconds


def parse_iso_utc(text):
    """Parse an ISO-8601 UTC timestamp into integer epoch seconds."""
    return int(_split_iso(text))


def format_iso_utc(epoch_seconds):
    """Format integer epoch seconds as ``YYYY-MM-DDTHH:MM:SSZ``."""
    epoch_seconds = int(epoch_seconds)
    days = epoch_seconds // 86400
    remainder = epoch_seconds - days * 86400
    y, m, d = civil_from_days(days)
    hour = remainder // 3600
    minute = (remainder % 3600) // 60
    second = remainder % 60
    return "%04d-%02d-%02dT%02d:%02d:%02dZ" % (y, m, d, hour, minute, second)


def local_day(epoch_seconds, offset_seconds=TZ_OFFSET_SECONDS):
    """Return the site-local ``YYYY-MM-DD`` for a UTC epoch."""
    if epoch_seconds is None:
        return None
    days = (int(epoch_seconds) + int(offset_seconds)) // 86400
    y, m, d = civil_from_days(days)
    return "%04d-%02d-%02d" % (y, m, d)


def day_start_epoch(day_text, offset_seconds=TZ_OFFSET_SECONDS):
    """Return the UTC epoch of local midnight for ``YYYY-MM-DD``."""
    y, m, d = day_text.split("-")
    return days_from_civil(int(y), int(m), int(d)) * 86400 - int(offset_seconds)


def ceil_seconds(milliseconds):
    if milliseconds <= 0:
        return 0
    return int(math.ceil(milliseconds / 1000.0))
