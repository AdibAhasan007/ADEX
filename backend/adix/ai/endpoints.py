"""Local provider endpoints must stay on the loopback interface."""

import ipaddress
from urllib.parse import urlparse


def is_loopback_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        _ = parsed.port
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return False
        if parsed.username or parsed.password or parsed.fragment or parsed.query:
            return False
        hostname = parsed.hostname.lower()
        if hostname == "localhost":
            return True
        return ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        return False
