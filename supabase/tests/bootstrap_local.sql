-- bootstrap_local.sql — LOCAL-ONLY Supabase-compatible bootstrap for tests/dev.
-- NOT a production migration and never applied to cloud Supabase.
--
-- The production migrations assume Supabase provides: roles anon,
-- authenticated, service_role; schema auth; auth.users; auth.uid();
-- auth.role(); publication supabase_realtime. This file provides local
-- stand-ins on a plain PostgreSQL server so the real migrations can run
-- unmodified. It is idempotent and safe to re-run.
--
-- Local auth model for tests: connect as postgres, then
--   set local role authenticated;
--   select set_config('request.jwt.claim.sub', '<uuid>', true);
-- auth.uid() reads request.jwt.claim.sub (empty/unset -> NULL).

-- ---------------------------------------------------------------------------
-- Supabase-like roles
-- ---------------------------------------------------------------------------
do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'anon') then
    create role anon nologin noinherit;
  end if;
  if not exists (select 1 from pg_roles where rolname = 'authenticated') then
    create role authenticated nologin noinherit;
  end if;
  if not exists (select 1 from pg_roles where rolname = 'service_role') then
    create role service_role nologin noinherit bypassrls;
  end if;
end $$;

alter role service_role bypassrls;

-- ---------------------------------------------------------------------------
-- auth schema stub: auth.users, auth.uid(), auth.role()
-- ---------------------------------------------------------------------------
create schema if not exists auth;

grant usage on schema auth to anon, authenticated, service_role;
grant usage on schema public to anon, authenticated, service_role;

create table if not exists auth.users (
  id uuid primary key default gen_random_uuid(),
  email text unique,
  encrypted_password text,
  raw_app_meta_data jsonb not null default '{}'::jsonb,
  raw_user_meta_data jsonb not null default '{}'::jsonb,
  aud text not null default 'authenticated',
  role text not null default 'authenticated',
  email_confirmed_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create or replace function auth.uid()
returns uuid
language sql
stable
as $$
  select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid;
$$;

create or replace function auth.role()
returns text
language sql
stable
as $$
  select nullif(current_setting('request.jwt.claim.role', true), '');
$$;

grant execute on function auth.uid() to public;
grant execute on function auth.role() to public;

-- ---------------------------------------------------------------------------
-- service_role: mirrors Supabase's admin role (full DML on public objects,
-- bypasses RLS). anon/authenticated get no table DML from the migrations.
-- ---------------------------------------------------------------------------
alter default privileges in schema public
  grant all on tables to service_role;
alter default privileges in schema public
  grant all on sequences to service_role;
alter default privileges in schema auth
  grant all on tables to service_role;

grant all on table auth.users to service_role;

-- ---------------------------------------------------------------------------
-- Realtime publication (the migrations add exactly four tables to it)
-- ---------------------------------------------------------------------------
do $$
begin
  if not exists (select 1 from pg_publication where pubname = 'supabase_realtime') then
    create publication supabase_realtime;
  end if;
end $$;
