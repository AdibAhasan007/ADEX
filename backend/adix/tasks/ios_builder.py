import os
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Any, Dict


def scaffold_swift_project(project_dir: Path, app_name: str = "AdixIOSApp") -> Path:
    project_dir.mkdir(parents=True, exist_ok=True)
    sources_dir = project_dir / "Sources" / app_name
    sources_dir.mkdir(parents=True, exist_ok=True)

    package_swift = f"""// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "{app_name}",
    platforms: [
        .iOS(.v17)
    ],
    products: [
        .executable(
            name: "{app_name}",
            targets: ["{app_name}"]
        ),
    ],
    targets: [
        .target(
            name: "{app_name}",
            path: "Sources/{app_name}"
        ),
    ]
)
"""
    (project_dir / "Package.swift").write_text(package_swift, encoding="utf-8")

    content_view = """import SwiftUI

@main
struct AdixIOSApp: App {
    var body: some Scene {
        WindowGroup {
            ContentView()
        }
    }
}

struct ContentView: View {
    @State private var counter: Int = 0

    var body: some View {
        ZStack {
            Color(red: 0.04, green: 0.06, blue: 0.10)
                .ignoresSafeArea()

            VStack(spacing: 20) {
                Image(systemName: "bolt.fill")
                    .resizable()
                    .scaledToFit()
                    .frame(width: 60, height: 60)
                    .foregroundColor(Color(red: 0.22, green: 0.74, blue: 0.97))

                Text("ADIX iOS Assistant")
                    .font(.title)
                    .fontWeight(.bold)
                    .foregroundColor(.white)

                Text("Interactions: \\(counter)")
                    .font(.headline)
                    .foregroundColor(Color(red: 0.58, green: 0.64, blue: 0.72))

                Button(action: { counter += 1 }) {
                    Text("Increment Pulse")
                        .fontWeight(.semibold)
                        .padding()
                        .frame(maxWidth: 200)
                        .background(Color(red: 0.01, green: 0.52, blue: 0.78))
                        .foregroundColor(.white)
                        .cornerRadius(10)
                }
            }
            .padding()
        }
    }
}
"""
    (sources_dir / "ContentView.swift").write_text(content_view, encoding="utf-8")

    readme_content = f"""# {app_name} — iOS Project
Generated autonomously by ADIX AI Assistant.

## macOS Compilation Instructions
1. Transfer this folder to a Mac running macOS Sonoma (14.0+) or Sequoia (15.0+).
2. Ensure Xcode 15 or 16 is installed (`xcode-select --install`).
3. Open Terminal, navigate to this directory, and run:
   ```bash
   swift build
   ```
4. Or open in Xcode:
   ```bash
   open Package.swift
   ```
"""
    (project_dir / "README.md").write_text(readme_content, encoding="utf-8")
    return project_dir


def package_ios_source_zip(project_dir: Path) -> Path:
    zip_path = project_dir / f"{project_dir.name}_ios_source.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, _, files in os.walk(project_dir):
            for file in files:
                p = Path(root) / file
                if not any(ign in p.parts for ign in [".build", ".git", ".swiftpm"]):
                    rel = p.relative_to(project_dir)
                    zf.write(p, arcname=str(rel))
    return zip_path


def build_ios_project(project_dir: Path) -> Dict[str, Any]:
    zip_file = package_ios_source_zip(project_dir)

    # Truth in Engineering platform limitation check
    if sys.platform != "darwin":
        return {
            "success": False,
            "status": "BLOCKED_BY_ENVIRONMENT",
            "message": "Native iOS IPA compilation requires Apple macOS hardware with Xcode installed. Current host is Windows.",
            "source_zip_path": str(zip_file.resolve()),
            "source_zip_size_kb": round(zip_file.stat().st_size / 1024, 2),
            "manifest": {
                "project_type": "SwiftPM iOS Application (iOS 17+)",
                "files_generated": ["Package.swift", "Sources/ContentView.swift", "README.md"],
                "export_ready": True,
            },
            "instructions": "Download the exported Swift package ZIP and run 'swift build' or open in Xcode on macOS.",
        }

    # On macOS with Xcode:
    try:
        proc = subprocess.run(
            ["swift", "build"],
            cwd=str(project_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=120,
            check=False,
        )
        return {
            "success": proc.returncode == 0,
            "status": "compiled" if proc.returncode == 0 else "compilation_failed",
            "logs": proc.stdout,
            "source_zip_path": str(zip_file.resolve()),
        }
    except Exception as e:
        return {
            "success": False,
            "status": "error",
            "message": str(e),
            "source_zip_path": str(zip_file.resolve()),
        }
