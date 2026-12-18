# AGENT-A9 Handoff - Local Supabase-compatible Backend + Demo Launcher

**Owner:** A9
**Status:** **COMPLETE** - local backend, demo launcher, tests, and real-client
smoke checks pass. No files outside the A9-owned paths were modified. Nothing
was committed to git.

## 1. Delivered paths

```text
services/local_backend/README.md
services/local_backend/pyproject.toml
services/local_backend/run.py
services/local_backend/farmloop_local_backend/__init__.py
services/local_backend/farmloop_local_backend/__main__.py
services/local_backend/farmloop_local_backend/server.py
services/local_backend/farmloop_local_backend/auth.py
services/local_backend/farmloop_local_backend/postgrest.py
services/local_backend/farmloop_local_backend/db.py
services/local_backend/farmloop_local_backend/jwt_hs256.py
services/local_backend/farmloop_local_backend/serialize.py
services/local_backend/tests/conftest.py
services/local_backend/tests/test_local_backend.py
scripts/run_local_demo.py
.env.local.example
docs/handoffs/AGENT-A9.md
```

No edits were made to `app/lib/**`, `services/worker/**`, `tools/simulator/**`,
`supabase/**`, frozen docs 00-07, other handoffs, or `.env.local`.

## 2. Protocol summary

### Backend (`farmloop_local_backend`)

Stdlib `ThreadingHTTPServer` + psycopg 3; fresh connection per request;
15 s statement timeout; commits on success and rolls back/closes on error.

* **Auth (GoTrue subset)** under `/auth/v1`:
  * `POST /token?grant_type=password` -> verifies
    `crypt(password, encrypted_password) = encrypted_password` against
    `auth.users`; issues an HS256 JWT valid ~1 year with
    `sub/aud/role/email/exp/iat/app_metadata/user_metadata/session_id`, an
    in-memory rotating refresh token, and a full user object. Response:
    `{access_token, token_type:"bearer", expires_in, expires_at,
    refresh_token, user}`.
  * `POST /token?grant_type=refresh_token` -> rotates refresh token.
  * `GET /user` -> user object (direct, not `{user: ...}`).
  * `POST /logout` -> 204, drops that user's refresh tokens.
  * Errors: `{"code": <int http status>, "error_code": "<str>", "msg": "<str>"}`
    with no `x-supabase-api-version` response header. Bad credentials -> 400
    `error_code:"invalid_credentials"`, `msg:"Invalid login credentials"`;
    unconfirmed email -> 400 `error_code:"email_not_confirmed"`,
    `msg:"Email not confirmed"`; bad JWT -> 401 `error_code:"bad_jwt"`.
    Verified against `gotrue-2.27.3` `fetch.dart`: `AuthApiException` surfaces
    `code=invalid_credentials`, `message="Invalid login credentials"`, which
    `error_mapper.dart` maps to `INVALID_CREDENTIALS`.
* **PostgREST** under `/rest/v1`:
  * `GET /rest/v1/{table}` for the 16 H0 tables only (whitelist from
    `0001_schema.sql`). Always a JSON array. Supports validated `select`,
    filters `eq/neq/gt/gte/lt/lte/in/is/like/ilike` (quoted or unquoted `in`
    lists), recursive `or=(...)` / `and=(...)` trees with nested `and(...)` /
    `or(...)`, `order=col.asc|desc[.nullsfirst|.nullslast]`, `limit`, `offset`.
    All values are psycopg parameters; column names validated by regex and
    quoted. Timestamp values where a form-decoded `+` became a space are
    repaired (`_fix_timestamp_space`).
  * `POST /rest/v1/rpc/{fn}` for only `request_command`, `ack_alert`,
    `log_water_test`, `get_trial_summary` with explicit casts
    (`::uuid`, `::timestamptz`, `::numeric`, `::jsonb`, `::text`). Composite
    returns are JSON objects; jsonb returns are parsed JSON values. Optional
    params (`p_target`, `p_temp_c`, `p_notes`) default to null; `p_params`
    defaults to `{}`; missing required params -> 400.
  * Errors: PostgREST shape `{code, message, details, hint}`. RPC
    `FL:<CODE>` -> 400 `code:"P0001"`, `message:"FL:<CODE>"`,
    `details:"<DETAIL>"`. SQLSTATE `42501` -> 403 `code:"42501"`. Data
    errors (22xxx/23xxx/undefined objects) -> 400 with SQLSTATE as code;
    unexpected -> 500 with generic message. Unknown table -> 404
    `PGRST205`; unknown RPC -> 404 `PGRST202`; direct table
    POST/PATCH/PUT/DELETE -> 405; bad JWT/missing bearer -> 401
    `PGRST301` `"JWT invalid"`.
  * Serialization: UUID -> string, datetime/date -> ISO-8601, `Decimal` ->
    JSON number (float), bool stays bool, bytes -> base64, None -> null.
* **RLS:** every table/RPC request runs inside a transaction with
  `set local role authenticated`, `set_config('request.jwt.claim.sub', <uuid>, true)`,
  `set_config('request.jwt.claim.role', 'authenticated', true)` - exactly like
  `supabase/tests/conftest.py`. Owner `postgres` is used only for the auth
  service's `auth.users` lookups and `/health`. Tests prove an authenticated
  non-member gets `[]` from all tenant tables and `FL:FORBIDDEN`/`FL:NOT_FOUND`
  from RPCs.
* **Realtime:** `/realtime/v1/**` returns HTTP 426 JSON
  `code:"REALTIME_DISABLED"` immediately with `Connection: close`. Real Dart
  client smoke showed `channelError` then `closed`, no crash, and REST reads
  continue (3 s polling fallback).
* **Static hosting:** optional `--static-dir` serves files with correct MIME
  types, `Cache-Control: no-cache` for `index.html`/`flutter_bootstrap.js`/
  `flutter_service_worker.js`/`manifest.json`, SPA fallback to `index.html` for
  unknown non-API paths, `HEAD` support, and traversal protection (decoded path
  resolved inside the static root; `..`, backslashes, `:` segments, and escapes
  -> 404). Without a static dir non-API paths return 404 JSON.
* **Health:** `GET /health` -> `200 {"ok":true,"db":true}` after a real
  `select 1`; 503 otherwise.
* **CORS:** every response echoes `Origin` (or `*`), allows
  `GET/POST/PUT/PATCH/DELETE/OPTIONS/HEAD` and the Supabase headers (`apikey,
  authorization, content-type, accept, accept-profile, content-profile, prefer,
  x-client-info, range, x-upsert, x-supabase-api-version, ...`), exposes
  `content-range, content-profile, preference-applied`; `OPTIONS` -> 204.
* **Logging:** compact access log line per request: method, path (no query
  string), status, duration. No headers, bodies, passwords, JWTs or secrets.
  Startup prints only DSN host/port/dbname and whether the JWT secret came from
  config or an ephemeral random value.

### CLI

```powershell
# from repo root
python services/local_backend/run.py --port 54321 `
  --dsn postgresql://postgres@127.0.0.1:55432/farmloop_demo `
  --static-dir app/build/web

# or from services/local_backend
python -m farmloop_local_backend --host 0.0.0.0 --port 54321 ...
```

Flags/env: `--host` (`LOCAL_BACKEND_HOST`, default `0.0.0.0`), `--port`
(`LOCAL_BACKEND_PORT`, default `54321`), `--dsn` (`LOCAL_DB_DSN`, default
`postgresql://postgres@127.0.0.1:55432/farmloop_demo`), `--static-dir`
(`LOCAL_STATIC_DIR`, optional; warns and serves API only if missing),
`--jwt-secret` (`LOCAL_JWT_SECRET`, optional; otherwise random per-process,
never logged). SIGINT/SIGTERM shut down gracefully.

## 3. `scripts/run_local_demo.py`

One command starts the full local stack on one machine:

1. **Database:** resolves target from `--dsn`/`--db`/`--admin-dsn` or
   `LOCAL_DB_DSN`/`LOCAL_DB_NAME`/`LOCAL_PG_ADMIN_DSN` in env/`.env.local`
   (CLI flags win over env file; OS env fills/overrides file). If `--reset`, or
   the DB is missing/unmigrated/unseeded, it runs
   `local_db.init_database(...)` and `scripts/seed_h0.py --local-dsn <dsn>`.
   Missing `DEMO_EMAIL`/`DEMO_PASSWORD` or a `CHANGE_ME...` password when
   seeding is required exits code 2 with a message pointing at
   `.env.local.example` (no password is hardcoded). An already-seeded DB without
   `--reset` starts without seeding and without requiring credentials, printing
   the seeded email from `auth.users`.
2. **Broker:** copies `qa/local_broker.yaml` into a temp dir with
   `bind: 127.0.0.1:<mqtt-port>` and starts `amqtt.exe`; temp dir removed on
   exit.
3. **Worker:** `python -m farmloop_worker` (cwd `services/worker`) with
   `MQTT_HOST=127.0.0.1`, `MQTT_PORT`, `MQTT_USERNAME=local-demo`,
   `MQTT_PASSWORD=local-demo-not-a-secret`, `MQTT_ALLOW_PLAINTEXT=true`,
   `DATABASE_URL=<postgresql://... URI>`, `SITE_ID`, `PYTHONIOENCODING=utf-8`
   (the launcher builds a URI; `local_db.dsn_for_db()` is libpq key/value
   format, which the worker rejects).
4. **Simulator:** `tools/simulator/farmloop_sim.py --host 127.0.0.1 --port
   <mqtt> --plaintext-localhost --site-id ... --device-id ... --mode MANUAL
   --control-port <control> --tick-ms 100` with `MQTT_USERNAME`,
   `MQTT_PASSWORD`, `MQTT_DEVICE_USERNAME`, `MQTT_DEVICE_PASSWORD`,
   `MQTT_CA_PATH` removed from its env. stdin is a pipe so the launcher can
   send `q` to publish retained offline status on shutdown.
5. **Backend:** `services/local_backend/run.py --host 0.0.0.0 --port <port>
   --dsn <dsn> [--static-dir <static>]`, with `LOCAL_JWT_SECRET` from
   env/`.env.local` or a random per-run secret.
6. **Readiness:** broker port, simulator control port, backend `/health`,
   simulator `/status`, and worker telemetry (`devices.online = true` plus a
   `device_state_latest` row) within ~30 s.
7. **Output:** PC preview `http://127.0.0.1:<port>/`, LAN URL
   `http://<lan-ip>:<port>/` (API base if no `app/build/web`), health URL,
   demo email, note to use `DEMO_PASSWORD` from `.env.local` (never printed),
   simulator control URL/keys, log dir. Children are placed in their own
   process group so Ctrl+C / Ctrl+Break (`SIGINT`/`SIGBREAK`) is handled by the
   launcher, which stops backend -> simulator (`q`) -> worker -> broker, removes
   the temp broker config, and exits 0. If a child dies, the launcher prints the
   error + log dir and exits 1.
8. **Flags:** `--db` (default `farmloop_demo` / `LOCAL_DB_NAME`),
   `--admin-dsn`, `--dsn`, `--host`, `--port` (default 54321 /
   `LOCAL_API_PORT`), `--static-dir` (default `app/build/web`), `--env-file`
   (default `.env.local`; OS env wins, file fills missing),
   `--reset`, `--no-seed`, `--mqtt-port` (default 18883 /
   `LOCAL_MQTT_PORT`), `--control-port` (default 18765 /
   `LOCAL_CONTROL_PORT`), `--log-dir` (default `qa/local_demo_logs`,
   gitignored via `*.log`), `--no-browser`.

Note: `.env.local` (gitignored) exists in the working tree with `DEMO_*` and
`LOCAL_*` keys; its values were never printed or copied into tracked files.

## 4. Verification run

All commands used `D:\python_file\python.exe` (3.14.4, psycopg 3.3.10) on
Windows; `PYTHONIOENCODING=utf-8` set.

* `python -m py_compile` on every new `.py` file -> OK.
* `python -m pytest services/local_backend/tests -q` -> **22 passed**
  (integration + unit; scratch DB created and dropped, server stopped).
  The only stderr noise is the repo-wide `pytest_asyncio` deprecation warning
  about the unset `asyncio_default_fixture_loop_scope` option, unrelated to
  this suite.
* Real Dart client smoke (temp script outside repo using
  `app/.dart_tool/package_config.json`, `SupabaseClient` from `supabase`
  2.16.6 against the backend + scratch DB):
  * bad login -> `AuthApiException code=invalid_credentials status=400
    msg=Invalid login credentials`;
  * good login -> user id/email, JWT `expiresAt` decoded from `exp` ~1 year
    ahead, `isExpired=false`, `getUser()` OK;
  * selects: sites, profiles, site_members, devices, device_configs, trials,
    commands, water_tests (numeric `ph`/`temp_c`), flow_calibrations; alerts
    with the exact app `or=(status.in.(open,acknowledged),and(status.eq.resolved,resolved_at.gte.<iso>))`
    + order/limit returned the seeded `WATER_PH_OUT_OF_RANGE` alert;
  * `get_trial_summary` -> Map with `delta_litres=-2.3`, 2 arms, 8 day rows;
  * `request_command` offline -> `PostgrestException code=P0001
    msg=FL:DEVICE_OFFLINE details=device_offline_or_stale`;
  * `log_water_test` pH 8.9 -> 1 alert, `ack_alert` -> `acknowledged`;
    in-range test -> 0 alerts and previous alert resolved;
    out-of-range pH 15 -> `FL:WATER_TEST_RANGE`;
  * realtime channel -> `channelError` with
    `... HTTP status code: 426` then `closed`; later selects still worked;
  * `signOut` OK; static `GET /` served `app/build/web/index.html` (200,
    text/html).
* Full-stack launcher smoke (`scripts/run_local_demo.py --reset --no-browser`
  on scratch DB `farmloop_demo_a9`, ports 54399/18983/18865, static
  `app/build/web`): broker, worker, simulator and backend ready; device online
  + `device_state_latest` present; login via HTTP; `request_command
  run_actuator irrigation.zone.1 5 s` went `pending` -> `completed` through
  worker/MQTT/simulator; `POST /scenario/low-rain` opened `LOW_RAIN_WATER`
  (critical) and toggling again resolved it; password never appeared in
  launcher stdout or any child log; `CTRL_BREAK_EVENT` produced a clean
  "stopping..." shutdown with exit code 0 and no leftover listeners/processes.
* Launcher edge checks: missing credentials with `--reset` -> exit 2, clear
  message pointing to `.env.local.example`, DB not created; existing seeded DB
  without `--reset`/credentials -> starts, prints seeded email, no reseed,
  exit 0 on stop.
* `python qa/check_no_secrets.py` -> No secrets found. OK.
* Scratch databases dropped; no test servers or child processes left running.

## 5. Known limitations

* No WebSocket Realtime implementation: `/realtime/v1/**` returns 426 so the
  app falls back to 3 s polling (verified with the real client).
* Refresh tokens are in-memory only; an access token is a stateless JWT valid
  ~1 year and logout does not revoke it (only refresh tokens are dropped).
* No signup/OTP/password-reset/user-update/admin/storage endpoints.
* Table API is read-only (405 on writes), only the 16 H0 tables and 4 H0 RPCs
  are exposed.
* No `Content-Range`/`count=exact` support (`maybeSingle` is client-side; plain
  selects return arrays).
* JWT secret is ephemeral per process/run unless `LOCAL_JWT_SECRET` is set in
  env/`.env.local`; logging in again is required after a backend restart
  without it.
* HTTP only (no TLS), intended for loopback/LAN demo use.
* `scripts/run_local_demo.py` redirects simulator stdout/stderr to a log file,
  so simulator keyboard hotkeys are not interactive in the launcher; use the
  simulator HTTP control API (`POST /scenario/<name>`) or run the simulator
  directly for hotkeys.

## 6. Cross-agent / orchestrator notes

* To start the final preview stack:
  `python scripts/run_local_demo.py --reset --no-browser` (or omit
  `--no-browser`). It honors the existing gitignored `.env.local` keys
  (`DEMO_EMAIL`, `DEMO_PASSWORD`, `LOCAL_DB_DSN`, `LOCAL_DB_NAME`,
  `LOCAL_API_PORT`, `LOCAL_MQTT_PORT`, `LOCAL_CONTROL_PORT`,
  `LOCAL_JWT_SECRET`); OS env wins over `.env.local`, and explicit CLI flags
  win over both. `.env.local` must never be committed.
* **`.gitignore` request (outside A9 ownership):** the root `.gitignore` has
  `.env.*` with only `!.env.example`, so `.env.local.example` is currently
  ignored (`git check-ignore -v .env.local.example` -> `.gitignore:3:.env.*`).
  Please either add `!.env.local.example` to `.gitignore` or
  `git add -f .env.local.example` when committing so the template is tracked
  (it passes `qa/check_no_secrets.py`; `.env.local` itself stays ignored and
  must never be committed).
* App builds: point `SUPABASE_URL` at `http://<PC-LAN-IP>:<port>` and supply
  any non-empty `SUPABASE_ANON_KEY` placeholder (e.g.
  `local-anon-key-not-a-secret`). The Android network security config already
  allows cleartext to `192.168.1.19`, `10.0.2.2`, `127.0.0.1`, `localhost`; if
  the PC's LAN IP changes, that XML (owned by another agent) needs updating.
* No app, worker, simulator, or migration changes are required for this
  backend. If direct table writes or Realtime WebSockets are ever needed,
  that would be new work outside H0's current RPC-only design.
