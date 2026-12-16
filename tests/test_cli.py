from techdesk import cli
from techdesk.core.diagnostics import WINDOWS_DIAGNOSTICS


def test_menu_has_14_core_support_tools():
    core = cli.MENU_GROUPS["01  |  IT SUPPORT DASHBOARD"]
    assert len(core) == 14
    assert core[0][1] == "Clean temporary files"
    assert core[2][1] == "Verify system files (SFC)"
    assert core[3][1] == "Repair Windows image (DISM)"
    assert core[13][1] == "View key service status"


def test_menu_numbers_are_unique_and_sequential():
    numbers = [int(number) for group in cli.MENU_GROUPS.values() for number, _, _ in group]
    assert sorted(numbers) == list(range(1, 38))
    assert cli.MENU_GROUPS["04  |  AUTOMATED MAINTENANCE"][0][2] == "maintenance"
    assert len(numbers) == len(set(numbers))


def test_system_diagnostic_waits_before_returning_to_menu(monkeypatch):
    inputs = iter(["15", "", "0"])
    prompts = []

    def fake_input(prompt):
        prompts.append(prompt)
        return next(inputs)

    monkeypatch.setattr(cli, "_show_menu", lambda: None)
    monkeypatch.setattr(
        cli,
        "collect_diagnostics",
        lambda: {"system": {"hostname": "TEST-PC"}, "storage": {}},
    )

    assert cli._menu(fake_input) == 0
    assert any("Press ENTER to return to the menu" in prompt for prompt in prompts)


def test_windows_diagnostic_waits_before_returning_to_menu(monkeypatch):
    diagnostic = next(iter(WINDOWS_DIAGNOSTICS))
    number = next(
        number
        for entries in cli.MENU_GROUPS.values()
        for number, _, topic in entries
        if topic == diagnostic
    )
    inputs = iter([number, "", "0"])
    prompts = []

    def fake_input(prompt):
        prompts.append(prompt)
        return next(inputs)

    monkeypatch.setattr(cli, "_show_menu", lambda: None)
    monkeypatch.setattr(cli, "run_windows_diagnostic", lambda _: "TEST DIAGNOSTIC")

    assert cli._menu(fake_input) == 0
    assert any("Press ENTER to return to the menu" in prompt for prompt in prompts)



def test_maintenance_menu_is_reachable_and_returns_to_main_menu(monkeypatch):
    inputs = iter(["36", "0", "0"])
    monkeypatch.setattr(cli, "_show_menu", lambda: None)
    monkeypatch.setattr(cli, "_maintenance_menu", lambda input_fn: None)

    assert cli._menu(lambda _prompt: next(inputs)) == 0



def test_portable_windows_menu_configures_maintenance_on_startup(monkeypatch, capsys):
    from types import SimpleNamespace

    calls = []
    monkeypatch.setattr(cli.platform, "system", lambda: "Windows")
    monkeypatch.setattr(cli.sys, "frozen", True, raising=False)
    monkeypatch.setattr(
        cli,
        "install_schedule",
        lambda: calls.append(True) or SimpleNamespace(success=True, output=""),
    )

    cli._configure_startup_maintenance()

    assert calls == [True]
    assert "every 8 hours" in capsys.readouterr().out


def test_source_development_does_not_auto_install_maintenance(monkeypatch):
    calls = []
    monkeypatch.setattr(cli.platform, "system", lambda: "Windows")
    monkeypatch.setattr(cli.sys, "frozen", False, raising=False)
    monkeypatch.setattr(cli, "install_schedule", lambda: calls.append(True))

    cli._configure_startup_maintenance()

    assert calls == []



def test_terminal_executable_exposes_maintenance_commands():
    args = cli.build_parser().parse_args(["--maintenance-run"])
    assert args.maintenance_run

    args = cli.build_parser().parse_args(["--install-schedule"])
    assert args.install_schedule

    args = cli.build_parser().parse_args(["--maintenance-menu"])
    assert args.maintenance_menu

    args = cli.build_parser().parse_args(["--remove-schedule"])
    assert args.remove_schedule



def test_dashboard_option_is_reachable_and_returns_to_main_menu(monkeypatch):
    inputs = iter(["37", "", "0"])
    launched = []
    monkeypatch.setattr(cli, "_show_menu", lambda: None)
    monkeypatch.setattr(
        cli,
        "_launch_dashboard",
        lambda: launched.append(True) or (True, "Personal Monitoring Dashboard launched."),
    )

    assert cli._menu(lambda _prompt: next(inputs)) == 0
    assert launched == [True]


def test_dashboard_launcher_uses_current_python_in_development(monkeypatch):
    commands = []
    monkeypatch.setattr(cli.sys, "frozen", False, raising=False)
    monkeypatch.setattr(
        cli.subprocess,
        "Popen",
        lambda command, **kwargs: commands.append((command, kwargs)),
    )

    success, message = cli._launch_dashboard()

    assert success is True
    assert "launched" in message.lower()
    assert commands == [
        ([cli.sys.executable, "-m", "techdesk.ui.app"], {"close_fds": True})
    ]
