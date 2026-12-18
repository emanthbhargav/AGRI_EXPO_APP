"""Shared pytest fixtures for worker unit tests."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Allow running from the repository root as `pytest services/worker/tests`.
WORKER_ROOT = Path(__file__).resolve().parents[1]
if str(WORKER_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKER_ROOT))

from fakes import FakeRepository, FakeTransport  # noqa: E402
from fixtures import DEVICE_ID, FIXED_NOW, SITE_ID  # noqa: E402
from farmloop_worker.engine import WorkerEngine  # noqa: E402


class MutableClock:
    def __init__(self, now=FIXED_NOW):
        self.now = now

    def __call__(self):
        return self.now

    def advance(self, **kwargs):
        from datetime import timedelta

        self.now = self.now + timedelta(**kwargs)
        return self.now


@pytest.fixture
def clock() -> MutableClock:
    return MutableClock()


@pytest.fixture
def repo() -> FakeRepository:
    fake = FakeRepository()
    fake.add_site(SITE_ID, "model")
    fake.add_device(
        DEVICE_ID,
        SITE_ID,
        online=False,
        last_seen_at=None,
        firmware_version="h0-0.1.0",
        config_applied_version=1,
        config_applied_hash="a1b2c3d4",
    )
    fake.set_desired(DEVICE_ID, SITE_ID, config_version=1, config_hash="a1b2c3d4")
    return fake


@pytest.fixture
def transport() -> FakeTransport:
    return FakeTransport()


@pytest.fixture
def engine(repo, transport, clock) -> WorkerEngine:
    return WorkerEngine(repo, transport, clock=clock)
