#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::path::PathBuf;
use std::process::{Child, Command};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

fn backend_command(python: &PathBuf, root: &PathBuf) -> Command {
    let mut cmd = Command::new(python);
    cmd.arg("scripts/run.py")
        .arg("--no-browser")
        .env_remove("ADIX_ALLOW_TEST_BYPASS")
        .current_dir(root);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x08000000;
        cmd.creation_flags(CREATE_NO_WINDOW);
    }
    cmd
}

#[cfg(test)]
mod launch_tests {
    use super::*;
    use std::ffi::OsStr;

    #[test]
    fn backend_launch_discards_inherited_test_bypass() {
        let cmd = backend_command(&PathBuf::from("python.exe"), &PathBuf::from("workspace"));
        let bypass = cmd.get_envs().find(|(key, _)| *key == OsStr::new("ADIX_ALLOW_TEST_BYPASS"));
        assert_eq!(bypass, Some((OsStr::new("ADIX_ALLOW_TEST_BYPASS"), None)));
        assert_eq!(cmd.get_args().collect::<Vec<_>>(), vec![OsStr::new("scripts/run.py"), OsStr::new("--no-browser")]);
    }
}

#[cfg(windows)]
mod win_job {
    use std::os::windows::io::RawHandle;

    #[repr(C)]
    struct IoCounters {
        read_operation_count: u64,
        write_operation_count: u64,
        other_operation_count: u64,
        read_transfer_count: u64,
        write_transfer_count: u64,
        other_transfer_count: u64,
    }

    #[repr(C)]
    struct JobobjectBasicLimitInformation {
        per_process_user_time_limit: i64,
        per_job_user_time_limit: i64,
        limit_flags: u32,
        minimum_working_set_size: usize,
        maximum_working_set_size: usize,
        active_process_limit: u32,
        affinity: usize,
        priority_class: u32,
        scheduling_class: u32,
    }

    #[repr(C)]
    struct JobobjectExtendedLimitInformation {
        basic_limit_information: JobobjectBasicLimitInformation,
        io_info: IoCounters,
        process_memory_limit: usize,
        job_memory_limit: usize,
        peak_process_memory_limit: usize,
        peak_job_memory_limit: usize,
    }

    const JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE: u32 = 0x00002000;
    const JOB_OBJECT_EXTENDED_LIMIT_INFORMATION_CLASS: u32 = 9;

    extern "system" {
        fn CreateJobObjectW(lp_job_attributes: *mut std::ffi::c_void, lp_name: *const u16) -> RawHandle;
        fn SetInformationJobObject(
            h_job: RawHandle,
            job_object_info_class: u32,
            lp_job_object_info: *const std::ffi::c_void,
            cb_job_object_info_length: u32,
        ) -> i32;
        fn AssignProcessToJobObject(h_job: RawHandle, h_process: RawHandle) -> i32;
        fn CloseHandle(h_object: RawHandle) -> i32;
    }

    pub struct JobObject(RawHandle);

    impl JobObject {
        pub fn create() -> Option<Self> {
            unsafe {
                let handle = CreateJobObjectW(std::ptr::null_mut(), std::ptr::null());
                if handle.is_null() {
                    return None;
                }
                let mut info: JobobjectExtendedLimitInformation = std::mem::zeroed();
                info.basic_limit_information.limit_flags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
                let res = SetInformationJobObject(
                    handle,
                    JOB_OBJECT_EXTENDED_LIMIT_INFORMATION_CLASS,
                    &info as *const _ as *const _,
                    std::mem::size_of::<JobobjectExtendedLimitInformation>() as u32,
                );
                if res == 0 {
                    CloseHandle(handle);
                    return None;
                }
                Some(JobObject(handle))
            }
        }

        pub fn assign_process(&self, process_handle: RawHandle) -> bool {
            unsafe { AssignProcessToJobObject(self.0, process_handle) != 0 }
        }
    }

    impl Drop for JobObject {
        fn drop(&mut self) {
            unsafe {
                CloseHandle(self.0);
            }
        }
    }
}

#[cfg(windows)]
fn acquire_single_instance_lock() -> bool {
    extern "system" {
        fn CreateMutexW(
            lp_mutex_attributes: *mut std::ffi::c_void,
            b_initial_owner: i32,
            lp_name: *const u16,
        ) -> *mut std::ffi::c_void;
        fn GetLastError() -> u32;
    }
    const ERROR_ALREADY_EXISTS: u32 = 183;
    let name: Vec<u16> = "Local\\ADIX_Desktop_SingleInstance_Mutex\0"
        .encode_utf16()
        .collect();
    unsafe {
        let handle = CreateMutexW(std::ptr::null_mut(), 1, name.as_ptr());
        if handle.is_null() || GetLastError() == ERROR_ALREADY_EXISTS {
            return false;
        }
        let _ = handle;
        true
    }
}

#[derive(Debug, PartialEq, Eq)]
enum BackendStatus {
    ReadyExistingAdix,
    PortOccupiedByAlien,
    PortAvailable,
}

fn check_backend_status() -> BackendStatus {
    use std::io::{Read, Write};
    use std::net::TcpStream;

    let Ok(mut stream) = TcpStream::connect_timeout(
        &"127.0.0.1:8765".parse().unwrap(),
        Duration::from_millis(600),
    ) else {
        return BackendStatus::PortAvailable;
    };

    let _ = stream.set_read_timeout(Some(Duration::from_millis(800)));
    let _ = stream.set_write_timeout(Some(Duration::from_millis(800)));
    let request = b"GET /api/snapshot HTTP/1.1\r\nHost: 127.0.0.1:8765\r\nConnection: close\r\n\r\n";
    if stream.write_all(request).is_err() {
        return BackendStatus::PortOccupiedByAlien;
    }

    let mut data = Vec::new();
    let mut chunk = [0u8; 1024];
    while let Ok(n) = stream.read(&mut chunk) {
        if n == 0 {
            break;
        }
        data.extend_from_slice(&chunk[..n]);
        let response = String::from_utf8_lossy(&data);
        if response.contains("200 OK")
            && (response.contains("\"profile\"")
                || response.contains("\"version\"")
                || response.contains("\"state\"")
                || response.contains("\"settings\"")
                || response.contains("\"mode\""))
        {
            return BackendStatus::ReadyExistingAdix;
        }
        if data.len() >= 8192 {
            break;
        }
    }
    BackendStatus::PortOccupiedByAlien
}

fn find_workspace_and_python() -> Option<(PathBuf, PathBuf)> {
    let mut candidates = Vec::new();

    if let Ok(root_env) = std::env::var("ADIX_ROOT") {
        candidates.push(PathBuf::from(root_env));
    }

    if let Ok(cwd) = std::env::current_dir() {
        candidates.push(cwd.clone());
        if let Some(parent) = cwd.parent() {
            candidates.push(parent.to_path_buf());
        }
    }

    if let Ok(exe) = std::env::current_exe() {
        if let Some(dir) = exe.parent() {
            candidates.push(dir.to_path_buf());
            let mut cur = dir;
            while let Some(parent) = cur.parent() {
                candidates.push(parent.to_path_buf());
                cur = parent;
            }
        }
    }

    for root in candidates {
        let python_candidates = if cfg!(windows) {
            vec![
                root.join("runtime").join("python").join("python.exe"),
                root.join(".venv").join("Scripts").join("python.exe"),
            ]
        } else {
            vec![root.join(".venv").join("bin").join("python")]
        };
        let run_script = root.join("scripts").join("run.py");
        for python in python_candidates {
            if python.is_file() && run_script.is_file() {
                return Some((root.clone(), python));
            }
        }
    }
    None
}

#[cfg(windows)]
fn show_error_dialog(title: &str, message: &str) {
    extern "system" {
        fn MessageBoxW(
            hwnd: *mut std::ffi::c_void,
            lp_text: *const u16,
            lp_caption: *const u16,
            u_type: u32,
        ) -> i32;
    }
    const MB_OK: u32 = 0x00000000;
    const MB_ICONERROR: u32 = 0x00000010;
    let t: Vec<u16> = format!("{}\0", title).encode_utf16().collect();
    let m: Vec<u16> = format!("{}\0", message).encode_utf16().collect();
    unsafe {
        MessageBoxW(std::ptr::null_mut(), m.as_ptr(), t.as_ptr(), MB_OK | MB_ICONERROR);
    }
}

fn main() {
    #[cfg(windows)]
    if !acquire_single_instance_lock() {
        show_error_dialog(
            "ADIX Desktop",
            "Another instance of ADIX Desktop is already running.\nPlease check your system tray or open http://127.0.0.1:8765 in your browser.",
        );
        return;
    }

    let owned_child: Arc<Mutex<Option<Child>>> = Arc::new(Mutex::new(None));
    #[cfg(windows)]
    let mut owned_job: Option<win_job::JobObject> = None;

    match check_backend_status() {
        BackendStatus::ReadyExistingAdix => {
            println!("Connected to existing ADIX backend on http://127.0.0.1:8765");
        }
        BackendStatus::PortOccupiedByAlien => {
            let msg = "Port 8765 is occupied by an unrecognized process.\nADIX will not terminate alien services.";
            eprintln!("{}", msg);
            #[cfg(windows)]
            show_error_dialog("ADIX Desktop Error", msg);
            return;
        }
        BackendStatus::PortAvailable => {
            let (root, python) = match find_workspace_and_python() {
                Some(p) => p,
                None => {
                    let msg = "Could not locate ADIX runtime.\nInstall ADIX components or run scripts/setup.ps1 first.";
                    eprintln!("{}", msg);
                    #[cfg(windows)]
                    show_error_dialog("ADIX Desktop Error", msg);
                    return;
                }
            };

            println!(
                "Spawning owned ADIX backend via {:?} in {:?}",
                python, root
            );

            let mut cmd = backend_command(&python, &root);

            let mut child = match cmd.spawn() {
                Ok(c) => c,
                Err(e) => {
                    eprintln!("Failed to spawn ADIX backend child process: {}", e);
                    return;
                }
            };

            #[cfg(windows)]
            if let Some(job) = win_job::JobObject::create() {
                use std::os::windows::io::AsRawHandle;
                job.assign_process(child.as_raw_handle());
                owned_job = Some(job);
            }

            let start = Instant::now();
            let mut ready = false;
            while start.elapsed() < Duration::from_secs(25) {
                if let Ok(Some(status)) = child.try_wait() {
                    eprintln!("ADIX backend exited prematurely with status: {:?}", status);
                    break;
                }
                if let BackendStatus::ReadyExistingAdix = check_backend_status() {
                    ready = true;
                    break;
                }
                std::thread::sleep(Duration::from_millis(250));
            }

            if !ready {
                let msg = "ADIX backend failed to become ready within timeout.\nCheck if another process is blocking port 8765.";
                eprintln!("{}", msg);
                #[cfg(windows)]
                show_error_dialog("ADIX Desktop Error", msg);
                let _ = child.kill();
                return;
            }

            println!("Owned ADIX backend is ready.");
            *owned_child.lock().unwrap() = Some(child);
        }
    }

    let child_handle = Arc::clone(&owned_child);

    tauri::Builder::default()
        .setup(|app| {
            use tauri::Manager;
            use tauri::menu::{Menu, MenuItem};
            use tauri::tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent};

            if let Some(window) = app.get_webview_window("main") {
                let win_clone = window.clone();
                window.on_window_event(move |event| {
                    if let tauri::WindowEvent::CloseRequested { api, .. } = event {
                        api.prevent_close();
                        let _ = win_clone.hide();
                    }
                });
                let _ = window.show();
                let _ = window.set_focus();
            }

            let show_item = MenuItem::with_id(app, "show", "Show Dashboard", true, None::<&str>)?;
            let hide_item = MenuItem::with_id(app, "hide", "Hide to Tray", true, None::<&str>)?;
            let quit_item = MenuItem::with_id(app, "quit", "Quit ADIX", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&show_item, &hide_item, &quit_item])?;

            let _tray = TrayIconBuilder::new()
                .menu(&menu)
                .show_menu_on_left_click(false)
                .on_menu_event(|app, event| {
                    match event.id.as_ref() {
                        "show" => {
                            if let Some(win) = app.get_webview_window("main") {
                                let _ = win.show();
                                let _ = win.set_focus();
                            }
                        }
                        "hide" => {
                            if let Some(win) = app.get_webview_window("main") {
                                let _ = win.hide();
                            }
                        }
                        "quit" => {
                            app.exit(0);
                        }
                        _ => {}
                    }
                })
                .on_tray_icon_event(|tray, event| {
                    if let TrayIconEvent::Click { button: MouseButton::Left, button_state: MouseButtonState::Up, .. } = event {
                        let app = tray.app_handle();
                        if let Some(win) = app.get_webview_window("main") {
                            if win.is_visible().unwrap_or(false) {
                                let _ = win.hide();
                            } else {
                                let _ = win.show();
                                let _ = win.set_focus();
                            }
                        }
                    }
                })
                .build(app)?;

            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("Could not build ADIX desktop host")
        .run(move |_app_handle, event| match event {
            tauri::RunEvent::ExitRequested { .. } | tauri::RunEvent::Exit => {
                if let Some(mut child) = child_handle.lock().unwrap().take() {
                    let _ = child.kill();
                }
            }
            _ => {}
        });

    #[cfg(windows)]
    drop(owned_job);
}
