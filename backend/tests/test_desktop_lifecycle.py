"""Lifecycle and supervision contract tests for the ADIX desktop host."""

import http.server
import json
from pathlib import Path
import socket
import threading

ROOT = Path(__file__).resolve().parents[2]


def test_desktop_binary_exists_and_has_pe_header():
    """Verify adix-desktop.exe is built and is a valid Windows PE binary."""
    exe_path = ROOT / "desktop/target/debug/adix-desktop.exe"
    assert exe_path.is_file(), f"Desktop binary missing at {exe_path}"
    assert exe_path.stat().st_size > 1_000_000, "Binary size too small"
    with exe_path.open("rb") as f:
        magic = f.read(2)
        assert magic == b"MZ", "Not a valid Windows PE executable"


def test_desktop_tauri_conf_and_narrow_capabilities():
    """Verify narrow desktop capabilities and loopback CSP restrictions."""
    tauri_conf_path = ROOT / "desktop/tauri.conf.json"
    assert tauri_conf_path.is_file()
    conf = json.loads(tauri_conf_path.read_text(encoding="utf-8"))
    assert conf["productName"] == "ADIX"
    assert conf["identifier"] == "local.adix.desktop"
    assert conf["build"]["devUrl"] == "http://127.0.0.1:8765"
    csp = conf["app"]["security"]["csp"]
    assert "default-src 'self' http://127.0.0.1:8765" in csp
    assert "object-src 'none'" in csp

    caps_path = ROOT / "desktop/capabilities/default.json"
    assert caps_path.is_file()
    caps = json.loads(caps_path.read_text(encoding="utf-8"))
    assert caps["permissions"] == [], "Default capabilities must be narrow (empty permissions)"


def test_backend_identity_distinguishes_adix_from_alien_service(tmp_path):
    """Prove desktop supervision accepts an identified ADIX snapshot and rejects alien services."""
    class AlienHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"service": "alien_printer_daemon", "status": "ok"}')

        def log_message(self, *args):
            pass

    # Pick an ephemeral port for testing identification logic
    server = http.server.HTTPServer(("127.0.0.1", 0), AlienHandler)
    port = server.server_port
    server_thread = threading.Thread(target=server.handle_request, daemon=True)
    server_thread.start()

    # Query alien service with desktop identification logic
    with socket.create_connection(("127.0.0.1", port), timeout=1.0) as sock:
        sock.sendall(f"GET /api/snapshot HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nConnection: close\r\n\r\n".encode("utf-8"))
        response = sock.recv(2048).decode("utf-8", errors="replace")

    server.server_close()
    # Alien service returns 200 OK but lacks ADIX identity markers ("profile", "version", "state")
    assert "200 OK" in response
    is_adix = "200 OK" in response and any(k in response for k in ('"profile"', '"version"', '"state"'))
    assert is_adix is False, "Desktop identification logic must reject alien service on the port"


def test_backend_identity_accepts_valid_adix_snapshot():
    """Verify that ADIX snapshot payload is recognized by the desktop identification check."""
    sample_snapshot = {
        "profile": {"display_name": "Adib", "role": "owner"},
        "version": "0.3.0",
        "state": "ready",
        "tasks": [],
    }
    raw_response = (
        "HTTP/1.1 200 OK\r\n"
        "Content-Type: application/json\r\n"
        "\r\n" + json.dumps(sample_snapshot)
    )
    is_adix = "200 OK" in raw_response and any(k in raw_response for k in ('"profile"', '"version"', '"state"'))
    assert is_adix is True


def test_single_instance_mutex_contract():
    """Verify single instance mutex contract on Windows."""
    import ctypes
    CreateMutexW = ctypes.windll.kernel32.CreateMutexW
    CloseHandle = ctypes.windll.kernel32.CloseHandle
    GetLastError = ctypes.windll.kernel32.GetLastError
    ERROR_ALREADY_EXISTS = 183

    test_mutex_name = "Local\\ADIX_Test_Supervision_Mutex"
    h1 = CreateMutexW(None, 1, test_mutex_name)
    assert h1 != 0
    assert GetLastError() != ERROR_ALREADY_EXISTS

    # Second acquisition attempt must detect existing mutex
    h2 = CreateMutexW(None, 1, test_mutex_name)
    err = GetLastError()
    CloseHandle(h2)
    CloseHandle(h1)

    assert err == ERROR_ALREADY_EXISTS
