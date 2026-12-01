from importlib.metadata import entry_points

from techdesk.ui import app


def test_desktop_console_entrypoint_is_registered():
    scripts = entry_points(group="console_scripts")
    gui = next((item for item in scripts if item.name == "techdesk-gui"), None)

    assert gui is not None
    assert gui.value == "techdesk.ui.app:main"


def test_desktop_application_exposes_callable_main():
    assert callable(app.main)
    assert callable(app.TechDeskWindow)
