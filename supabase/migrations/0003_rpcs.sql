-- 0003_rpcs.sql — Farm Loop H0 RPCs
-- Source of truth: docs/05-api-data-and-firmware-contract.md §7, §8.5, §12.
--
-- All RPCs are security definer with `set search_path = public, pg_temp`,
-- granted to `authenticated` only (EXECUTE revoked from PUBLIC and anon).
-- Errors are raised as `FL:<CODE>` with a machine-safe DETAIL.
--
-- H0 RPCs: request_command, ack_alert, log_water_test, get_trial_summary.
-- H1 RPCs (update_device_config, create_trial, record_observation, ...) are
-- intentionally not built.

-- ===========================================================================
-- request_command(p_cmd_id, p_device_id, p_type, p_target, p_params)
-- ===========================================================================
create or replace function public.request_command(
  p_cmd_id uuid,
  p_device_id text,
  p_type text,
  p_target text,
  p_params jsonb
)
returns public.commands
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_uid uuid := auth.uid();
  v_device public.devices%rowtype;
  v_site public.sites%rowtype;
  v_existing public.commands%rowtype;
  v_cmd public.commands%rowtype;
  v_params jsonb;
  v_duration_raw jsonb;
  v_duration_num numeric;
  v_duration int;
  v_mode text;
  v_now timestamptz := now();
begin
  if v_uid is null then
    raise exception 'FL:FORBIDDEN' using detail = 'unauthenticated';
  end if;

  if p_cmd_id is null then
    raise exception 'FL:VALIDATION_ERROR' using detail = 'cmd_id_required';
  end if;

  -- The caller must be owner/operator somewhere. Checking this before the
  -- device lookup means an outsider gets the same FORBIDDEN error whether or
  -- not the device id exists (no existence oracle).
  if not exists (
    select 1
    from public.site_members sm
    where sm.user_id = v_uid
      and sm.role in ('owner', 'operator')
  ) then
    raise exception 'FL:FORBIDDEN' using detail = 'operator_role_required';
  end if;

  select * into v_device
  from public.devices d
  where d.id = p_device_id;

  if not found then
    raise exception 'FL:NOT_FOUND' using detail = 'device_not_found';
  end if;

  if not public.has_site_role(v_device.site_id, array['owner', 'operator']) then
    raise exception 'FL:FORBIDDEN' using detail = 'operator_role_required';
  end if;

  -- Idempotent replay: same issuer + same device returns the existing row.
  select * into v_existing
  from public.commands c
  where c.id = p_cmd_id;

  if found then
    if v_existing.issued_by = v_uid and v_existing.device_id = v_device.id then
      return v_existing;
    end if;
    raise exception 'FL:CONFLICT' using detail = 'cmd_id_already_used';
  end if;

  -- Device must be online AND fresh (<= 90 s since last state/status).
  if not coalesce(v_device.online, false)
     or v_device.last_seen_at is null
     or v_device.last_seen_at <= v_now - interval '90 seconds' then
    raise exception 'FL:DEVICE_OFFLINE' using detail = 'device_offline_or_stale';
  end if;

  select * into v_site
  from public.sites s
  where s.id = v_device.site_id;

  -- -------------------------------------------------------------------------
  -- Validation mirrors contract §7.2 (H0 commands only).
  -- -------------------------------------------------------------------------
  v_params := coalesce(p_params, '{}'::jsonb);
  if jsonb_typeof(v_params) <> 'object' then
    raise exception 'FL:INVALID_PARAMS' using detail = 'params_must_be_object';
  end if;

  if p_type is null or p_type not in (
    'set_mode',
    'run_actuator',
    'stop_actuator',
    'stop_irrigation',
    'enter_maintenance',
    'exit_maintenance',
    'pause_aerator',
    'pause_return_pump'
  ) then
    raise exception 'FL:INVALID_PARAMS' using detail = 'unknown_command_type';
  end if;

  if p_type = 'set_mode' then
    if p_target is not null then
      raise exception 'FL:INVALID_PARAMS' using detail = 'target_must_be_null';
    end if;
    if (select count(*) from jsonb_object_keys(v_params)) <> 1
       or not (v_params ? 'mode')
       or jsonb_typeof(v_params -> 'mode') <> 'string' then
      raise exception 'FL:INVALID_PARAMS' using detail = 'invalid_mode_params';
    end if;
    v_mode := v_params ->> 'mode';
    if v_mode not in ('AUTO', 'MANUAL', 'MAINTENANCE') then
      raise exception 'FL:INVALID_PARAMS' using detail = 'invalid_mode_value';
    end if;

  elsif p_type = 'run_actuator' then
    if p_target is null or p_target not in (
      'irrigation.zone.1', 'irrigation.zone.2', 'irrigation.zone.3',
      'irrigation.zone.4', 'mist'
    ) then
      raise exception 'FL:INVALID_PARAMS' using detail = 'invalid_target';
    end if;
    if (select count(*) from jsonb_object_keys(v_params)) <> 1
       or not (v_params ? 'duration_s') then
      raise exception 'FL:INVALID_PARAMS' using detail = 'invalid_duration_params';
    end if;
    v_duration_raw := v_params -> 'duration_s';
    if jsonb_typeof(v_duration_raw) <> 'number'
       or (v_duration_raw #>> '{}') !~ '^-?[0-9]+$' then
      raise exception 'FL:INVALID_PARAMS' using detail = 'duration_must_be_integer';
    end if;
    v_duration_num := (v_duration_raw #>> '{}')::numeric;
    if p_target = 'mist' then
      if v_duration_num > 30 then
        raise exception 'FL:DURATION_EXCEEDS_LIMIT' using detail = 'mist_max_30';
      end if;
    else
      if v_duration_num > 60 then
        raise exception 'FL:DURATION_EXCEEDS_LIMIT' using detail = 'irrigation_max_60';
      end if;
    end if;
    if v_duration_num < 5 then
      raise exception 'FL:INVALID_DURATION' using detail = 'duration_min_5';
    end if;
    v_duration := v_duration_num::int;

  elsif p_type = 'stop_actuator' then
    if p_target is null or p_target not in (
      'irrigation.zone.1', 'irrigation.zone.2', 'irrigation.zone.3',
      'irrigation.zone.4', 'mist'
    ) then
      raise exception 'FL:INVALID_PARAMS' using detail = 'invalid_target';
    end if;
    if v_params <> '{}'::jsonb then
      raise exception 'FL:INVALID_PARAMS' using detail = 'params_must_be_empty';
    end if;

  elsif p_type = 'stop_irrigation' then
    if p_target is not null then
      raise exception 'FL:INVALID_PARAMS' using detail = 'target_must_be_null';
    end if;
    if v_params <> '{}'::jsonb then
      raise exception 'FL:INVALID_PARAMS' using detail = 'params_must_be_empty';
    end if;

  elsif p_type in ('enter_maintenance', 'exit_maintenance') then
    if p_target is not null then
      raise exception 'FL:INVALID_PARAMS' using detail = 'target_must_be_null';
    end if;
    if v_params <> '{}'::jsonb then
      raise exception 'FL:INVALID_PARAMS' using detail = 'params_must_be_empty';
    end if;

  else
    -- pause_aerator (target aerator) / pause_return_pump (target return_pump)
    if p_type = 'pause_aerator' and p_target is distinct from 'aerator' then
      raise exception 'FL:INVALID_PARAMS' using detail = 'invalid_target';
    end if;
    if p_type = 'pause_return_pump' and p_target is distinct from 'return_pump' then
      raise exception 'FL:INVALID_PARAMS' using detail = 'invalid_target';
    end if;
    if (select count(*) from jsonb_object_keys(v_params)) <> 1
       or not (v_params ? 'duration_s') then
      raise exception 'FL:INVALID_PARAMS' using detail = 'invalid_duration_params';
    end if;
    v_duration_raw := v_params -> 'duration_s';
    if jsonb_typeof(v_duration_raw) <> 'number'
       or (v_duration_raw #>> '{}') !~ '^-?[0-9]+$' then
      raise exception 'FL:INVALID_PARAMS' using detail = 'duration_must_be_integer';
    end if;
    v_duration_num := (v_duration_raw #>> '{}')::numeric;
    if v_duration_num > 600 then
      raise exception 'FL:DURATION_EXCEEDS_LIMIT' using detail = 'pause_max_600';
    end if;
    if v_duration_num < 60 then
      raise exception 'FL:INVALID_DURATION' using detail = 'pause_min_60';
    end if;
    v_duration := v_duration_num::int;
    if v_site.livestock_mode = 'live' then
      raise exception 'FL:LIVESTOCK_PROTECTED' using detail = 'livestock_mode_live';
    end if;
  end if;

  -- Insert pending command; expires_at = issued_at + 30 s (same v_now).
  begin
    insert into public.commands (
      id, site_id, device_id, type, target, params, status, issued_by,
      issued_at, expires_at
    )
    values (
      p_cmd_id, v_device.site_id, v_device.id, p_type, p_target, v_params,
      'pending', v_uid, v_now, v_now + interval '30 seconds'
    )
    returning * into v_cmd;
  exception when unique_violation then
    -- Concurrent duplicate submit with the same cmd_id.
    select * into v_existing
    from public.commands c
    where c.id = p_cmd_id;
    if v_existing.issued_by = v_uid and v_existing.device_id = v_device.id then
      return v_existing;
    end if;
    raise exception 'FL:CONFLICT' using detail = 'cmd_id_already_used';
  end;

  return v_cmd;
end;
$$;

revoke all on function public.request_command(uuid, text, text, text, jsonb) from public, anon;
grant execute on function public.request_command(uuid, text, text, text, jsonb) to authenticated;

-- ===========================================================================
-- ack_alert(p_alert_id) — open -> acknowledged (idempotent, never resolves)
-- ===========================================================================
create or replace function public.ack_alert(p_alert_id uuid)
returns public.alerts
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_uid uuid := auth.uid();
  v_alert public.alerts%rowtype;
  v_role text;
begin
  if v_uid is null then
    raise exception 'FL:FORBIDDEN' using detail = 'unauthenticated';
  end if;

  select * into v_alert
  from public.alerts a
  where a.id = p_alert_id;

  if not found then
    raise exception 'FL:NOT_FOUND' using detail = 'alert_not_found';
  end if;

  select sm.role into v_role
  from public.site_members sm
  where sm.site_id = v_alert.site_id
    and sm.user_id = v_uid;

  -- Non-members (outsiders) get NOT_FOUND so the error does not reveal that
  -- an alert with this id exists in another tenant.
  if v_role is null then
    raise exception 'FL:NOT_FOUND' using detail = 'alert_not_found';
  end if;

  if v_role not in ('owner', 'operator') then
    raise exception 'FL:FORBIDDEN' using detail = 'operator_role_required';
  end if;

  if v_alert.status = 'open' then
    update public.alerts a
       set status = 'acknowledged',
           acknowledged_at = now(),
           acknowledged_by = v_uid
     where a.id = v_alert.id
       and a.status = 'open'
    returning * into v_alert;

    if not found then
      -- Concurrent acknowledge; return the current row unchanged.
      select * into v_alert from public.alerts a where a.id = p_alert_id;
    end if;
  end if;

  -- acknowledged / resolved rows are returned unchanged. Never resolves.
  return v_alert;
end;
$$;

revoke all on function public.ack_alert(uuid) from public, anon;
grant execute on function public.ack_alert(uuid) to authenticated;

-- ===========================================================================
-- log_water_test(p_site_id, p_tested_at, p_ph, p_ammonia_ppm, p_nitrite_ppm,
--                p_temp_c default null, p_notes default null) returns jsonb
-- ===========================================================================
create or replace function public.log_water_test(
  p_site_id uuid,
  p_tested_at timestamptz,
  p_ph numeric,
  p_ammonia_ppm numeric,
  p_nitrite_ppm numeric,
  p_temp_c numeric default null,
  p_notes text default null
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_uid uuid := auth.uid();
  v_role text;
  v_is_demo boolean;
  v_site_exists boolean;
  v_now timestamptz := now();
  v_ph numeric;
  v_ammonia numeric;
  v_nitrite numeric;
  v_temp numeric;
  v_test public.water_tests%rowtype;
  v_alert public.alerts%rowtype;
  v_alerts jsonb := '[]'::jsonb;
  v_code text;
begin
  if v_uid is null then
    raise exception 'FL:FORBIDDEN' using detail = 'unauthenticated';
  end if;

  select true, s.is_demo into v_site_exists, v_is_demo
  from public.sites s
  where s.id = p_site_id;

  select sm.role into v_role
  from public.site_members sm
  where sm.site_id = p_site_id
    and sm.user_id = v_uid;

  if not coalesce(v_site_exists, false)
     or v_role is null
     or v_role not in ('owner', 'operator') then
    raise exception 'FL:FORBIDDEN' using detail = 'operator_role_required';
  end if;

  -- Validation (contract §8.5).
  if p_tested_at is null
     or p_ph is null
     or p_ammonia_ppm is null
     or p_nitrite_ppm is null then
    raise exception 'FL:VALIDATION_ERROR' using detail = 'required_field_missing';
  end if;

  if p_tested_at < v_now - interval '7 days'
     or p_tested_at > v_now + interval '5 minutes' then
    raise exception 'FL:VALIDATION_ERROR' using detail = 'tested_at_out_of_range';
  end if;

  if p_notes is not null and char_length(p_notes) > 500 then
    raise exception 'FL:VALIDATION_ERROR' using detail = 'notes_too_long';
  end if;

  if p_ph < 0 or p_ph > 14 then
    raise exception 'FL:WATER_TEST_RANGE' using detail = 'ph_out_of_range';
  end if;
  if p_ammonia_ppm < 0 or p_ammonia_ppm > 8 then
    raise exception 'FL:WATER_TEST_RANGE' using detail = 'ammonia_out_of_range';
  end if;
  if p_nitrite_ppm < 0 or p_nitrite_ppm > 5 then
    raise exception 'FL:WATER_TEST_RANGE' using detail = 'nitrite_out_of_range';
  end if;
  if p_temp_c is not null and (p_temp_c < 0 or p_temp_c > 45) then
    raise exception 'FL:WATER_TEST_RANGE' using detail = 'temp_out_of_range';
  end if;

  -- Store at column precision; thresholds are evaluated on the stored values
  -- so alerts always agree with what the app displays.
  v_ph := round(p_ph, 2);
  v_ammonia := round(p_ammonia_ppm, 3);
  v_nitrite := round(p_nitrite_ppm, 3);
  v_temp := round(p_temp_c, 1);

  insert into public.water_tests (
    site_id, tested_at, ph, ammonia_ppm, nitrite_ppm, temp_c, notes, is_demo, created_by
  )
  values (
    p_site_id, p_tested_at, v_ph, v_ammonia, v_nitrite, v_temp, p_notes,
    coalesce(v_is_demo, false), v_uid
  )
  returning * into v_test;

  -- A new test resolves every prior active water-quality alert for the site
  -- (only the three water codes, only worker-rpc dedupe keys 'water:%').
  update public.alerts a
     set status = 'resolved',
         resolved_at = v_now,
         resolution_note = 'new_test_logged'
   where a.site_id = p_site_id
     and a.status in ('open', 'acknowledged')
     and a.code in (
       'WATER_PH_OUT_OF_RANGE',
       'WATER_AMMONIA_OUT_OF_RANGE',
       'WATER_NITRITE_OUT_OF_RANGE'
     )
     and a.dedupe_key like 'water:%';

  -- Thresholds (H0 constants): pH 6.5–8.5; ammonia <= 0.25 ppm; nitrite <= 0.25 ppm.
  if v_ph < 6.5 or v_ph > 8.5 then
    v_code := 'WATER_PH_OUT_OF_RANGE';
    insert into public.alerts (
      site_id, device_id, code, severity, status, source, dedupe_key,
      opened_at, last_seen_at, context
    )
    values (
      p_site_id, null, v_code, 'warning', 'open', 'rpc',
      'water:' || v_test.id::text || ':' || v_code,
      v_now, v_now,
      jsonb_build_object('test_id', v_test.id, 'value', v_ph, 'min', 6.5, 'max', 8.5)
    )
    returning * into v_alert;
    v_alerts := v_alerts || jsonb_build_array(to_jsonb(v_alert));
  end if;

  if v_ammonia > 0.25 then
    v_code := 'WATER_AMMONIA_OUT_OF_RANGE';
    insert into public.alerts (
      site_id, device_id, code, severity, status, source, dedupe_key,
      opened_at, last_seen_at, context
    )
    values (
      p_site_id, null, v_code, 'warning', 'open', 'rpc',
      'water:' || v_test.id::text || ':' || v_code,
      v_now, v_now,
      jsonb_build_object('test_id', v_test.id, 'value', v_ammonia, 'min', 0, 'max', 0.25)
    )
    returning * into v_alert;
    v_alerts := v_alerts || jsonb_build_array(to_jsonb(v_alert));
  end if;

  if v_nitrite > 0.25 then
    v_code := 'WATER_NITRITE_OUT_OF_RANGE';
    insert into public.alerts (
      site_id, device_id, code, severity, status, source, dedupe_key,
      opened_at, last_seen_at, context
    )
    values (
      p_site_id, null, v_code, 'warning', 'open', 'rpc',
      'water:' || v_test.id::text || ':' || v_code,
      v_now, v_now,
      jsonb_build_object('test_id', v_test.id, 'value', v_nitrite, 'min', 0, 'max', 0.25)
    )
    returning * into v_alert;
    v_alerts := v_alerts || jsonb_build_array(to_jsonb(v_alert));
  end if;

  return jsonb_build_object(
    'test', to_jsonb(v_test),
    'alerts', v_alerts
  );
end;
$$;

revoke all on function public.log_water_test(uuid, timestamptz, numeric, numeric, numeric, numeric, text) from public, anon;
grant execute on function public.log_water_test(uuid, timestamptz, numeric, numeric, numeric, numeric, text) to authenticated;

-- ===========================================================================
-- get_trial_summary(p_trial_id) returns jsonb (contract §8.5)
-- ===========================================================================
create or replace function public.get_trial_summary(p_trial_id uuid)
returns jsonb
language plpgsql
stable
security definer
set search_path = public, pg_temp
as $$
declare
  v_uid uuid := auth.uid();
  v_trial public.trials%rowtype;
  v_site public.sites%rowtype;
  v_today date;
  v_end date;
  v_device_id text;
  v_device_source text;
  v_arms jsonb := '[]'::jsonb;
  v_days jsonb := '[]'::jsonb;
  v_arm record;
  v_runtime int;
  v_hist int;
  v_live int;
  v_litres numeric;
  v_fixed_zone int;
  v_sensor_zone int;
  v_fixed_flow numeric;
  v_sensor_flow numeric;
  v_fixed_litres numeric;
  v_sensor_litres numeric;
  v_delta numeric;
  v_day date;
  v_fixed_day int;
  v_sensor_day int;
  v_fixed_day_litres numeric;
  v_sensor_day_litres numeric;
  v_fixed_src text;
  v_sensor_src text;
begin
  if v_uid is null then
    raise exception 'FL:FORBIDDEN' using detail = 'unauthenticated';
  end if;

  select * into v_trial
  from public.trials t
  where t.id = p_trial_id;

  if not found then
    raise exception 'FL:NOT_FOUND' using detail = 'trial_not_found';
  end if;

  -- Non-members get NOT_FOUND (do not reveal existence in another tenant).
  if not public.is_site_member(v_trial.site_id) then
    raise exception 'FL:NOT_FOUND' using detail = 'trial_not_found';
  end if;

  select * into v_site
  from public.sites s
  where s.id = v_trial.site_id;

  v_today := (now() at time zone v_site.timezone)::date;
  v_end := least(coalesce(v_trial.end_date, v_today), v_today);

  select d.id, d.source
    into v_device_id, v_device_source
  from public.devices d
  where d.site_id = v_trial.site_id
  order by d.created_at asc, d.id asc
  limit 1;

  -- Arms (ordered fixed then sensor) with totals over the inclusive window
  -- [start_date, min(end_date, today)].
  for v_arm in
    select ta.*
    from public.trial_arms ta
    where ta.trial_id = p_trial_id
    order by case ta.arm when 'fixed' then 1 when 'sensor' then 2 else 3 end, ta.arm
  loop
    select
      coalesce(sum(ad.runtime_s), 0)::int,
      coalesce(sum(ad.runtime_s) filter (where ad.day < v_today), 0)::int,
      coalesce(sum(ad.runtime_s) filter (where ad.day = v_today), 0)::int
    into v_runtime, v_hist, v_live
    from public.actuator_daily ad
    where ad.site_id = v_trial.site_id
      and ad.actuator = 'irrigation.zone.' || v_arm.zone::text
      and ad.day between v_trial.start_date and v_end;

    v_litres := case
      when v_arm.flow_lpm is null then null
      else round(v_runtime * v_arm.flow_lpm / 60.0, 1)
    end;

    v_arms := v_arms || jsonb_build_array(jsonb_build_object(
      'arm', v_arm.arm,
      'zone', v_arm.zone,
      'flow_lpm', v_arm.flow_lpm,
      'schedule', v_arm.schedule,
      'thresholds', v_arm.thresholds,
      'runtime_s', v_runtime,
      'estimated_litres', v_litres,
      'history_seed_s', v_hist,
      'live_today_s', v_live
    ));

    if v_arm.arm = 'fixed' then
      v_fixed_zone := v_arm.zone;
      v_fixed_flow := v_arm.flow_lpm;
      v_fixed_litres := v_litres;
    elsif v_arm.arm = 'sensor' then
      v_sensor_zone := v_arm.zone;
      v_sensor_flow := v_arm.flow_lpm;
      v_sensor_litres := v_litres;
    end if;
  end loop;

  if v_fixed_litres is not null and v_sensor_litres is not null then
    v_delta := round(v_sensor_litres - v_fixed_litres, 1);
  else
    v_delta := null;
  end if;

  -- Per-day rows for every date from start_date to min(end_date, today).
  if v_end is not null and v_end >= v_trial.start_date then
    for v_day in
      select (v_trial.start_date + g)::date
      from generate_series(0, v_end - v_trial.start_date) as g
    loop
      select
        coalesce(sum(ad.runtime_s), 0)::int,
        (array_agg(ad.source order by ad.updated_at desc, ad.source))[1]
      into v_fixed_day, v_fixed_src
      from public.actuator_daily ad
      where ad.site_id = v_trial.site_id
        and ad.day = v_day
        and ad.actuator = 'irrigation.zone.' || v_fixed_zone::text;

      select
        coalesce(sum(ad.runtime_s), 0)::int,
        (array_agg(ad.source order by ad.updated_at desc, ad.source))[1]
      into v_sensor_day, v_sensor_src
      from public.actuator_daily ad
      where ad.site_id = v_trial.site_id
        and ad.day = v_day
        and ad.actuator = 'irrigation.zone.' || v_sensor_zone::text;

      -- Days with no rows: today is live (device source, default simulator);
      -- earlier days are seeded history.
      v_fixed_src := coalesce(
        v_fixed_src,
        case when v_day = v_today then coalesce(v_device_source, 'simulator') else 'seed' end
      );
      v_sensor_src := coalesce(
        v_sensor_src,
        case when v_day = v_today then coalesce(v_device_source, 'simulator') else 'seed' end
      );

      v_fixed_day_litres := case
        when v_fixed_flow is null then null
        else round(v_fixed_day * v_fixed_flow / 60.0, 1)
      end;
      v_sensor_day_litres := case
        when v_sensor_flow is null then null
        else round(v_sensor_day * v_sensor_flow / 60.0, 1)
      end;

      v_days := v_days || jsonb_build_array(jsonb_build_object(
        'day', to_jsonb(v_day),
        'fixed_runtime_s', v_fixed_day,
        'sensor_runtime_s', v_sensor_day,
        'fixed_litres', v_fixed_day_litres,
        'sensor_litres', v_sensor_day_litres,
        'fixed_source', v_fixed_src,
        'sensor_source', v_sensor_src
      ));
    end loop;
  end if;

  return jsonb_build_object(
    'trial', jsonb_build_object(
      'id', v_trial.id,
      'name', v_trial.name,
      'crop', v_trial.crop,
      'start_date', to_jsonb(v_trial.start_date),
      'end_date', to_jsonb(v_trial.end_date),
      'status', v_trial.status,
      'is_demo', v_trial.is_demo
    ),
    'site_id', v_trial.site_id,
    'device_id', v_device_id,
    'arms', v_arms,
    'days', v_days,
    'delta_litres', v_delta,
    'formula', 'estimated_litres = runtime_s * flow_lpm / 60',
    'notes', jsonb_build_array(
      'Estimated from runtime and calibrated flow.',
      'Demo trial uses seeded history; today''s runtime is live from the simulator. No yield claim.'
    )
  );
end;
$$;

revoke all on function public.get_trial_summary(uuid) from public, anon;
grant execute on function public.get_trial_summary(uuid) to authenticated;
