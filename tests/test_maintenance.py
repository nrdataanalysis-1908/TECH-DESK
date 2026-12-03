from unittest.mock import patch

from techdesk.core import maintenance


def test_clear_recycle_bin_uses_native_command_and_reports_failure():
    with patch(
        "techdesk.core.maintenance._run_powershell",
        return_value=maintenance.OperationResult(False, "failed", "file not found"),
    ) as run:
        result = maintenance.clear_recycle_bin()

    assert not result.success
    assert "No internal metadata" in result.message
    assert "Clear-RecycleBin" in run.call_args.args[0]


def test_run_maintenance_records_partial_failure():
    with (
        patch(
            "techdesk.core.maintenance._cleanup_temp",
            return_value=maintenance.OperationResult(True, "TEMP ok"),
        ),
        patch(
            "techdesk.core.maintenance.clear_recycle_bin",
            return_value=maintenance.OperationResult(False, "Recycle Bin warning"),
        ),
        patch("techdesk.core.maintenance._write_log") as log,
    ):
        result = maintenance.run_maintenance()

    assert not result.success
    assert "TEMP ok" in result.message
    assert "Recycle Bin warning" in result.message
    assert log.call_count == 2


def test_install_schedule_is_idempotent_and_uses_expected_hours():
    with patch(
        "techdesk.core.maintenance._run_powershell",
        return_value=maintenance.OperationResult(True, "registered"),
    ) as run:
        result = maintenance.install_schedule()

    assert result.success
    script = run.call_args.args[0]
    assert "Register-ScheduledTask" in script
    assert "three daily runs, 8 hours apart" in script
    assert "$times = @($start, $start.AddHours(8), $start.AddHours(16))" in script
    assert "New-ScheduledTaskTrigger -Daily -At $_" in script
    assert "TECH DESK - Daily cleanup 8 AM" in script
    assert "TECH DESK - Daily cleanup 6 PM" in script
    assert "TECH DESK - Limpeza diaria 8h" in script
    assert "TECH DESK - Limpeza diaria 18h" in script
    assert "Get-ScheduledTask | Where-Object" in script
    assert "-TaskPath $taskPath" in script
    assert "Verified exactly one scheduled task" in script
    assert "Unregister-ScheduledTask" in script
    assert "-RepetitionInterval" not in script
    assert "-Force" in script


def test_task_names_include_legacy_schedules_for_migration():
    assert maintenance.TASK_NAMES == (
        "TECH DESK - Automatic cleanup every 8 hours",
        "TECH DESK - Daily cleanup 8 AM",
        "TECH DESK - Daily cleanup 6 PM",
        "TECH DESK - Limpeza diaria 8h",
        "TECH DESK - Limpeza diaria 18h",
    )



def test_frozen_cli_copies_maintenance_runtime_to_stable_user_location(tmp_path, monkeypatch):
    download_dir = tmp_path / "download"
    download_dir.mkdir()
    menu_exe = download_dir / "techdesk.exe"
    menu_exe.write_bytes(b"portable-runtime")
    app_data = tmp_path / "localappdata"

    monkeypatch.setattr(maintenance.sys, "frozen", True, raising=False)
    monkeypatch.setattr(maintenance.sys, "executable", str(menu_exe))
    monkeypatch.setenv("LOCALAPPDATA", str(app_data))

    with patch(
        "techdesk.core.maintenance._run_powershell",
        return_value=maintenance.OperationResult(True, "registered"),
    ) as run:
        result = maintenance.install_schedule()

    installed_runtime = (
        app_data / "NRTech" / "TechDesk" / "bin" / "techdesk.exe"
    )
    assert result.success
    assert installed_runtime.read_bytes() == b"portable-runtime"
    script = run.call_args.args[0]
    assert str(installed_runtime) in script
    assert "'--maintenance-run'" in script
    assert "-MultipleInstances IgnoreNew" in script
    assert "-Force" in script
