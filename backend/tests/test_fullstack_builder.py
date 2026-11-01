"""Unit tests for the FullStackBuilder enterprise scaffolding engine."""

import ast
import json
from pathlib import Path

from adix.builders.fullstack import FullStackBuilder
from adix.workspace.manager import WorkspaceManager


def test_fullstack_builder_scaffolds_all_tiers(tmp_path: Path):
    workspace = WorkspaceManager(tmp_path)
    project_id = "test_fullstack_proj_001"

    prompt = """
    Client Partner: FinTech Global Ltd.
    Budget: $15,000 USD
    Deliverables:
    - FastAPI Backend with REST endpoints
    - SQLite database layer with schema migrations
    - Interactive Dashboard client with dark mode
    """

    files = FullStackBuilder.scaffold(
        manager=workspace,
        project_id=project_id,
        title="FinTech Risk Assessment Platform",
        prompt=prompt,
    )

    # 1. Assert all essential files exist
    expected_files = {
        "index.html",
        "styles.css",
        "app.js",
        "server.py",
        "database.py",
        "models.py",
        "schema.sql",
        "requirements.txt",
        "README.md",
        "manifest.json",
    }
    assert expected_files.issubset(set(files))

    # 2. Assert Python syntax is valid AST
    server_py = workspace.read_file(project_id, "server.py")
    database_py = workspace.read_file(project_id, "database.py")
    models_py = workspace.read_file(project_id, "models.py")

    ast.parse(server_py)
    ast.parse(database_py)
    ast.parse(models_py)

    assert "FastAPI" in server_py
    assert "/api/records" in server_py
    assert "sqlite3" in database_py
    assert "RecordCreate" in models_py

    # 3. Assert SQL schema is well-formed
    schema_sql = workspace.read_file(project_id, "schema.sql")
    assert "CREATE TABLE IF NOT EXISTS records" in schema_sql
    assert "CREATE INDEX" in schema_sql

    # 4. Assert HTML/CSS/JS frontend
    html = workspace.read_file(project_id, "index.html")
    assert "<!DOCTYPE html>" in html
    assert "FinTech Global Ltd." in html
    assert "apiStatusBadge" in html

    # 5. Assert manifest structure
    manifest_data = json.loads(workspace.read_file(project_id, "manifest.json"))
    assert manifest_data["target"] == "fullstack"
    assert manifest_data["partner"] == "FinTech Global Ltd."
    assert manifest_data["stack"]["backend"] == "FastAPI"
    assert manifest_data["stack"]["database"] == "SQLite3"


def test_fullstack_builder_verify_and_repair_resilience():
    corrupted_files = {
        "index.html": "<h1>No doctype or closing</h1>",
        "server.py": "def invalid_syntax( broken",
        "models.py": "class Broken ::: syntax",
    }

    repaired = FullStackBuilder.verify_and_repair(corrupted_files)

    # HTML repaired
    assert "<!DOCTYPE html>" in repaired["index.html"]
    assert "</html>" in repaired["index.html"]

    # Python files repaired to syntactically valid code
    ast.parse(repaired["server.py"])
    ast.parse(repaired["models.py"])
    assert "FastAPI" in repaired["server.py"]
    assert "RecordItem" in repaired["models.py"]
