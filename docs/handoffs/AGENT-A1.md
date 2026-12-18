# Agent A1 handoff — H0 database vertical slice

Status: **COMPLETE** (local Postgres verified; cloud Supabase not available — see Unverified).

Delivered the four Supabase migrations, local-only Supabase bootstrap, local Postgres test suite, deterministic/idempotent H0 seed (cloud REST + local DSN), local DB CLI, and this handoff. No files outside `supabase/**`, `scripts/seed_h0.py`, `scripts/local_db.py`, and `docs/handoffs/AGENT-A1.md` were modified. Frozen docs, `.env.example`, `.gitignore`, and other agents' directories were not touched.

## Test result

Command (run from `D:\SIgma porject`):

```powershell
$env:PYTHONIOENCODING='utf-8'; & D:\python_file\python.exe -m pytest supabase/tests -q
```

Result: **`86 passed, 1 skipped in 38.18s`** (exit code 0). A final confirmation run after the last CLI-text tweak also returned exit code 0 with `86 passed, 1 skipped` (longer wall time because of concurrent local activity). The skipped test is the cloud seed smoke test, which skips cleanly because no real Supabase credentials are configured.

Test coverage (`supabase/tests/`):

| File | Covers |
|---|---|
| `conftest.py` | Session/function fixtures: fresh temp DB per run (`farmloop_t_<hex>` / `farmloop_seed_<hex>`, dropped after), bootstrap + migrations, `act_as(conn, uid, role)` (role switch + `request.jwt.claim.sub`), FL error assertion helper, row builders. |
| `test_migrations.py` | All 16 H0 tables exist / no H1 tables; RLS enabled on every table; Realtime publication has exactly the four tables; helpers + RPCs are `security definer`, `search_path = public, pg_temp`, exact signatures, EXECUTE only for `authenticated`; table privileges (authenticated SELECT only; anon/service_role checks); partial unique alert index behavior; required indexes; key CHECK constraints. |
| `test_rls.py` | Two-tenant matrix (owner/operator/viewer in A and B + outsider, plus org-member/non-member) across all 16 tables; cross-tenant isolation; direct INSERT/UPDATE/DELETE denied on every table; anon denied SELECT + RPC calls; RPC role/tenant checks for all four RPCs; viewer can read `get_trial_summary`. |
| `test_request_command.py` | All H0 command types/targets/params, duration bounds/types, target/param validation matrix, offline/stale (90 s boundary) checks, `cmd_id` idempotency (same issuer+device, even after terminal state/offline) and `CONFLICT` (other issuer/device), TTL = 30 s from same `now()`, livestock protection for `pause_*`. |
| `test_ack_alert.py` | `open → acknowledged` fields, owner/operator allowed, idempotent repeated ack, resolved/acknowledged unchanged, never resolves, only target alert touched, viewer/outsider/other-tenant and unknown-alert behavior. |
| `test_log_water_test.py` | Auth/tenant/role checks; required-field, `tested_at` window (−7 d … +5 min), notes ≤ 500 and numeric range validation; `is_demo` copied from site; thresholds on stored rounded values (pH 6.5–8.5, ammonia/nitrite ≤ 0.25); alert shape/dedupe/context; resolving previous active water alerts (`water:%` + 3 codes only) without touching other alerts; multi-alert creation. |
| `test_get_trial_summary.py` | Exact response shape/keys and docs/05 example totals (735 s → 9.8 L, 560 s → 7.5 L, delta −2.3 L, 8 days, today's 0/0 simulator row); live-today vs history split; mixed per-day sources and latest-row source precedence; end-date clipping / NULL end / future trial / today-only; device selection by `created_at, id`; rounding-then-delta; null `flow_lpm` branch (fresh DB with NOT NULL temporarily relaxed); auth/membership errors. |
| `test_seed_local.py` | Local CLI seed end-to-end on a fresh DB: every seeded row/field, config hash `8a8224ba` + independent canonical recomputation, login password hash via `crypt`, docs/05 trial summary as demo `authenticated` user; idempotency (no duplicate rows, stable IDs, live today rows preserved, device online/applied config not clobbered, alert restored to open); pure `build_rows` determinism + date-boundary test; `SITE_ID` override; CLI credential/placeholder/SITE_ID/DEVICE_ID guards; cloud-mode test skipped unless real credentials exist. |

## Delivered paths

- `supabase/migrations/0001_schema.sql` — 16 H0 tables with constraints/FKs/checks and indexes, including partial unique `alerts_site_dedupe_active_uidx` on `(site_id, dedupe_key) where status <> 'resolved'`, `commands(status, expires_at)`, `commands(site_id, issued_at desc)`, `water_tests(site_id, tested_at desc)`, `actuator_events(site_id, ts desc)`, flow/trial/device helper indexes.
- `supabase/migrations/0002_rls_helpers_policies.sql` — helpers `is_site_member`, `has_site_role`, `is_org_member` (security definer, `set search_path = public, pg_temp`, stable); RLS enabled on all 16 tables; SELECT policies per docs/05 §8.4; default-deny writes; revokes from `public`/`anon`/`authenticated`, table SELECT granted to `authenticated`, sequence revoked; helper EXECUTE granted to `authenticated` only.
- `supabase/migrations/0003_rpcs.sql` — H0 RPCs only (`request_command`, `ack_alert`, `log_water_test`, `get_trial_summary`), all security definer with fixed search path, EXECUTE revoked from PUBLIC/anon and granted to `authenticated`. Errors raised as `FL:<CODE>` with machine-safe DETAIL. No H1 RPCs.
- `supabase/migrations/0004_realtime_publication.sql` — idempotent DO-guarded add of exactly `device_state_latest`, `alerts`, `commands`, `actuator_daily` to `supabase_realtime` (creates publication only if missing; safe on Supabase).
- `supabase/tests/bootstrap_local.sql` — LOCAL-ONLY stand-ins (never a production migration): roles `anon`/`authenticated`/`service_role` (DO-guarded), `auth` schema + `auth.users` stub, `auth.uid()` reading `current_setting('request.jwt.claim.sub', true)::uuid`, `auth.role()`, grants/default privileges for `service_role` (bypassrls), `supabase_realtime` publication. Idempotent.
- `scripts/local_db.py` — reusable local DB CLI: `init` (create if missing + bootstrap + migrations), `reset` (drop + recreate + bootstrap + migrations), `apply` (bootstrap + migrations on an existing not-yet-migrated DB). Default admin DSN `postgresql://postgres@127.0.0.1:55432/postgres`; overrides `--admin-dsn`, `LOCAL_PG_ADMIN_DSN`, `--db`, `LOCAL_PG_DB`.
- `scripts/seed_h0.py` — deterministic, idempotent H0 seed in cloud (Supabase Admin API + PostgREST via httpx, service-role key) and local (`--local-dsn`, psycopg) modes. No hardcoded secrets; optional `--env-file` (defaults to repo `.env` if present, real env vars win).
- `supabase/tests/conftest.py` + `test_*.py` — suite described above.
- `docs/handoffs/AGENT-A1.md` — this file.

## Local DB details

- Server: local PostgreSQL 16.2 at `127.0.0.1:55432`, user `postgres`, trust auth, maintenance DB `postgres`; `pgcrypto` available. No `psql`/`pg_isready` needed (psycopg 3 only).
- Default database `farmloop` was created and migrated with `python scripts/local_db.py init --db farmloop` (bootstrap + 0001–0004 + `service_role` grants). It is **not seeded**; run the seed command below when demo data is needed. Tests create and drop their own fresh temp databases and do not touch `farmloop`.
- Commands verified:

```text
> & D:\python_file\python.exe scripts\local_db.py init --db farmloop
initialised database 'farmloop'
dsn: user=postgres dbname=farmloop host=127.0.0.1 port=55432

> & D:\python_file\python.exe scripts\local_db.py reset --db farmloop_a1_dev
reset + migrated database 'farmloop_a1_dev'
dsn: user=postgres dbname=farmloop_a1_dev host=127.0.0.1 port=55432
```

- Local DB DSN for other agents: `postgresql://postgres@127.0.0.1:55432/farmloop` (or `user=postgres dbname=farmloop host=127.0.0.1 port=55432`).
- Supabase compatibility: migrations assume roles `anon`, `authenticated`, `service_role`, schema `auth`, `auth.uid()`, `auth.role()`, `pgcrypto` (as Supabase provides). Local-only definitions live in `supabase/tests/bootstrap_local.sql`; migrations contain only safe DO-guards (publication creation/add membership).

## Seed usage

Cloud (default mode; requires real values in environment or local `.env`):

```powershell
$env:SUPABASE_URL='https://<project>.supabase.co'
$env:SUPABASE_SERVICE_ROLE_KEY='<service-role key>'
$env:DEMO_EMAIL='demo@farmloop.local'
$env:DEMO_PASSWORD='<non-placeholder password>'
& D:\python_file\python.exe scripts\seed_h0.py
```

Local Postgres mode (`--local-dsn`):

```powershell
$env:DEMO_EMAIL='demo@farmloop.local'
$env:DEMO_PASSWORD='<non-placeholder password>'
& D:\python_file\python.exe scripts\seed_h0.py --local-dsn "postgresql://postgres@127.0.0.1:55432/farmloop"
```

- Env: `DEMO_EMAIL`, `DEMO_PASSWORD` required in both modes; cloud additionally requires `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`; optional `SITE_ID` (UUID override for site id) and `DEVICE_ID` (default `fl-esp32-001`). Template placeholders (`YOUR_*`, `CHANGE_ME*`) are rejected.
- Cloud: looks up the auth user by email via Admin API (`GET /auth/v1/admin/users`), creates via `POST /auth/v1/admin/users` or updates password/`email_confirm` via `PUT /auth/v1/admin/users/{id}`, then upserts via PostgREST `on_conflict=...` + `Prefer: resolution=merge-duplicates`.
- Local: upserts `auth.users` directly with `crypt(password, gen_salt('bf'))` from pgcrypto, then the same row plan through psycopg.
- Deterministic IDs: fixed UUIDv5 namespace `SEED_NAMESPACE`; IDs for org (`org:farm-loop-demo`), site (`site:farm-loop-model-farm`, overridable), flow calibration zones 1/2, trial (`trial:water-trial-fixed-vs-sensor`), 3 water tests, seeded alert (`alert:water-test:3:WATER_PH_OUT_OF_RANGE`), and local auth user (`auth-user:<lowercased email>`). Changing the namespace changes all IDs.
- Idempotency: identity/config rows are UPSERTs on PK; `actuator_daily` seed history is scoped delete-and-reseed (`site_id + device_id + source='seed'`) then 14 deterministic rows inserted; `devices` upsert touches only static columns (`site_id`, `name`, `hardware_rev`, `source`) so worker-updated `online`/`last_seen_at`/applied config/firmware fields survive; seeded alert is upserted by deterministic id (restores open state, never duplicates); live today's `actuator_daily` rows (source simulator/device) are untouched.
- Seeded data: org `Farm Loop Demo`; site `Farm Loop Model Farm` (Asia/Kolkata, en, model, is_demo=true); demo user (profile locale en, `org_owner`, site `owner`); device `fl-esp32-001` (`Model Farm Controller`, rev B, simulator); config v1 exactly docs/05 §6.1 with canonical hash `8a8224ba` (same algorithm as `firmware/farmloop/domain/config.py`); flow calibrations zones 1 & 2 = 0.8 L/min, is_demo, measured_at = seed time − 7 d; trial `Water trial — fixed vs sensor` (`Spinach (model bed)`, start today−7, end today+7 local Asia/Kolkata, running, is_demo, fixed zone 1 with schedule slots 06:00…18:00 × 15 s, sensor zone 2 with thresholds 35/55); 7 days of seed history for fixed (105 s/day = 735 s) and sensor `[80,90,60,100,75,85,70]` = 560 s, source `seed`, no rows for today; 3 demo water tests (now−3 d 7.2/0.100/0.050/24.5, now−1 d 7.4/0.150/0.080/24.8, now−2 h 8.9/0.100/0.050/25.1 with notes `Seeded demo test - pH high warning`) plus the matching open `WATER_PH_OUT_OF_RANGE` warning alert (source `rpc`, device_id null, dedupe `water:{test_id}:WATER_PH_OUT_OF_RANGE`, context `{test_id,value:8.9,min:6.5,max:8.5}`).
- `get_trial_summary` for the seeded trial reproduces the docs/05 example exactly: fixed 735 s → 9.8 L, sensor 560 s → 7.5 L, delta −2.3 L, first day 105/80 (1.4/1.1 L, seed), today 0/0 with source `simulator`, days length 8.

## Decisions / deviations

- `profiles`: RLS SELECT own row only; no self-update policy/UPDATE grant in H0 (docs/05 marks self-update "H0 not required"). All direct DML on every table is denied for `authenticated`; writes go through the four RPCs or `service_role`.
- Helper and RPC EXECUTE is revoked from PUBLIC/anon and granted to `authenticated` only. Tables: `SELECT` only for `authenticated`; `anon` has no table/sequence/function access.
- `request_command` validation choices (mirroring docs/05 §7/§8.5):
  - null auth → `FL:FORBIDDEN`; null `p_cmd_id` → `FL:VALIDATION_ERROR`; viewer / outsider / other-tenant user → `FL:FORBIDDEN` (outsider role check happens before device lookup, so outsiders get `FL:FORBIDDEN` even for unknown device ids — no existence oracle); a site owner/operator gets `FL:NOT_FOUND` for an unknown device id.
  - Existing `cmd_id` idempotency/`FL:CONFLICT` is checked before the offline check (a replayed submit returns the original row even if the device has gone offline or the command already completed; different issuer or device → `FL:CONFLICT`).
  - Unknown type, wrong target, wrong/extra/missing params, non-object params, non-integer duration, invalid mode, null target where a target is required → `FL:INVALID_PARAMS`; duration above max → `FL:DURATION_EXCEEDS_LIMIT`; duration below min (including 0/negative integers) → `FL:INVALID_DURATION` (docs/05 §7.3 lists both `DURATION_EXCEEDS_LIMIT` and `INVALID_DURATION` for out-of-range integer durations; §8.5 names `INVALID_PARAMS`/`DURATION_EXCEEDS_LIMIT`). Null `p_params` is treated as `{}` for no-param commands.
  - Pause targets are `aerator` and `return_pump`; durations 60–600 int; `FL:LIVESTOCK_PROTECTED` when site `livestock_mode='live'` (checked after parameter validation).
  - `issued_at`/`expires_at` use one `v_now` and differ by exactly 30 s.
- `ack_alert`: null auth → `FL:FORBIDDEN`; unknown alert / outsider / other-tenant user → `FL:NOT_FOUND` (no existence leak); viewer → `FL:FORBIDDEN`; open → acknowledged with `acknowledged_at=now(), acknowledged_by=auth.uid()`; acknowledged/resolved returned unchanged; same-transaction race re-select handled; never resolves.
- `log_water_test`: null auth / outsider / other-tenant / viewer / unknown site → `FL:FORBIDDEN`; missing required field, `tested_at` outside `[now − 7 d, now + 5 min]`, notes > 500 → `FL:VALIDATION_ERROR`; numeric ranges → `FL:WATER_TEST_RANGE`; stored values rounded to column precision and thresholds evaluated on the rounded values; new test resolves prior site alerts with status `open`/`acknowledged` AND the three `WATER_*` codes AND `dedupe_key LIKE 'water:%'` (`resolved_at=now(), resolution_note='new_test_logged'`); each out-of-range parameter inserts a warning/rpc alert with `device_id=null`, `dedupe_key='water:'||test_id::text||':'||code`, context `{test_id, value, min, max}` (pH 6.5/8.5, ammonia 0/0.25, nitrite 0/0.25); returns `{"test": <row>, "alerts": [...]}` in pH→ammonia→nitrite order. `is_demo` copied from `sites.is_demo`.
- `get_trial_summary`: null auth → `FL:FORBIDDEN`; missing trial / non-member → `FL:NOT_FOUND` (viewers who are site members may read); `today = (now() AT TIME ZONE site.timezone)::date`; window end = `LEAST(COALESCE(end_date, today), today)`; days generated by integer date offset (DST-safe) for every date `start_date..end`; per-day source is the most recently updated row's source (tie: alphabetical), falling back to the site device's source (or `simulator`) for today and `seed` for earlier empty days; `estimated_litres` rounded per arm/day via numeric `round(...,1)`; `delta_litres` computed from the rounded arm litres; `device_id` is the earliest device by `(created_at, id)` or null; null-`flow_lpm` null-litres branch is defensive only (schema has `flow_lpm NOT NULL`).
- Local bootstrap adds `service_role` table/sequence grants after migrations (mirrors Supabase default privileges) and `service_role` bypassrls; migrations themselves do not create roles/auth stub (except DO-guarded publication creation).
- `SITE_ID` override with deterministic entity IDs is intended for a fresh project; on a database that already has the seeded rows, re-seeding with a different `SITE_ID` re-points the deterministic org/trial/device/water-test rows to the new site rather than creating a parallel seeded copy. (Covered by a local test that cleans up afterwards.)

## Known gaps / unverified

- **Cloud Supabase is not available in this environment.** The migrations were written for Supabase compatibility and verified on local Postgres with the local bootstrap, but have not been applied to a real Supabase project. The cloud seed path (Admin API user lookup/create/update + PostgREST upserts) is implemented but not exercised live; `test_seed_local.py::test_seed_cloud_idempotent_smoke` skips cleanly without real credentials and will run the cloud seed twice if they are provided.
- Supabase Realtime publication membership is verified structurally (exactly the four tables in `supabase_realtime`); actual Realtime websocket replication/delivery and Supabase JWT claim wiring were not tested locally (local `auth.uid()` reads `request.jwt.claim.sub` via `set_config`).
- `supabase/tests/bootstrap_local.sql` is a simplified local stand-in for Supabase Auth (no GoTrue, minimal `auth.users` columns); it is not intended for production.
- `local_db.py` defaults to port 55432 / user `postgres`; it reads `LOCAL_PG_ADMIN_DSN` and `LOCAL_PG_DB` (not `LOCAL_PG_PORT`); pass `--admin-dsn` if the server differs.
- Timing of the final full-suite confirmation run was long under concurrent local load, but the result was stable (`86 passed, 1 skipped`, exit 0).
