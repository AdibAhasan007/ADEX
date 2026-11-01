# ADIX desktop host

This directory contains the Tauri 2 native Windows host for ADIX. The host owns
the desktop window and tray lifecycle, discovers an available backend runtime,
starts the backend on the local loopback port, and cleans up the child process
when the desktop host exits.

## Development

Install Rust with the MSVC toolchain, Microsoft C++ Build Tools, and WebView2.
Start the frontend and backend from the repository root, then run:

```powershell
Set-Location desktop
..\frontend\node_modules\.bin\tauri.cmd dev
```

The host can also start the backend itself when the source `.venv` is available.
For an installed or staged payload it prefers `runtime\python\python.exe`,
followed by the source `.venv` and then a system Python fallback. Application data
uses the configured ADIX data-root contract and is not stored in the installed
program directory.

## Release build

```powershell
cargo build --release --manifest-path desktop\Cargo.toml
```

The native executable is written to
`desktop\target\release\adix-desktop.exe`. The current release build has been
compiled successfully in this workspace.

## Packaging status

`desktop\tauri.conf.json` currently keeps Tauri bundling disabled. The Windows
distribution pipeline stages `adix-desktop.exe` into the payload and creates the
source distribution ZIP; Inno Setup remains the intended installer path.

The native release binary has not yet been accepted as a clean-Windows installed
EXE. Inno Setup compilation, code signing, WebView2 validation, install/repair/
upgrade/uninstall flows, and full runtime lifecycle testing require a Windows
machine with the relevant tools and a clean test environment.

Reference: https://v2.tauri.app/start/prerequisites/
