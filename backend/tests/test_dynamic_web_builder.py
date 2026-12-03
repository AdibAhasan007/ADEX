import json
from pathlib import Path

from adix.builders.web import WebBuilder
from adix.builders.web_templates import extract_prompt_details
from adix.workspace.manager import WorkspaceManager


def test_extract_prompt_details_from_markdown():
    proposal_text = """# Executive Project Proposal: Enterprise AI Operations Dashboard

Client: Apex Global Solutions
Estimated Quote: $4,500
Estimated Timeline: 3 Weeks

Key Deliverables:
- Real-Time Event Stream Pipeline
- Biometric Security Gateway
- Swarm Worker Dispatch Center
- Automated Audit Reporter
"""
    details = extract_prompt_details(proposal_text)
    assert details["client"] == "Apex Global Solutions"
    assert details["budget"] == "$4,500"
    assert details["timeline"] == "3 Weeks"
    assert len(details["deliverables"]) >= 4
    assert "Real-Time Event Stream Pipeline" in details["deliverables"]
    assert "Biometric Security Gateway" in details["deliverables"]


def test_web_builder_scaffolds_dashboard_with_extracted_scope(tmp_path: Path):
    manager = WorkspaceManager(tmp_path)
    project_id = "test_dashboard_project"
    prompt = """Client: Apex Global Solutions
Budget: $4,500
Deliverables:
- Event Stream Ingestion
- Worker Health Monitor
"""
    files = WebBuilder.scaffold(manager, project_id, "Operations Dashboard", prompt)
    assert files == ["index.html", "styles.css", "app.js", "manifest.json"]

    html = manager.read_file(project_id, "index.html")
    assert "Apex Global Solutions" in html
    assert "$4,500" in html
    assert "Event Stream Ingestion" in html
    assert "EXECUTIVE OPERATIONS DASHBOARD" in html

    css = manager.read_file(project_id, "styles.css")
    assert "--accent: #44DCE2" in css
    assert "@media (max-width: 768px)" in css

    js = manager.read_file(project_id, "app.js")
    assert "recordSearch" in js
    assert "pipelineTable" in html
    assert "tableBody" in js

    manifest = json.loads(manager.read_file(project_id, "manifest.json"))
    assert manifest["app_type"] == "dashboard"
    assert manifest["status"] == "ready"


def test_web_builder_scaffolds_ecommerce_archetype(tmp_path: Path):
    manager = WorkspaceManager(tmp_path)
    project_id = "test_store_project"
    files = WebBuilder.scaffold(
        manager,
        project_id,
        "Cyber Hardware Store",
        "Online ecommerce shop with shopping cart and product catalog for TechCorp",
    )
    assert files == ["index.html", "styles.css", "app.js", "manifest.json"]

    html = manager.read_file(project_id, "index.html")
    assert "E-COMMERCE CATALOG & CHECKOUT" in html
    assert "cartDrawerBackdrop" in html

    manifest = json.loads(manager.read_file(project_id, "manifest.json"))
    assert manifest["app_type"] == "ecommerce"


def test_web_builder_scaffolds_saas_pricing_archetype(tmp_path: Path):
    manager = WorkspaceManager(tmp_path)
    project_id = "test_saas_project"
    files = WebBuilder.scaffold(
        manager,
        project_id,
        "Cloud Agent Suite",
        "Modern SaaS software subscription with pricing tiers and FAQ",
    )
    assert files == ["index.html", "styles.css", "app.js", "manifest.json"]

    html = manager.read_file(project_id, "index.html")
    assert "AUTONOMOUS SOFTWARE SUITE" in html
    assert "billingSwitch" in html

    manifest = json.loads(manager.read_file(project_id, "manifest.json"))
    assert manifest["app_type"] == "saas"


def test_web_builder_scaffolds_booking_archetype(tmp_path: Path):
    manager = WorkspaceManager(tmp_path)
    project_id = "test_booking_project"
    files = WebBuilder.scaffold(
        manager,
        project_id,
        "Apex Executive Clinic",
        "Online consultation booking and reservation appointment system",
    )
    assert files == ["index.html", "styles.css", "app.js", "manifest.json"]

    html = manager.read_file(project_id, "index.html")
    assert "CONSULTATION & SERVICE RESERVATION" in html
    assert "bookingForm" in html

    manifest = json.loads(manager.read_file(project_id, "manifest.json"))
    assert manifest["app_type"] == "booking"


def test_web_builder_verify_and_repair_malformed_files():
    malformed = {
        "index.html": "<head><title>Test</title></head><h1>Missing tags</h1>",
        "styles.css": "body { color: red; }",
        "app.js": "",
    }
    repaired = WebBuilder.verify_and_repair(malformed)

    assert "<!DOCTYPE html>" in repaired["index.html"]
    assert '<meta name="viewport"' in repaired["index.html"]
    assert "</body>" in repaired["index.html"]
    assert "</html>" in repaired["index.html"]

    assert "--accent: #44DCE2" in repaired["styles.css"]
    assert "@media (max-width: 768px)" in repaired["styles.css"]

    assert "DOMContentLoaded" in repaired["app.js"]
