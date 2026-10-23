from pathlib import Path
from unittest.mock import MagicMock, patch

from adix.desktop import DesktopNotifier, StartupManager, TraySupervisor


def test_startup_manager_command_construction(tmp_path: Path):
    manager = StartupManager(workspace_root=tmp_path)
    # Default without scripts creates standard command
    cmd = manager.get_target_command()
    assert "run.py" in cmd

    # With scripts/start.ps1, uses powershell hidden window command
    scripts_dir = tmp_path / "scripts"
    scripts_dir.mkdir(parents=True)
    (scripts_dir / "start.ps1").write_text("# start script", encoding="utf-8")

    ps_cmd = manager.get_target_command()
    assert "powershell.exe" in ps_cmd
    assert "-WindowStyle Hidden" in ps_cmd
    assert "start.ps1" in ps_cmd
    assert "-NoBrowser" in ps_cmd


def test_startup_manager_status_and_toggle():
    manager = StartupManager()

    with patch.object(manager, "is_supported", return_value=True):
        fake_registry = {}

        def mock_open_key(root, path, res, access):
            return MagicMock()

        def mock_query_val(key, name):
            if name in fake_registry:
                return fake_registry[name], 1
            raise FileNotFoundError()

        def mock_set_val(key, name, res, type_, val):
            fake_registry[name] = val

        def mock_del_val(key, name):
            if name in fake_registry:
                del fake_registry[name]
            else:
                raise FileNotFoundError()

        with patch("winreg.OpenKey", side_effect=mock_open_key), \
             patch("winreg.QueryValueEx", side_effect=mock_query_val), \
             patch("winreg.SetValueEx", side_effect=mock_set_val), \
             patch("winreg.DeleteValue", side_effect=mock_del_val):

            # Initial status: disabled
            status = manager.get_status()
            assert status["available"] is True
            assert status["enabled"] is False

            # Enable autostart
            res_enable = manager.set_autostart(True)
            assert res_enable["success"] is True
            assert res_enable["status"]["enabled"] is True
            assert "ADIX" in fake_registry

            # Disable autostart
            res_disable = manager.set_autostart(False)
            assert res_disable["success"] is True
            assert res_disable["status"]["enabled"] is False
            assert "ADIX" not in fake_registry


def test_desktop_notifier():
    notifier = DesktopNotifier(app_id="ADIX Test")
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0, stderr="")
        res = notifier.notify("Test Notification", "This is an alert from ADIX")
        assert res["sent"] is True
        assert res["title"] == "Test Notification"
        assert res["message"] == "This is an alert from ADIX"


def test_tray_supervisor_actions():
    fake_startup = MagicMock()
    fake_startup.get_status.return_value = {"enabled": False, "available": True}
    fake_startup.set_autostart.return_value = {"success": True, "status": {"enabled": True}}

    fake_notifier = MagicMock()
    fake_notifier.notify.return_value = {"sent": True}

    supervisor = TraySupervisor(
        dashboard_url="http://127.0.0.1:8765",
        startup_manager=fake_startup,
        notifier=fake_notifier,
    )

    status = supervisor.get_status()
    assert status["service_running"] is True
    assert status["dashboard_url"] == "http://127.0.0.1:8765"
    assert len(status["actions"]) == 4

    # Execute toggle autostart
    toggle_res = supervisor.execute_action("toggle_autostart")
    assert toggle_res["success"] is True
    assert toggle_res["enabled"] is True
    fake_startup.set_autostart.assert_called_once_with(True)

    # Execute emergency stop
    stop_res = supervisor.execute_action("emergency_stop")
    assert stop_res["success"] is True

    # Execute open dashboard
    with patch("webbrowser.open") as mock_open:
        open_res = supervisor.execute_action("open_dashboard")
        assert open_res["success"] is True
        mock_open.assert_called_once_with("http://127.0.0.1:8765")
