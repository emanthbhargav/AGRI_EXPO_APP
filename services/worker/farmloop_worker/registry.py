"""Small thread-safe device cache (docs/05 §10.2: cache device map, refresh on unknown)."""

from __future__ import annotations

import threading

from .repository import DeviceRow, Repository


class DeviceRegistry:
    def __init__(self, repo: Repository) -> None:
        self._repo = repo
        self._cache: dict[str, DeviceRow] = {}
        self._lock = threading.Lock()

    def lookup(self, device_id: str, *, refresh: bool = False) -> DeviceRow | None:
        if not refresh:
            with self._lock:
                cached = self._cache.get(device_id)
            if cached is not None:
                return cached
        row = self._repo.get_device(device_id)
        with self._lock:
            if row is None:
                self._cache.pop(device_id, None)
            else:
                self._cache[device_id] = row
        return row

    def remember(self, device: DeviceRow) -> None:
        with self._lock:
            self._cache[device.id] = device

    def invalidate(self, device_id: str | None = None) -> None:
        with self._lock:
            if device_id is None:
                self._cache.clear()
            else:
                self._cache.pop(device_id, None)
