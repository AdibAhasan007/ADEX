import json
from pathlib import Path

from adix.builders import AndroidBuilder, IOSBuilder, WebBuilder
from adix.workspace.manager import WorkspaceManager


def test_web_builder_scaffolds_responsive_website(tmp_path: Path):
    manager = WorkspaceManager(tmp_path)
    project_id = "test_portfolio"
    files = WebBuilder.scaffold(manager, project_id, "Portfolio Showcase", "Personal developer site")

    assert "index.html" in files
    assert "styles.css" in files
    assert "app.js" in files
    assert "manifest.json" in files

    html = manager.read_file(project_id, "index.html")
    assert "Portfolio Showcase" in html
    assert "viewport" in html
    assert "Personal developer site" in html

    css = manager.read_file(project_id, "styles.css")
    assert "--accent: #44DCE2" in css
    assert "@media (max-width: 768px)" in css

    manifest = json.loads(manager.read_file(project_id, "manifest.json"))
    assert manifest["target"] == "website"
    assert "desktop" in manifest["viewports"]
    assert "mobile" in manifest["viewports"]


def test_android_builder_preflight_and_scaffold(tmp_path: Path):
    preflight = AndroidBuilder.preflight()
    assert "tools" in preflight
    assert "flutter" in preflight["tools"]
    assert "adb" in preflight["tools"]
    assert "java" in preflight["tools"]
    assert "android_sdk" in preflight["tools"]

    manager = WorkspaceManager(tmp_path)
    project_id = "test_android_app"
    files = AndroidBuilder.scaffold(manager, project_id, "Task Manager Mobile", "Track tasks on the go")

    assert "pubspec.yaml" in files
    assert "lib/main.dart" in files
    assert "android/app/build.gradle" in files
    assert "manifest.json" in files

    dart = manager.read_file(project_id, "lib/main.dart")
    assert "Task Manager Mobile" in dart
    assert "AdixMobileApp" in dart

    manifest = json.loads(manager.read_file(project_id, "manifest.json"))
    assert manifest["target"] == "android"
    assert manifest["build_status"] in ("ready", "tools_missing")


def test_ios_builder_preflight_and_scaffold(tmp_path: Path):
    preflight = IOSBuilder.preflight()
    assert "tools" in preflight
    assert "wsl" in preflight["tools"]
    assert "Physical iOS device" in preflight["truthful_boundary"]

    manager = WorkspaceManager(tmp_path)
    project_id = "test_ios_app"
    files = IOSBuilder.scaffold(manager, project_id, "Health Tracker iOS", "Native Swift app")

    assert "Package.swift" in files
    assert any("App.swift" in f for f in files)
    assert any("ContentView.swift" in f for f in files)
    assert "manifest.json" in files

    swift = manager.read_file(project_id, "Package.swift")
    assert ".iOS(.v16)" in swift

    manifest = json.loads(manager.read_file(project_id, "manifest.json"))
    assert manifest["target"] == "ios"
    assert manifest["device_verification"] == "device_test_pending"


def test_android_builder_analysis_and_build_record(tmp_path: Path):
    manager = WorkspaceManager(tmp_path)
    project_id = "test_android_analysis"
    AndroidBuilder.scaffold(manager, project_id, "Inventory App", "Manage stock")

    # Analyze project
    analysis = AndroidBuilder.analyze_project(manager, project_id)
    assert analysis["has_pubspec"] is True
    assert analysis["has_main_dart"] is True
    assert analysis["has_gradle"] is True
    assert analysis["syntax_valid"] is True
    assert analysis["package_name"] == "com.adix.app"
    assert analysis["compile_sdk"] == 34
    assert analysis["target_sdk"] == 34

    # Build APK record
    build_rec = AndroidBuilder.build_apk(manager, project_id)
    assert build_rec["target"] == "android"
    assert "runtime_verification" in build_rec
    assert "pending" in build_rec["runtime_verification"] or "verified" in build_rec["runtime_verification"]

    # Manifest updated
    manifest = json.loads(manager.read_file(project_id, "manifest.json"))
    assert "build_record" in manifest
    assert manifest["runtime_verification"] == build_rec["runtime_verification"]


def test_ios_builder_package_analysis_and_build_record(tmp_path: Path):
    manager = WorkspaceManager(tmp_path)
    project_id = "test_ios_analysis"
    IOSBuilder.scaffold(manager, project_id, "Fitness Pro iOS", "Track workouts")

    # Analyze package
    analysis = IOSBuilder.analyze_package(manager, project_id)
    assert analysis["has_package"] is True
    assert analysis["has_app_swift"] is True
    assert analysis["has_content_view"] is True
    assert analysis["status"] == "compatible"
    assert "SwiftPM native compatible" in analysis["plugin_compatibility"]

    # Build package record
    build_rec = IOSBuilder.build_package(manager, project_id)
    assert build_rec["target"] == "ios"
    assert "physical iOS device required" in build_rec["runtime_verification"]
    assert "flutter_ios_comparison" in build_rec

    # Manifest updated
    manifest = json.loads(manager.read_file(project_id, "manifest.json"))
    assert "build_record" in manifest
    assert manifest["runtime_verification"] == build_rec["runtime_verification"]


def test_ios_builder_detects_unsupported_plugins(tmp_path: Path):
    manager = WorkspaceManager(tmp_path)
    project_id = "test_ios_unsupported"
    IOSBuilder.scaffold(manager, project_id, "Legacy Plugin App", "App with pods")

    # Inject unsupported Podfile
    manager.write_file(project_id, "Podfile", "platform :ios, '14.0'\npod 'Alamofire'")

    analysis = IOSBuilder.analyze_package(manager, project_id)
    assert analysis["status"] == "incompatible"
    assert any("CocoaPods" in p for p in analysis["unsupported_plugins"])
    assert "Compatibility warnings" in analysis["plugin_compatibility"]


def test_android_success_does_not_alter_ios_status(tmp_path: Path):
    manager = WorkspaceManager(tmp_path)

    # Scaffold both
    android_id = "android_proj"
    ios_id = "ios_proj"
    AndroidBuilder.scaffold(manager, android_id, "Android Proj", "Android")
    IOSBuilder.scaffold(manager, ios_id, "iOS Proj", "iOS")

    # Run Android build
    AndroidBuilder.build_apk(manager, android_id)

    # Verify iOS manifest is untouched and remains independent
    ios_manifest = json.loads(manager.read_file(ios_id, "manifest.json"))
    assert ios_manifest["target"] == "ios"
    assert ios_manifest["device_verification"] == "device_test_pending"


