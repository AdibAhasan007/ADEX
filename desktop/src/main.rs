#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

fn main() {
    // Source-mode host only. The loopback service is started separately.
    // No shell, filesystem, microphone or command execution bridge is granted.
    tauri::Builder::default()
        .run(tauri::generate_context!())
        .expect("Could not start the ADIX desktop host");
}
