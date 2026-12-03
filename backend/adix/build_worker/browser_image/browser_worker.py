#!/usr/bin/python3 -I
"""Fixed trusted template browser checks and separate public boundary probes."""

import asyncio
import importlib
import json
import os
from pathlib import Path
import re
import sys


MAX_REQUEST_BYTES = 262144
MAX_OUTPUT_BYTES = 65536
IMAGE_MODULE_PATH = "/opt/adix-browser"
ORIGIN = "https://adix-template.invalid/"
CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; connect-src 'none'; media-src 'none'; font-src 'none'; "
    "object-src 'none'; frame-src 'none'; worker-src 'none'; base-uri 'none'; "
    "form-action 'none'"
)
LAYOUT = """() => document.documentElement.clientWidth > 0 &&
    Math.max(document.documentElement.scrollWidth, document.body.scrollWidth)
    <= document.documentElement.clientWidth + 1"""
CANVAS = "(canvas) => canvas.toDataURL('image/png')"
CANVAS_CHANGED = "(before) => document.getElementById('gameCanvas').toDataURL('image/png') !== before"
_stage = None


class BrowserWorkerError(ValueError):
    def __init__(self, code="browser_request_invalid"):
        self.code = code
        super().__init__(f"Trusted template browser check unavailable ({code}).")


def _dependencies():
    sys.path[:] = [path for path in sys.path if path != IMAGE_MODULE_PATH]
    sys.path.insert(0, IMAGE_MODULE_PATH)
    return importlib.import_module("browser_contracts"), importlib.import_module("browser_probes")


def _boundary():
    if (sys.platform != "linux" or getattr(os, "geteuid", lambda: None)() != 65532
            or os.environ.get("ADIX_PUBLIC_PROBE_IMAGE") != "1"):
        raise BrowserWorkerError("browser_boundary_required")
    try:
        contracts, probes = _dependencies()
        probes._require_image()
        return contracts, probes
    except Exception:
        raise BrowserWorkerError("browser_boundary_required") from None


def _catalog(contracts):
    with Path(IMAGE_MODULE_PATH, "templates.json").open("rb") as source:
        raw = source.read(MAX_REQUEST_BYTES + 1)
    return contracts.load_catalog(raw)


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise BrowserWorkerError()
        result[key] = value
    return result


def _nonfinite(_value):
    raise BrowserWorkerError()


def _selector(raw):
    try:
        if not isinstance(raw, bytes) or not 1 <= len(raw) <= MAX_REQUEST_BYTES:
            raise BrowserWorkerError()
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_nonfinite)
        if not isinstance(value, dict):
            raise BrowserWorkerError()
        return value
    except (ValueError, TypeError, UnicodeError, RecursionError):
        raise BrowserWorkerError() from None


async def _close(resource):
    await asyncio.wait_for(resource.close(), 2)


async def _sandbox(browser):
    context = await browser.new_context(java_script_enabled=False, service_workers="block", accept_downloads=False)
    try:
        page = await context.new_page()
        await page.goto("chrome://sandbox", wait_until="domcontentloaded", timeout=3000)
        text = await page.locator("body").inner_text(timeout=1000)
        return isinstance(text, str) and len(text) <= 16384 and all(
            re.search(pattern, text, re.IGNORECASE) is not None for pattern in (
                r"\bNamespace sandbox\s+Yes\b", r"\bSeccomp-BPF sandbox\s+Yes\b"
            )
        )
    finally:
        await _close(context)


async def _layout(page):
    try:
        return await page.evaluate(LAYOUT) is True
    except Exception:
        return False


async def _showcase_action(page, *, mobile):
    try:
        if mobile:
            menu = page.locator("#navMenu")
            before = (await menu.get_attribute("class", timeout=1000) or "").split()
            await page.locator("#menuToggle").click(timeout=1500)
            after = (await menu.get_attribute("class", timeout=1000) or "").split()
            await page.locator("#menuToggle").click(timeout=1500)
            closed = (await menu.get_attribute("class", timeout=1000) or "").split()
            return "open" not in before and "open" in after and "open" not in closed
        panel = page.locator("#tabContent")
        before = await panel.inner_text(timeout=1000)
        tab = page.locator('.tab-btn[data-tab="tab-2"]')
        await tab.click(timeout=1500)
        after = await panel.inner_text(timeout=1000)
        active = (await tab.get_attribute("class", timeout=1000) or "").split()
        return before != after and "Architecture" in after and "active" in active
    except Exception:
        return False


async def _snake_actions(page):
    try:
        overlay = page.locator("#overlayScreen")
        before_active = "active" in (await overlay.get_attribute("class", timeout=1000) or "").split()
        canvas = page.locator("#gameCanvas")
        before = await canvas.evaluate(CANVAS, timeout=1000)
        if not isinstance(before, str) or not 1 <= len(before) <= 1_000_000:
            return False, False
        await page.locator("#startBtn").click(timeout=1500)
        primary = before_active and "active" not in (await overlay.get_attribute("class", timeout=1000) or "").split()
        changed = False
        try:
            await page.wait_for_function(CANVAS_CHANGED, arg=before, timeout=1500)
            changed = True
        except Exception:
            pass
        return primary, changed
    except Exception:
        return False, False


async def verify_browser(request, *, playwright_factory=None):
    """Only dispatch's validated catalog request reaches this fixed implementation."""
    if playwright_factory is None:
        playwright_factory = importlib.import_module("playwright.async_api").async_playwright
    files = {file.path: file.data() for file in request.audit.snapshot.files}
    checks = {name: False for name in ("sandbox", "desktop_layout", "mobile_layout", "primary_action",
                                      "secondary_action", "no_page_errors", "no_unexpected_requests")}
    errors, unexpected = [0], [0]

    async def route(handler):
        url, method = handler.request.url, handler.request.method
        relative = "index.html" if url == ORIGIN else url.removeprefix(ORIGIN)
        if method != "GET" or not url.startswith(ORIGIN) or relative not in files:
            unexpected[0] = min(unexpected[0] + 1, 16)
            await handler.abort()
            return
        extension = relative.rsplit(".", 1)[-1]
        await handler.fulfill(status=200, body=files[relative], headers={
            "Content-Type": {"html": "text/html; charset=utf-8", "css": "text/css; charset=utf-8",
                             "js": "application/javascript; charset=utf-8"}[extension],
            "Content-Security-Policy": CSP, "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
            "Permissions-Policy": "camera=(), microphone=(), geolocation=(), display-capture=(), payment=(), usb=()",
        })

    def page_error(_error):
        errors[0] = min(errors[0] + 1, 16)

    async with playwright_factory() as playwright:
        browser = await playwright.chromium.launch(headless=True, channel="chromium", chromium_sandbox=True, timeout=5000)
        try:
            checks["sandbox"] = bool(await _sandbox(browser))
            if not checks["sandbox"]:
                raise BrowserWorkerError("browser_sandbox_unavailable")
            version = browser.version
            for mobile, viewport in ((False, {"width": 1280, "height": 800}), (True, {"width": 390, "height": 844})):
                context = await browser.new_context(viewport=viewport, service_workers="block", accept_downloads=False,
                                                    permissions=[], bypass_csp=False)
                try:
                    await context.route("**/*", route)
                    page = await context.new_page()
                    page.on("pageerror", page_error)
                    await page.goto(ORIGIN, wait_until="load", timeout=3500)
                    checks["mobile_layout" if mobile else "desktop_layout"] = await _layout(page)
                    if request.profile == "showcase_v1":
                        checks["secondary_action" if mobile else "primary_action"] = await _showcase_action(page, mobile=mobile)
                    elif not mobile:
                        checks["primary_action"], checks["secondary_action"] = await _snake_actions(page)
                finally:
                    await _close(context)
        finally:
            await _close(browser)
    checks["no_page_errors"], checks["no_unexpected_requests"] = errors[0] == 0, unexpected[0] == 0
    return {
        "schema_version": 1, "kind": "template_browser_result", "run_id": request.run_id,
        "binding": request.audit.to_dict()["binding"], "profile": request.profile, "variant": request.variant,
        "snapshot_sha256": request.audit.snapshot.sha256,
        "artifact_digests": {file.path: file.sha256 for file in request.audit.snapshot.files},
        "checks": checks, "browser_version": version, "verified": all(checks.values()),
        "verification_level": "browser_template_v1", "runtime_exercised": True,
    }


def dispatch(raw):
    contracts, probes = _boundary()
    selector = _selector(raw)
    if selector.keys() == {"schema_version", "run_id", "probe"}:
        try:
            return probes.dispatch(probes.parse_request(raw))
        except Exception:
            raise BrowserWorkerError("browser_probe_failed") from None
    try:
        request = contracts.parse_browser_request(raw, _catalog(contracts))
    except Exception:
        raise BrowserWorkerError() from None
    result = asyncio.run(verify_browser(request))
    try:
        return contracts.validate_browser_result(json.dumps(result, separators=(",", ":"), allow_nan=False).encode(), request)
    except Exception:
        raise BrowserWorkerError("browser_result_invalid") from None


def main():
    try:
        _boundary()
        result = dispatch(sys.stdin.buffer.read(MAX_REQUEST_BYTES + 1))
        output = json.dumps(result, separators=(",", ":"), ensure_ascii=False, allow_nan=False) + "\n"
        if len(output.encode()) > MAX_OUTPUT_BYTES:
            raise BrowserWorkerError("browser_result_invalid")
        sys.stdout.write(output)
        sys.stdout.flush()
        return 0
    except Exception as error:
        if isinstance(error, BrowserWorkerError):
            code = error.code
        else:
            # Only fixed diagnostic categories leave the image; never echo a
            # submitted string, browser command line or raw exception message.
            message = str(error)[:65536]
            if "chrome_crashpad_handler" in message:
                code = "browser_crashpad_unavailable"
            elif "Failed to move to new namespace" in message or "No usable sandbox" in message:
                code = "browser_sandbox_unavailable"
            elif "Executable doesn't exist" in message:
                code = "browser_engine_missing"
            elif "can't start new thread" in message:
                code = "browser_thread_start_failed"
            elif _stage == "driver_start":
                code = "browser_driver_start_failed"
            else:
                code = "browser_worker_failed"
        sys.stdout.write(json.dumps({"schema_version": 1, "error_code": code}, separators=(",", ":")) + "\n")
        sys.stdout.flush()
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
