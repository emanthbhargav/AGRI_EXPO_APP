"""Integration + unit tests for the Farm Loop local Supabase-compatible backend.

Integration tests create a throwaway database on the local PostgreSQL server
(default admin DSN ``postgresql://postgres@127.0.0.1:55432/postgres``; override
with ``TEST_DATABASE_URL`` or ``LOCAL_PG_ADMIN_DSN``), apply the real local
bootstrap + production migrations, seed via ``scripts/seed_h0.py --local-dsn``,
start the backend on an ephemeral port and exercise it with stdlib HTTP calls.
If PostgreSQL is unreachable the integration tests skip cleanly.
"""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import threading
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from urllib import error as urlerror
from urllib import parse as urlparse
from urllib import request as urlrequest

import psycopg
import pytest
from psycopg.rows import dict_row

import local_db
from farmloop_local_backend import jwt_hs256
from farmloop_local_backend.postgrest import (
    PostgrestError,
    _fix_timestamp_space,
    _parse_in_list,
    build_select_sql,
    translate_db_error,
)
from farmloop_local_backend.serialize import to_jsonable
from farmloop_local_backend.server import ServerConfig, create_server

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ADMIN_DSN = "postgresql://postgres@127.0.0.1:55432/postgres"
JWT_SECRET = "test-only-local-backend-jwt-secret-" + uuid.uuid4().hex
SITE_TZ = timezone(timedelta(hours=5, minutes=30))


# ---------------------------------------------------------------------------
# HTTP helpers (stdlib only)
# ---------------------------------------------------------------------------


class Response:
    def __init__(self, status: int, headers: dict[str, str], body: bytes) -> None:
        self.status = status
        # Normalise header names to lower case for case-insensitive asserts.
        self.headers = {key.lower(): value for key, value in headers.items()}
        self.body = body

    @property
    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")

    def json(self):
        return json.loads(self.body.decode("utf-8")) if self.body else None


def http_request(
    base_url: str,
    method: str,
    path: str,
    *,
    json_body=None,
    raw_body: bytes | str | None = None,
    headers: dict[str, str] | None = None,
    token: str | None = None,
    timeout: float = 10.0,
) -> Response:
    url = base_url + path
    data: bytes | None = None
    hdrs: dict[str, str] = {"Accept": "application/json"}
    if headers:
        hdrs.update(headers)
    if json_body is not None:
        data = json.dumps(json_body).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    elif raw_body is not None:
        data = (
            raw_body if isinstance(raw_body, bytes) else raw_body.encode("utf-8")
        )
        hdrs.setdefault("Content-Type", "application/json")
    if token is not None:
        hdrs["Authorization"] = f"Bearer {token}"
    request = urlrequest.Request(url, data=data, method=method, headers=hdrs)
    try:
        with urlrequest.urlopen(request, timeout=timeout) as resp:
            return Response(resp.status, dict(resp.headers.items()), resp.read())
    except urlerror.HTTPError as exc:
        return Response(exc.code, dict(exc.headers.items()), exc.read())


def rest_get(
    stack, token: str, table: str, params: list[tuple[str, str]]
) -> Response:
    query = urlparse.urlencode(params)
    return http_request(
        stack.base_url, "GET", f"/rest/v1/{table}?{query}", token=token
    )


def rest_rpc(stack, token: str, fn: str, body) -> Response:
    return http_request(
        stack.base_url, "POST", f"/rest/v1/rpc/{fn}", json_body=body, token=token
    )


def login(stack, email: str, password: str) -> Response:
    return http_request(
        stack.base_url,
        "POST",
        "/auth/v1/token?grant_type=password",
        json_body={
            "email": email,
            "password": password,
            "gotrue_meta_security": {"captcha_token": None},
        },
    )


def iso_utc(moment: datetime | None = None) -> str:
    moment = moment or datetime.now(timezone.utc)
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def wait_health(base_url: str, timeout: float = 5.0) -> None:
    deadline = time.monotonic() + timeout
    last: Exception | None = None
    while time.monotonic() < deadline:
        try:
            resp = http_request(base_url, "GET", "/health", timeout=1.0)
            if resp.status == 200 and resp.json().get("ok") is True:
                return
        except Exception as exc:  # server thread still starting
            last = exc
        time.sleep(0.05)
    raise AssertionError(f"backend did not become healthy: {last!r}")


# ---------------------------------------------------------------------------
# Session fixtures: scratch DB + seeded data + running server
# ---------------------------------------------------------------------------


def _load_seed_ids(dsn: str, email: str) -> dict:
    with psycopg.connect(dsn, row_factory=dict_row) as conn:
        user = conn.execute(
            "select id, email from auth.users where lower(email) = lower(%s)",
            (email,),
        ).fetchone()
        assert user is not None, "seeded auth user missing"
        site = conn.execute(
            "select id, name from sites order by created_at limit 1"
        ).fetchone()
        assert site is not None, "seeded site missing"
        device = conn.execute(
            "select id from devices where site_id = %s order by id limit 1",
            (site["id"],),
        ).fetchone()
        trial = conn.execute(
            "select id from trials where site_id = %s order by created_at limit 1",
            (site["id"],),
        ).fetchone()
        alert = conn.execute(
            "select id from alerts where site_id = %s "
            "and code = 'WATER_PH_OUT_OF_RANGE' and status = 'open' "
            "order by opened_at desc limit 1",
            (site["id"],),
        ).fetchone()
        tests = conn.execute(
            "select id from water_tests where site_id = %s order by tested_at asc",
            (site["id"],),
        ).fetchall()
    assert device is not None and trial is not None and alert is not None
    return {
        "user_id": str(user["id"]),
        "site_id": str(site["id"]),
        "device_id": device["id"],
        "trial_id": str(trial["id"]),
        "seeded_alert_id": str(alert["id"]),
        "seeded_water_test_ids": [str(row["id"]) for row in tests],
    }


@pytest.fixture(scope="session")
def stack(tmp_path_factory):
    admin_dsn = (
        os.environ.get("TEST_DATABASE_URL")
        or os.environ.get("LOCAL_PG_ADMIN_DSN")
        or DEFAULT_ADMIN_DSN
    )
    try:
        with psycopg.connect(admin_dsn, connect_timeout=4) as conn:
            conn.execute("select 1")
    except Exception as exc:  # pragma: no cover - environment dependent
        pytest.skip(f"local PostgreSQL not reachable at admin DSN: {exc}")

    dbname = f"farmloop_lb_{uuid.uuid4().hex[:10]}"
    dsn: str | None = None
    created = False
    server = None
    thread: threading.Thread | None = None
    try:
        local_db.create_database(dbname, admin_dsn)
        created = True
        dsn = local_db.dsn_for_db(dbname, admin_dsn)
        local_db.bootstrap_local(dsn)
        local_db.apply_migrations(dsn)

        email = f"owner-{uuid.uuid4().hex[:8]}@test.local"
        password = f"Pw-{uuid.uuid4().hex}-Aa1!"
        seed_env = dict(os.environ)
        seed_env["PYTHONIOENCODING"] = "utf-8"
        seed_env["DEMO_EMAIL"] = email
        seed_env["DEMO_PASSWORD"] = password
        seed_env.pop("SITE_ID", None)
        seed_env.pop("DEVICE_ID", None)
        seed_env.pop("SUPABASE_URL", None)
        seed_env.pop("SUPABASE_SERVICE_ROLE_KEY", None)
        seed_run = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "scripts" / "seed_h0.py"),
                "--local-dsn",
                dsn,
            ],
            cwd=REPO_ROOT,
            env=seed_env,
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert seed_run.returncode == 0, (
            f"seed_h0 failed:\n{seed_run.stdout}\n{seed_run.stderr}"
        )
        ids = _load_seed_ids(dsn, email)

        static_dir = tmp_path_factory.mktemp("web_static")
        (static_dir / "index.html").write_text(
            "<!doctype html><html><body>farm-loop-index</body></html>",
            encoding="utf-8",
        )
        (static_dir / "assets").mkdir()
        (static_dir / "assets" / "app.js").write_text(
            "console.log('farm-loop');", encoding="utf-8"
        )
        (static_dir / "flutter_bootstrap.js").write_text(
            "// flutter bootstrap", encoding="utf-8"
        )
        (static_dir / "canvaskit").mkdir()
        (static_dir / "canvaskit" / "canvaskit.wasm").write_bytes(
            b"\x00asm\x01\x00\x00\x00"
        )

        server = create_server(
            ServerConfig(
                host="127.0.0.1",
                port=0,
                dsn=dsn,
                static_dir=str(static_dir),
                jwt_secret=JWT_SECRET,
            )
        )
        port = server.server_address[1]
        thread = threading.Thread(
            target=server.serve_forever,
            kwargs={"poll_interval": 0.05},
            daemon=True,
        )
        thread.start()
        base_url = f"http://127.0.0.1:{port}"
        wait_health(base_url)
        yield SimpleNamespace(
            admin_dsn=admin_dsn,
            dbname=dbname,
            dsn=dsn,
            base_url=base_url,
            email=email,
            password=password,
            static_dir=static_dir,
            jwt_secret=JWT_SECRET,
            **ids,
        )
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()
        if thread is not None:
            thread.join(timeout=5)
        if created and dsn is not None:
            try:
                local_db.drop_database(dbname, admin_dsn)
            except Exception:
                pass


@pytest.fixture(scope="session")
def owner_token(stack) -> str:
    resp = login(stack, stack.email, stack.password)
    assert resp.status == 200, resp.text
    return resp.json()["access_token"]


@pytest.fixture
def admin_conn(stack):
    with psycopg.connect(
        stack.dsn, autocommit=True, row_factory=dict_row
    ) as conn:
        yield conn


@pytest.fixture
def make_user(stack, admin_conn):
    created: list[str] = []

    def _make(*, confirmed: bool = True, label: str = "user") -> dict:
        user_id = str(uuid.uuid4())
        email = f"{label}-{uuid.uuid4().hex[:8]}@test.local"
        password = f"Pw-{uuid.uuid4().hex}-Bb2!"
        admin_conn.execute(
            "insert into auth.users "
            "(id, email, encrypted_password, email_confirmed_at, "
            " raw_app_meta_data, raw_user_meta_data, aud, role) "
            "values (%s, %s, crypt(%s, gen_salt('bf', 6)), "
            "        case when %s then now() else null end, "
            "        '{}'::jsonb, '{}'::jsonb, 'authenticated', 'authenticated')",
            (user_id, email, password, confirmed),
        )
        created.append(user_id)
        return {"id": user_id, "email": email, "password": password}

    yield _make
    if created:
        admin_conn.execute(
            "delete from auth.users where id = any(%s::uuid[])", (created,)
        )


# ---------------------------------------------------------------------------
# Health + Auth
# ---------------------------------------------------------------------------


def test_health(stack):
    resp = http_request(stack.base_url, "GET", "/health")
    assert resp.status == 200
    body = resp.json()
    assert body["ok"] is True
    assert body["db"] is True
    assert resp.headers.get("access-control-allow-origin") == "*"


def test_bad_password_and_unknown_email_return_invalid_credentials(stack):
    bad = login(stack, stack.email, "definitely-the-wrong-password")
    assert bad.status == 400
    body = bad.json()
    assert "Invalid login credentials" in body["msg"]
    assert body["error_code"] == "invalid_credentials"
    assert "Invalid login credentials" in bad.text

    unknown = login(stack, f"nobody-{uuid.uuid4().hex[:8]}@test.local", "x")
    assert unknown.status == 400
    assert unknown.json()["error_code"] == "invalid_credentials"
    assert "Invalid login credentials" in unknown.json()["msg"]

    malformed = http_request(
        stack.base_url,
        "POST",
        "/auth/v1/token?grant_type=password",
        raw_body="{not-json",
    )
    assert malformed.status == 400
    assert malformed.json()["error_code"] == "validation_failed"


def test_good_login_returns_jwt_and_user(stack):
    resp = login(stack, stack.email, stack.password)
    assert resp.status == 200, resp.text
    data = resp.json()
    assert data["token_type"] == "bearer"
    assert isinstance(data["expires_in"], int)
    assert data["expires_in"] > 300 * 24 * 3600
    assert data["refresh_token"]
    token = data["access_token"]
    assert token.count(".") == 2

    claims = jwt_hs256.decode(token, stack.jwt_secret)
    now = time.time()
    assert claims["exp"] > now + 300 * 24 * 3600
    assert claims["sub"] == stack.user_id
    assert claims["aud"] == "authenticated"
    assert claims["role"] == "authenticated"
    assert claims["email"] == stack.email

    user = data["user"]
    assert user["id"] == stack.user_id
    assert user["email"] == stack.email
    assert user["aud"] == "authenticated"
    assert user["role"] == "authenticated"
    assert user["email_confirmed_at"] is not None
    assert isinstance(user["app_metadata"], dict)
    assert isinstance(user["user_metadata"], dict)
    assert user["user_metadata"].get("full_name") == "Demo Owner"
    assert user["created_at"]
    assert user["updated_at"]
    assert isinstance(user["identities"], list)

    # GET /auth/v1/user returns the user object directly (not {user: ...}).
    me = http_request(stack.base_url, "GET", "/auth/v1/user", token=token)
    assert me.status == 200, me.text
    me_user = me.json()
    assert me_user["id"] == stack.user_id
    assert me_user["email"] == stack.email

    # Missing / tampered / wrong-secret tokens are rejected.
    no_auth = http_request(stack.base_url, "GET", "/auth/v1/user")
    assert no_auth.status == 401
    assert no_auth.json()["error_code"] == "bad_jwt"
    tampered = token[:-3] + ("AAA" if not token.endswith("AAA") else "BBB")
    assert (
        http_request(stack.base_url, "GET", "/auth/v1/user", token=tampered).status
        == 401
    )
    forged = jwt_hs256.encode(
        {"sub": stack.user_id, "exp": int(time.time()) + 3600}, "wrong-secret"
    )
    assert (
        http_request(stack.base_url, "GET", "/auth/v1/user", token=forged).status
        == 401
    )


def test_rest_requires_valid_bearer_jwt(stack, owner_token):
    missing = http_request(stack.base_url, "GET", "/rest/v1/sites?select=id")
    assert missing.status == 401
    assert missing.json()["code"] == "PGRST301"
    assert "JWT invalid" in missing.json()["message"]

    # The public anon key in Authorization (not a valid user JWT) is rejected.
    anon = http_request(
        stack.base_url,
        "GET",
        "/rest/v1/sites?select=id",
        headers={"apikey": "local-anon-key", "Authorization": "Bearer local-anon-key"},
    )
    assert anon.status == 401
    assert anon.json()["code"] == "PGRST301"

    tampered = owner_token[:-3] + ("AAA" if not owner_token.endswith("AAA") else "BBB")
    bad = http_request(
        stack.base_url, "GET", "/rest/v1/sites?select=id", token=tampered
    )
    assert bad.status == 401
    assert bad.json()["code"] == "PGRST301"

    expired = jwt_hs256.encode(
        {"sub": stack.user_id, "exp": int(time.time()) - 60}, JWT_SECRET
    )
    exp_resp = http_request(
        stack.base_url, "GET", "/rest/v1/sites?select=id", token=expired
    )
    assert exp_resp.status == 401
    assert exp_resp.json()["code"] == "PGRST301"


def test_refresh_logout_and_unsupported_grants(stack, owner_token):
    first = login(stack, stack.email, stack.password)
    assert first.status == 200
    session1 = first.json()
    refresh1 = session1["refresh_token"]

    refreshed = http_request(
        stack.base_url,
        "POST",
        "/auth/v1/token?grant_type=refresh_token",
        json_body={"refresh_token": refresh1},
    )
    assert refreshed.status == 200, refreshed.text
    session2 = refreshed.json()
    assert session2["user"]["id"] == stack.user_id
    assert session2["access_token"] != session1["access_token"]
    assert session2["refresh_token"] != refresh1
    claims = jwt_hs256.decode(session2["access_token"], JWT_SECRET)
    assert claims["exp"] > time.time() + 300 * 24 * 3600

    # Rotated token cannot be replayed.
    replay = http_request(
        stack.base_url,
        "POST",
        "/auth/v1/token?grant_type=refresh_token",
        json_body={"refresh_token": refresh1},
    )
    assert replay.status == 400
    assert replay.json()["error_code"] == "refresh_token_not_found"

    logout = http_request(
        stack.base_url,
        "POST",
        "/auth/v1/logout?scope=local",
        token=session2["access_token"],
    )
    assert logout.status == 204
    assert logout.body == b""

    after_logout = http_request(
        stack.base_url,
        "POST",
        "/auth/v1/token?grant_type=refresh_token",
        json_body={"refresh_token": session2["refresh_token"]},
    )
    assert after_logout.status == 400
    # Access tokens are stateless JWTs; the user endpoint still answers until
    # the token expires.
    still = http_request(
        stack.base_url, "GET", "/auth/v1/user", token=session2["access_token"]
    )
    assert still.status == 200

    unsupported = http_request(
        stack.base_url,
        "POST",
        "/auth/v1/token?grant_type=magic_link",
        json_body={},
    )
    assert unsupported.status == 400
    assert unsupported.json()["error_code"] == "unsupported_grant_type"

    # The original owner token remains valid for later tests.
    assert (
        http_request(stack.base_url, "GET", "/rest/v1/sites?select=id", token=owner_token).status
        == 200
    )


# ---------------------------------------------------------------------------
# Owner reads through PostgREST (RLS as authenticated)
# ---------------------------------------------------------------------------


def test_owner_reads_enforced_by_rls(stack, owner_token):
    # sites
    resp = rest_get(
        stack,
        owner_token,
        "sites",
        [("select", "id,name,timezone"), ("id", f"eq.{stack.site_id}")],
    )
    assert resp.status == 200, resp.text
    rows = resp.json()
    assert isinstance(rows, list) and len(rows) == 1
    assert rows[0] == {
        "id": stack.site_id,
        "name": "Farm Loop Model Farm",
        "timezone": "Asia/Kolkata",
    }

    # profiles (own row only)
    resp = rest_get(
        stack,
        owner_token,
        "profiles",
        [("select", "full_name,locale"), ("id", f"eq.{stack.user_id}")],
    )
    assert resp.status == 200
    assert resp.json() == [{"full_name": "Demo Owner", "locale": "en"}]

    # site_members role
    resp = rest_get(
        stack,
        owner_token,
        "site_members",
        [
            ("select", "role"),
            ("site_id", f"eq.{stack.site_id}"),
            ("user_id", f"eq.{stack.user_id}"),
        ],
    )
    assert resp.status == 200
    assert resp.json() == [{"role": "owner"}]

    # orgs / org_members visible to member
    resp = rest_get(stack, owner_token, "orgs", [("select", "name,plan")])
    assert resp.status == 200
    assert resp.json() == [{"name": "Farm Loop Demo", "plan": "free"}]
    resp = rest_get(
        stack, owner_token, "org_members", [("select", "role,user_id")]
    )
    assert resp.status == 200
    assert resp.json()[0]["role"] == "org_owner"
    assert resp.json()[0]["user_id"] == stack.user_id

    # devices
    resp = rest_get(
        stack,
        owner_token,
        "devices",
        [
            (
                "select",
                "id,site_id,name,hardware_rev,source,online,last_seen_at",
            ),
            ("id", f"eq.{stack.device_id}"),
        ],
    )
    assert resp.status == 200
    rows = resp.json()
    assert len(rows) == 1
    assert rows[0]["id"] == stack.device_id
    assert rows[0]["site_id"] == stack.site_id
    assert rows[0]["name"] == "Model Farm Controller"
    assert rows[0]["hardware_rev"] == "B"
    assert rows[0]["source"] == "simulator"
    assert isinstance(rows[0]["online"], bool)

    # device_configs (config is a JSON object; numbers/bools preserved)
    resp = rest_get(
        stack,
        owner_token,
        "device_configs",
        [
            ("select", "device_id,site_id,config_version,config_hash,config"),
            ("device_id", f"eq.{stack.device_id}"),
        ],
    )
    assert resp.status == 200
    rows = resp.json()
    assert len(rows) == 1
    assert rows[0]["device_id"] == stack.device_id
    assert rows[0]["config_version"] == 1
    assert isinstance(rows[0]["config_hash"], str) and len(rows[0]["config_hash"]) == 8
    config = rows[0]["config"]
    assert isinstance(config, dict)
    assert config["schema"] == 1
    assert config["site"]["timezone"] == "Asia/Kolkata"
    assert config["mist"]["max_run_s"] == 30

    # device_state_latest has no row before a device/worker connects.
    resp = rest_get(
        stack,
        owner_token,
        "device_state_latest",
        [("select", "device_id,state"), ("device_id", f"eq.{stack.device_id}")],
    )
    assert resp.status == 200
    assert resp.json() == []

    # trials + limit/order
    resp = rest_get(
        stack,
        owner_token,
        "trials",
        [
            ("select", "id,name,status,is_demo,start_date,end_date"),
            ("site_id", f"eq.{stack.site_id}"),
            ("order", "created_at.desc"),
            ("limit", "1"),
        ],
    )
    assert resp.status == 200
    rows = resp.json()
    assert len(rows) == 1
    assert rows[0]["id"] == stack.trial_id
    assert rows[0]["name"] == "Water trial \u2014 fixed vs sensor"
    assert rows[0]["status"] == "running"
    assert rows[0]["is_demo"] is True
    assert isinstance(rows[0]["start_date"], str) and len(rows[0]["start_date"]) == 10

    # water_tests: numeric fields are JSON numbers, ordered newest first.
    resp = rest_get(
        stack,
        owner_token,
        "water_tests",
        [
            (
                "select",
                "id,site_id,tested_at,ph,ammonia_ppm,nitrite_ppm,temp_c,notes,"
                "is_demo,created_by,created_at",
            ),
            ("site_id", f"eq.{stack.site_id}"),
            ("order", "tested_at.desc"),
            ("limit", "50"),
        ],
    )
    assert resp.status == 200
    rows = resp.json()
    assert len(rows) == 3
    assert [row["id"] for row in rows] == list(reversed(stack.seeded_water_test_ids))
    latest = rows[0]
    for key in ("ph", "ammonia_ppm", "nitrite_ppm", "temp_c"):
        assert isinstance(latest[key], (int, float)) and not isinstance(
            latest[key], bool
        ), (key, latest[key])
    assert latest["ph"] == 8.9
    assert latest["temp_c"] == 25.1
    assert latest["is_demo"] is True
    assert latest["created_by"] == stack.user_id
    assert latest["notes"] == "Seeded demo test - pH high warning"
    assert "T" in latest["tested_at"]

    # flow_calibrations
    resp = rest_get(
        stack,
        owner_token,
        "flow_calibrations",
        [
            ("select", "zone,l_per_min,measured_at,is_demo"),
            ("site_id", f"eq.{stack.site_id}"),
            ("order", "measured_at.desc"),
        ],
    )
    assert resp.status == 200
    rows = resp.json()
    assert {row["zone"] for row in rows} == {1, 2}
    assert all(abs(float(row["l_per_min"]) - 0.8) < 1e-9 for row in rows)

    # trial_arms + in filters (quoted and unquoted values)
    resp = rest_get(
        stack,
        owner_token,
        "trial_arms",
        [
            ("select", "trial_id,arm,zone,flow_lpm,schedule,thresholds"),
            ("trial_id", f"eq.{stack.trial_id}"),
        ],
    )
    assert resp.status == 200
    arms = {row["arm"]: row for row in resp.json()}
    assert set(arms) == {"fixed", "sensor"}
    assert arms["fixed"]["zone"] == 1 and arms["fixed"]["flow_lpm"] == 0.8
    assert arms["fixed"]["schedule"]["duration_s"] == 15
    assert len(arms["fixed"]["schedule"]["slots"]) == 7
    assert arms["fixed"]["thresholds"] is None
    assert arms["sensor"]["zone"] == 2
    assert arms["sensor"]["thresholds"] == {"on_below_pct": 35, "off_above_pct": 55}
    for in_expr in ("in.(fixed,sensor)", 'in.("fixed","sensor")'):
        resp = rest_get(
            stack,
            owner_token,
            "trial_arms",
            [("select", "arm"), ("trial_id", f"eq.{stack.trial_id}"), ("arm", in_expr)],
        )
        assert resp.status == 200, resp.text
        assert {row["arm"] for row in resp.json()} == {"fixed", "sensor"}
    resp = rest_get(
        stack,
        owner_token,
        "trial_arms",
        [("select", "arm"), ("trial_id", f"eq.{stack.trial_id}"), ("arm", "in.()")],
    )
    assert resp.status == 200
    assert resp.json() == []

    # actuator_daily: 14 seeded rows (7 days x 2 zones); runtime ints.
    resp = rest_get(
        stack,
        owner_token,
        "actuator_daily",
        [
            ("select", "day,actuator,runtime_s,source"),
            ("site_id", f"eq.{stack.site_id}"),
            ("order", "day.asc,actuator.asc"),
        ],
    )
    assert resp.status == 200
    rows = resp.json()
    assert len(rows) == 14
    assert all(isinstance(row["runtime_s"], int) for row in rows)
    assert all(row["source"] == "seed" for row in rows)
    fixed_total = sum(
        row["runtime_s"] for row in rows if row["actuator"] == "irrigation.zone.1"
    )
    sensor_total = sum(
        row["runtime_s"] for row in rows if row["actuator"] == "irrigation.zone.2"
    )
    assert fixed_total == 735
    assert sensor_total == 560

    # actuator_events is empty at seed time but readable.
    resp = rest_get(
        stack,
        owner_token,
        "actuator_events",
        [("select", "id,event_id"), ("site_id", f"eq.{stack.site_id}")],
    )
    assert resp.status == 200
    assert resp.json() == []

    # commands is readable (empty before any request_command).
    resp = rest_get(
        stack,
        owner_token,
        "commands",
        [("select", "id"), ("site_id", f"eq.{stack.site_id}")],
    )
    assert resp.status == 200
    assert resp.json() == []


def test_alerts_or_filter_ordering_and_limit(stack, owner_token, admin_conn):
    old_id = str(
        admin_conn.execute(
            "insert into public.alerts "
            "(site_id, code, severity, status, source, dedupe_key, opened_at, "
            " last_seen_at, resolved_at, resolution_note) "
            "values (%s, 'TEST_OLD_RESOLVED', 'info', 'resolved', 'worker', %s, "
            "        now() - interval '40 days', now() - interval '40 days', "
            "        now() - interval '40 days', 'test') returning id",
            (stack.site_id, f"test:old:{uuid.uuid4().hex}"),
        ).fetchone()["id"]
    )
    recent_id = str(
        admin_conn.execute(
            "insert into public.alerts "
            "(site_id, code, severity, status, source, dedupe_key, opened_at, "
            " last_seen_at, resolved_at, resolution_note) "
            "values (%s, 'TEST_RECENT_RESOLVED', 'info', 'resolved', 'worker', %s, "
            "        now() - interval '2 days', now() - interval '1 hour', "
            "        now() - interval '1 hour', 'test') returning id",
            (stack.site_id, f"test:recent:{uuid.uuid4().hex}"),
        ).fetchone()["id"]
    )
    try:
        resolved_since = iso_utc(
            datetime.now(timezone.utc) - timedelta(days=30)
        )
        or_expr = (
            "(status.in.(open,acknowledged),"
            f"and(status.eq.resolved,resolved_at.gte.{resolved_since}))"
        )
        columns = (
            "id,site_id,device_id,code,severity,status,source,dedupe_key,"
            "opened_at,last_seen_at,acknowledged_at,acknowledged_by,"
            "resolved_at,resolution_note,context"
        )
        params = [
            ("select", columns),
            ("site_id", f"eq.{stack.site_id}"),
            ("or", or_expr),
            ("order", "opened_at.desc"),
            ("limit", "50"),
        ]
        resp = rest_get(stack, owner_token, "alerts", params)
        assert resp.status == 200, resp.text
        rows = resp.json()
        ids = [row["id"] for row in rows]
        assert stack.seeded_alert_id in ids
        assert recent_id in ids
        assert old_id not in ids
        opened = [row["opened_at"] for row in rows]
        assert opened == sorted(opened, reverse=True)

        seeded = next(row for row in rows if row["id"] == stack.seeded_alert_id)
        assert seeded["code"] == "WATER_PH_OUT_OF_RANGE"
        assert seeded["severity"] == "warning"
        assert seeded["status"] == "open"
        assert seeded["source"] == "rpc"
        assert seeded["device_id"] is None
        assert seeded["resolved_at"] is None
        assert isinstance(seeded["context"], dict)
        assert seeded["context"]["value"] == 8.9
        assert seeded["context"]["min"] == 6.5
        assert seeded["context"]["max"] == 8.5
        recent = next(row for row in rows if row["id"] == recent_id)
        assert recent["status"] == "resolved" and recent["resolved_at"] is not None

        # limit applies after ordering (same top rows as the full list).
        limited = rest_get(
            stack,
            owner_token,
            "alerts",
            [
                ("select", "id"),
                ("site_id", f"eq.{stack.site_id}"),
                ("or", or_expr),
                ("order", "opened_at.desc"),
                ("limit", "2"),
            ],
        )
        assert limited.status == 200
        assert [r["id"] for r in limited.json()] == ids[:2]

        # offset skips the first ordered row.
        offset = rest_get(
            stack,
            owner_token,
            "alerts",
            [
                ("select", "id"),
                ("site_id", f"eq.{stack.site_id}"),
                ("or", or_expr),
                ("order", "opened_at.desc"),
                ("limit", "2"),
                ("offset", "1"),
            ],
        )
        assert offset.status == 200
        assert [r["id"] for r in offset.json()] == ids[1:3]

        # top-level and= + neq + quoted in list
        resp = rest_get(
            stack,
            owner_token,
            "alerts",
            [
                ("select", "id,status"),
                ("site_id", f"eq.{stack.site_id}"),
                ("status", 'in.("open","acknowledged")'),
                ("code", "neq.WATER_PH_OUT_OF_RANGE"),
            ],
        )
        assert resp.status == 200
        assert resp.json() == []
        resp = rest_get(
            stack,
            owner_token,
            "alerts",
            [
                ("select", "id"),
                ("site_id", f"eq.{stack.site_id}"),
                ("and", "(status.eq.open,code.eq.WATER_PH_OUT_OF_RANGE)"),
            ],
        )
        assert resp.status == 200
        assert [r["id"] for r in resp.json()] == [stack.seeded_alert_id]
    finally:
        admin_conn.execute(
            "delete from public.alerts where id = any(%s::uuid[])",
            ([old_id, recent_id],),
        )


# ---------------------------------------------------------------------------
# RLS isolation, outsider RPC denial, unconfirmed email
# ---------------------------------------------------------------------------


def test_unconfirmed_email_login_rejected(stack, make_user):
    user = make_user(confirmed=False, label="unconfirmed")
    resp = login(stack, user["email"], user["password"])
    assert resp.status == 400
    body = resp.json()
    assert body["error_code"] == "email_not_confirmed"
    assert "Email not confirmed" in body["msg"]


def test_outsider_gets_no_rows_and_rpc_denied(
    stack, owner_token, admin_conn, make_user
):
    outsider = make_user(label="outsider")
    login_resp = login(stack, outsider["email"], outsider["password"])
    assert login_resp.status == 200, login_resp.text
    outsider_token = login_resp.json()["access_token"]
    assert login_resp.json()["user"]["id"] == outsider["id"]

    # RLS: every tenant table returns an empty array for a non-member.
    tenant_queries = [
        ("sites", [("select", "id")]),
        ("devices", [("select", "id")]),
        ("device_configs", [("select", "device_id")]),
        ("device_state_latest", [("select", "device_id")]),
        ("alerts", [("select", "id")]),
        ("commands", [("select", "id")]),
        ("water_tests", [("select", "id")]),
        ("flow_calibrations", [("select", "id")]),
        ("trials", [("select", "id")]),
        ("trial_arms", [("select", "arm")]),
        ("actuator_daily", [("select", "day")]),
        ("actuator_events", [("select", "id")]),
        ("site_members", [("select", "site_id")]),
        ("org_members", [("select", "org_id")]),
        ("orgs", [("select", "id")]),
        # Other users' profile rows are hidden too (profiles_select_own).
        ("profiles", [("select", "id"), ("id", f"eq.{stack.user_id}")]),
    ]
    for table, params in tenant_queries:
        resp = rest_get(stack, outsider_token, table, params)
        assert resp.status == 200, (table, resp.text)
        assert resp.json() == [], f"{table} leaked rows to an outsider"

    # The owner still sees the tenant rows with the same server/DB.
    owner_sites = rest_get(stack, owner_token, "sites", [("select", "id")])
    assert owner_sites.status == 200 and len(owner_sites.json()) == 1

    # RPCs as outsider: denied by the RPCs' own membership checks (FL errors).
    cmd_resp = rest_rpc(
        stack,
        outsider_token,
        "request_command",
        {
            "p_cmd_id": str(uuid.uuid4()),
            "p_device_id": stack.device_id,
            "p_type": "run_actuator",
            "p_target": "irrigation.zone.1",
            "p_params": {"duration_s": 10},
        },
    )
    assert cmd_resp.status == 400
    assert cmd_resp.json()["code"] == "P0001"
    assert "FL:FORBIDDEN" in cmd_resp.json()["message"]
    assert cmd_resp.json()["details"] == "operator_role_required"

    water_resp = rest_rpc(
        stack,
        outsider_token,
        "log_water_test",
        {
            "p_site_id": stack.site_id,
            "p_tested_at": iso_utc(),
            "p_ph": 7.2,
            "p_ammonia_ppm": 0.1,
            "p_nitrite_ppm": 0.05,
        },
    )
    assert water_resp.status == 400
    assert "FL:FORBIDDEN" in water_resp.json()["message"]

    ack_resp = rest_rpc(
        stack,
        outsider_token,
        "ack_alert",
        {"p_alert_id": stack.seeded_alert_id},
    )
    assert ack_resp.status == 400
    assert "FL:NOT_FOUND" in ack_resp.json()["message"]

    summary_resp = rest_rpc(
        stack,
        outsider_token,
        "get_trial_summary",
        {"p_trial_id": stack.trial_id},
    )
    assert summary_resp.status == 400
    assert "FL:NOT_FOUND" in summary_resp.json()["message"]

    # No state changed for the owner's tenant.
    counts = admin_conn.execute(
        "select (select count(*) from water_tests) as tests, "
        "(select count(*) from commands) as commands, "
        "(select count(*) from alerts where status = 'open') as open_alerts"
    ).fetchone()
    assert counts["tests"] == 3
    assert counts["commands"] == 0
    assert counts["open_alerts"] == 1


# ---------------------------------------------------------------------------
# PostgREST rejects writes / bad queries
# ---------------------------------------------------------------------------


def test_table_writes_unknown_tables_and_bad_queries_rejected(
    stack, owner_token
):
    for method in ("POST", "PATCH", "PUT", "DELETE"):
        resp = http_request(
            stack.base_url,
            method,
            f"/rest/v1/sites?id=eq.{stack.site_id}",
            json_body={"name": "hacked"},
            token=owner_token,
        )
        assert resp.status == 405, (method, resp.status, resp.text)

    resp = rest_get(stack, owner_token, "not_a_table", [("select", "id")])
    assert resp.status == 404
    assert resp.json()["code"] == "PGRST205"
    assert resp.json()["message"] == "Table not found"

    # H1 tables do not exist and are not in the whitelist either.
    resp = rest_get(stack, owner_token, "audit_logs", [("select", "id")])
    assert resp.status == 404
    assert resp.json()["code"] == "PGRST205"

    resp = rest_rpc(stack, owner_token, "not_a_function", {})
    assert resp.status == 404
    assert resp.json()["code"] == "PGRST202"

    resp = rest_get(
        stack,
        owner_token,
        "sites",
        [("select", "id;drop table sites")],
    )
    assert resp.status == 400
    assert resp.json()["code"] == "PGRST100"

    resp = rest_get(
        stack,
        owner_token,
        "sites",
        [("select", "id"), ("order", "id.sideways")],
    )
    assert resp.status == 400
    assert resp.json()["code"] == "PGRST100"

    resp = rest_get(
        stack,
        owner_token,
        "sites",
        [("select", "id"), ("id", "bogus.value")],
    )
    assert resp.status == 400
    assert resp.json()["code"] == "PGRST100"

    resp = rest_get(stack, owner_token, "sites", [("select", "id"), ("limit", "-1")])
    assert resp.status == 400

    # Bad UUID in a filter is a client data error (SQLSTATE 22P02), not a 500.
    resp = rest_get(
        stack,
        owner_token,
        "sites",
        [("select", "id"), ("id", "eq.not-a-uuid")],
    )
    assert resp.status == 400
    assert resp.json()["code"] == "22P02"

    # Bad JSON body for RPC.
    resp = http_request(
        stack.base_url,
        "POST",
        "/rest/v1/rpc/get_trial_summary",
        raw_body="{bad",
        token=owner_token,
    )
    assert resp.status == 400
    assert resp.json()["code"] == "PGRST102"

    resp = http_request(
        stack.base_url,
        "POST",
        "/rest/v1/rpc/get_trial_summary",
        json_body=["not", "an", "object"],
        token=owner_token,
    )
    assert resp.status == 400
    assert resp.json()["code"] == "PGRST102"


def test_ack_alert_rpc(stack, owner_token, admin_conn):
    alert_id = str(
        admin_conn.execute(
            "insert into public.alerts "
            "(site_id, code, severity, status, source, dedupe_key) "
            "values (%s, 'TEST_ACK', 'warning', 'open', 'worker', %s) "
            "returning id",
            (stack.site_id, f"test:ack:{uuid.uuid4().hex}"),
        ).fetchone()["id"]
    )
    try:
        resp = rest_rpc(stack, owner_token, "ack_alert", {"p_alert_id": alert_id})
        assert resp.status == 200, resp.text
        alert = resp.json()
        assert isinstance(alert, dict)
        assert alert["id"] == alert_id
        assert alert["status"] == "acknowledged"
        assert alert["acknowledged_by"] == stack.user_id
        assert alert["acknowledged_at"] is not None
        assert alert["resolved_at"] is None
        first_ack_at = alert["acknowledged_at"]

        # Idempotent: a second ack returns the same acknowledged row.
        again = rest_rpc(stack, owner_token, "ack_alert", {"p_alert_id": alert_id})
        assert again.status == 200
        assert again.json()["status"] == "acknowledged"
        assert again.json()["acknowledged_at"] == first_ack_at

        # Unknown alert -> FL:NOT_FOUND (400).
        missing = rest_rpc(
            stack,
            owner_token,
            "ack_alert",
            {"p_alert_id": str(uuid.uuid4())},
        )
        assert missing.status == 400
        assert "FL:NOT_FOUND" in missing.json()["message"]
        assert missing.json()["details"] == "alert_not_found"

        # Missing parameter -> 400 (not 500).
        no_param = rest_rpc(stack, owner_token, "ack_alert", {})
        assert no_param.status == 400
        assert "p_alert_id" in no_param.json()["message"]
    finally:
        admin_conn.execute(
            "delete from public.alerts where id = %s", (alert_id,)
        )


# ---------------------------------------------------------------------------
# request_command
# ---------------------------------------------------------------------------


def test_request_command_rpc(stack, owner_token, admin_conn):
    admin_conn.execute(
        "update public.devices set online = false, last_seen_at = null "
        "where id = %s",
        (stack.device_id,),
    )
    cmd_id = str(uuid.uuid4())
    body = {
        "p_cmd_id": cmd_id,
        "p_device_id": stack.device_id,
        "p_type": "run_actuator",
        "p_target": "irrigation.zone.1",
        "p_params": {"duration_s": 30},
    }
    offline = rest_rpc(stack, owner_token, "request_command", body)
    assert offline.status == 400, offline.text
    assert offline.json()["code"] == "P0001"
    assert offline.json()["message"] == "FL:DEVICE_OFFLINE"
    assert offline.json()["details"] == "device_offline_or_stale"

    # Bring the device online (fresh last_seen_at) as the worker would.
    admin_conn.execute(
        "update public.devices set online = true, last_seen_at = now() "
        "where id = %s",
        (stack.device_id,),
    )
    try:
        created = rest_rpc(stack, owner_token, "request_command", body)
        assert created.status == 200, created.text
        command = created.json()
        assert isinstance(command, dict)
        assert command["id"] == cmd_id
        assert command["site_id"] == stack.site_id
        assert command["device_id"] == stack.device_id
        assert command["type"] == "run_actuator"
        assert command["target"] == "irrigation.zone.1"
        assert command["params"] == {"duration_s": 30}
        assert command["status"] == "pending"
        assert command["reason_code"] is None
        assert command["issued_by"] == stack.user_id
        assert command["sent_at"] is None
        assert command["acked_at"] is None
        assert command["completed_at"] is None
        issued_at = datetime.fromisoformat(command["issued_at"])
        expires_at = datetime.fromisoformat(command["expires_at"])
        assert expires_at.tzinfo is not None and issued_at.tzinfo is not None
        assert expires_at - issued_at == timedelta(seconds=30)

        # Idempotent replay (same issuer + device + cmd_id).
        replay = rest_rpc(stack, owner_token, "request_command", body)
        assert replay.status == 200
        assert replay.json()["id"] == cmd_id
        assert replay.json()["status"] == "pending"

        # Visible through PostgREST with RLS, newest first.
        listed = rest_get(
            stack,
            owner_token,
            "commands",
            [
                (
                    "select",
                    "id,site_id,device_id,type,target,params,status,reason_code,"
                    "issued_by,issued_at,expires_at,sent_at,acked_at,completed_at",
                ),
                ("site_id", f"eq.{stack.site_id}"),
                ("device_id", f"eq.{stack.device_id}"),
                ("order", "issued_at.desc"),
                ("limit", "50"),
            ],
        )
        assert listed.status == 200
        rows = listed.json()
        assert rows[0]["id"] == cmd_id
        assert rows[0]["params"] == {"duration_s": 30}
        assert rows[0]["status"] == "pending"

        # Validation errors from the RPC (FL:<CODE> -> HTTP 400).
        bad_target = rest_rpc(
            stack,
            owner_token,
            "request_command",
            {
                "p_cmd_id": str(uuid.uuid4()),
                "p_device_id": stack.device_id,
                "p_type": "run_actuator",
                "p_target": "irrigation.zone.9",
                "p_params": {"duration_s": 30},
            },
        )
        assert bad_target.status == 400
        assert bad_target.json()["message"] == "FL:INVALID_PARAMS"
        assert bad_target.json()["details"] == "invalid_target"

        too_short = rest_rpc(
            stack,
            owner_token,
            "request_command",
            {
                "p_cmd_id": str(uuid.uuid4()),
                "p_device_id": stack.device_id,
                "p_type": "run_actuator",
                "p_target": "irrigation.zone.2",
                "p_params": {"duration_s": 1},
            },
        )
        assert too_short.status == 400
        assert too_short.json()["message"] == "FL:INVALID_DURATION"
        assert too_short.json()["details"] == "duration_min_5"

        too_long = rest_rpc(
            stack,
            owner_token,
            "request_command",
            {
                "p_cmd_id": str(uuid.uuid4()),
                "p_device_id": stack.device_id,
                "p_type": "run_actuator",
                "p_target": "irrigation.zone.2",
                "p_params": {"duration_s": 61},
            },
        )
        assert too_long.status == 400
        assert too_long.json()["message"] == "FL:DURATION_EXCEEDS_LIMIT"
        assert too_long.json()["details"] == "irrigation_max_60"

        mist_too_long = rest_rpc(
            stack,
            owner_token,
            "request_command",
            {
                "p_cmd_id": str(uuid.uuid4()),
                "p_device_id": stack.device_id,
                "p_type": "run_actuator",
                "p_target": "mist",
                "p_params": {"duration_s": 31},
            },
        )
        assert mist_too_long.status == 400
        assert mist_too_long.json()["message"] == "FL:DURATION_EXCEEDS_LIMIT"
        assert mist_too_long.json()["details"] == "mist_max_30"

        set_mode = rest_rpc(
            stack,
            owner_token,
            "request_command",
            {
                "p_cmd_id": str(uuid.uuid4()),
                "p_device_id": stack.device_id,
                "p_type": "set_mode",
                "p_target": None,
                "p_params": {"mode": "AUTO"},
            },
        )
        assert set_mode.status == 200, set_mode.text
        assert set_mode.json()["status"] == "pending"
        assert set_mode.json()["target"] is None
        assert set_mode.json()["params"] == {"mode": "AUTO"}

        # Missing required parameter -> 400 with a clear message, not 500.
        missing = rest_rpc(
            stack,
            owner_token,
            "request_command",
            {
                "p_cmd_id": str(uuid.uuid4()),
                "p_device_id": stack.device_id,
                "p_params": {},
            },
        )
        assert missing.status == 400
        assert "p_type" in missing.json()["message"]

        # Stale last_seen_at (> 90 s) is also DEVICE_OFFLINE.
        admin_conn.execute(
            "update public.devices set online = true, "
            "last_seen_at = now() - interval '2 minutes' where id = %s",
            (stack.device_id,),
        )
        stale = rest_rpc(
            stack,
            owner_token,
            "request_command",
            {
                "p_cmd_id": str(uuid.uuid4()),
                "p_device_id": stack.device_id,
                "p_type": "set_mode",
                "p_target": None,
                "p_params": {"mode": "AUTO"},
            },
        )
        assert stale.status == 400
        assert stale.json()["message"] == "FL:DEVICE_OFFLINE"

        # Failed RPCs did not insert rows: only the two successful commands.
        count = admin_conn.execute(
            "select count(*) as n from public.commands where site_id = %s",
            (stack.site_id,),
        ).fetchone()["n"]
        assert count == 2
    finally:
        admin_conn.execute(
            "update public.devices set online = true, last_seen_at = now() "
            "where id = %s",
            (stack.device_id,),
        )


# ---------------------------------------------------------------------------
# get_trial_summary
# ---------------------------------------------------------------------------


def test_get_trial_summary_rpc(stack, owner_token):
    resp = rest_rpc(
        stack, owner_token, "get_trial_summary", {"p_trial_id": stack.trial_id}
    )
    assert resp.status == 200, resp.text
    summary = resp.json()
    assert isinstance(summary, dict)
    assert set(summary) >= {
        "trial",
        "site_id",
        "device_id",
        "arms",
        "days",
        "delta_litres",
        "formula",
        "notes",
    }
    assert summary["site_id"] == stack.site_id
    assert summary["device_id"] == stack.device_id
    trial = summary["trial"]
    assert trial["id"] == stack.trial_id
    assert trial["name"] == "Water trial \u2014 fixed vs sensor"
    assert trial["crop"] == "Spinach (model bed)"
    assert trial["status"] == "running"
    assert trial["is_demo"] is True
    assert isinstance(trial["start_date"], str) and len(trial["start_date"]) == 10
    assert isinstance(trial["end_date"], str) and len(trial["end_date"]) == 10

    arms = summary["arms"]
    assert isinstance(arms, list) and [arm["arm"] for arm in arms] == [
        "fixed",
        "sensor",
    ]
    fixed, sensor = arms
    assert fixed["zone"] == 1 and sensor["zone"] == 2
    assert fixed["flow_lpm"] == 0.8 and sensor["flow_lpm"] == 0.8
    assert fixed["runtime_s"] == 735 and sensor["runtime_s"] == 560
    assert fixed["estimated_litres"] == pytest.approx(9.8)
    assert sensor["estimated_litres"] == pytest.approx(7.5)
    assert fixed["history_seed_s"] == 735
    assert sensor["history_seed_s"] == 560
    assert fixed["live_today_s"] == 0
    assert sensor["live_today_s"] == 0
    assert fixed["schedule"] == {
        "slots": ["06:00", "08:00", "10:00", "12:00", "14:00", "16:00", "18:00"],
        "duration_s": 15,
    }
    assert fixed["thresholds"] is None
    assert sensor["schedule"] is None
    assert sensor["thresholds"] == {"on_below_pct": 35, "off_above_pct": 55}

    delta = summary["delta_litres"]
    assert isinstance(delta, (int, float)) and not isinstance(delta, bool)
    assert delta < 0
    assert delta == pytest.approx(-2.3)
    assert delta == pytest.approx(
        round(sensor["estimated_litres"] - fixed["estimated_litres"], 1)
    )
    assert summary["formula"] == "estimated_litres = runtime_s * flow_lpm / 60"
    assert isinstance(summary["notes"], list) and len(summary["notes"]) == 2

    days = summary["days"]
    assert isinstance(days, list) and len(days) == 8
    today_kolkata = datetime.now(SITE_TZ).date()
    today_iso = today_kolkata.isoformat()
    assert days[-1]["day"] == min(trial["end_date"], today_iso)
    assert days[0]["day"] == trial["start_date"]
    for index, day in enumerate(days):
        assert set(day) == {
            "day",
            "fixed_runtime_s",
            "sensor_runtime_s",
            "fixed_litres",
            "sensor_litres",
            "fixed_source",
            "sensor_source",
        }
        if index < 7:
            assert day["fixed_runtime_s"] == 105
            assert day["fixed_litres"] == pytest.approx(1.4)
            assert day["sensor_runtime_s"] in {60, 70, 75, 80, 85, 90, 100}
            assert day["fixed_source"] == "seed"
            assert day["sensor_source"] == "seed"
        else:
            # No rows for today (no worker running in this test DB).
            assert day["fixed_runtime_s"] == 0
            assert day["sensor_runtime_s"] == 0
            assert day["fixed_litres"] == 0.0
            assert day["sensor_litres"] == 0.0
            assert day["fixed_source"] in {"seed", "simulator", "device"}
            assert day["sensor_source"] in {"seed", "simulator", "device"}

    missing = rest_rpc(
        stack, owner_token, "get_trial_summary", {"p_trial_id": str(uuid.uuid4())}
    )
    assert missing.status == 400
    assert missing.json()["message"] == "FL:NOT_FOUND"
    assert missing.json()["details"] == "trial_not_found"


# ---------------------------------------------------------------------------
# log_water_test
# ---------------------------------------------------------------------------


def test_log_water_test_rpc_alerts_and_validation(
    stack, owner_token, admin_conn
):
    # 1) In-range test resolves the seeded open pH warning, creates no alert.
    in_range = rest_rpc(
        stack,
        owner_token,
        "log_water_test",
        {
            "p_site_id": stack.site_id,
            "p_tested_at": iso_utc(),
            "p_ph": 7.2,
            "p_ammonia_ppm": 0.1,
            "p_nitrite_ppm": 0.05,
            "p_temp_c": 25.0,
            "p_notes": "e2e in range",
        },
    )
    assert in_range.status == 200, in_range.text
    result = in_range.json()
    assert isinstance(result, dict)
    test = result["test"]
    alerts = result["alerts"]
    assert alerts == []
    assert test["site_id"] == stack.site_id
    assert test["created_by"] == stack.user_id
    assert test["ph"] == 7.2
    assert test["ammonia_ppm"] == 0.1
    assert test["nitrite_ppm"] == 0.05
    assert test["temp_c"] == 25.0
    assert test["notes"] == "e2e in range"
    assert test["is_demo"] is True
    assert isinstance(test["id"], str)
    assert isinstance(test["tested_at"], str)
    assert isinstance(test["created_at"], str)

    seeded_alert = rest_get(
        stack,
        owner_token,
        "alerts",
        [
            ("select", "id,status,resolved_at,resolution_note"),
            ("id", f"eq.{stack.seeded_alert_id}"),
        ],
    )
    assert seeded_alert.status == 200
    rows = seeded_alert.json()
    assert len(rows) == 1
    assert rows[0]["status"] == "resolved"
    assert rows[0]["resolved_at"] is not None
    assert rows[0]["resolution_note"] == "new_test_logged"

    # 2) Out-of-range pH creates a warning alert; optional params omitted.
    out_of_range = rest_rpc(
        stack,
        owner_token,
        "log_water_test",
        {
            "p_site_id": stack.site_id,
            "p_tested_at": iso_utc(),
            "p_ph": 8.9,
            "p_ammonia_ppm": 0.1,
            "p_nitrite_ppm": 0.05,
        },
    )
    assert out_of_range.status == 200, out_of_range.text
    result2 = out_of_range.json()
    test2 = result2["test"]
    alerts2 = result2["alerts"]
    assert test2["temp_c"] is None
    assert test2["notes"] is None
    assert len(alerts2) == 1
    alert = alerts2[0]
    assert alert["site_id"] == stack.site_id
    assert alert["device_id"] is None
    assert alert["code"] == "WATER_PH_OUT_OF_RANGE"
    assert alert["severity"] == "warning"
    assert alert["status"] == "open"
    assert alert["source"] == "rpc"
    assert alert["dedupe_key"] == f"water:{test2['id']}:WATER_PH_OUT_OF_RANGE"
    assert alert["resolved_at"] is None
    assert alert["context"]["test_id"] == test2["id"]
    assert alert["context"]["value"] == 8.9
    assert alert["context"]["min"] == 6.5
    assert alert["context"]["max"] == 8.5

    listed = rest_get(
        stack,
        owner_token,
        "alerts",
        [("select", "id,code,status,context"), ("id", f"eq.{alert['id']}")],
    )
    assert listed.status == 200
    assert listed.json()[0]["status"] == "open"
    assert listed.json()[0]["code"] == "WATER_PH_OUT_OF_RANGE"

    # Acknowledge it, then resolve via the next test.
    acked = rest_rpc(
        stack, owner_token, "ack_alert", {"p_alert_id": alert["id"]}
    )
    assert acked.status == 200
    assert acked.json()["status"] == "acknowledged"
    assert acked.json()["acknowledged_by"] == stack.user_id

    # 3) Second in-range test resolves the (acknowledged) water alert.
    second = rest_rpc(
        stack,
        owner_token,
        "log_water_test",
        {
            "p_site_id": stack.site_id,
            "p_tested_at": iso_utc(),
            "p_ph": 7.1,
            "p_ammonia_ppm": 0.05,
            "p_nitrite_ppm": 0.02,
            "p_temp_c": 24.5,
            "p_notes": "second in range",
        },
    )
    assert second.status == 200, second.text
    result3 = second.json()
    assert result3["alerts"] == []
    resolved = rest_get(
        stack,
        owner_token,
        "alerts",
        [
            ("select", "status,resolved_at,resolution_note"),
            ("id", f"eq.{alert['id']}"),
        ],
    )
    assert resolved.status == 200
    row = resolved.json()[0]
    assert row["status"] == "resolved"
    assert row["resolved_at"] is not None
    assert row["resolution_note"] == "new_test_logged"

    # Water tests list: 6 rows newest-first, newest is the second in-range test.
    tests_list = rest_get(
        stack,
        owner_token,
        "water_tests",
        [
            ("select", "id,ph,tested_at"),
            ("site_id", f"eq.{stack.site_id}"),
            ("order", "tested_at.desc"),
            ("limit", "50"),
        ],
    )
    assert tests_list.status == 200
    rows = tests_list.json()
    assert len(rows) == 6
    assert rows[0]["id"] == result3["test"]["id"]
    assert isinstance(rows[0]["ph"], (int, float))
    tested_times = [row["tested_at"] for row in rows]
    assert tested_times == sorted(tested_times, reverse=True)

    # 4) Validation errors: FL:<CODE> at HTTP 400, nothing inserted.
    cases = [
        ({"p_ph": 15}, "FL:WATER_TEST_RANGE", "ph_out_of_range"),
        ({"p_ph": -1}, "FL:WATER_TEST_RANGE", "ph_out_of_range"),
        ({"p_ammonia_ppm": 9}, "FL:WATER_TEST_RANGE", "ammonia_out_of_range"),
        ({"p_nitrite_ppm": 6}, "FL:WATER_TEST_RANGE", "nitrite_out_of_range"),
        ({"p_temp_c": 50}, "FL:WATER_TEST_RANGE", "temp_out_of_range"),
        (
            {"p_tested_at": iso_utc(datetime.now(timezone.utc) - timedelta(days=8))},
            "FL:VALIDATION_ERROR",
            "tested_at_out_of_range",
        ),
        ({"p_notes": "x" * 501}, "FL:VALIDATION_ERROR", "notes_too_long"),
    ]
    base_payload = {
        "p_site_id": stack.site_id,
        "p_tested_at": iso_utc(),
        "p_ph": 7.2,
        "p_ammonia_ppm": 0.1,
        "p_nitrite_ppm": 0.05,
    }
    for override, expected_message, expected_detail in cases:
        payload = dict(base_payload)
        payload.update(override)
        resp = rest_rpc(stack, owner_token, "log_water_test", payload)
        assert resp.status == 400, (override, resp.text)
        body = resp.json()
        assert body["message"] == expected_message, (override, body)
        assert body["details"] == expected_detail, (override, body)
        assert body["code"] == "P0001"

    missing_param = dict(base_payload)
    missing_param.pop("p_ph")
    resp = rest_rpc(stack, owner_token, "log_water_test", missing_param)
    assert resp.status == 400
    assert "p_ph" in resp.json()["message"]

    bad_uuid = dict(base_payload)
    bad_uuid["p_site_id"] = "not-a-uuid"
    resp = rest_rpc(stack, owner_token, "log_water_test", bad_uuid)
    assert resp.status == 400
    assert resp.json()["code"] == "22P02"

    count = admin_conn.execute(
        "select count(*) as n from public.water_tests where site_id = %s",
        (stack.site_id,),
    ).fetchone()["n"]
    assert count == 6


# ---------------------------------------------------------------------------
# CORS, static hosting, realtime rejection
# ---------------------------------------------------------------------------


def test_cors_preflight_and_headers(stack):
    origin = "http://localhost:8080"
    preflight = http_request(
        stack.base_url,
        "OPTIONS",
        "/rest/v1/sites?select=id",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "apikey, authorization, content-type",
        },
    )
    assert preflight.status == 204
    assert preflight.body == b""
    assert preflight.headers["access-control-allow-origin"] == origin
    allow_methods = preflight.headers["access-control-allow-methods"]
    for method in ("GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"):
        assert method in allow_methods
    allow_headers = preflight.headers["access-control-allow-headers"].lower()
    for header in (
        "apikey",
        "authorization",
        "content-type",
        "accept",
        "accept-profile",
        "content-profile",
        "prefer",
        "x-client-info",
        "range",
        "x-upsert",
        "x-supabase-api-version",
    ):
        assert header in allow_headers, header
    assert "content-range" in preflight.headers["access-control-expose-headers"].lower()

    auth_preflight = http_request(
        stack.base_url,
        "OPTIONS",
        "/auth/v1/token?grant_type=password",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "apikey, content-type",
        },
    )
    assert auth_preflight.status == 204
    assert auth_preflight.headers["access-control-allow-origin"] == origin

    # Actual GET echoes the Origin and exposes Content-Range.
    health = http_request(
        stack.base_url, "GET", "/health", headers={"Origin": origin}
    )
    assert health.status == 200
    assert health.headers["access-control-allow-origin"] == origin
    assert "content-range" in health.headers["access-control-expose-headers"].lower()

    # OPTIONS on any path is handled (permissive).
    unknown = http_request(stack.base_url, "OPTIONS", "/anything/else")
    assert unknown.status == 204


def test_static_hosting_and_spa_fallback(stack):
    index = http_request(stack.base_url, "GET", "/")
    assert index.status == 200
    assert index.headers["content-type"].startswith("text/html")
    assert index.headers["cache-control"] == "no-cache"
    assert "farm-loop-index" in index.text

    js = http_request(stack.base_url, "GET", "/assets/app.js")
    assert js.status == 200
    assert "javascript" in js.headers["content-type"]
    assert "farm-loop" in js.text

    bootstrap = http_request(stack.base_url, "GET", "/flutter_bootstrap.js")
    assert bootstrap.status == 200
    assert "javascript" in bootstrap.headers["content-type"]
    assert bootstrap.headers["cache-control"] == "no-cache"

    wasm = http_request(stack.base_url, "GET", "/canvaskit/canvaskit.wasm")
    assert wasm.status == 200
    assert wasm.headers["content-type"] == "application/wasm"
    assert wasm.body.startswith(b"\x00asm")

    spa = http_request(stack.base_url, "GET", "/some/deep/route")
    assert spa.status == 200
    assert spa.headers["content-type"].startswith("text/html")
    assert spa.headers["cache-control"] == "no-cache"
    assert "farm-loop-index" in spa.text

    head = http_request(stack.base_url, "HEAD", "/")
    assert head.status == 200
    assert head.body == b""
    assert int(head.headers["content-length"]) == len(index.body)

    # Path traversal must not escape the static root.
    secret = stack.static_dir.parent / "outside-secret.txt"
    secret.write_text("TOP-SECRET-OUTSIDE-ROOT", encoding="utf-8")
    for attack in (
        "/..%2foutside-secret.txt",
        "/assets/..%2f..%2foutside-secret.txt",
        "/..%5coutside-secret.txt",
        "/%2e%2e/outside-secret.txt",
    ):
        resp = http_request(stack.base_url, "GET", attack)
        assert resp.status == 404, (attack, resp.status, resp.text[:120])
        assert "TOP-SECRET-OUTSIDE-ROOT" not in resp.text


def test_api_only_mode_without_static_dir(stack, owner_token):
    server = create_server(
        ServerConfig(
            host="127.0.0.1",
            port=0,
            dsn=stack.dsn,
            static_dir=None,
            jwt_secret=JWT_SECRET,
        )
    )
    port = server.server_address[1]
    thread = threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True
    )
    thread.start()
    try:
        base = f"http://127.0.0.1:{port}"
        wait_health(base)
        root = http_request(base, "GET", "/")
        assert root.status == 404
        assert root.json()["code"] == "PGRST404"
        spa = http_request(base, "GET", "/some/route")
        assert spa.status == 404
        sites = http_request(
            base,
            "GET",
            "/rest/v1/sites?select=id",
            token=owner_token,
        )
        assert sites.status == 200
        assert len(sites.json()) == 1
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_realtime_websocket_path_rejected_quickly(stack):
    started = time.monotonic()
    resp = http_request(
        stack.base_url,
        "GET",
        "/realtime/v1/websocket?apikey=local-anon-key&vsn=1.0.0",
        headers={
            "Upgrade": "websocket",
            "Connection": "Upgrade",
            "Sec-WebSocket-Key": base64.b64encode(os.urandom(16)).decode("ascii"),
            "Sec-WebSocket-Version": "13",
        },
        timeout=5.0,
    )
    elapsed = time.monotonic() - started
    assert resp.status in (400, 404, 426)
    assert resp.status != 101
    assert elapsed < 2.0, f"realtime rejection took {elapsed:.2f}s"
    body = resp.json()
    assert body["code"] == "REALTIME_DISABLED"
    assert "polling" in body["message"].lower()

    plain = http_request(stack.base_url, "GET", "/realtime/v1/websocket")
    assert plain.status == 426


# ---------------------------------------------------------------------------
# Unit tests (no database needed)
# ---------------------------------------------------------------------------


def test_jwt_hs256_unit():
    secret = "unit-test-secret"
    token = jwt_hs256.encode(
        {"sub": "u", "exp": int(time.time()) + 60, "role": "authenticated"},
        secret,
    )
    claims = jwt_hs256.decode(token, secret)
    assert claims["sub"] == "u" and claims["role"] == "authenticated"

    header_seg, payload_seg, sig_seg = token.split(".")
    assert json.loads(base64.urlsafe_b64decode(header_seg + "=="))["alg"] == "HS256"

    with pytest.raises(jwt_hs256.JwtError):
        jwt_hs256.decode(token, "other-secret")
    with pytest.raises(jwt_hs256.JwtError):
        jwt_hs256.decode(token[:-2] + ("AA" if not token.endswith("AA") else "BB"), secret)
    with pytest.raises(jwt_hs256.JwtError):
        jwt_hs256.decode("not-a-token", secret)
    with pytest.raises(jwt_hs256.JwtError):
        jwt_hs256.decode("a.b", secret)

    expired = jwt_hs256.encode({"sub": "u", "exp": int(time.time()) - 5}, secret)
    with pytest.raises(jwt_hs256.JwtError) as excinfo:
        jwt_hs256.decode(expired, secret)
    assert excinfo.value.expired is True

    no_exp = jwt_hs256.encode({"sub": "u"}, secret)
    with pytest.raises(jwt_hs256.JwtError):
        jwt_hs256.decode(no_exp, secret)

    # alg=none / other alg is rejected even if the signature segment is junk.
    header = base64.urlsafe_b64encode(
        json.dumps({"alg": "none", "typ": "JWT"}).encode()
    ).rstrip(b"=").decode()
    payload = base64.urlsafe_b64encode(
        json.dumps({"sub": "u", "exp": int(time.time()) + 60}).encode()
    ).rstrip(b"=").decode()
    with pytest.raises(jwt_hs256.JwtError):
        jwt_hs256.decode(f"{header}.{payload}.x", secret)


def test_serialize_types_unit():
    moment = datetime(2026, 11, 18, 12, 30, 15, 123456, tzinfo=timezone.utc)
    uid = uuid.UUID("07361862-2d36-505b-b596-282f17a24f27")
    value = {
        "decimal": Decimal("8.90"),
        "int_decimal": Decimal("105"),
        "uuid": uid,
        "dt": moment,
        "date": date(2026, 11, 18),
        "bytes": b"\x00\x01\xff",
        "bool": True,
        "none": None,
        "nested": [Decimal("0.8"), {"uuid": uid}],
    }
    out = to_jsonable(value)
    assert out["decimal"] == 8.9 and isinstance(out["decimal"], float)
    assert out["int_decimal"] == 105.0 and isinstance(out["int_decimal"], float)
    assert out["uuid"] == str(uid)
    assert out["dt"] == "2026-11-18T12:30:15.123456+00:00"
    assert out["date"] == "2026-11-18"
    assert base64.b64decode(out["bytes"]) == b"\x00\x01\xff"
    assert out["bool"] is True
    assert out["none"] is None
    assert out["nested"] == [0.8, {"uuid": str(uid)}]
    # Everything round-trips through stdlib json.
    json.dumps(out)


def test_postgrest_parser_units():
    assert _parse_in_list("(open,acknowledged)") == ["open", "acknowledged"]
    assert _parse_in_list('("a,b","c\\"d","e\\\\f")') == ['a,b', 'c"d', "e\\f"]
    assert _parse_in_list("()") == []
    with pytest.raises(PostgrestError):
        _parse_in_list("open,acknowledged")

    assert (
        _fix_timestamp_space("2026-11-18T00:00:00.123456 00:00")
        == "2026-11-18T00:00:00.123456+00:00"
    )
    assert (
        _fix_timestamp_space("2026-11-18T00:00:00Z") == "2026-11-18T00:00:00Z"
    )

    since = "2026-11-18T00:00:00.000Z"
    sql, params = build_select_sql(
        "alerts",
        [
            ("select", "id,status,resolved_at"),
            ("site_id", "eq.abc"),
            (
                "or",
                f"(status.in.(open,acknowledged),"
                f"and(status.eq.resolved,resolved_at.gte.{since}))",
            ),
            ("order", "opened_at.desc.nullslast,id.asc"),
            ("limit", "50"),
            ("offset", "2"),
        ],
    )
    assert sql.startswith('SELECT "id", "status", "resolved_at" FROM public."alerts"')
    assert 'WHERE "site_id" = %s AND ("status" IN (%s, %s) OR ("status" = %s AND "resolved_at" >= %s))' in sql
    assert 'ORDER BY "opened_at" DESC NULLS LAST, "id" ASC' in sql
    assert sql.endswith("LIMIT %s OFFSET %s")
    assert params == ["abc", "open", "acknowledged", "resolved", since, 50, 2]

    with pytest.raises(PostgrestError) as excinfo:
        build_select_sql("alerts", [("select", "id;drop")])
    assert excinfo.value.status == 400
    with pytest.raises(PostgrestError) as excinfo:
        build_select_sql("not_a_table", [("select", "id")])
    assert excinfo.value.status == 404 and excinfo.value.code == "PGRST205"
    with pytest.raises(PostgrestError) as excinfo:
        build_select_sql("alerts", [("status", "bogus.open")])
    assert excinfo.value.status == 400 and excinfo.value.code == "PGRST100"

    # A valid quoted `in` filter at top level and a plain eq filter.
    sql2, params2 = build_select_sql(
        "alerts",
        [("select", "id"), ("status", 'in.("open","acknowledged")'), ("id", "eq.x")],
    )
    assert '"status" IN (%s, %s)' in sql2
    assert params2 == ["open", "acknowledged", "x"]


def _fake_db_error(sqlstate, primary, detail=None):
    class _Diag:
        message_primary = primary
        message_detail = detail

    _Diag.sqlstate = sqlstate

    class _Err(psycopg.Error):
        pass

    _Err.diag = _Diag()
    return _Err(primary or "db error")


def test_translate_db_error_sqlstate_unit():
    # RAISE EXCEPTION 'FL:...' -> 400 P0001 with message + details.
    fl = translate_db_error(_fake_db_error("P0001", "FL:FORBIDDEN", "operator_role_required"))
    assert fl.status == 400
    assert fl.code == "P0001"
    assert fl.message == "FL:FORBIDDEN"
    assert fl.details == "operator_role_required"

    # SQLSTATE 42501 -> 403 with code "42501" (PostgREST shape).
    denied = translate_db_error(
        _fake_db_error("42501", "permission denied for table sites")
    )
    assert denied.status == 403
    assert denied.code == "42501"
    assert "permission denied" in denied.message

    # Client data errors -> 400 with the SQLSTATE code kept for the app mapper.
    bad_uuid = translate_db_error(
        _fake_db_error("22P02", "invalid input syntax for type uuid")
    )
    assert bad_uuid.status == 400
    assert bad_uuid.code == "22P02"
    conflict = translate_db_error(
        _fake_db_error("23505", "duplicate key value violates unique constraint")
    )
    assert conflict.status == 400 and conflict.code == "23505"

    # Unknown/internal errors -> 500 with a safe message (no internals leaked).
    internal = translate_db_error(_fake_db_error("XX000", "secret internal detail"))
    assert internal.status == 500
    assert internal.message == "Internal server error"
    assert "secret internal detail" not in json.dumps(internal.to_dict())

    generic = translate_db_error(ValueError("boom"))
    assert generic.status == 500
    assert generic.code == "PGRST000"
    assert "boom" not in json.dumps(generic.to_dict())
