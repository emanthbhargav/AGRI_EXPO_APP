#!/usr/bin/env python3
"""Contract checklist CT-01..CT-16 (docs/05 §14) mapping and runner.

Default behaviour runs the four fast local pytest suites (supabase, worker,
simulator, firmware) and then prints the contract table. Use:
  --no-run        only print the mapping/evidence (no tests executed)
  --with-e2e      also run qa/local_e2e.py (needs local Postgres + amqtt;
                  takes ~35 s and uses ports 18883/18765)
  --with-flutter  also run `flutter analyze --no-pub` and `flutter test`
                  in app/ (requires Flutter on PATH or at D:/tools/flutter)

Statuses are deliberately honest:
  PASS       covered by named passing automated tests in this repo
  PARTIAL    a local part is covered, a stated part is not
  UNVERIFIED no local evidence (cloud credentials / managed broker needed)
Cloud Supabase, managed TLS MQTT + broker ACLs, physical hardware and the
live Android emulator journey remain UNVERIFIED and are never reported green.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable

CONTRACTS: list[dict] = [
    {
        "id": "CT-01",
        "title": "State schema validation",
        "status": "PASS",
        "suites": ["worker", "simulator"],
        "evidence": [
            "services/worker/tests/test_models.py::test_golden_state_parses_and_serializes",
            "services/worker/tests/test_models.py::test_state_missing_required_field_rejected",
            "services/worker/tests/test_models.py::test_state_invalid_scalar_values_rejected",
            "services/worker/tests/test_models.py::test_on_true_with_block_or_off_source_rejected",
            "services/worker/tests/test_simulator_fixtures_compat.py::test_state_fixture_validates_against_state_model",
            "firmware/tests/test_contract_payloads.py::test_state_snapshot_has_exact_contract_fields_and_enums",
        ],
    },
    {
        "id": "CT-02",
        "title": "State invariants",
        "status": "PASS",
        "suites": ["worker", "simulator", "firmware"],
        "evidence": [
            "services/worker/tests/test_models.py::test_low_water_invariant_rejects_running_or_unblocked_irrigation",
            "services/worker/tests/test_models.py::test_estop_invariant_requires_actuation_off_and_blocked",
            "services/worker/tests/test_models.py::test_aerator_off_only_during_maintenance_pause_on_model_site",
            "tools/simulator/tests/test_state_engine.py::test_stress_all_states_remain_valid_through_combined_scenarios",
            "firmware/tests/test_contract_payloads.py::test_state_invariants_hold_across_all_actuator_block_states",
        ],
    },
    {
        "id": "CT-03",
        "title": "Status / LWT offline",
        "status": "PARTIAL",
        "suites": ["worker"],
        "evidence": [
            "PASS part - simulator online + config sync + graceful shutdown opens DEVICE_OFFLINE: qa/local_e2e.py checks telemetry_ingest_and_config_sync, device_offline_alert",
            "PASS part - worker unit tests: services/worker/tests/test_status_ingest.py::test_status_online_marks_device_online_and_resolves_offline_alert",
            "PASS part - services/worker/tests/test_status_ingest.py::test_lwt_after_stale_window_marks_offline_with_worker_alert",
            "PASS part - services/worker/tests/test_status_ingest.py::test_shutdown_offline_always_processed_even_when_fresh",
            "UNVERIFIED - abrupt-kill broker LWT timeout + restart resolution end-to-end on a real broker (only unit-tested)",
        ],
    },
    {
        "id": "CT-04",
        "title": "Command happy path",
        "status": "PASS",
        "suites": ["worker", "simulator", "firmware"],
        "evidence": [
            "PASS part - qa/local_e2e.py: pending -> sent -> accepted -> state on -> completed + actuator_daily + events (10 s example; contract example uses 30 s, duration handling covered by unit/widget tests)",
            "PASS part - tools/simulator/tests/test_commands.py::test_run_actuator_happy_path_accepted_started_completed",
            "PASS part - services/worker/tests/test_ack.py::test_ack_accepted_then_completed",
            "PASS part - services/worker/tests/test_postgres_integration.py::test_dispatcher_and_ack_state_machine_against_postgres (TEST_DATABASE_URL)",
            "PASS part - app/test/zones_run_test.dart: 30 s run UI lifecycle (Sending -> Waiting -> Running -> Completed)",
        ],
    },
    {
        "id": "CT-05",
        "title": "Command expiry",
        "status": "PASS",
        "suites": ["worker", "simulator", "firmware"],
        "evidence": [
            "tools/simulator/tests/test_commands.py::test_command_expiry_and_ttl_boundary",
            "services/worker/tests/test_sweepers.py::test_expiry_expires_pending_and_sent_but_not_accepted",
            "services/worker/tests/test_sweepers.py::test_engine_tick_expires_before_dispatch_so_expired_never_published",
            "firmware/tests/test_ut06_commands.py::test_ut06_command_expiry_boundary_and_no_execution",
            "firmware/tests/test_safe_rules.py::test_safe_12_commands_expire_require_synced_clock_and_never_re_execute_duplicates",
        ],
    },
    {
        "id": "CT-06",
        "title": "Idempotency",
        "status": "PASS",
        "suites": ["supabase", "worker", "simulator", "firmware"],
        "evidence": [
            "supabase/tests/test_request_command.py::test_duplicate_cmd_id_same_issuer_device_is_idempotent",
            "supabase/tests/test_request_command.py::test_duplicate_cmd_id_conflict_for_different_issuer_or_device",
            "services/worker/tests/test_ack.py::test_ack_retries_are_idempotent_and_never_regress_terminal",
            "tools/simulator/tests/test_commands.py::test_duplicate_cmd_id_resends_last_ack_without_reexecuting",
            "firmware/tests/test_ut06_commands.py::test_ut06_duplicate_cmd_id_is_not_re_executed",
        ],
    },
    {
        "id": "CT-07",
        "title": "Low-water block",
        "status": "PASS",
        "suites": ["worker", "simulator", "firmware"],
        "evidence": [
            "qa/local_e2e.py: low_water_alert_and_block, forced_command_rejected_low_water, low_water_alert_resolves",
            "tools/simulator/tests/test_scenarios.py::test_rain_low_debounce_alarm_and_stable_clear",
            "tools/simulator/tests/test_scenarios.py::test_rain_low_interrupts_running_irrigation_with_failed_ack",
            "firmware/tests/test_ut03_rain_block.py (5 tests)",
            "firmware/tests/test_safe_rules.py::test_safe_01_low_rain_blocks_all_irrigation_rejects_new_starts_and_stops_within_one_cycle",
            "app/test/zones_run_test.dart: LOW_RAIN_WATER blocks zones and disables run",
        ],
    },
    {
        "id": "CT-08",
        "title": "Sump / E-stop / expander blocks",
        "status": "PASS",
        "suites": ["worker", "simulator", "firmware"],
        "evidence": [
            "tools/simulator/tests/test_scenarios.py::test_sump_low_debounce_stops_return_pump_and_resumes_on_clear",
            "tools/simulator/tests/test_scenarios.py::test_estop_200ms_both_ways_blocks_all_but_aerator",
            "tools/simulator/tests/test_scenarios.py::test_expander_fault_immediate_failsafe_and_release",
            "services/worker/tests/test_models.py::test_estop_invariant_requires_actuation_off_and_blocked",
            "firmware/tests/test_ut04_blocks.py (4 tests incl. block priority)",
            "firmware/tests/test_safe_rules.py::test_safe_02..07",
            "app/test/domain_test.dart: E-stop blocks manual irrigation; app reason copy via localizeReason",
        ],
    },
    {
        "id": "CT-09",
        "title": "Aerator pause boundaries",
        "status": "PASS",
        "suites": ["supabase", "worker", "simulator", "firmware"],
        "evidence": [
            "firmware/tests/test_ut05_aerator.py (8 tests: maintenance-only, 60-600 bounds, auto-resume, exit/reboot, live reject)",
            "firmware/tests/test_safe_rules.py::test_safe_04_aerator_is_fail_safe_on_and_pause_is_bounded_maintenance_model_only",
            "tools/simulator/tests/test_commands.py::test_enter_and_exit_maintenance_and_pause_commands",
            "tools/simulator/tests/test_commands.py::test_set_mode_maintenance_alias_and_livestock_protection",
            "supabase/tests/test_request_command.py::test_pause_commands_rejected_when_livestock_mode_live",
            "services/worker/tests/test_models.py::test_aerator_off_only_during_maintenance_pause_on_model_site",
        ],
    },
    {
        "id": "CT-10",
        "title": "Config validation",
        "status": "PASS",
        "suites": ["supabase", "worker", "simulator", "firmware"],
        "evidence": [
            "tools/simulator/tests/test_config.py::test_default_config_hash_and_validation",
            "tools/simulator/tests/test_config.py::test_apply_new_version_emits_event_ack_and_retained_state",
            "tools/simulator/tests/test_config.py::test_stale_config_rejected_with_current_applied",
            "services/worker/tests/test_config_ack.py::test_config_ack_applied_in_sync_updates_device_and_cancels_republish",
            "services/worker/tests/test_config_sync.py::test_is_in_sync_requires_version_and_hash_match",
            "firmware/tests/test_ut08_config.py (8 tests)",
            "supabase/tests/test_seed_local.py::test_config_v1_matches_contract_hash",
        ],
    },
    {
        "id": "CT-11",
        "title": "Water test RPC",
        "status": "PASS",
        "suites": ["supabase"],
        "evidence": [
            "supabase/tests/test_log_water_test.py::test_ph_out_of_range_creates_warning_alert",
            "supabase/tests/test_log_water_test.py::test_ammonia_and_nitrite_thresholds_and_alerts",
            "supabase/tests/test_log_water_test.py::test_new_test_resolves_previous_active_water_alerts",
            "supabase/tests/test_log_water_test.py::test_numeric_range_validation",
            "supabase/tests/test_log_water_test.py::test_required_fields_validation",
            "supabase/tests/test_log_water_test.py::test_notes_validation",
            "app/test/water_test.dart: form validation/preview/save + alert list",
        ],
    },
    {
        "id": "CT-12",
        "title": "Trial summary math",
        "status": "PASS",
        "suites": ["supabase"],
        "evidence": [
            "supabase/tests/test_get_trial_summary.py::test_doc_example_totals_shape_and_formula",
            "supabase/tests/test_get_trial_summary.py::test_live_today_rows_mixed_sources_and_positive_delta",
            "supabase/tests/test_get_trial_summary.py::test_litres_round_before_delta_and_half_up",
            "supabase/tests/test_get_trial_summary.py::test_missing_flow_lpm_returns_null_litres",
            "app/test/domain_test.dart: flow estimates + delta; app/test/trial_test.dart: Estimated labels, method note, no winner language",
        ],
    },
    {
        "id": "CT-13",
        "title": "Tenant isolation",
        "status": "PARTIAL",
        "suites": ["supabase"],
        "evidence": [
            "PASS part - supabase/tests/test_rls.py::test_outsider_sees_zero_rows_on_every_table",
            "PASS part - supabase/tests/test_rls.py::test_tenant_b_never_sees_tenant_a_rows",
            "PASS part - supabase/tests/test_rls.py::test_direct_insert_update_delete_denied_on_every_table",
            "PASS part - supabase/tests/test_rls.py::test_anon_cannot_select_or_call_anything",
            "PASS part - supabase/tests/test_rls.py::test_request_command_denies_outsider_viewer_and_other_tenant",
            "UNVERIFIED - live cloud Realtime channel delivery isolation (Supabase hosted Realtime not available locally)",
        ],
    },
    {
        "id": "CT-14",
        "title": "Role checks",
        "status": "PASS",
        "suites": ["supabase"],
        "evidence": [
            "supabase/tests/test_rls.py::test_request_command_denies_outsider_viewer_and_other_tenant",
            "supabase/tests/test_rls.py::test_ack_alert_denies_outsider_and_viewer",
            "supabase/tests/test_rls.py::test_log_water_test_denies_outsider_viewer_and_other_tenant",
            "supabase/tests/test_rls.py::test_get_trial_summary_membership_and_viewer_read",
            "supabase/tests/test_migrations.py::test_all_h0_tables_exist_and_no_h1_tables",
            "supabase/tests/test_migrations.py::test_function_execute_privileges",
        ],
    },
    {
        "id": "CT-15",
        "title": "Broker ACL",
        "status": "UNVERIFIED",
        "suites": [],
        "evidence": [
            "No managed MQTT broker credentials available; local amqtt config (qa/local_broker.yaml) is anonymous loopback only and does not enforce per-device/bridge ACLs.",
            "Only transport-config unit tests exist: services/worker/tests/test_config.py::test_tls_is_default_for_loopback_without_opt_in, test_plaintext_opt_in_rejected_for_non_loopback_host",
        ],
    },
    {
        "id": "CT-16",
        "title": "App offline",
        "status": "PARTIAL",
        "suites": [],
        "evidence": [
            "PASS part - app/test/offline_test.dart: cached snapshot shown with OfflineBanner, run/log controls disabled with reason, no command queued, no cache -> empty state",
            "PASS part - app/test/more_sign_out_test.dart: cache cleared on sign-out",
            "UNVERIFIED - live cloud Realtime disconnect/reconnect and refetch against Supabase",
        ],
    },
]


def run_command(cmd: list[str], cwd: Path, env: dict[str, str] | None = None) -> dict:
    proc = subprocess.run(
        cmd,
        cwd=cwd,
        env={**os.environ, **(env or {})},
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    output = (proc.stdout or "") + (proc.stderr or "")
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    summary = lines[-1] if lines else "(no output)"
    for line in reversed(lines):
        if re.search(r"\d+ (?:passed|failed|skipped|error)", line) or "ALL LOCAL E2E" in line:
            summary = line
            break
    return {
        "cmd": " ".join(cmd),
        "cwd": str(cwd.relative_to(ROOT)) if cwd != ROOT else ".",
        "exit": proc.returncode,
        "summary": summary,
        "output_tail": "\n".join(lines[-6:]),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-run", action="store_true", help="print mapping without running suites")
    parser.add_argument("--with-e2e", action="store_true", help="also run qa/local_e2e.py")
    parser.add_argument("--with-flutter", action="store_true", help="also run Flutter analyze + test")
    parser.add_argument("--json", action="store_true", help="also print JSON results")
    args = parser.parse_args(argv)

    env_extra = {"PYTHONIOENCODING": "utf-8"}
    suite_results: list[dict] = []
    failed_suites: list[str] = []

    if not args.no_run:
        plan: list[tuple[str, list[str], Path, dict | None]] = [
            ("supabase", [PY, "-m", "pytest", "supabase/tests", "-q"], ROOT, env_extra),
            ("worker", [PY, "-m", "pytest", "services/worker/tests", "-q"], ROOT, env_extra),
            ("simulator", [PY, "-m", "pytest", "tools/simulator/tests", "-q"], ROOT, env_extra),
            ("firmware", [PY, "-m", "pytest", "firmware/tests", "-q"], ROOT, env_extra),
        ]
        if args.with_e2e:
            plan.append(("e2e", [PY, "qa/local_e2e.py"], ROOT, env_extra))
        if args.with_flutter:
            flutter = shutil.which("flutter") or str(Path("D:/tools/flutter/bin/flutter.bat"))
            plan.append(("flutter_analyze", [flutter, "analyze", "--no-pub"], ROOT / "app", env_extra))
            plan.append(("flutter_test", [flutter, "test", "--no-pub"], ROOT / "app", env_extra))

        print("== Running local evidence suites ==")
        for name, cmd, cwd, env in plan:
            result = run_command(cmd, cwd, env)
            result["suite"] = name
            suite_results.append(result)
            status = "exit 0" if result["exit"] == 0 else f"exit {result['exit']}"
            print(f"  {name:16s} {status:8s}  {result['summary']}")
            if result["exit"] != 0:
                failed_suites.append(name)
        print()

    print(
        "== Contract checklist CT-01..CT-16 (docs/05 §14) ==\n"
        "Status legend: PASS=covered by named tests; PARTIAL=local part covered, "
        "stated part unverified; UNVERIFIED=no local evidence/cloud-only.\n"
    )
    for item in CONTRACTS:
        print(f"{item['id']}  {item['status']:10s}  {item['title']}")
        for ev in item["evidence"]:
            print(f"      - {ev}")
        print()

    counts = {"PASS": 0, "PARTIAL": 0, "UNVERIFIED": 0}
    for item in CONTRACTS:
        counts[item["status"]] += 1
    print(
        "Summary: "
        + ", ".join(f"{k}={v}" for k, v in counts.items())
        + " (16 items). "
        "Cloud Supabase deploy/RLS live/Realtime, managed TLS MQTT + broker ACLs, "
        "Android emulator live journey and physical HITL remain UNVERIFIED."
    )

    if args.json:
        print(json.dumps({"suites": suite_results, "contracts": CONTRACTS}, indent=2))

    if failed_suites:
        print(f"ERROR: evidence suites failed: {', '.join(failed_suites)}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
