from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from adix.app import create_app
from adix.desktop import DictationManager, ScreenManager
from adix.workspace.manager import WorkspaceManager


@pytest.fixture
def desktop_client(tmp_path: Path):
    db_path = tmp_path / "state.sqlite3"
    workspace = WorkspaceManager(base_dir=tmp_path / "workspace")
    app = create_app(
        db_path,
        manage_runtime=False,
        workspace_manager=workspace,
        allow_test_bypass=True,
    )
    with TestClient(app) as client:
        yield client


def test_dictation_manager_unit():
    dm = DictationManager()
    active = dm.get_active_window()
    assert isinstance(active, dict)
    assert "supported" in active
    assert "hwnd" in active
    assert "title" in active

    # Empty text types 0 chars safely
    res_empty = dm.type_unicode_text("")
    assert res_empty["success"] is True
    assert res_empty["chars_typed"] == 0

    # Focus mismatch protection
    res_mismatch = dm.type_unicode_text("Test", target_hwnd=99999999)
    if dm.is_windows and active.get("hwnd", 0) != 99999999:
        assert res_mismatch["success"] is False
        assert res_mismatch.get("paused_on_focus_change") is True


def test_screen_manager_unit():
    sm = ScreenManager()
    metrics = sm.get_display_metrics()
    assert isinstance(metrics, dict)
    assert "primary_width" in metrics
    assert "primary_height" in metrics
    assert metrics["primary_width"] > 0
    assert metrics["primary_height"] > 0

    info = sm.get_active_window_info()
    assert isinstance(info, dict)
    assert "title" in info

    cap = sm.capture_screen(max_dim=320)
    assert isinstance(cap, dict)
    assert cap.get("success") is True
    assert "data_url" in cap
    assert cap["data_url"].startswith("data:image/bmp;base64,")
    assert cap["width"] <= 320 or cap["height"] <= 320


def test_desktop_api_endpoints(desktop_client):
    token = desktop_client.get("/api/session").json()["token"]
    headers = {"x-adix-token": token}

    # GET /api/desktop/active-window
    res_win = desktop_client.get("/api/desktop/active-window")
    assert res_win.status_code == 200
    assert "title" in res_win.json()

    # GET /api/desktop/screen
    res_screen = desktop_client.get("/api/desktop/screen")
    assert res_screen.status_code == 200
    data_screen = res_screen.json()
    assert "display" in data_screen
    assert "active_window" in data_screen

    # POST /api/desktop/screen/capture
    res_cap = desktop_client.post(
        "/api/desktop/screen/capture",
        json={"max_dim": 240},
        headers=headers,
    )
    assert res_cap.status_code == 200
    data_cap = res_cap.json()
    assert data_cap["success"] is True
    assert data_cap["data_url"].startswith("data:image/bmp;base64,")

    # POST /api/desktop/dictate without owner verification -> 403 Forbidden
    res_dictate_unauth = desktop_client.post(
        "/api/desktop/dictate",
        json={"text": "Test dictation"},
        headers=headers,
    )
    assert res_dictate_unauth.status_code == 403

    # POST /api/desktop/dictate with verification bypass -> 200 OK
    res_dictate_auth = desktop_client.post(
        "/api/desktop/dictate",
        json={"text": "Test verified dictation"},
        headers={**headers, "X-Test-Bypass-Owner": "true"},
    )
    assert res_dictate_auth.status_code == 200
    assert "success" in res_dictate_auth.json()


def test_android_device_api_endpoints(desktop_client, tmp_path: Path):
    token = desktop_client.get("/api/session").json()["token"]
    headers = {"x-adix-token": token}

    # GET /api/builders/android/devices
    res_devices = desktop_client.get("/api/builders/android/devices")
    assert res_devices.status_code == 200
    data_devices = res_devices.json()
    assert "devices" in data_devices
    assert "count" in data_devices
    assert isinstance(data_devices["devices"], list)

    # POST /api/builders/android/install with missing APK -> returns graceful error response
    fake_apk = tmp_path / "non_existent.apk"
    res_install = desktop_client.post(
        "/api/builders/android/install",
        json={"apk_path": str(fake_apk)},
        headers=headers,
    )
    assert res_install.status_code == 200
    data_install = res_install.json()
    assert data_install["success"] is False
    assert "error" in data_install

