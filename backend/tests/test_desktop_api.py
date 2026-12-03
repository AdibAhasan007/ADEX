# Service/diagnostic wiring fixtures explicitly bypass the production command lock.
# Production default-deny acceptance is covered by test_command_lock.py.
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from adix.app import create_app
from adix.owner.capture import CaptureController
from adix.owner.checks import OwnerIdentityChecks
from adix.owner.profile import OwnerProfileStore
from adix.owner.verifier import SpeakerVerifier
from adix.tasks import TaskRunner
from adix.workspace import WorkspaceManager


def auth(client: TestClient) -> dict[str, str]:
    token = client.get("/api/session").json()["token"]
    return {"X-Adix-Token": token}


def test_desktop_api_endpoints(tmp_path: Path):
    db_file = tmp_path / "test_desktop.sqlite3"
    profile_file = tmp_path / "test_desktop_profile.enc"
    workspace_dir = tmp_path / "workspace"
    workspace_dir.mkdir(parents=True)

    app = create_app(
        database=db_file,
        manage_runtime=False,
        owner_identity=OwnerIdentityChecks(),
        owner_profile=OwnerProfileStore(profile_file),
        speaker_verifier=SpeakerVerifier(OwnerProfileStore(profile_file)),
        capture_controller=CaptureController(OwnerProfileStore(profile_file), SpeakerVerifier(OwnerProfileStore(profile_file))),
        workspace_manager=WorkspaceManager(workspace_dir),
        task_runner=TaskRunner(None, WorkspaceManager(workspace_dir)),
        allow_test_bypass=True,
    )

    with TestClient(app) as client:
        headers = auth(client)

        # 1. GET /api/desktop/status
        res_status = client.get("/api/desktop/status", headers=headers)
        assert res_status.status_code == 200
        data = res_status.json()
        assert data["service_running"] is True
        assert "dashboard_url" in data
        assert "autostart" in data
        assert len(data["actions"]) >= 4

        # 2. POST /api/desktop/autostart
        with patch.object(app.state.startup_manager, "set_autostart") as mock_set:
            mock_set.return_value = {
                "success": True,
                "status": {"enabled": True, "available": True},
            }
            res_auto = client.post("/api/desktop/autostart", headers=headers, json={"enabled": True})
            assert res_auto.status_code == 200
            assert res_auto.json()["success"] is True
            assert res_auto.json()["status"]["enabled"] is True
            mock_set.assert_called_once_with(True)

        # 3. POST /api/desktop/notify
        with patch.object(app.state.desktop_notifier, "notify") as mock_notify:
            mock_notify.return_value = {
                "sent": True,
                "title": "Build Finished",
                "message": "Website build ready",
            }
            res_notify = client.post(
                "/api/desktop/notify",
                headers=headers,
                json={"title": "Build Finished", "message": "Website build ready"},
            )
            assert res_notify.status_code == 200
            assert res_notify.json()["sent"] is True

        # 4. POST /api/desktop/action
        with patch.object(app.state.tray_supervisor, "execute_action") as mock_action:
            mock_action.return_value = {"action": "emergency_stop", "success": True}
            res_action = client.post(
                "/api/desktop/action",
                headers=headers,
                json={"action": "emergency_stop"},
            )
            assert res_action.status_code == 200
            assert res_action.json()["success"] is True
