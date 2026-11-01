"""Image worker fixtures only; never launch a browser or run host probes."""

import asyncio
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO, StringIO
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


IMAGE = Path(__file__).resolve().parents[1] / "adix/build_worker/browser_image"


@pytest.fixture
def worker():
    assert (IMAGE / "browser_worker.py").is_file(), "Fixed browser worker is not implemented"
    spec = spec_from_file_location("template_browser_image_fixture", IMAGE / "browser_worker.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_host_guard_precedes_dependencies_and_input(worker, monkeypatch):
    loader = Mock(side_effect=AssertionError("Must not load image modules on host"))
    read = Mock(side_effect=AssertionError("Must not read supplied source on host"))
    output = StringIO()
    monkeypatch.setattr(worker.sys, "platform", "win32")
    monkeypatch.setattr(worker, "_dependencies", loader)
    monkeypatch.setattr(worker.sys, "stdin", SimpleNamespace(buffer=SimpleNamespace(read=read)))
    monkeypatch.setattr(worker.sys, "stdout", output)
    assert worker.main() == 2
    assert json.loads(output.getvalue())["error_code"] == "browser_boundary_required"
    loader.assert_not_called()
    read.assert_not_called()


@pytest.mark.parametrize("uid,marker", [(0, "1"), (65532, "0"), (65532, "")])
def test_nonroot_fixed_image_marker_is_required(worker, monkeypatch, uid, marker):
    loader = Mock()
    monkeypatch.setattr(worker.sys, "platform", "linux")
    monkeypatch.setattr(worker.os, "geteuid", lambda: uid, raising=False)
    monkeypatch.setenv("ADIX_PUBLIC_PROBE_IMAGE", marker)
    monkeypatch.setattr(worker, "_dependencies", loader)
    with pytest.raises(worker.BrowserWorkerError):
        worker.dispatch(b"PRIVATE")
    loader.assert_not_called()


class FakeLocator:
    def __init__(self, page, selector):
        self.page, self.selector = page, selector

    async def inner_text(self, **_kwargs):
        if self.selector == "body":
            return self.page.browser.sandbox
        return "Architecture" if self.page.tabbed else "Initial public panel"

    async def get_attribute(self, name, **_kwargs):
        assert name == "class"
        if self.selector == "#overlayScreen":
            return "overlay" if self.page.started else "overlay active"
        if self.selector == "#navMenu":
            return "nav-menu open" if self.page.menu else "nav-menu"
        return "tab-btn active" if self.page.tabbed else "tab-btn"

    async def click(self, **_kwargs):
        if self.page.browser.missing:
            return
        if "tab-2" in self.selector:
            self.page.tabbed = True
        elif self.selector == "#menuToggle":
            if not (self.page.menu and self.page.browser.sticky_menu):
                self.page.menu = not self.page.menu
        elif self.selector == "#startBtn":
            self.page.started = True

    async def evaluate(self, expression, **_kwargs):
        assert "toDataURL" in expression
        return "data:image/png;base64,started" if self.page.started else "data:image/png;base64,idle"


class FakePage:
    def __init__(self, context):
        self.context, self.browser = context, context.browser
        self.tabbed = self.menu = self.started = False
        self.events = {}

    def on(self, event, callback):
        self.events[event] = callback

    async def goto(self, url, **_kwargs):
        if url == "chrome://sandbox":
            return
        if self.context.route_handler is not None:
            for target in (url, url + "styles.css", url + ("game.js" if self.browser.game else "app.js")):
                route = FakeRoute(target)
                await self.context.route_handler(route)
                self.browser.routes.append(route)
            if self.browser.unexpected:
                route = FakeRoute("http://127.0.0.1:8765/api/session")
                await self.context.route_handler(route)
                self.browser.routes.append(route)
        if self.browser.page_error and "pageerror" in self.events:
            self.events["pageerror"](RuntimeError("PRIVATE"))

    def locator(self, selector):
        return FakeLocator(self, selector)

    async def evaluate(self, expression):
        assert "scrollWidth" in expression
        return not self.browser.overflow

    async def wait_for_function(self, expression, *, arg, **_kwargs):
        assert "toDataURL" in expression and arg.startswith("data:image/png")
        if not self.started or self.browser.frozen_canvas:
            raise TimeoutError("Synthetic missing frame change")


class FakeRoute:
    def __init__(self, url, method="GET"):
        self.request = SimpleNamespace(url=url, method=method)
        self.fulfilled = None
        self.aborted = False

    async def fulfill(self, **kwargs):
        self.fulfilled = kwargs

    async def abort(self):
        self.aborted = True


class FakeContext:
    def __init__(self, browser, options):
        self.browser, self.options = browser, options
        self.route_handler = None
        self.closed = False

    async def new_page(self):
        return FakePage(self)

    async def route(self, pattern, handler):
        assert pattern == "**/*"
        self.route_handler = handler

    async def close(self):
        self.closed = True


class FakeBrowser:
    version = "146.0.7680.0"

    def __init__(self, *, game=False, missing=False, unexpected=False, page_error=False,
                 overflow=False, frozen_canvas=False, sandbox=None, sticky_menu=False):
        self.game, self.missing, self.unexpected = game, missing, unexpected
        self.page_error, self.overflow, self.frozen_canvas = page_error, overflow, frozen_canvas
        self.sticky_menu = sticky_menu
        self.sandbox = sandbox if sandbox is not None else "Namespace sandbox Yes\nSeccomp-BPF sandbox Yes\n"
        self.contexts, self.routes = [], []
        self.closed = False
        self.launch_args = None

    async def launch(self, **kwargs):
        self.launch_args = kwargs
        return self

    async def new_context(self, **kwargs):
        context = FakeContext(self, kwargs)
        self.contexts.append(context)
        return context

    async def close(self):
        self.closed = True


class FakePlaywright:
    def __init__(self, browser):
        self.browser = browser
        self.closed = False

    async def __aenter__(self):
        return SimpleNamespace(chromium=self.browser)

    async def __aexit__(self, *_args):
        self.closed = True


@pytest.fixture
def public_request():
    from adix.build_worker.browser_contracts import catalog_snapshot, load_catalog, make_browser_request
    from adix.build_worker.source_contracts import make_request

    catalog = load_catalog((IMAGE / "templates.json").read_bytes())
    binding = {"task_id": "public_task", "project_id": "public_project", "attempt_id": "16bd2e52-ad76-46a7-8367-5700ca931be5",
               "source_request_id": "37cab162-c217-44fd-9f31-2b9ec8828803", "scope_id": "6afc8921-fc4b-4a6c-96a9-67f177b333a3",
               "goal_sha256": "a" * 64, "spec_sha256": "b" * 64, "cancel_generation": 0, "task_generation": 0}

    def make(profile="showcase_v1", variant="normal"):
        audit = make_request("16bd2e52-ad76-46a7-8367-5700ca931be5", binding,
                             "game" if profile == "snake_v1" else "web", catalog_snapshot(catalog, profile, variant))
        return make_browser_request(audit, profile, variant, catalog)

    return make, catalog


@pytest.mark.parametrize("game", [False, True])
def test_actual_fixed_actions_and_sandbox_options_produce_exact_bound_result(worker, public_request, game):
    from adix.build_worker.browser_contracts import validate_browser_result
    from adix.build_worker.source_contracts import canonical

    make, _ = public_request
    request = make("snake_v1" if game else "showcase_v1")
    browser = FakeBrowser(game=game)
    playwright = FakePlaywright(browser)
    result = asyncio.run(worker.verify_browser(request, playwright_factory=lambda: playwright))
    assert validate_browser_result(canonical(result), request) == result
    assert result["verified"] and result["runtime_exercised"] is True
    assert browser.launch_args["chromium_sandbox"] is True
    assert browser.launch_args["channel"] == "chromium"
    assert "--no-sandbox" not in browser.launch_args.get("args", [])
    assert browser.closed and playwright.closed and all(context.closed for context in browser.contexts)
    assert [context.options["viewport"] for context in browser.contexts[1:]] == [{"width": 1280, "height": 800}, {"width": 390, "height": 844}]
    assert all(context.options.get("service_workers") == "block" and context.options.get("accept_downloads") is False
               for context in browser.contexts[1:])
    for route in browser.routes:
        assert route.fulfilled and not route.aborted
        assert "unsafe-eval" not in route.fulfilled["headers"]["Content-Security-Policy"]


@pytest.mark.parametrize("status", ["Namespace sandbox No\nSeccomp-BPF sandbox Yes", "Namespace sandbox Yes", "Namespace sandbox Yes\nSeccomp-BPF sandbox No"])
def test_missing_actual_sandbox_proof_never_executes_source(worker, public_request, status):
    make, _ = public_request
    browser = FakeBrowser(sandbox=status)
    with pytest.raises(worker.BrowserWorkerError) as error:
        asyncio.run(worker.verify_browser(make(), playwright_factory=lambda: FakePlaywright(browser)))
    assert error.value.code == "browser_sandbox_unavailable"
    assert len(browser.contexts) == 1 and browser.routes == [] and browser.closed


@pytest.mark.parametrize("game", [False, True])
def test_missing_handlers_stay_unverified(worker, public_request, game):
    make, _ = public_request
    browser = FakeBrowser(game=game, missing=True)
    result = asyncio.run(worker.verify_browser(make("snake_v1" if game else "showcase_v1", "missing_handler"),
                                               playwright_factory=lambda: FakePlaywright(browser)))
    assert result["verified"] is False and result["checks"]["primary_action"] is False
    assert browser.closed


def test_mobile_menu_must_close_as_well_as_open(worker, public_request):
    make, _ = public_request
    browser = FakeBrowser(sticky_menu=True)
    result = asyncio.run(worker.verify_browser(make(), playwright_factory=lambda: FakePlaywright(browser)))
    assert result["verified"] is False and result["checks"]["secondary_action"] is False


def test_dependency_path_is_protected_even_if_already_present_later(worker, monkeypatch):
    monkeypatch.setattr(worker.sys, "path", ["/untrusted-fixture", worker.IMAGE_MODULE_PATH])
    imports = []

    def load(name):
        imports.append((name, worker.sys.path[0]))
        return name

    monkeypatch.setattr(worker.importlib, "import_module", load)
    assert worker._dependencies() == ("browser_contracts", "browser_probes")
    assert imports == [("browser_contracts", worker.IMAGE_MODULE_PATH), ("browser_probes", worker.IMAGE_MODULE_PATH)]


@pytest.mark.parametrize("option,check", [("page_error", "no_page_errors"), ("unexpected", "no_unexpected_requests"),
                                        ("overflow", "desktop_layout"), ("frozen_canvas", "secondary_action")])
def test_fault_evidence_is_observed_without_raw_error_or_source_echo(worker, public_request, option, check):
    make, _ = public_request
    game = option == "frozen_canvas"
    browser = FakeBrowser(game=game, **{option: True})
    result = asyncio.run(worker.verify_browser(make("snake_v1" if game else "showcase_v1"),
                                               playwright_factory=lambda: FakePlaywright(browser)))
    assert result["verified"] is False and result["checks"][check] is False
    assert "PRIVATE" not in json.dumps(result)
    if option == "unexpected":
        assert any(route.aborted for route in browser.routes)


def test_exact_probe_is_delegated_and_extended_probe_is_not(worker, monkeypatch):
    probes = SimpleNamespace(parse_request=Mock(), dispatch=Mock(), _require_image=Mock())
    contracts = SimpleNamespace(parse_browser_request=Mock(side_effect=ValueError("PRIVATE")))
    monkeypatch.setattr(worker, "_boundary", lambda: (contracts, probes))
    supplied = {"schema_version": 1, "run_id": "16bd2e52-ad76-46a7-8367-5700ca931be5", "probe": "network"}
    probes.parse_request.return_value = supplied
    probes.dispatch.return_value = {**supplied, "evidence": {"only_loopback": True, "unreachable_errno": 101}}
    assert worker.dispatch(json.dumps(supplied).encode()) == probes.dispatch.return_value
    probes.dispatch.assert_called_once_with(supplied)
    monkeypatch.setattr(worker, "_catalog", lambda _contracts: {})
    with pytest.raises(worker.BrowserWorkerError):
        worker.dispatch(json.dumps({**supplied, "command": "PRIVATE"}).encode())
    assert probes.dispatch.call_count == 1


def test_dispatch_validates_request_before_fixed_browser_and_result_after(worker, public_request, monkeypatch):
    from adix.build_worker import browser_contracts

    make, catalog = public_request
    request = make()
    monkeypatch.setattr(worker, "_boundary", lambda: (browser_contracts, SimpleNamespace()))
    monkeypatch.setattr(worker, "_catalog", lambda _contracts: catalog)
    original = worker.verify_browser
    browser = FakeBrowser()

    async def verify(value):
        return await original(value, playwright_factory=lambda: FakePlaywright(browser))

    monkeypatch.setattr(worker, "verify_browser", verify)
    assert worker.dispatch(request.to_bytes())["verified"] is True


def test_modified_html_rejects_before_browser_even_with_self_consistent_hashes(worker, public_request, monkeypatch):
    from adix.build_worker import browser_contracts
    from adix.build_worker.source_contracts import canonical, create_snapshot, make_request

    make, catalog = public_request
    request = make()
    files = {file.path: file.data() for file in request.snapshot.files}
    files["index.html"] += b"<!-- modified public fixture -->"
    changed = make_request(request.run_id, request.audit.to_dict()["binding"], "web", create_snapshot(files))
    value = request.to_dict()
    value["audit"] = changed.to_dict()
    verify = Mock(side_effect=AssertionError("No browser before exact catalog trust"))
    monkeypatch.setattr(worker, "_boundary", lambda: (browser_contracts, SimpleNamespace()))
    monkeypatch.setattr(worker, "_catalog", lambda _contracts: catalog)
    monkeypatch.setattr(worker, "verify_browser", verify)
    with pytest.raises(worker.BrowserWorkerError) as error:
        worker.dispatch(canonical(value))
    assert error.value.code == "browser_request_invalid"
    verify.assert_not_called()


def test_browser_cancellation_closes_every_owned_context_and_browser(worker, public_request):
    make, _ = public_request

    async def run():
        browser = FakeBrowser()
        entered = asyncio.Event()
        original = FakePage.goto

        async def wait(self, url, **kwargs):
            if url != "chrome://sandbox":
                entered.set()
                await asyncio.Event().wait()
            return await original(self, url, **kwargs)

        FakePage.goto = wait
        playwright = FakePlaywright(browser)
        task = asyncio.create_task(worker.verify_browser(make(), playwright_factory=lambda: playwright))
        try:
            await asyncio.wait_for(entered.wait(), 1)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(task, 1)
            assert browser.closed and playwright.closed and all(context.closed for context in browser.contexts)
        finally:
            FakePage.goto = original
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    asyncio.run(run())


def test_main_caps_input_and_output_even_when_internal_dispatch_is_replaced(worker, monkeypatch):
    read = Mock(return_value=b"{}")
    monkeypatch.setattr(worker, "_boundary", lambda: (SimpleNamespace(), SimpleNamespace()))
    monkeypatch.setattr(worker, "dispatch", lambda _raw: {"too_large": "x" * 65537})
    monkeypatch.setattr(worker.sys, "stdin", SimpleNamespace(buffer=SimpleNamespace(read=read)))
    output = StringIO()
    monkeypatch.setattr(worker.sys, "stdout", output)
    assert worker.main() == 2
    read.assert_called_once_with(262145)
    assert json.loads(output.getvalue())["error_code"] == "browser_result_invalid"
    assert len(output.getvalue().encode()) < 65536


@pytest.mark.parametrize("memory,pids,valid", [("1073741824", "256", True), ("536870912", "64", False),
                                             ("max", "256", False), ("1073741824", "max", False)])
def test_separate_probe_guard_requires_exact_new_limits(monkeypatch, memory, pids, valid):
    spec = spec_from_file_location("template_browser_probe_fixture", IMAGE / "browser_probes.py")
    probes = module_from_spec(spec)
    spec.loader.exec_module(probes)
    monkeypatch.setattr(probes.sys, "platform", "linux")
    monkeypatch.setattr(probes.os, "geteuid", lambda: 65532, raising=False)
    monkeypatch.setattr(probes.os, "statvfs", lambda _path: SimpleNamespace(f_flag=1), raising=False)
    monkeypatch.setattr(probes.os, "ST_RDONLY", 1, raising=False)
    monkeypatch.setenv("ADIX_PUBLIC_PROBE_IMAGE", "1")
    monkeypatch.setattr(probes, "_read_cgroup", lambda name: {"memory.max": memory, "pids.max": pids}[name])
    if valid:
        assert probes._require_image() is None
    else:
        with pytest.raises(probes.ProbeProtocolError):
            probes._require_image()


@pytest.mark.parametrize("raw", [b"", b"PRIVATE", b"\xff", b"[]", b"null", b"x" * 262145,
                                 b'{"schema_version":1,"schema_version":1}', b'{"x":NaN}'],
                         ids=["empty", "text", "utf8", "array", "null", "large", "duplicate", "nonfinite"])
def test_input_rejection_is_bounded_and_safe(worker, monkeypatch, raw):
    monkeypatch.setattr(worker, "_boundary", lambda: (SimpleNamespace(), SimpleNamespace()))
    output = StringIO()
    monkeypatch.setattr(worker.sys, "stdin", SimpleNamespace(buffer=BytesIO(raw)))
    monkeypatch.setattr(worker.sys, "stdout", output)
    assert worker.main() == 2
    assert "PRIVATE" not in output.getvalue()
    assert len(output.getvalue().encode()) < 65536


def test_fixed_image_context_uses_offline_hash_install_and_protected_nonroot_paths(worker):
    source = (IMAGE / "Dockerfile").read_text()
    assert source.startswith("ARG BASE_IMAGE\nFROM ${BASE_IMAGE}\n")
    assert "--no-index" in source and "--require-hashes" in source and "--no-cache-dir" in source
    assert "USER 65532:65532" in source and "WORKDIR /work" in source and "CMD []" in source
    assert "COPY ." not in source and "ADD " not in source
    assert 'org.adix.worker.protocol="browser-template-v1"' in source
    assert "--chmod=0555" in source
    assert (IMAGE / "browser_worker.py").read_bytes().startswith(b"#!/usr/bin/python3 -I\n")
    probes = (IMAGE / "browser_probes.py").read_text()
    assert '"1073741824"' in probes and '"256"' in probes
    assert "range(262)" in probes and "range(40)" in probes


@pytest.mark.parametrize("message,code", [
    ("chrome_crashpad_handler: --database is required PRIVATE", "browser_crashpad_unavailable"),
    ("Failed to move to new namespace: Operation not permitted PRIVATE", "browser_sandbox_unavailable"),
    ("Executable doesn't exist at PRIVATE", "browser_engine_missing"),
    ("can't start new thread PRIVATE", "browser_thread_start_failed"),
    ("PRIVATE unknown startup failure", "browser_worker_failed"),
])
def test_startup_failures_report_only_allowlisted_diagnostic_codes(worker, monkeypatch, message, code):
    monkeypatch.setattr(worker, "_boundary", lambda: (None, None))
    monkeypatch.setattr(worker, "dispatch", Mock(side_effect=RuntimeError(message)))
    output = StringIO()
    monkeypatch.setattr(worker.sys, "stdin", SimpleNamespace(buffer=BytesIO(b"{}")))
    monkeypatch.setattr(worker.sys, "stdout", output)
    assert worker.main() == 2
    assert json.loads(output.getvalue())["error_code"] == code
    assert "PRIVATE" not in output.getvalue()


def test_driver_stage_failure_is_identified_without_raw_error(worker, monkeypatch):
    monkeypatch.setattr(worker, "_boundary", lambda: (None, None))
    monkeypatch.setattr(worker, "_stage", "driver_start", raising=False)
    monkeypatch.setattr(worker, "dispatch", Mock(side_effect=RuntimeError("PRIVATE startup detail")))
    output = StringIO()
    monkeypatch.setattr(worker.sys, "stdin", SimpleNamespace(buffer=BytesIO(b"{}")))
    monkeypatch.setattr(worker.sys, "stdout", output)
    assert worker.main() == 2
    assert json.loads(output.getvalue())["error_code"] == "browser_driver_start_failed"
    assert "PRIVATE" not in output.getvalue()
