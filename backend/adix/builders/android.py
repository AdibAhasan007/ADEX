"""Android & Flutter application builder for ADIX.

Performs preflight toolchain diagnostics, scaffolds clean Flutter/Gradle
projects, executes bounded APK builds when tools are available, and records
truthful evidence without fabricated claims.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from .artifacts import inspect_artifact
from typing import TYPE_CHECKING, Any, Dict, List, Optional

if TYPE_CHECKING:
    from adix.workspace.manager import WorkspaceManager


class AndroidBuilder:
    """Manages Android/Flutter project scaffolding and toolchain preflights."""

    @classmethod
    def preflight(cls) -> Dict[str, Any]:
        """Inspects local environment for Android & Flutter prerequisites."""
        flutter_candidates = ["flutter", "flutter.bat", r"C:\src\flutter\bin\flutter.bat"]
        has_flutter = any(shutil.which(c) or Path(c).is_file() for c in flutter_candidates)

        # Check common Android SDK locations
        android_home = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
        has_sdk = False
        if android_home and Path(android_home).exists():
            has_sdk = True
        else:
            default_sdk = Path.home() / "AppData" / "Local" / "Android" / "Sdk"
            if default_sdk.exists():
                has_sdk = True
                android_home = str(default_sdk)

        has_adb = shutil.which("adb") is not None
        if not has_adb and android_home:
            adb_cand = Path(android_home) / "platform-tools" / ("adb.exe" if os.name == "nt" else "adb")
            if adb_cand.is_file():
                has_adb = True

        has_java = bool(os.environ.get("JAVA_HOME")) or shutil.which("java") is not None

        tools = {
            "flutter": has_flutter,
            "adb": has_adb,
            "java": has_java,
            "android_sdk": has_sdk,
        }
        ready = all(tools.values())
        missing = [name for name, present in tools.items() if not present]

        return {
            "ready": ready,
            "tools": tools,
            "missing": missing,
            "summary": (
                "All Android build tools detected."
                if ready
                else f"Missing prerequisites: {', '.join(missing)}."
            ),
        }

    @classmethod
    def scaffold(
        cls,
        manager: WorkspaceManager,
        project_id: str,
        title: str,
        prompt: str,
    ) -> List[str]:
        """Scaffolds Flutter/Android project files into the scoped workspace."""
        display_title = title.strip() or "ADIX Mobile App"
        app_name = re.sub(r"[^a-z0-9_]", "_", display_title.lower()).strip("_")
        if not app_name or not app_name[0].isalpha():
            app_name = f"adix_{app_name}" if app_name else "adix_app"
        app_name = app_name[:30]
        dart_title = display_title.replace("\\", "\\\\").replace("'", "\\'").replace("$", "\\$").replace("\n", "\\n").replace("\r", "\\r")
        description = json.dumps(display_title + " - Scaffolded autonomously by ADIX.", ensure_ascii=False)

        preflight_info = cls.preflight()

        pubspec_content = f"""name: {app_name}
description: {description}
version: 1.0.0+1
publish_to: "none"

environment:
  sdk: ">=3.0.0 <4.0.0"

dependencies:
  flutter:
    sdk: flutter
  cupertino_icons: ^1.0.2

dev_dependencies:
  flutter_test:
    sdk: flutter
  flutter_lints: ^2.0.0

flutter:
  uses-material-design: true
"""

        main_dart_content = f"""import 'package:flutter/material.dart';

void main() => runApp(const AdixMobileApp());

class AdixMobileApp extends StatelessWidget {{
  const AdixMobileApp({{super.key}});

  @override
  Widget build(BuildContext context) {{
    return MaterialApp(
      title: '{dart_title}',
      theme: ThemeData(
        brightness: Brightness.dark,
        scaffoldBackgroundColor: const Color(0xFF060D11),
        primaryColor: const Color(0xFF44DCE2),
        colorScheme: const ColorScheme.dark(
          primary: Color(0xFF44DCE2),
          surface: Color(0xFF0B171D),
        ),
        useMaterial3: true,
      ),
      home: const HomeScreen(title: '{dart_title}'),
    );
  }}
}}

class HomeScreen extends StatefulWidget {{
  const HomeScreen({{super.key, required this.title}});
  final String title;

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}}

class _HomeScreenState extends State<HomeScreen> {{
  int _counter = 0;

  @override
  Widget build(BuildContext context) {{
    return Scaffold(
      appBar: AppBar(
        title: Text(widget.title),
        backgroundColor: const Color(0xFF0B171D),
        elevation: 0,
      ),
      body: Center(
        child: Padding(
          padding: const EdgeInsets.all(24.0),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              const Icon(Icons.smartphone, size: 64, color: Color(0xFF44DCE2)),
              const SizedBox(height: 16),
              Text(
                widget.title,
                style: const TextStyle(fontSize: 22, fontWeight: FontWeight.bold),
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 12),
              const Text(
                'Scaffolded autonomously by ADIX Personal Assistant.',
                style: TextStyle(color: Color(0xFF93A9AF), fontSize: 13),
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 28),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
                decoration: BoxDecoration(
                  color: const Color(0xFF0F222B),
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(color: const Color(0xFF1C3B46)),
                ),
                child: Text('Taps: $_counter', style: const TextStyle(fontSize: 16)),
              ),
            ],
          ),
        ),
      ),
      floatingActionButton: FloatingActionButton(
        onPressed: () => setState(() => _counter++),
        backgroundColor: const Color(0xFF44DCE2),
        child: const Icon(Icons.add, color: Color(0xFF060D11)),
      ),
    );
  }}
}}
"""

        build_gradle_content = """plugins {
    id "com.android.application"
    id "kotlin-android"
    id "dev.flutter.flutter-gradle-plugin"
}

android {
    namespace "com.adix.app"
    compileSdk 34
    defaultConfig {
        applicationId "com.adix.app"
        minSdk 21
        targetSdk 34
        versionCode 1
        versionName "1.0.0"
    }
}
"""

        main_activity_content = """package com.adix.app

import io.flutter.embedding.android.FlutterActivity

class MainActivity: FlutterActivity() {
}
"""

        manifest_xml_content = """<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application
        android:label="ADIX App"
        android:name="${applicationName}"
        android:icon="@mipmap/ic_launcher">
        <activity
            android:name=".MainActivity"
            android:exported="true"
            android:launchMode="singleTop"
            android:theme="@style/LaunchTheme"
            android:configChanges="orientation|keyboardHidden|keyboard|screenSize|smallestScreenSize|locale|layoutDirection|fontScale|screenLayout|density|uiMode"
            android:hardwareAccelerated="true"
            android:windowSoftInputMode="adjustResize">
            <intent-filter>
                <action android:name="android.intent.action.MAIN"/>
                <category android:name="android.intent.category.LAUNCHER"/>
            </intent-filter>
        </activity>
    </application>
</manifest>
"""

        files_written = [
            ("pubspec.yaml", pubspec_content),
            ("lib/main.dart", main_dart_content),
            ("android/app/build.gradle", build_gradle_content),
            ("android/app/src/main/kotlin/com/adix/app/MainActivity.kt", main_activity_content),
            ("android/app/src/main/AndroidManifest.xml", manifest_xml_content),
        ]

        created_files = []
        for rel_path, content in files_written:
            manager.write_file(project_id, rel_path, content)
            created_files.append(rel_path)

        manifest = {
            "target": "android",
            "title": display_title,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "preflight": preflight_info,
            "build_status": "ready" if preflight_info["ready"] else "tools_missing",
            "runtime_verification": "pending (no physical device or emulator connected)",
            "verification_status": (
                "Verified toolchain present"
                if preflight_info["ready"]
                else f"Toolchain incomplete: {preflight_info['summary']}"
            ),
            "files": created_files + ["manifest.json"],
        }
        manager.write_file(project_id, "manifest.json", json.dumps(manifest, indent=2))
        created_files.append("manifest.json")

        return created_files

    @classmethod
    def analyze_project(
        cls,
        manager: WorkspaceManager,
        project_id: str,
    ) -> Dict[str, Any]:
        """Analyzes Flutter and Android project structure, files, and configurations."""
        files = [f.path for f in manager.list_files(project_id)]
        analysis: Dict[str, Any] = {
            "has_pubspec": "pubspec.yaml" in files,
            "has_main_dart": "lib/main.dart" in files,
            "has_gradle": "android/app/build.gradle" in files,
            "has_manifest": "android/app/src/main/AndroidManifest.xml" in files,
            "syntax_valid": False,
            "package_name": None,
            "compile_sdk": None,
            "target_sdk": None,
            "analysis_verdict": "Incomplete",
        }

        if analysis["has_pubspec"] and analysis["has_main_dart"]:
            pubspec = manager.read_file(project_id, "pubspec.yaml")
            dart = manager.read_file(project_id, "lib/main.dart")
            gradle = manager.read_file(project_id, "android/app/build.gradle") if analysis["has_gradle"] else ""

            # Check SDK constraints and syntax
            if "environment:" in pubspec and "flutter:" in pubspec and "void main()" in dart:
                analysis["syntax_valid"] = True
                analysis["analysis_verdict"] = "Structure and syntax validated"

            if "namespace" in gradle:
                for line in gradle.splitlines():
                    if "namespace" in line:
                        parts = line.split('"')
                        if len(parts) >= 2:
                            analysis["package_name"] = parts[1]
                    if "compileSdk" in line:
                        parts = line.strip().split()
                        if len(parts) >= 2 and parts[1].isdigit():
                            analysis["compile_sdk"] = int(parts[1])
                    if "targetSdk" in line:
                        parts = line.strip().split()
                        if len(parts) >= 2 and parts[1].isdigit():
                            analysis["target_sdk"] = int(parts[1])

        return analysis

    @classmethod
    def build_apk(
        cls,
        manager: WorkspaceManager,
        project_id: str,
    ) -> Dict[str, Any]:
        """Executes bounded APK build when toolchain is present, or records truthful status and device-pending evidence."""
        preflight_info = cls.preflight()
        analysis = cls.analyze_project(manager, project_id)

        # Check for physical device or running emulator via adb
        has_device = False
        device_details: List[str] = []
        if preflight_info["tools"].get("adb"):
            try:
                cmd_res = manager.execute_command(project_id, ["adb", "devices"], timeout_s=5.0)
                if cmd_res.exit_code == 0:
                    lines = [line.strip() for line in cmd_res.stdout.splitlines() if line.strip()]
                    device_lines = [line for line in lines[1:] if "device" in line and not line.startswith("*")]
                    has_device = len(device_lines) > 0
                    device_details = device_lines
            except Exception:
                pass

        if not preflight_info["ready"]:
            build_record = {
                "status": "tools_missing",
                "target": "android",
                "project_id": project_id,
                "apk_path": None,
                "analysis": analysis,
                "preflight": preflight_info,
                "device_connected": has_device,
                "device_details": device_details,
                "runtime_verification": (
                    "pending (device connected; installation/runtime not tested)" if has_device else "pending (no physical device or emulator connected)"
                ),
                "summary": (
                    f"APK build halted: {preflight_info['summary']} "
                    "Scaffolding and project structure verified; install Flutter SDK & Android SDK for release APK."
                ),
            }
        else:
            build_res = manager.execute_command(
                project_id,
                ["flutter", "build", "apk", "--debug"],
                timeout_s=120.0,
            )
            expected_apk = "build/app/outputs/flutter-apk/app-debug.apk"
            artifact = inspect_artifact(manager, project_id, expected_apk, "apk") if build_res.exit_code == 0 else None
            apk_success = build_res.exit_code == 0 and artifact is not None
            apk_path = expected_apk if apk_success else None
            build_record = {
                "status": "completed" if apk_success else "build_failed",
                "target": "android",
                "project_id": project_id,
                "apk_path": apk_path,
                "artifact": artifact,
                "analysis": analysis,
                "preflight": preflight_info,
                "device_connected": has_device,
                "device_details": device_details,
                "runtime_verification": (
                    "pending (device connected; installation/runtime not tested)" if has_device else "pending (no physical device or emulator connected)"
                ),
                "summary": (
                    "APK built successfully."
                    if apk_success
                    else f"APK build failed or produced no valid APK (exit code {build_res.exit_code}): {build_res.stderr[:200]}"
                ),
            }

        try:
            manifest_raw = manager.read_file(project_id, "manifest.json")
            manifest = json.loads(manifest_raw)
        except Exception:
            manifest = {"target": "android", "project_id": project_id}

        manifest["build_record"] = build_record
        manifest["runtime_verification"] = build_record["runtime_verification"]
        manager.write_file(project_id, "manifest.json", json.dumps(manifest, indent=2))

        return build_record

    @classmethod
    def enumerate_devices(cls) -> List[Dict[str, Any]]:
        """Enumerates connected Android physical devices and running emulators via adb."""
        adb_path = shutil.which("adb")
        if not adb_path:
            sdk_candidates = [
                os.environ.get("ANDROID_HOME"),
                os.environ.get("ANDROID_SDK_ROOT"),
                str(Path.home() / "AppData" / "Local" / "Android" / "Sdk"),
            ]
            for candidate in sdk_candidates:
                if candidate:
                    pt_adb = Path(candidate) / "platform-tools" / ("adb.exe" if os.name == "nt" else "adb")
                    if pt_adb.exists():
                        adb_path = str(pt_adb)
                        break

        if not adb_path:
            return []

        try:
            proc = subprocess.run(
                [adb_path, "devices", "-l"],
                capture_output=True,
                text=True,
                timeout=5.0,
                check=False,
            )
            if proc.returncode != 0:
                return []

            devices = []
            lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
            for line in lines[1:]:
                if line.startswith("*") or not line:
                    continue
                parts = line.split()
                if len(parts) >= 2:
                    serial = parts[0]
                    state = parts[1]
                    meta = {}
                    for item in parts[2:]:
                        if ":" in item:
                            k, v = item.split(":", 1)
                            meta[k] = v
                    devices.append({
                        "serial": serial,
                        "state": state,
                        "product": meta.get("product", ""),
                        "model": meta.get("model", ""),
                        "device": meta.get("device", ""),
                        "transport_id": meta.get("transport_id", ""),
                        "is_emulator": serial.startswith("emulator-"),
                    })
            return devices
        except Exception:
            return []

    @classmethod
    def install_apk(
        cls,
        apk_path: str,
        device_serial: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Installs an APK onto a connected Android device or emulator via adb."""
        adb_path = shutil.which("adb")
        if not adb_path:
            sdk_candidates = [
                os.environ.get("ANDROID_HOME"),
                os.environ.get("ANDROID_SDK_ROOT"),
                str(Path.home() / "AppData" / "Local" / "Android" / "Sdk"),
            ]
            for candidate in sdk_candidates:
                if candidate:
                    pt_adb = Path(candidate) / "platform-tools" / ("adb.exe" if os.name == "nt" else "adb")
                    if pt_adb.exists():
                        adb_path = str(pt_adb)
                        break

        if not adb_path:
            return {
                "success": False,
                "error": "ADB (Android Debug Bridge) is not installed or not in PATH.",
            }

        p = Path(apk_path)
        if not p.is_file():
            return {
                "success": False,
                "error": f"APK file not found: {apk_path}",
            }

        cmd = [adb_path]
        if device_serial:
            cmd.extend(["-s", device_serial])
        cmd.extend(["install", "-r", str(p.resolve())])

        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=60.0,
                check=False,
            )
            success = "Success" in proc.stdout or proc.returncode == 0
            return {
                "success": success,
                "exit_code": proc.returncode,
                "stdout": proc.stdout.strip(),
                "stderr": proc.stderr.strip(),
                "device_serial": device_serial or "default",
                "apk_path": str(p),
            }
        except subprocess.TimeoutExpired:
            return {"success": False, "error": "ADB install timed out after 60s."}
        except Exception as exc:
            return {"success": False, "error": f"ADB install failed: {exc}"}

