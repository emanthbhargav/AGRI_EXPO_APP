# Farm Loop H0 local backend

A stdlib-Python, Supabase-compatible local server that lets the real Flutter app
(`supabase_flutter` 2.18.5 / `gotrue` 2.27.3 / `postgrest` 2.9.2) sign in and
read/write through the **real** H0 PostgreSQL schema, RLS policies and RPCs,
while the worker/simulator/broker keep handling device traffic.

No Flask/FastAPI dependency: `http.server.ThreadingHTTPServer` + `psycopg` 3
only. See `docs/handoffs/AGENT-A9.md` for the handoff summary.

## Quick start

From the repository root:

```powershell
# Full local demo stack (DB + backend + amqtt + worker + simulator)
python scripts/run_local_demo.py --reset --no-browser

# Backend only (serves API + app/build/web if present)
python services/local_backend/run.py `
  --port 54321 `
  --dsn postgresql://postgres@127.0.0.1:55432/farmloop_demo `
  --static-dir app/build/web
```

Or as a module from `services/local_backend`:

```powershell
cd services/local_backend
python -m farmloop_local_backend --port 54321 --dsn postgresql://postgres@127.0.0.1:55432/farmloop_demo
```

Point the Flutter app at `http://<host>:54321` with any non-empty anon/publishable
key placeholder (the server ignores `apikey` and always requires a real user
JWT in `Authorization: Bearer <jwt>` for `/rest/v1/**`).

## CLI / configuration

| Flag | Env | Default |
|---|---|---|
| `--host` | `LOCAL_BACKEND_HOST` | `0.0.0.0` |
| `--port` | `LOCAL_BACKEND_PORT` | `54321` |
| `--dsn` | `LOCAL_DB_DSN` | `postgresql://postgres@127.0.0.1:55432/farmloop_demo` |
| `--static-dir` | `LOCAL_STATIC_DIR` | none (API only) |
| `--jwt-secret` | `LOCAL_JWT_SECRET` | random per-process secret |

* The JWT secret is never printed or logged. Without `LOCAL_JWT_SECRET` /
  `--jwt-secret`, tokens are invalidated when the backend restarts.
* Each request uses a fresh psycopg connection; transactions are scoped to the
  request and always committed/rolled back and closed. Statement timeout is
  15 s.
* `SIGINT`/`SIGTERM` trigger a graceful shutdown.
* If `--static-dir` does not exist the backend warns and serves the API only.

## HTTP surface

### Health

* `GET /health` -> `200 {"ok": true, "db": true}` when PostgreSQL answers
  `select 1`; `503 {"ok": false, "db": false}` otherwise.

### Auth (GoTrue subset) — `/auth/v1`

| Endpoint | Behaviour |
|---|---|
| `POST /auth/v1/token?grant_type=password` | Body `{email, password, gotrue_meta_security?}`. Verifies bcrypt hash via pgcrypto `crypt(password, encrypted_password)`. Returns `{access_token, token_type:"bearer", expires_in, expires_at, refresh_token, user}`. Access token is an HS256 JWT with `exp` ~1 year ahead. |
| `POST /auth/v1/token?grant_type=refresh_token` | Body `{refresh_token}`. Rotates the in-memory refresh token and returns a fresh session. |
| `GET /auth/v1/user` | Bearer JWT -> user object (not wrapped). |
| `POST /auth/v1/logout` | 204 (empty body); drops that user's refresh tokens. |
| `GET /auth/v1/health` | `200 {"ok": true}`. |

Errors use the GoTrue legacy shape `{"code": <http status int>, "error_code": "<string>", "msg": "<text>"}`
(no `x-supabase-api-version` response header is sent, so gotrue reads
`error_code`):

* bad email/password -> HTTP 400, `error_code: "invalid_credentials"`,
  `msg: "Invalid login credentials"` (maps to `INVALID_CREDENTIALS`);
* unconfirmed email -> HTTP 400, `error_code: "email_not_confirmed"`,
  `msg: "Email not confirmed"`;
* bad/expired/missing JWT -> HTTP 401, `error_code: "bad_jwt"`.

Not implemented (404): signup, OTP/magic link, password recovery, user update,
admin API, JWKS.

### PostgREST — `/rest/v1`

Every request requires `Authorization: Bearer <valid HS256 user JWT>`; missing
or invalid tokens return HTTP 401 `{"code":"PGRST301","message":"JWT invalid",...}`.
`apikey` is accepted and ignored.

**`GET /rest/v1/{table}`** — SELECT for the 16 H0 public tables only (`orgs`,
`profiles`, `org_members`, `sites`, `site_members`, `devices`, `device_configs`,
`device_state_latest`, `commands`, `alerts`, `water_tests`, `flow_calibrations`,
`trials`, `trial_arms`, `actuator_daily`, `actuator_events`). Always returns a
JSON array (empty -> `[]`; `maybeSingle` is handled client-side).

* `select=col1,col2` (validated identifiers; default `*`).
* Filters: `col=eq.v`, `neq`, `gt`, `gte`, `lt`, `lte`, `in.(a,b)` / `in.("a","b")`,
  `is.null|true|false`, `like`, `ilike`; logic `or=(...)` / `and=(...)` with
  nested `and(...)`/`or(...)` and `col.op.value` leaves (timestamps containing
  `.`/`:` work; a `+` offset decoded as space is restored).
* `order=col.asc|desc[.nullsfirst|.nullslast]` (comma-separated).
* `limit`, `offset`.
* All values are psycopg parameters; identifiers must match
  `^[a-z_][a-z0-9_]*$` and are quoted.
* Unknown table -> HTTP 404 `{"code":"PGRST205","message":"Table not found",...}`.
* `POST`/`PATCH`/`PUT`/`DELETE` on tables -> HTTP 405 (all writes go through RPCs).

**`POST /rest/v1/rpc/{fn}`** — only the four H0 RPCs: `request_command`,
`ack_alert`, `log_water_test`, `get_trial_summary`. JSON body keys are the
function argument names. Unknown function -> 404 `PGRST202`; missing required
parameter -> 400. Composite-return functions return one JSON object; jsonb
functions return the parsed JSON value.

* RPC `FL:<CODE>` exceptions -> HTTP 400
  `{"code":"P0001","message":"FL:<CODE>","details":"<detail>","hint":null}`.
* SQLSTATE `42501` -> HTTP 403 `{"code":"42501",...}`.
* Other data/SQLSTATE errors (22xxx, 23xxx, undefined column/function) -> 400
  with the SQLSTATE as `code`; unexpected errors -> 500 with a safe message.

### Realtime

`/realtime/v1/**` returns HTTP 426 JSON
`{"code":"REALTIME_DISABLED","message":"... polling."}` immediately (no WebSocket
implementation). Verified with the real Dart realtime client: the channel
reports `channelError`/`closed` and does not crash; the app's 3-second polling
fallback takes over.

### Static hosting

If `--static-dir` exists (e.g. `app/build/web`):

* existing files are served with MIME types for html/js/mjs/css/wasm/json/map/
  png/jpg/svg/ico/ttf/otf/woff/woff2/txt/xml/webmanifest; `index.html`,
  `flutter_bootstrap.js`, `flutter_service_worker.js`, `manifest.json` are sent
  `Cache-Control: no-cache`, other assets `public, max-age=3600`;
* `/` and unknown non-API GET/HEAD paths fall back to `index.html` (SPA);
* paths are URL-decoded and resolved inside the static root; `..`, backslashes,
  drive/colon segments and symlink escapes are rejected with 404;
* `HEAD` works; without a static dir, non-API paths return 404 JSON.

### CORS

All responses include `Access-Control-Allow-Origin` (echoed `Origin` or `*`),
`Access-Control-Allow-Methods: GET, POST, PUT, PATCH, DELETE, OPTIONS, HEAD`,
`Access-Control-Allow-Headers` covering `apikey, authorization, content-type,
accept, accept-profile, content-profile, prefer, x-client-info, range, x-upsert,
x-supabase-api-version, ...`, and `Access-Control-Expose-Headers:
content-range, content-profile, preference-applied`. `OPTIONS` on any path
returns 204 with no body.

## Security model

* App data requests never run as the `postgres` owner. Each runs in a
  transaction with:

  ```sql
  set local role authenticated;
  select set_config('request.jwt.claim.sub', <uuid>, true);
  select set_config('request.jwt.claim.role', 'authenticated', true);
  ```

  which mirrors `supabase/tests/conftest.py` and `supabase/tests/bootstrap_local.sql`.
  RLS policies and RPC grants from the production migrations therefore apply
  for real; an authenticated user with no membership gets `[]` from every
  tenant table and `FL:FORBIDDEN` / `FL:NOT_FOUND` from RPCs (covered by tests).
* The owner connection is only used by the auth service to read `auth.users`
  and verify bcrypt hashes, and by `/health` for `select 1`.
* Logging: one access line per request with method, path (no query string),
  status and duration. Headers, bodies, passwords, JWTs, refresh tokens and the
  JWT secret are never logged. Startup prints only host/port/db of the DSN.

## Tests

```powershell
python -m pytest services/local_backend/tests -q
```

The integration tests create a scratch database (admin DSN defaults to
`postgresql://postgres@127.0.0.1:55432/postgres`; override with
`TEST_DATABASE_URL` or `LOCAL_PG_ADMIN_DSN`), apply
`supabase/tests/bootstrap_local.sql` + all migrations, seed with
`scripts/seed_h0.py --local-dsn`, start the server on an ephemeral port, and
exercise auth, RLS isolation, all four RPCs, the alerts `or` filter, CORS,
static hosting/SPA fallback/traversal, realtime rejection and error shapes with
stdlib HTTP calls. They drop the scratch DB and stop the server afterwards. If
PostgreSQL is unreachable they skip cleanly. Unit tests cover JWT, serialization,
filter parsing/building and SQLSTATE translation.

## Known limitations

* No WebSocket realtime (app uses 3 s polling).
* Refresh tokens are in-memory only (lost on process restart); access tokens are
  stateless JWTs valid ~1 year and are not revoked by logout.
* No signup, OTP, password reset, user update, admin API or storage endpoints.
* Read-only table API: no direct inserts/updates/deletes (by design, H0).
* Only the four H0 RPCs and the H0 table whitelist are exposed.
* No `Content-Range` count support / `Prefer: count=exact`; `maybeSingle` and
  plain selects are what the app uses.
* HTTP only (no TLS); intended for loopback/LAN demo use.
