# ADIX desktop source host

This is a Tauri 2 source scaffold. It opens the local service at `http://127.0.0.1:8765`; it does not manage a bundled Python sidecar yet. Native IPC capabilities are empty. Native OS window controls are retained until close/tray lifecycle is implemented.

After installing Rust MSVC, Microsoft C++ Build Tools and WebView2, run the local service with `Start-ADIX.cmd`, then:

```powershell
Set-Location desktop
../frontend/node_modules/.bin/tauri.cmd dev
```

Rust was unavailable during this milestone. No native executable was built or tested. Sidecar packaging, tray, autostart, single-instance handoff and Windows-authenticated enrollment remain pending. Do not enable launch-at-login with this scaffold.

Reference: https://v2.tauri.app/start/prerequisites/
