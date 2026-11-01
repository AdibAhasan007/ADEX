"""Native iOS application builder for ADIX using SwiftPM and xtool.

Performs preflight toolchain diagnostics, scaffolds native SwiftPM iOS packages,
and records truthful build/device evidence without fabricated simulator claims.
"""

from __future__ import annotations

import json
import os
import shutil
from .artifacts import inspect_artifact
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Dict, List

if TYPE_CHECKING:
    from adix.workspace.manager import WorkspaceManager


class IOSBuilder:
    """Manages SwiftPM iOS project scaffolding and xtool/WSL preflights."""

    @classmethod
    def preflight(cls) -> Dict[str, Any]:
        """Inspects local environment for WSL, Swift, xtool, and Apple signing credentials."""
        has_wsl = shutil.which("wsl") is not None
        has_swift = shutil.which("swift") is not None
        has_xtool = shutil.which("xtool") is not None
        has_apple_team = bool(os.environ.get("APPLE_DEVELOPER_TEAM_ID"))

        tools = {
            "wsl": has_wsl,
            "swift": has_swift,
            "xtool": has_xtool,
            "apple_developer_team": has_apple_team,
        }

        # A Windows WSL build is unavailable until Stop can own Linux children.
        build_ready = os.name != "nt" and has_swift and has_xtool and has_apple_team

        missing = [name for name, present in tools.items() if not present]

        return {
            "ready": build_ready,
            "tools": tools,
            "missing": missing,
            "truthful_boundary": (
                "Windows does not provide a native iOS simulator. "
                "Physical iOS device tethering and a valid Apple Developer Team profile "
                "are required for runtime verification. WSL presence alone does not establish "
                "xtool toolchain readiness."
            ),
            "summary": (
                "Native Swift/xtool tools and Apple team setup detected; device acceptance pending."
                if build_ready
                else "Windows WSL compilation is unavailable until Linux process-family cancellation is implemented."
                if os.name == "nt"
                else f"Prerequisites incomplete: {', '.join(missing)}."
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
        """Scaffolds a SwiftPM iOS project into the scoped workspace."""
        display_title = title.strip() or "ADIX iOS App"
        app_name = "".join(c for c in display_title if c.isalnum())
        if not app_name or not app_name[0].isalpha():
            app_name = f"Adix{app_name}" if app_name else "AdixApp"
        app_name = app_name[:30]

        preflight_info = cls.preflight()

        swift_title = '"' + display_title.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t") + '"'

        package_swift_content = f"""// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "{app_name}",
    platforms: [
        .iOS(.v16)
    ],
    products: [
        .executable(
            name: "{app_name}",
            targets: ["{app_name}"]
        )
    ],
    dependencies: [],
    targets: [
        .executableTarget(
            name: "{app_name}",
            dependencies: [],
            path: "Sources/{app_name}"
        ),
        .testTarget(
            name: "{app_name}Tests",
            dependencies: ["{app_name}"],
            path: "Tests/{app_name}Tests"
        )
    ]
)
"""

        app_swift_content = f"""import SwiftUI

@main
struct {app_name}App: App {{
    var body: some Scene {{
        WindowGroup {{
            ContentView()
        }}
    }}
}}
"""

        content_view_swift = f"""import SwiftUI

struct ContentView: View {{
    @State private var counter = 0

    var body: some View {{
        ZStack {{
            Color(red: 0.024, green: 0.051, blue: 0.067)
                .ignoresSafeArea()

            VStack(spacing: 24) {{
                Image(systemName: "iphone.gen3")
                    .resizable()
                    .scaledToFit()
                    .frame(width: 64, height: 64)
                    .foregroundColor(Color(red: 0.267, green: 0.863, blue: 0.886))

                Text({swift_title})
                    .font(.title2)
                    .fontWeight(.bold)
                    .foregroundColor(.white)

                Text("Scaffolded autonomously by ADIX Personal Assistant.")
                    .font(.footnote)
                    .foregroundColor(Color(red: 0.576, green: 0.663, blue: 0.686))
                    .multilineTextAlignment(.center)
                    .padding(.horizontal)

                Button(action: {{ counter += 1 }}) {{
                    HStack {{
                        Image(systemName: "hand.tap")
                        Text("Taps: \\(counter)")
                    }}
                    .font(.subheadline)
                    .fontWeight(.medium)
                    .foregroundColor(Color(red: 0.024, green: 0.051, blue: 0.067))
                    .padding(.horizontal, 24)
                    .padding(.vertical, 12)
                    .background(Color(red: 0.267, green: 0.863, blue: 0.886))
                    .cornerRadius(8)
                }}
            }}
            .padding()
        }}
    }}
}}

struct ContentView_Previews: PreviewProvider {{
    static var previews: some View {{
        ContentView()
    }}
}}
"""

        test_swift_content = f"""import XCTest
@testable import {app_name}

final class {app_name}Tests: XCTestCase {{
    func testExample() throws {{
        XCTAssertTrue(true, "Initial scaffold test passes.")
    }}
}}
"""

        files_written = [
            ("Package.swift", package_swift_content),
            (f"Sources/{app_name}/App.swift", app_swift_content),
            (f"Sources/{app_name}/ContentView.swift", content_view_swift),
            (f"Tests/{app_name}Tests/{app_name}Tests.swift", test_swift_content),
        ]

        created_files = []
        for rel_path, content in files_written:
            manager.write_file(project_id, rel_path, content)
            created_files.append(rel_path)

        manifest = {
            "target": "ios",
            "title": display_title,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "preflight": preflight_info,
            "build_status": "ready" if preflight_info["ready"] else "tools_missing",
            "device_verification": "device_test_pending",
            "runtime_verification": "pending (physical iOS device required; Windows does not run iOS simulator)",
            "truthful_boundary": preflight_info["truthful_boundary"],
            "files": created_files + ["manifest.json"],
        }
        manager.write_file(project_id, "manifest.json", json.dumps(manifest, indent=2))
        created_files.append("manifest.json")

        return created_files

    @classmethod
    def analyze_package(
        cls,
        manager: WorkspaceManager,
        project_id: str,
    ) -> Dict[str, Any]:
        """Analyzes SwiftPM iOS package, verifies compatibility, and inspects for unsupported plugins."""
        files = [f.path for f in manager.list_files(project_id)]
        has_package = "Package.swift" in files
        has_app = any("App.swift" in f for f in files)
        has_content = any("ContentView.swift" in f for f in files)

        unsupported_plugins: List[str] = []
        if "Podfile" in files or "Podfile.lock" in files:
            unsupported_plugins.append("CocoaPods (unsupported in standalone xtool SwiftPM pipeline)")

        package_content = manager.read_file(project_id, "Package.swift") if has_package else ""
        if "AppKit" in package_content or ("macOS" in package_content and ".iOS" not in package_content):
            unsupported_plugins.append("macOS-only AppKit dependency")

        is_compatible = has_package and has_app and has_content and len(unsupported_plugins) == 0

        return {
            "has_package": has_package,
            "has_app_swift": has_app,
            "has_content_view": has_content,
            "swift_tools_version": "5.9",
            "platform": "iOS 16.0+",
            "unsupported_plugins": unsupported_plugins,
            "plugin_compatibility": (
                "SwiftPM native compatible; no unsupported CocoaPods or macOS plugins detected."
                if is_compatible
                else f"Compatibility warnings: {'; '.join(unsupported_plugins)}"
            ),
            "status": "compatible" if is_compatible else "incompatible",
        }

    @classmethod
    def build_package(
        cls,
        manager: WorkspaceManager,
        project_id: str,
    ) -> Dict[str, Any]:
        """Evaluates xtool cross-platform compilation or records truthful preflight evidence."""
        preflight_info = cls.preflight()
        analysis = cls.analyze_package(manager, project_id)

        has_physical_device = False
        device_details: List[str] = []

        if os.name == "nt" and preflight_info["ready"]:
            build_record = {
                "status": "unsupported_environment", "target": "ios", "project_id": project_id,
                "bundle_path": None, "analysis": analysis, "preflight": preflight_info,
                "device_connected": False, "device_details": [],
                "runtime_verification": "pending (physical iOS device required; WSL cancellation unavailable)",
                "flutter_ios_comparison": "Native iOS compilation requires a supported Apple/xtool environment.",
                "android_independence": "Android build success is independent of iOS verification.",
                "summary": "WSL build is unavailable until Linux process-family cancellation is implemented.",
            }
        elif not preflight_info["ready"]:
            build_record = {
                "status": "preflight_missing",
                "target": "ios",
                "project_id": project_id,
                "bundle_path": None,
                "analysis": analysis,
                "preflight": preflight_info,
                "device_connected": has_physical_device,
                "device_details": device_details,
                "runtime_verification": "pending (physical iOS device required; Windows does not run iOS simulator)",
                "flutter_ios_comparison": "Standard Flutter iOS build requires macOS/Xcode; xtool route requires WSL, Swift, and physical device tethering.",
                "android_independence": "Android build success is independent and does not alter iOS verification status.",
                "summary": (
                    f"iOS build preflight incomplete: {preflight_info['summary']} "
                    "Physical iOS device and Apple Developer Team profile required for runtime installation."
                ),
            }
        else:
            cmd = ["wsl", "xtool", "build", "--target", "ios"] if shutil.which("wsl") else ["xtool", "build"]
            build_res = manager.execute_command(project_id, cmd, timeout_s=120.0)
            expected_bundle = ".build/xtool/App.ipa"
            artifact = inspect_artifact(manager, project_id, expected_bundle, "ipa") if build_res.exit_code == 0 else None
            build_success = build_res.exit_code == 0 and artifact is not None
            build_record = {
                "status": "completed" if build_success else "build_failed",
                "target": "ios",
                "project_id": project_id,
                "bundle_path": expected_bundle if build_success else None,
                "artifact": artifact,
                "analysis": analysis,
                "preflight": preflight_info,
                "device_connected": has_physical_device,
                "device_details": device_details,
                "runtime_verification": (
                    "verified_on_device" if has_physical_device else "pending (physical iOS device required)"
                ),
                "flutter_ios_comparison": "Standard Flutter iOS build requires macOS/Xcode; xtool route operates via WSL.",
                "android_independence": "Android build success is independent and does not alter iOS verification status.",
                "summary": (
                    "iOS package compiled via xtool."
                    if build_success
                    else f"xtool produced no valid IPA or failed (exit code {build_res.exit_code}): {build_res.stderr[:200]}"
                ),
            }

        try:
            manifest_raw = manager.read_file(project_id, "manifest.json")
            manifest = json.loads(manifest_raw)
        except Exception:
            manifest = {"target": "ios", "project_id": project_id}

        manifest["build_record"] = build_record
        manifest["runtime_verification"] = build_record["runtime_verification"]
        manager.write_file(project_id, "manifest.json", json.dumps(manifest, indent=2))

        return build_record
