# Service/diagnostic wiring fixtures explicitly bypass the production command lock.
# Production default-deny acceptance is covered by test_command_lock.py.
from pathlib import Path
import json
import pytest
from fastapi.testclient import TestClient

from adix.app import create_app
from adix.builders.game import GameBuilder
from adix.workspace.manager import WorkspaceManager


@pytest.fixture
def game_setup(tmp_path: Path):
    db_path = tmp_path / "state.sqlite3"
    workspace_dir = tmp_path / "workspace"
    workspace = WorkspaceManager(base_dir=workspace_dir)

    app = create_app(
        db_path,
        manage_runtime=False,
        workspace_manager=workspace,
        allow_test_bypass=True,
    )
    with TestClient(app) as client:
        yield client, workspace


def test_game_builder_detect_game_type():
    assert GameBuilder.detect_game_type("make a snake game") == "snake"
    assert GameBuilder.detect_game_type("একটি সাপের খেলা বানাও") == "snake"

    assert GameBuilder.detect_game_type("retro space shooter with lasers and asteroids") == "space_shooter"
    assert GameBuilder.detect_game_type("মহাকাশ স্পেস যুদ্ধ গেম") == "space_shooter"

    assert GameBuilder.detect_game_type("breakout brick breaker with paddle") == "breakout"
    assert GameBuilder.detect_game_type("একটি বল এবং প্যাডেল খেলা") == "breakout"


def test_game_builder_scaffold(game_setup):
    _, workspace = game_setup
    project_id = "test_cyber_snake"

    files = GameBuilder.scaffold(
        workspace,
        project_id=project_id,
        title="Cyber Arcade Snake",
        prompt="retro neon snake game",
        game_type="snake",
    )

    assert "index.html" in files
    assert "game.js" in files
    assert "styles.css" in files
    assert "manifest.json" in files

    # Verify manifest
    manifest_data = json.loads(workspace.read_file(project_id, "manifest.json"))
    assert manifest_data["target"] == "game"
    assert manifest_data["title"] == "Cyber Arcade Snake"
    assert manifest_data["game_type"] == "snake"
    assert "desktop" in manifest_data["viewports"]

    # Verify HTML canvas & audio
    html = workspace.read_file(project_id, "index.html")
    assert "<canvas" in html
    assert "Cyber Arcade Snake" in html

    # Verify JS logic contains procedural Web Audio and game loop
    js = workspace.read_file(project_id, "game.js")
    assert "AudioContext" in js
    assert "requestAnimationFrame" in js
    assert "localStorage" in js


def test_game_builder_api_and_preview(game_setup):
    client, _ = game_setup
    token = client.get("/api/session").json()["token"]
    headers = {"x-adix-token": token}

    # Test POST /api/projects/build for game target
    res_build = client.post(
        "/api/projects/build",
        json={
            "target": "game",
            "title": "Neon Galaxy Defender",
            "prompt": "neon space shooter",
            "game_type": "space_shooter",
        },
        headers=headers,
    )
    assert res_build.status_code == 200
    data_build = res_build.json()
    assert data_build["success"] is True
    project_id = data_build["project_id"]
    assert project_id.startswith("game_")
    assert "index.html" in data_build["files"]

    # Preview game via /api/builders/preview/{project_id}
    res_preview = client.get(f"/api/builders/preview/{project_id}")
    assert res_preview.status_code == 200
    assert "text/html" in res_preview.headers["content-type"]
    assert "<canvas" in res_preview.text

    # Verify asset delivery for game.js and styles.css
    res_js = client.get(f"/api/builders/preview/{project_id}/game.js")
    assert res_js.status_code == 200
    assert "application/javascript" in res_js.headers["content-type"]

    res_css = client.get(f"/api/builders/preview/{project_id}/styles.css")
    assert res_css.status_code == 200
    assert "text/css" in res_css.headers["content-type"]
