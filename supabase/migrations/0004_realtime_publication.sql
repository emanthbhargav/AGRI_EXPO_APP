-- 0004_realtime_publication.sql — enable Supabase Realtime for the H0 tables
-- Source of truth: docs/05-api-data-and-firmware-contract.md §8.4, §9;
-- docs/06-24h-agent-execution-plan.md WP-02 acceptance.
--
-- Exactly four tables are added to the supabase_realtime publication:
--   device_state_latest, alerts, commands, actuator_daily.
-- (RLS SELECT policies from 0002 apply to Realtime; Realtime respects them.)
--
-- Idempotent and Supabase-compatible: creates the publication if missing and
-- skips tables already present.

do $$
declare
  v_table text;
  v_tables text[] := array[
    'device_state_latest',
    'alerts',
    'commands',
    'actuator_daily'
  ];
begin
  if not exists (
    select 1 from pg_publication where pubname = 'supabase_realtime'
  ) then
    create publication supabase_realtime;
  end if;

  foreach v_table in array v_tables loop
    if not exists (
      select 1
      from pg_publication_tables pt
      where pt.pubname = 'supabase_realtime'
        and pt.schemaname = 'public'
        and pt.tablename = v_table
    ) then
      execute format(
        'alter publication supabase_realtime add table public.%I',
        v_table
      );
    end if;
  end loop;
end $$;
