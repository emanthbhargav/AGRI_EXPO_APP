-- 0001_schema.sql — Farm Loop H0 schema (contract schema 1)
-- Source of truth: docs/05-api-data-and-firmware-contract.md §2, §8.2, §8.3.
--
-- H0 tables only. H1/H2 tables (sensor_readings, trial_observations,
-- maintenance_tasks, maintenance_logs, calibration_records, audit_logs,
-- push_tokens, water_quality_targets, device_claim_codes, firmware_releases,
-- subscriptions) are intentionally absent.
--
-- Supabase-compatible: assumes auth.users exists (Supabase-managed; local
-- tests/scripts bootstrap a stub in supabase/tests/bootstrap_local.sql).

create extension if not exists pgcrypto;

-- ---------------------------------------------------------------------------
-- Tenancy: orgs, profiles, org_members, sites, site_members
-- ---------------------------------------------------------------------------

create table public.orgs (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  plan text not null default 'free',
  created_at timestamptz not null default now()
);

create table public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  full_name text,
  locale text not null default 'en',
  created_at timestamptz not null default now()
);

create table public.org_members (
  org_id uuid not null references public.orgs (id) on delete cascade,
  user_id uuid not null references auth.users (id) on delete cascade,
  role text not null check (role in ('org_owner', 'org_admin', 'member')),
  created_at timestamptz not null default now(),
  primary key (org_id, user_id)
);

create table public.sites (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references public.orgs (id) on delete cascade,
  name text not null,
  timezone text not null default 'Asia/Kolkata',
  locale_default text not null default 'en' check (locale_default in ('en', 'hi', 'te')),
  livestock_mode text not null default 'model' check (livestock_mode in ('model', 'live')),
  is_demo boolean not null default true,
  created_at timestamptz not null default now()
);

create table public.site_members (
  site_id uuid not null references public.sites (id) on delete cascade,
  user_id uuid not null references auth.users (id) on delete cascade,
  role text not null check (role in ('owner', 'operator', 'viewer')),
  created_at timestamptz not null default now(),
  primary key (site_id, user_id)
);

-- ---------------------------------------------------------------------------
-- Devices and configuration
-- ---------------------------------------------------------------------------

create table public.devices (
  id text primary key check (id ~ '^[a-z0-9-]{3,32}$'),
  site_id uuid not null references public.sites (id) on delete cascade,
  name text not null,
  hardware_rev text not null default 'B',
  source text not null default 'simulator' check (source in ('device', 'simulator')),
  online boolean not null default false,
  last_seen_at timestamptz,
  firmware_version text,
  config_applied_version int,
  config_applied_hash text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index devices_site_id_idx on public.devices (site_id);

create table public.device_configs (
  device_id text primary key references public.devices (id) on delete cascade,
  site_id uuid not null references public.sites (id) on delete cascade,
  config_version int not null default 1,
  config jsonb not null,
  config_hash text not null,
  updated_by uuid references auth.users (id) on delete set null,
  updated_at timestamptz not null default now()
);

create index device_configs_site_id_idx on public.device_configs (site_id);

create table public.device_state_latest (
  device_id text primary key references public.devices (id) on delete cascade,
  site_id uuid not null references public.sites (id) on delete cascade,
  boot_id text,
  seq bigint,
  device_ts timestamptz,
  received_at timestamptz not null default now(),
  source text not null check (source in ('device', 'simulator')),
  state jsonb not null
);

create index device_state_latest_site_id_idx on public.device_state_latest (site_id);

-- ---------------------------------------------------------------------------
-- Commands
-- ---------------------------------------------------------------------------

create table public.commands (
  id uuid primary key default gen_random_uuid(),
  site_id uuid not null references public.sites (id) on delete cascade,
  device_id text not null references public.devices (id) on delete cascade,
  type text not null,
  target text,
  params jsonb not null default '{}'::jsonb,
  status text not null default 'pending'
    check (status in ('pending', 'sent', 'accepted', 'completed', 'rejected', 'failed', 'expired')),
  reason_code text,
  issued_by uuid not null references auth.users (id),
  issued_at timestamptz not null default now(),
  expires_at timestamptz not null,
  sent_at timestamptz,
  acked_at timestamptz,
  completed_at timestamptz
);

create index commands_status_expires_idx on public.commands (status, expires_at);
create index commands_site_issued_idx on public.commands (site_id, issued_at desc);
create index commands_device_idx on public.commands (device_id, issued_at desc);

-- ---------------------------------------------------------------------------
-- Alerts
-- ---------------------------------------------------------------------------

create table public.alerts (
  id uuid primary key default gen_random_uuid(),
  site_id uuid not null references public.sites (id) on delete cascade,
  device_id text references public.devices (id) on delete set null,
  code text not null,
  severity text not null check (severity in ('critical', 'warning', 'info')),
  status text not null default 'open' check (status in ('open', 'acknowledged', 'resolved')),
  source text not null check (source in ('device', 'simulator', 'worker', 'rpc')),
  dedupe_key text not null,
  opened_at timestamptz not null default now(),
  last_seen_at timestamptz not null default now(),
  acknowledged_at timestamptz,
  acknowledged_by uuid references auth.users (id) on delete set null,
  resolved_at timestamptz,
  resolution_note text,
  context jsonb not null default '{}'::jsonb
);

-- At most one non-resolved alert per (site_id, dedupe_key).
create unique index alerts_site_dedupe_active_uidx
  on public.alerts (site_id, dedupe_key)
  where status <> 'resolved';

create index alerts_site_opened_idx on public.alerts (site_id, opened_at desc);
create index alerts_device_idx on public.alerts (device_id);

-- ---------------------------------------------------------------------------
-- Water tests and flow calibrations
-- ---------------------------------------------------------------------------

create table public.water_tests (
  id uuid primary key default gen_random_uuid(),
  site_id uuid not null references public.sites (id) on delete cascade,
  tested_at timestamptz not null,
  ph numeric(4, 2) not null check (ph between 0 and 14),
  ammonia_ppm numeric(6, 3) not null check (ammonia_ppm between 0 and 8),
  nitrite_ppm numeric(6, 3) not null check (nitrite_ppm between 0 and 5),
  temp_c numeric(4, 1) check (temp_c between 0 and 45),
  notes text check (char_length(notes) <= 500),
  is_demo boolean not null default false,
  created_by uuid not null references auth.users (id),
  created_at timestamptz not null default now()
);

create index water_tests_site_tested_idx on public.water_tests (site_id, tested_at desc);

create table public.flow_calibrations (
  id uuid primary key default gen_random_uuid(),
  site_id uuid not null references public.sites (id) on delete cascade,
  zone int not null check (zone between 1 and 4),
  l_per_min numeric(6, 3) not null check (l_per_min > 0 and l_per_min <= 20),
  measured_at timestamptz not null,
  measured_by uuid references auth.users (id) on delete set null,
  note text,
  is_demo boolean not null default false
);

create index flow_calibrations_site_zone_idx
  on public.flow_calibrations (site_id, zone, measured_at desc);

-- ---------------------------------------------------------------------------
-- Trials
-- ---------------------------------------------------------------------------

create table public.trials (
  id uuid primary key default gen_random_uuid(),
  site_id uuid not null references public.sites (id) on delete cascade,
  name text not null,
  crop text,
  start_date date not null,
  end_date date check (end_date is null or end_date >= start_date),
  status text not null default 'running' check (status in ('draft', 'running', 'completed')),
  is_demo boolean not null default false,
  created_by uuid references auth.users (id) on delete set null,
  created_at timestamptz not null default now()
);

create index trials_site_idx on public.trials (site_id);

create table public.trial_arms (
  trial_id uuid not null references public.trials (id) on delete cascade,
  arm text not null check (arm in ('fixed', 'sensor')),
  zone int not null check (zone between 1 and 4),
  flow_lpm numeric(6, 3) not null check (flow_lpm > 0),
  schedule jsonb,
  thresholds jsonb,
  primary key (trial_id, arm)
);

-- ---------------------------------------------------------------------------
-- Runtime history and events
-- ---------------------------------------------------------------------------

create table public.actuator_daily (
  site_id uuid not null references public.sites (id) on delete cascade,
  device_id text not null references public.devices (id) on delete cascade,
  day date not null,
  actuator text not null,
  runtime_s int not null default 0 check (runtime_s >= 0),
  source text not null default 'simulator' check (source in ('device', 'simulator', 'seed')),
  updated_at timestamptz not null default now(),
  primary key (site_id, device_id, day, actuator)
);

create index actuator_daily_site_day_idx on public.actuator_daily (site_id, day);

create table public.actuator_events (
  id bigserial primary key,
  event_id text not null unique,
  site_id uuid not null references public.sites (id) on delete cascade,
  device_id text not null references public.devices (id) on delete cascade,
  ts timestamptz not null,
  actuator text not null,
  action text not null check (action in ('started', 'stopped', 'completed')),
  reason_code text,
  source text,
  cmd_id uuid,
  runtime_s int,
  data jsonb not null default '{}'::jsonb
);

create index actuator_events_site_ts_idx on public.actuator_events (site_id, ts desc);
