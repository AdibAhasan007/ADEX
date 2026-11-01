# Service/diagnostic wiring fixtures explicitly bypass the production command lock.
# Production default-deny acceptance is covered by test_command_lock.py.
from pathlib import Path
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient

from adix.app import create_app
from adix.builders import AndroidBuilder, WebBuilder
from adix.workspace.manager import WorkspaceManager


class APIBuilderFixture:
    """Exercise response/manifest wiring without launching installed native tools."""
    def __init__(self, workspace):
        self.workspace = workspace

    async def build(self, target, project_id):
        from adix.builders import IOSBuilder
        builder = {"android": AndroidBuilder, "ios": IOSBuilder}[target]
        preflight = {**builder.preflight(), "ready": False, "tools": {}}
        with patch.object(builder, "preflight", return_value=preflight):
            return builder.build_apk(self.workspace, project_id) if target == "android" else builder.build_package(self.workspace, project_id)

    async def cancel(self):
        return False

    async def close(self):
        pass


@pytest.fixture
def builder_setup(tmp_path: Path):
    db_path = tmp_path / "state.sqlite3"
    workspace_dir = tmp_path / "workspace"
    workspace = WorkspaceManager(base_dir=workspace_dir)

    app = create_app(
        db_path,
        manage_runtime=False,
        workspace_manager=workspace,
        builder_operations=APIBuilderFixture(workspace),
        allow_test_bypass=True,
    )
    with TestClient(app) as client:
        yield client, app.state.store, workspace


def test_builders_status_endpoint(builder_setup):
    client, _, _ = builder_setup
    res = client.get("/api/builders/status")
    assert res.status_code == 200
    data = res.json()

    assert "website" in data
    assert "tools" in data["website"]
    assert "node" in data["website"]["tools"]
    assert "git" in data["website"]["tools"]

    assert "android" in data
    assert "tools" in data["android"]
    assert "flutter" in data["android"]["tools"]

    assert "ios" in data
    assert "truthful_boundary" in data["ios"]
    assert "Physical iOS device" in data["ios"]["truthful_boundary"]


def test_builders_projects_and_preview_endpoints(builder_setup):
    client, _, workspace = builder_setup

    # Initially empty projects
    res = client.get("/api/builders/projects")
    assert res.status_code == 200
    assert res.json() == []

    # Scaffold a web project
    project_id = "test_web_portfolio"
    WebBuilder.scaffold(workspace, project_id, "Portfolio Site", "Personal showcase")

    # Scaffold an Android project
    android_id = "test_android_app"
    AndroidBuilder.scaffold(workspace, android_id, "Mobile App", "Android task app")

    # List builder projects
    res_list = client.get("/api/builders/projects")
    assert res_list.status_code == 200
    projects = res_list.json()
    assert len(projects) == 2

    targets = {p["project_id"]: p["target"] for p in projects}
    assert targets[project_id] == "website"
    assert targets[android_id] == "android"

    # Preview HTML
    res_preview = client.get(f"/api/builders/preview/{project_id}")
    assert res_preview.status_code == 200
    assert "text/html" in res_preview.headers["Content-Type"]
    assert "Portfolio Site" in res_preview.text
    assert "SAMEORIGIN" in res_preview.headers.get("X-Frame-Options", "")

    # Preview CSS Asset
    res_css = client.get(f"/api/builders/preview/{project_id}/styles.css")
    assert res_css.status_code == 200
    assert "text/css" in res_css.headers["Content-Type"]
    assert "--accent: #44DCE2" in res_css.text

    # Preview JS Asset
    res_js = client.get(f"/api/builders/preview/{project_id}/app.js")
    assert res_js.status_code == 200
    assert "application/javascript" in res_js.headers["Content-Type"]

    # Missing project preview
    assert client.get("/api/builders/preview/non_existent_project").status_code == 404

    # Missing asset in existing project
    assert client.get(f"/api/builders/preview/{project_id}/missing.png").status_code == 404


def test_builders_build_endpoints(builder_setup):
    client, _, workspace = builder_setup

    token = client.get("/api/session").json()["token"]
    headers = {"x-adix-token": token}

    android_id = "test_build_android"
    AndroidBuilder.scaffold(workspace, android_id, "Android Build Test", "App")

    # Call Android build endpoint
    res_android_build = client.post(f"/api/builders/android/build/{android_id}", headers=headers)
    assert res_android_build.status_code == 200
    android_rec = res_android_build.json()
    assert android_rec["target"] == "android"
    assert "runtime_verification" in android_rec
    assert "pending" in android_rec["runtime_verification"] or "verified" in android_rec["runtime_verification"]

    # Scaffold iOS and call iOS build endpoint
    from adix.builders import IOSBuilder
    ios_id = "test_build_ios"
    IOSBuilder.scaffold(workspace, ios_id, "iOS Build Test", "App")

    res_ios_build = client.post(f"/api/builders/ios/build/{ios_id}", headers=headers)
    assert res_ios_build.status_code == 200
    ios_rec = res_ios_build.json()
    assert ios_rec["target"] == "ios"
    assert "physical iOS device required" in ios_rec["runtime_verification"]

    # Verify projects list includes updated runtime_verification
    res_list = client.get("/api/builders/projects")
    assert res_list.status_code == 200
    projects = {p["project_id"]: p for p in res_list.json()}
    assert android_id in projects
    assert projects[android_id]["runtime_verification"] == android_rec["runtime_verification"]
    assert ios_id in projects
    assert projects[ios_id]["runtime_verification"] == ios_rec["runtime_verification"]

def test_builders_download_endpoint(builder_setup):
    client, _, workspace = builder_setup
    project_id = 'test_download_proj'
    workspace.write_file(project_id, 'build/app.apk', 'fake_apk_binary_payload')

    res = client.get(f'/api/builders/download/{project_id}/build/app.apk')
    assert res.status_code == 200
    assert res.headers['content-type'] == 'application/vnd.android.package-archive'
    assert res.content == b'fake_apk_binary_payload'

    # Missing file returns 404
    res_404 = client.get(f'/api/builders/download/{project_id}/missing.apk')
    assert res_404.status_code == 404
