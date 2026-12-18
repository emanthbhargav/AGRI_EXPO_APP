#!/usr/bin/env python
"""Deterministic, idempotent H0 seed for Farm Loop (docs/05 §8.3).

Two modes
---------
1. Cloud (default): Supabase Admin API + PostgREST with the service-role key.
   Required env: SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, DEMO_EMAIL,
   DEMO_PASSWORD. Optional env: SITE_ID (override site UUID), DEVICE_ID
   (default fl-esp32-001). A local `.env` file (gitignored) is loaded if
   present without overriding real environment variables; use --env-file to
   point elsewhere.

2. Local Postgres: `python scripts/seed_h0.py --local-dsn postgresql://...`
   Seeds the same rows directly through psycopg (for the local test stack:
   `python scripts/local_db.py init` first). Needs DEMO_EMAIL and DEMO_PASSWORD.

Never hardcode secrets: credentials come only from env/.env. Nothing secret
is printed.

What is seeded (exact H0 demo scope, docs/05 §8.3)
--------------------------------------------------
org 'Farm Loop Demo'; site 'Farm Loop Model Farm' (Asia/Kolkata, en, model,
is_demo=true); demo auth user (profile locale en, org_owner, site owner);
device fl-esp32-001 'Model Farm Controller' rev B source simulator; config v1
exactly per §6.1 with the canonical config_hash; flow calibrations 0.8 L/min
for zones 1 and 2 (is_demo, measured_at = seed time - 7 days); trial
'Water trial — fixed vs sensor' (today-7..today+7, running, is_demo) with
fixed/sensor arms; actuator_daily seed history for the 7 days before today
(fixed 105 s/day = 735 s; sensor 80+90+60+100+75+85+70 = 560 s, source
'seed', no rows for today); 3 demo water tests (is_demo=true; the latest has
pH 8.9, slightly out of range) plus the matching open warning alert
(WATER_PH_OUT_OF_RANGE, source rpc, dedupe_key water:{test_id}:{code},
context {test_id,value,min,max}) exactly as log_water_test would create it.

Idempotency strategy
--------------------
* Deterministic UUIDv5 ids (fixed namespace constant below) for org, site,
  flow calibrations, trial, water tests, the seeded alert, and the local
  auth user. Cloud auth users are looked up by email and updated in place.
* Every identity/config row is an upsert on its primary key (REST
  `on_conflict=...` + `Prefer: resolution=merge-duplicates`; local
  `INSERT ... ON CONFLICT ... DO UPDATE`).
* Seeded actuator_daily history is scoped delete-and-reseed: delete rows for
  this site+device with source='seed', then upsert the 14 deterministic rows.
  Rows written by the worker for today (source simulator/device) are left
  untouched.
* devices upsert only static columns (site_id, name, hardware_rev, source),
  so re-running the seed never clobbers live online/last_seen_at/applied
  config fields.
* The seeded open alert is upserted by its deterministic id (re-seed restores
  it to open), so it never duplicates and never trips the partial unique
  index (site_id, dedupe_key) WHERE status <> 'resolved'.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx

REPO_ROOT = Path(__file__).resolve().parent.parent

# Fixed namespace for deterministic UUIDv5 seed ids. Changing this changes
# every deterministic id; keep it stable.
SEED_NAMESPACE = uuid.UUID("5f2d6c1a-3b7e-4c9d-8a10-6e4f2b9c7d31")

ORG_NAME = "Farm Loop Demo"
SITE_NAME = "Farm Loop Model Farm"
SITE_TIMEZONE = "Asia/Kolkata"
# Asia/Kolkata has no DST, so a fixed offset is exact and avoids needing the
# IANA tz database on Windows.
SITE_TZ = timezone(timedelta(hours=5, minutes=30))
LOCALE_DEFAULT = "en"
LIVESTOCK_MODE = "model"
DEVICE_ID_DEFAULT = "fl-esp32-001"
DEVICE_NAME = "Model Farm Controller"
HARDWARE_REV = "B"
DEVICE_SOURCE = "simulator"
DEMO_FULL_NAME = "Demo Owner"

DEFAULT_ORG_ID = str(uuid.uuid5(SEED_NAMESPACE, "org:farm-loop-demo"))
DEFAULT_SITE_ID = str(uuid.uuid5(SEED_NAMESPACE, "site:farm-loop-model-farm"))
TRIAL_ID = str(uuid.uuid5(SEED_NAMESPACE, "trial:water-trial-fixed-vs-sensor"))
TRIAL_NAME = "Water trial \u2014 fixed vs sensor"
TRIAL_CROP = "Spinach (model bed)"

FIXED_SCHEDULE = {
    "slots": ["06:00", "08:00", "10:00", "12:00", "14:00", "16:00", "18:00"],
    "duration_s": 15,
}
SENSOR_THRESHOLDS = {"on_below_pct": 35, "off_above_pct": 55}

FLOW_LPM = Decimal("0.8")
FIXED_DAILY_RUNTIME_S = 105
# Deterministic sensor-arm history for the 7 days before today: 55..100 s/day,
# sum = 560 s (matches the docs/05 §8.5 example totals: 735 s vs 560 s).
SENSOR_DAILY_RUNTIME_S = [80, 90, 60, 100, 75, 85, 70]

WATER_TEST_SPECS = [
    {
        "key": "water-test:1",
        "offset": timedelta(days=3),
        "ph": Decimal("7.20"),
        "ammonia_ppm": Decimal("0.100"),
        "nitrite_ppm": Decimal("0.050"),
        "temp_c": Decimal("24.5"),
        "notes": "Seeded demo test - baseline",
    },
    {
        "key": "water-test:2",
        "offset": timedelta(days=1),
        "ph": Decimal("7.40"),
        "ammonia_ppm": Decimal("0.150"),
        "nitrite_ppm": Decimal("0.080"),
        "temp_c": Decimal("24.8"),
        "notes": "Seeded demo test - within range",
    },
    {
        "key": "water-test:3",
        "offset": timedelta(hours=2),
        "ph": Decimal("8.90"),
        "ammonia_ppm": Decimal("0.100"),
        "nitrite_ppm": Decimal("0.050"),
        "temp_c": Decimal("25.1"),
        "notes": "Seeded demo test - pH high warning",
    },
]

# H0 water-quality thresholds from log_water_test (docs/05 §8.5).
PH_MIN = Decimal("6.5")
PH_MAX = Decimal("8.5")
AMMONIA_MAX = Decimal("0.25")
NITRITE_MAX = Decimal("0.25")

DEVICE_ID_RE = re.compile(r"^[a-z0-9-]{3,32}$")
PLACEHOLDER_PREFIX = "CHANGE_ME"


# ---------------------------------------------------------------------------
# Deterministic config + hash (docs/05 §6.1)
# ---------------------------------------------------------------------------


def canonical_json(value: Any) -> str:
    """Canonical JSON: lexicographically sorted keys, no spaces, UTF-8."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_config_hash(config: dict) -> str:
    """First 8 lowercase hex of SHA-256 over canonical JSON minus config_hash."""
    body = {key: value for key, value in config.items() if key != "config_hash"}
    return hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()[:8]


def _zone(z: int) -> dict:
    return {
        "zone": z,
        "enabled": True,
        "on_below_pct": 35,
        "off_above_pct": 55,
        "max_run_s": 8,
        "cooldown_s": 300,
        "max_runtime_per_day_s": 360,
        "calibration": {"dry_raw": 3000, "wet_raw": 1400},
    }


def build_config() -> dict:
    """Config v1 exactly as docs/05 §6.1, with the computed config_hash."""
    config: dict[str, Any] = {
        "schema": 1,
        "config_version": 1,
        "config_hash": "",
        "site": {"timezone": SITE_TIMEZONE, "livestock_mode": LIVESTOCK_MODE},
        "irrigation": {
            "manual_max_s": 60,
            "zones": [_zone(1), _zone(2), _zone(3), _zone(4)],
        },
        "mist": {
            "enabled": True,
            "on_below_rh": 55,
            "off_above_rh": 65,
            "max_run_s": 30,
            "cooldown_s": 60,
            "max_runtime_per_day_s": 1200,
            "manual_max_s": 30,
        },
        "aquaponics": {
            "return_pump_mode": "on",
            "aerator_pause_max_s": 600,
            "return_pump_pause_max_s": 600,
        },
        "tank_temp": {"min_c": 22, "max_c": 30, "offset_c": 0.0},
        "sampling": {
            "sensor_ms": 2000,
            "temp_ms": 5000,
            "state_publish_s": 5,
            "state_retain_s": 30,
        },
        "safety": {
            "command_ttl_s": 30,
            "float_debounce_ms": 3000,
            "estop_debounce_ms": 200,
        },
        "driver": {"active_high": True},
    }
    config["config_hash"] = compute_config_hash(config)
    return config


# ---------------------------------------------------------------------------
# Seed plan (shared by local and cloud writers)
# ---------------------------------------------------------------------------


def _uuid(name: str) -> str:
    return str(uuid.uuid5(SEED_NAMESPACE, name))


def local_today(now: datetime) -> date:
    """Today's date in the site timezone (Asia/Kolkata)."""
    return now.astimezone(SITE_TZ).date()


@dataclass(frozen=True)
class SeedIds:
    org_id: str
    site_id: str
    device_id: str
    trial_id: str
    flow_zone1_id: str
    flow_zone2_id: str
    water_test_ids: tuple[str, str, str]
    water_alert_id: str


def resolve_ids(site_id_override: str | None = None,
                device_id: str | None = None) -> SeedIds:
    site_id = (site_id_override or "").strip() or DEFAULT_SITE_ID
    try:
        site_id = str(uuid.UUID(site_id))
    except ValueError as exc:
        raise ValueError(f"SITE_ID is not a valid UUID: {site_id!r}") from exc
    device_id = (device_id or "").strip() or DEVICE_ID_DEFAULT
    if not DEVICE_ID_RE.match(device_id):
        raise ValueError(
            f"DEVICE_ID must match [a-z0-9-]{{3,32}} (got {device_id!r})"
        )
    return SeedIds(
        org_id=DEFAULT_ORG_ID,
        site_id=site_id,
        device_id=device_id,
        trial_id=TRIAL_ID,
        flow_zone1_id=_uuid("flow-calibration:zone:1"),
        flow_zone2_id=_uuid("flow-calibration:zone:2"),
        water_test_ids=tuple(_uuid(spec["key"]) for spec in WATER_TEST_SPECS),
        water_alert_id=_uuid("alert:water-test:3:WATER_PH_OUT_OF_RANGE"),
    )


def build_rows(ids: SeedIds, user_id: str, now: datetime) -> dict[str, Any]:
    """Build every seed row deterministically from ``ids``, ``user_id``, ``now``."""
    today = local_today(now)
    config = build_config()
    config_hash = config["config_hash"]

    org = {"id": ids.org_id, "name": ORG_NAME, "plan": "free"}
    site = {
        "id": ids.site_id,
        "org_id": ids.org_id,
        "name": SITE_NAME,
        "timezone": SITE_TIMEZONE,
        "locale_default": LOCALE_DEFAULT,
        "livestock_mode": LIVESTOCK_MODE,
        "is_demo": True,
    }
    profile = {"id": user_id, "full_name": DEMO_FULL_NAME, "locale": "en"}
    org_member = {"org_id": ids.org_id, "user_id": user_id, "role": "org_owner"}
    site_member = {"site_id": ids.site_id, "user_id": user_id, "role": "owner"}
    # Static columns only: never overwrite online/last_seen_at/applied config.
    device = {
        "id": ids.device_id,
        "site_id": ids.site_id,
        "name": DEVICE_NAME,
        "hardware_rev": HARDWARE_REV,
        "source": DEVICE_SOURCE,
    }
    device_config = {
        "device_id": ids.device_id,
        "site_id": ids.site_id,
        "config_version": 1,
        "config": config,
        "config_hash": config_hash,
        "updated_by": user_id,
        "updated_at": now,
    }
    measured_at = now - timedelta(days=7)
    flow_calibrations = [
        {
            "id": ids.flow_zone1_id,
            "site_id": ids.site_id,
            "zone": 1,
            "l_per_min": FLOW_LPM,
            "measured_at": measured_at,
            "measured_by": user_id,
            "note": "Seeded model-farm flow calibration (zone 1)",
            "is_demo": True,
        },
        {
            "id": ids.flow_zone2_id,
            "site_id": ids.site_id,
            "zone": 2,
            "l_per_min": FLOW_LPM,
            "measured_at": measured_at,
            "measured_by": user_id,
            "note": "Seeded model-farm flow calibration (zone 2)",
            "is_demo": True,
        },
    ]
    trial = {
        "id": ids.trial_id,
        "site_id": ids.site_id,
        "name": TRIAL_NAME,
        "crop": TRIAL_CROP,
        "start_date": today - timedelta(days=7),
        "end_date": today + timedelta(days=7),
        "status": "running",
        "is_demo": True,
        "created_by": user_id,
    }
    trial_arms = [
        {
            "trial_id": ids.trial_id,
            "arm": "fixed",
            "zone": 1,
            "flow_lpm": FLOW_LPM,
            "schedule": FIXED_SCHEDULE,
            "thresholds": None,
        },
        {
            "trial_id": ids.trial_id,
            "arm": "sensor",
            "zone": 2,
            "flow_lpm": FLOW_LPM,
            "schedule": None,
            "thresholds": SENSOR_THRESHOLDS,
        },
    ]

    # 7 days of history ending yesterday; no rows for today.
    actuator_daily: list[dict] = []
    for offset in range(7):
        day = today - timedelta(days=7 - offset)
        actuator_daily.append({
            "site_id": ids.site_id,
            "device_id": ids.device_id,
            "day": day,
            "actuator": "irrigation.zone.1",
            "runtime_s": FIXED_DAILY_RUNTIME_S,
            "source": "seed",
            "updated_at": now,
        })
        actuator_daily.append({
            "site_id": ids.site_id,
            "device_id": ids.device_id,
            "day": day,
            "actuator": "irrigation.zone.2",
            "runtime_s": SENSOR_DAILY_RUNTIME_S[offset],
            "source": "seed",
            "updated_at": now,
        })

    water_tests: list[dict] = []
    for test_id, spec in zip(ids.water_test_ids, WATER_TEST_SPECS):
        tested_at = now - spec["offset"]
        water_tests.append({
            "id": test_id,
            "site_id": ids.site_id,
            "tested_at": tested_at,
            "ph": spec["ph"],
            "ammonia_ppm": spec["ammonia_ppm"],
            "nitrite_ppm": spec["nitrite_ppm"],
            "temp_c": spec["temp_c"],
            "notes": spec["notes"],
            "is_demo": True,
            "created_by": user_id,
            "created_at": tested_at,
        })

    # The latest seeded test has pH 8.9 -> WATER_PH_OUT_OF_RANGE, exactly as
    # log_water_test would insert it (source rpc, warning, open, water:{id}:{code}).
    latest = water_tests[-1]
    alerts: list[dict] = []
    if latest["ph"] < PH_MIN or latest["ph"] > PH_MAX:
        alerts.append({
            "id": ids.water_alert_id,
            "site_id": ids.site_id,
            "device_id": None,
            "code": "WATER_PH_OUT_OF_RANGE",
            "severity": "warning",
            "status": "open",
            "source": "rpc",
            "dedupe_key": f"water:{latest['id']}:WATER_PH_OUT_OF_RANGE",
            "opened_at": latest["tested_at"],
            "last_seen_at": latest["tested_at"],
            "acknowledged_at": None,
            "acknowledged_by": None,
            "resolved_at": None,
            "resolution_note": None,
            "context": {
                "test_id": latest["id"],
                "value": float(latest["ph"]),
                "min": float(PH_MIN),
                "max": float(PH_MAX),
            },
        })

    return {
        "now": now,
        "today": today,
        "config": config,
        "config_hash": config_hash,
        "org": org,
        "site": site,
        "profile": profile,
        "org_member": org_member,
        "site_member": site_member,
        "device": device,
        "device_config": device_config,
        "flow_calibrations": flow_calibrations,
        "trial": trial,
        "trial_arms": trial_arms,
        "actuator_daily": actuator_daily,
        "water_tests": water_tests,
        "alerts": alerts,
    }


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def load_env_file(path: Path) -> None:
    """Minimal .env loader; existing environment variables take precedence."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


def _require_env(name: str) -> str:
    value = (os.environ.get(name) or "").strip()
    if not value:
        raise SystemExit(
            f"missing required environment variable {name} "
            "(set it in the environment or a local .env file)"
        )
    return value


def _check_password(password: str) -> str:
    if password.upper().startswith(PLACEHOLDER_PREFIX):
        raise SystemExit(
            "DEMO_PASSWORD is still the template placeholder; set a real "
            "value in the environment or .env"
        )
    return password


def _summary(ids: SeedIds, email: str, user_id: str, mode: str,
             rows: dict[str, Any]) -> dict[str, Any]:
    return {
        "mode": mode,
        "demo_email": email,
        "user_id": user_id,
        "org_id": ids.org_id,
        "site_id": ids.site_id,
        "device_id": ids.device_id,
        "trial_id": ids.trial_id,
        "trial_start_date": rows["trial"]["start_date"].isoformat(),
        "trial_end_date": rows["trial"]["end_date"].isoformat(),
        "config_hash": rows["config_hash"],
        "counts": {
            "orgs": 1,
            "sites": 1,
            "profiles": 1,
            "org_members": 1,
            "site_members": 1,
            "devices": 1,
            "device_configs": 1,
            "flow_calibrations": len(rows["flow_calibrations"]),
            "trials": 1,
            "trial_arms": len(rows["trial_arms"]),
            "actuator_daily": len(rows["actuator_daily"]),
            "water_tests": len(rows["water_tests"]),
            "alerts": len(rows["alerts"]),
        },
    }


def _print_summary(summary: dict[str, Any]) -> None:
    print(f"seed_h0 ({summary['mode']}) complete — idempotent upsert")
    print(f"  demo user : {summary['demo_email']} ({summary['user_id']})")
    print(f"  org       : {ORG_NAME} ({summary['org_id']})")
    print(f"  site      : {SITE_NAME} ({summary['site_id']})")
    print(f"  device    : {summary['device_id']}")
    print(
        f"  trial     : {TRIAL_NAME} ({summary['trial_id']}) "
        f"{summary['trial_start_date']}..{summary['trial_end_date']}"
    )
    print(f"  config    : v1 hash {summary['config_hash']}")
    print(
        "  rows      : "
        + ", ".join(f"{k}={v}" for k, v in summary["counts"].items())
    )


# ---------------------------------------------------------------------------
# Local PostgreSQL writer (psycopg)
# ---------------------------------------------------------------------------

LOCAL_JSONB_COLUMNS = {
    "device_configs": {"config"},
    "trial_arms": {"schedule", "thresholds"},
    "alerts": {"context"},
}


def run_local(local_dsn: str, email: str, password: str,
              ids: SeedIds, now: datetime) -> dict[str, Any]:
    import psycopg
    from psycopg.types.json import Jsonb

    def adapt_row(table: str, row: dict[str, Any]) -> list[Any]:
        jsonb_cols = LOCAL_JSONB_COLUMNS.get(table, set())
        return [
            Jsonb(value) if (col in jsonb_cols and value is not None) else value
            for col, value in row.items()
        ]

    def upsert(conn, table: str, row: dict[str, Any], conflict_cols: list[str]) -> None:
        cols = list(row.keys())
        placeholders = ", ".join(["%s"] * len(cols))
        update_cols = [c for c in cols if c not in conflict_cols]
        conflict_sql = ", ".join(conflict_cols)
        if update_cols:
            action = "do update set " + ", ".join(
                f"{col} = excluded.{col}" for col in update_cols
            )
        else:
            action = "do nothing"
        conn.execute(
            f"insert into public.{table} ({', '.join(cols)}) "
            f"values ({placeholders}) "
            f"on conflict ({conflict_sql}) {action}",
            adapt_row(table, row),
        )

    with psycopg.connect(local_dsn, connect_timeout=10) as conn:
        # --- demo auth user (local auth.users stub) -------------------------
        existing = conn.execute(
            "select id from auth.users where lower(email) = lower(%s)",
            (email,),
        ).fetchone()
        if existing is not None:
            user_id = str(existing[0])
            conn.execute(
                "update auth.users "
                "set encrypted_password = crypt(%s, gen_salt('bf')), "
                "    email_confirmed_at = coalesce(email_confirmed_at, now()), "
                "    updated_at = now() "
                "where id = %s",
                (password, user_id),
            )
        else:
            user_id = _uuid(f"auth-user:{email.lower()}")
            conn.execute(
                "insert into auth.users "
                "(id, email, encrypted_password, email_confirmed_at, "
                " raw_app_meta_data, raw_user_meta_data, aud, role) "
                "values (%s, %s, crypt(%s, gen_salt('bf')), now(), "
                "        %s, %s, 'authenticated', 'authenticated')",
                (
                    user_id,
                    email,
                    password,
                    Jsonb({"provider": "email", "providers": ["email"]}),
                    Jsonb({"full_name": DEMO_FULL_NAME}),
                ),
            )

        rows = build_rows(ids, user_id, now)

        upsert(conn, "orgs", rows["org"], ["id"])
        upsert(conn, "sites", rows["site"], ["id"])
        upsert(conn, "profiles", rows["profile"], ["id"])
        upsert(conn, "org_members", rows["org_member"], ["org_id", "user_id"])
        upsert(conn, "site_members", rows["site_member"], ["site_id", "user_id"])
        upsert(conn, "devices", rows["device"], ["id"])
        upsert(conn, "device_configs", rows["device_config"], ["device_id"])
        for row in rows["flow_calibrations"]:
            upsert(conn, "flow_calibrations", row, ["id"])
        upsert(conn, "trials", rows["trial"], ["id"])
        for row in rows["trial_arms"]:
            upsert(conn, "trial_arms", row, ["trial_id", "arm"])

        # Scoped delete-and-reseed for seeded history only.
        conn.execute(
            "delete from public.actuator_daily "
            "where site_id = %s and device_id = %s and source = 'seed'",
            (ids.site_id, ids.device_id),
        )
        for row in rows["actuator_daily"]:
            upsert(
                conn, "actuator_daily", row,
                ["site_id", "device_id", "day", "actuator"],
            )

        for row in rows["water_tests"]:
            upsert(conn, "water_tests", row, ["id"])
        for row in rows["alerts"]:
            upsert(conn, "alerts", row, ["id"])

        conn.commit()
    return _summary(ids, email, user_id, "local", rows)


# ---------------------------------------------------------------------------
# Cloud writer (Supabase Admin API + PostgREST, service role)
# ---------------------------------------------------------------------------


def _json_default(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    raise TypeError(f"not JSON serialisable: {type(value).__name__}")


class SupabaseAdmin:
    def __init__(self, url: str, service_key: str, timeout: float = 30.0):
        self.base = url.rstrip("/")
        self.client = httpx.Client(
            timeout=timeout,
            headers={
                "apikey": service_key,
                "Authorization": f"Bearer {service_key}",
                "Accept": "application/json",
            },
        )

    def close(self) -> None:
        self.client.close()

    def _check(self, resp: httpx.Response, label: str) -> httpx.Response:
        if resp.status_code >= 400:
            # Never include request headers/keys; body is safe API error text.
            raise RuntimeError(
                f"{label} failed: HTTP {resp.status_code}: {resp.text[:500]}"
            )
        return resp

    # --- Auth Admin API -----------------------------------------------------
    def find_user_by_email(self, email: str) -> str | None:
        target = email.strip().lower()
        per_page = 1000
        for page in range(1, 101):
            resp = self._check(
                self.client.get(
                    f"{self.base}/auth/v1/admin/users",
                    params={"page": page, "per_page": per_page},
                ),
                "list auth users",
            )
            data = resp.json()
            users = data.get("users", []) if isinstance(data, dict) else data
            if not users:
                break
            for user in users:
                if (user.get("email") or "").strip().lower() == target:
                    return str(user["id"])
            if len(users) < per_page:
                break
        return None

    def ensure_user(self, email: str, password: str) -> str:
        user_id = self.find_user_by_email(email)
        if user_id is not None:
            # Keep demo credentials in sync with the environment.
            self._check(
                self.client.put(
                    f"{self.base}/auth/v1/admin/users/{user_id}",
                    json={
                        "password": password,
                        "email_confirm": True,
                        "user_metadata": {"full_name": DEMO_FULL_NAME},
                    },
                ),
                "update auth user",
            )
            return user_id
        resp = self.client.post(
            f"{self.base}/auth/v1/admin/users",
            json={
                "email": email,
                "password": password,
                "email_confirm": True,
                "user_metadata": {"full_name": DEMO_FULL_NAME},
            },
        )
        if resp.status_code >= 400:
            # Possible race / unlisted existing user: retry lookup once.
            user_id = self.find_user_by_email(email)
            if user_id is not None:
                return user_id
            self._check(resp, "create auth user")
        data = resp.json()
        user = data.get("user", data) if isinstance(data, dict) else data
        if not isinstance(user, dict) or not user.get("id"):
            raise RuntimeError(f"create auth user returned unexpected body: {data!r}")
        return str(user["id"])

    # --- PostgREST ----------------------------------------------------------
    def _body(self, payload: Any) -> bytes:
        return json.dumps(
            payload, default=_json_default, ensure_ascii=False
        ).encode("utf-8")

    def upsert(self, table: str, payload: Any, on_conflict: str) -> None:
        rows = payload if isinstance(payload, list) else [payload]
        self._check(
            self.client.post(
                f"{self.base}/rest/v1/{table}",
                params={"on_conflict": on_conflict},
                content=self._body(rows),
                headers={
                    "Content-Type": "application/json",
                    "Prefer": "resolution=merge-duplicates,return=minimal",
                },
            ),
            f"upsert {table}",
        )

    def delete(self, table: str, filters: dict[str, str]) -> None:
        params = {key: f"eq.{value}" for key, value in filters.items()}
        self._check(
            self.client.delete(
                f"{self.base}/rest/v1/{table}",
                params=params,
                headers={"Prefer": "return=minimal"},
            ),
            f"delete {table}",
        )


def run_cloud(supabase_url: str, service_key: str, email: str, password: str,
              ids: SeedIds, now: datetime) -> dict[str, Any]:
    admin = SupabaseAdmin(supabase_url, service_key)
    try:
        user_id = admin.ensure_user(email, password)
        rows = build_rows(ids, user_id, now)

        admin.upsert("orgs", rows["org"], "id")
        admin.upsert("sites", rows["site"], "id")
        admin.upsert("profiles", rows["profile"], "id")
        admin.upsert("org_members", rows["org_member"], "org_id,user_id")
        admin.upsert("site_members", rows["site_member"], "site_id,user_id")
        admin.upsert("devices", rows["device"], "id")
        admin.upsert("device_configs", rows["device_config"], "device_id")
        admin.upsert("flow_calibrations", rows["flow_calibrations"], "id")
        admin.upsert("trials", rows["trial"], "id")
        admin.upsert("trial_arms", rows["trial_arms"], "trial_id,arm")

        # Scoped delete-and-reseed for seeded history only.
        admin.delete(
            "actuator_daily",
            {
                "site_id": ids.site_id,
                "device_id": ids.device_id,
                "source": "seed",
            },
        )
        admin.upsert(
            "actuator_daily",
            rows["actuator_daily"],
            "site_id,device_id,day,actuator",
        )

        admin.upsert("water_tests", rows["water_tests"], "id")
        if rows["alerts"]:
            admin.upsert("alerts", rows["alerts"], "id")

        return _summary(ids, email, user_id, "cloud", rows)
    finally:
        admin.close()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Deterministic, idempotent Farm Loop H0 seed"
    )
    parser.add_argument(
        "--local-dsn",
        default=None,
        help=(
            "seed directly into local PostgreSQL via psycopg "
            "(e.g. postgresql://postgres@127.0.0.1:55432/farmloop) "
            "instead of cloud Supabase"
        ),
    )
    parser.add_argument(
        "--env-file",
        default=None,
        help=(
            "optional .env file path; defaults to <repo>/.env when present. "
            "Real environment variables always win."
        ),
    )
    args = parser.parse_args(argv)

    env_path = Path(args.env_file) if args.env_file else (REPO_ROOT / ".env")
    if args.env_file and not env_path.is_file():
        raise SystemExit(f"env file not found: {env_path}")
    if env_path.is_file():
        load_env_file(env_path)

    email = _require_env("DEMO_EMAIL")
    password = _check_password(_require_env("DEMO_PASSWORD"))
    site_id_override = (os.environ.get("SITE_ID") or "").strip() or None
    device_id_override = (os.environ.get("DEVICE_ID") or "").strip() or None

    try:
        ids = resolve_ids(site_id_override, device_id_override)
    except ValueError as exc:
        raise SystemExit(str(exc))

    now = datetime.now(timezone.utc).replace(microsecond=0)

    if args.local_dsn:
        summary = run_local(args.local_dsn, email, password, ids, now)
    else:
        supabase_url = _require_env("SUPABASE_URL")
        service_key = _require_env("SUPABASE_SERVICE_ROLE_KEY")
        if "YOUR_PROJECT" in supabase_url or service_key.startswith("YOUR_"):
            raise SystemExit(
                "SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY are still template "
                "placeholders; fill real values in the environment or .env"
            )
        try:
            summary = run_cloud(
                supabase_url, service_key, email, password, ids, now
            )
        except (httpx.HTTPError, RuntimeError) as exc:
            raise SystemExit(f"cloud seed failed: {exc}")

    _print_summary(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
