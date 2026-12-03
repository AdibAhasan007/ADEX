"""Separate browser protocol over the existing bounded owned source lifecycle."""

import hashlib
from pathlib import Path

from .browser_contracts import load_catalog, parse_browser_request, validate_browser_result
from .browser_pin import BrowserPinError, _read_fixed
from .browser_qualification import BrowserQualificationRunner, validate_browser_container
from .source_session import SourceAuditSession


class BrowserSession(SourceAuditSession, BrowserQualificationRunner):
    _validate_container = staticmethod(validate_browser_container)
    _validate_result = staticmethod(validate_browser_result)

    def __init__(self, transport, pin, journal_dir):
        super().__init__(transport, pin, journal_dir)
        raw = _read_fixed(Path(__file__).parent, "browser_image/templates.json", 262144)
        if hashlib.sha256(raw).hexdigest() != dict(pin.context_sha256)["templates.json"]:
            raise BrowserPinError("worker_browser_pin_source_mismatch")
        self.catalog = load_catalog(raw)

    def _parse_request(self, raw):
        return parse_browser_request(raw, self.catalog)
