"""System mode transitions and bounded maintenance pauses."""

from .constants import MODE_AUTO, MODE_MAINTENANCE, MODE_MANUAL, MODES
from .timeutil import ceil_seconds


def boot_mode(stored_mode):
    """SAFE-14: never restore MAINTENANCE; otherwise restore AUTO/MANUAL."""
    if stored_mode in (MODE_AUTO, MODE_MANUAL):
        return stored_mode
    return MODE_MANUAL


def set_mode_reason(current_mode, target_mode):
    """Return a rejection reason for ``set_mode`` or ``None`` if allowed."""
    if target_mode not in MODES:
        return "MODE_NOT_ALLOWED"
    if current_mode == MODE_MAINTENANCE:
        # MAINTENANCE is entered/exited by dedicated commands.
        return "MODE_NOT_ALLOWED"
    if current_mode == MODE_AUTO and target_mode == MODE_AUTO:
        return None
    if current_mode == MODE_MANUAL and target_mode == MODE_MANUAL:
        return None
    if current_mode in (MODE_AUTO, MODE_MANUAL):
        return None
    return "MODE_NOT_ALLOWED"


def mode_after_exit(previous_mode):
    return MODE_AUTO if previous_mode == MODE_AUTO else MODE_MANUAL


def leaving_auto(current_mode, target_mode):
    """AUTO -> MANUAL/MAINTENANCE stops automatic irrigation and mist."""
    return current_mode == MODE_AUTO and target_mode != MODE_AUTO


class MaintenancePause:
    """A bounded pause with an auto-resume deadline."""

    def __init__(self, kind):
        self.kind = kind
        self.paused = False
        self.started_ms = None
        self.until_ms = None
        self.duration_s = 0
        self.source = "maintenance"

    def start(self, now_ms, duration_s):
        self.paused = True
        self.started_ms = now_ms
        self.duration_s = int(duration_s)
        self.until_ms = now_ms + self.duration_s * 1000
        self.source = "maintenance"

    def cancel(self):
        self.paused = False
        self.started_ms = None
        self.until_ms = None
        self.duration_s = 0
        self.source = "maintenance"

    def remaining_ms(self, now_ms):
        if not self.paused or self.until_ms is None:
            return 0
        value = self.until_ms - now_ms
        return value if value > 0 else 0

    def remaining_s(self, now_ms):
        return ceil_seconds(self.remaining_ms(now_ms))

    def expired(self, now_ms):
        return self.paused and self.until_ms is not None and now_ms >= self.until_ms

    def tick(self, now_ms):
        """Cancel an expired pause; return True when it just resumed."""
        if self.expired(now_ms):
            self.cancel()
            return True
        return False


def pause_is_valid(pause, now_ms, mode, livestock_mode):
    return (
        pause.paused
        and mode == MODE_MAINTENANCE
        and livestock_mode == "model"
        and pause.remaining_ms(now_ms) > 0
    )
