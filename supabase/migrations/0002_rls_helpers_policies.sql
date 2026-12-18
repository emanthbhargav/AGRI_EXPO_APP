-- 0002_rls_helpers_policies.sql — RLS helpers, policies, and privileges
-- Source of truth: docs/05-api-data-and-firmware-contract.md §2, §8.4.
--
-- Model:
--   * RLS is enabled on every public table (default deny).
--   * Authenticated users may only SELECT rows of sites/orgs they belong to.
--   * There are NO insert/update/delete policies for anon or authenticated on
--     domain tables; all writes go through security definer RPCs (0003) or the
--     service role (worker/seed). Table DML privileges are revoked as well.
--   * anon has no domain table or RPC access at all.
--
-- Supabase-compatible: assumes roles anon, authenticated, service_role and
-- auth.uid() exist (Supabase provides them; local tests bootstrap them).

-- ---------------------------------------------------------------------------
-- Helper functions (security definer so policy evaluation cannot recurse
-- through the RLS policies on org_members / site_members)
-- ---------------------------------------------------------------------------

create or replace function public.is_site_member(p_site uuid)
returns boolean
language sql
stable
security definer
set search_path = public, pg_temp
as $$
  select exists (
    select 1
    from public.site_members sm
    where sm.site_id = p_site
      and sm.user_id = auth.uid()
  );
$$;

create or replace function public.has_site_role(p_site uuid, p_roles text[])
returns boolean
language sql
stable
security definer
set search_path = public, pg_temp
as $$
  select exists (
    select 1
    from public.site_members sm
    where sm.site_id = p_site
      and sm.user_id = auth.uid()
      and sm.role = any (coalesce(p_roles, array[]::text[]))
  );
$$;

create or replace function public.is_org_member(p_org uuid)
returns boolean
language sql
stable
security definer
set search_path = public, pg_temp
as $$
  select exists (
    select 1
    from public.org_members om
    where om.org_id = p_org
      and om.user_id = auth.uid()
  );
$$;

revoke all on function public.is_site_member(uuid) from public, anon;
revoke all on function public.has_site_role(uuid, text[]) from public, anon;
revoke all on function public.is_org_member(uuid) from public, anon;

grant execute on function public.is_site_member(uuid) to authenticated;
grant execute on function public.has_site_role(uuid, text[]) to authenticated;
grant execute on function public.is_org_member(uuid) to authenticated;

-- ---------------------------------------------------------------------------
-- Enable RLS on every table (default deny)
-- ---------------------------------------------------------------------------

alter table public.orgs enable row level security;
alter table public.profiles enable row level security;
alter table public.org_members enable row level security;
alter table public.sites enable row level security;
alter table public.site_members enable row level security;
alter table public.devices enable row level security;
alter table public.device_configs enable row level security;
alter table public.device_state_latest enable row level security;
alter table public.commands enable row level security;
alter table public.alerts enable row level security;
alter table public.water_tests enable row level security;
alter table public.flow_calibrations enable row level security;
alter table public.trials enable row level security;
alter table public.trial_arms enable row level security;
alter table public.actuator_daily enable row level security;
alter table public.actuator_events enable row level security;

-- ---------------------------------------------------------------------------
-- SELECT policies (authenticated only; no write policies exist)
-- ---------------------------------------------------------------------------

create policy orgs_select_member on public.orgs
  for select to authenticated
  using (public.is_org_member(id));

create policy org_members_select_member on public.org_members
  for select to authenticated
  using (public.is_org_member(org_id));

-- Own profile row only. Profile self-update is not required in H0 and is
-- intentionally not granted.
create policy profiles_select_own on public.profiles
  for select to authenticated
  using (id = auth.uid());

create policy sites_select_member on public.sites
  for select to authenticated
  using (public.is_site_member(id));

create policy site_members_select_member on public.site_members
  for select to authenticated
  using (public.is_site_member(site_id));

create policy devices_select_member on public.devices
  for select to authenticated
  using (public.is_site_member(site_id));

create policy device_configs_select_member on public.device_configs
  for select to authenticated
  using (public.is_site_member(site_id));

create policy device_state_latest_select_member on public.device_state_latest
  for select to authenticated
  using (public.is_site_member(site_id));

create policy commands_select_member on public.commands
  for select to authenticated
  using (public.is_site_member(site_id));

create policy alerts_select_member on public.alerts
  for select to authenticated
  using (public.is_site_member(site_id));

create policy water_tests_select_member on public.water_tests
  for select to authenticated
  using (public.is_site_member(site_id));

create policy flow_calibrations_select_member on public.flow_calibrations
  for select to authenticated
  using (public.is_site_member(site_id));

create policy trials_select_member on public.trials
  for select to authenticated
  using (public.is_site_member(site_id));

create policy trial_arms_select_member on public.trial_arms
  for select to authenticated
  using (
    exists (
      select 1
      from public.trials t
      where t.id = trial_arms.trial_id
        and public.is_site_member(t.site_id)
    )
  );

create policy actuator_daily_select_member on public.actuator_daily
  for select to authenticated
  using (public.is_site_member(site_id));

create policy actuator_events_select_member on public.actuator_events
  for select to authenticated
  using (public.is_site_member(site_id));

-- ---------------------------------------------------------------------------
-- Table privileges: revoke DML from anon/authenticated, grant SELECT to
-- authenticated only. Writes are service_role / security definer RPCs only.
-- ---------------------------------------------------------------------------

revoke all on table
  public.orgs,
  public.profiles,
  public.org_members,
  public.sites,
  public.site_members,
  public.devices,
  public.device_configs,
  public.device_state_latest,
  public.commands,
  public.alerts,
  public.water_tests,
  public.flow_calibrations,
  public.trials,
  public.trial_arms,
  public.actuator_daily,
  public.actuator_events
from anon, authenticated;

grant select on table
  public.orgs,
  public.profiles,
  public.org_members,
  public.sites,
  public.site_members,
  public.devices,
  public.device_configs,
  public.device_state_latest,
  public.commands,
  public.alerts,
  public.water_tests,
  public.flow_calibrations,
  public.trials,
  public.trial_arms,
  public.actuator_daily,
  public.actuator_events
to authenticated;

revoke all on sequence public.actuator_events_id_seq from anon, authenticated;
