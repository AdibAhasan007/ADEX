"""Bounded on-demand extraction of public career HTML without executing page scripts.

Every DNS target is validated; sockets connect to the chosen public address with
the original hostname for TLS verification. No browser, subresources, proxies,
credentials or downloads are used. JavaScript-only pages need another adapter.
"""

from __future__ import annotations

import asyncio
from html.parser import HTMLParser
import ipaddress
import re
import socket
import ssl
from typing import Any
from urllib.parse import quote, urljoin, urlsplit

import h11

MAX_HTML_BYTES = 2_000_000


def _public_address(value: str) -> bool:
    try:
        address = ipaddress.ip_address(value)
        if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
            address = address.ipv4_mapped
        elif isinstance(address, ipaddress.IPv6Address) and (
            address.sixtofour or address.teredo
            or address in ipaddress.ip_network("64:ff9b::/96")
        ):
            return False  # Transition/NAT64 routes require a separate policy.
        return address.is_global and not address.is_multicast and not address.is_unspecified
    except ValueError:
        return False


def _target(url: str):
    if not isinstance(url, str) or not 1 <= len(url) <= 2048 or any(ord(char) <= 32 or ord(char) == 127 for char in url):
        raise ValueError("Disallowed or invalid URL.")
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or parsed.username is not None or parsed.password is not None:
        raise ValueError("Use a public HTTP(S) URL without credentials.")
    host = (parsed.hostname or "").rstrip(".").encode("idna").decode("ascii").lower()
    port = parsed.port if parsed.port is not None else (443 if parsed.scheme == "https" else 80)
    if port != (443 if parsed.scheme == "https" else 80) or not host or "%" in host:
        raise ValueError("Only standard public HTTP(S) ports are supported.")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        if "." not in host or not re.fullmatch(r"[a-z0-9.-]+", host) or any(
            not label or len(label) > 63 or label.startswith("-") or label.endswith("-")
            for label in host.split(".")
        ) or host.endswith((".localhost", ".local", ".internal", ".home", ".lan")):
            raise ValueError("Use a public, fully qualified hostname.")
    else:
        if not _public_address(host):
            raise ValueError("Private, reserved and local addresses are not permitted.")
    return parsed, host, port


async def _addresses(host: str, port: int) -> list[str]:
    records = await asyncio.get_running_loop().getaddrinfo(host, port, type=socket.SOCK_STREAM)
    addresses = list(dict.fromkeys(record[4][0] for record in records))
    if not addresses or any(not _public_address(address) for address in addresses):
        raise ValueError("Target DNS includes a private, reserved or local address.")
    return addresses


async def _fetch(url: str):
    parsed, host, port = _target(url)
    addresses = await _addresses(host, port)
    # A validated literal address prevents a second DNS lookup/rebinding. The
    # certificate must still match the originally requested hostname.
    options = {"ssl": ssl.create_default_context(), "server_hostname": host} if parsed.scheme == "https" else {}
    reader, writer = await asyncio.open_connection(addresses[0], port, limit=65536, **options)
    try:
        protocol = h11.Connection(h11.CLIENT, max_incomplete_event_size=16384)
        path = quote(parsed.path or "/", safe="/%:@!$&'()*+,;=-._~")
        if parsed.query:
            path += "?" + quote(parsed.query, safe="/%?:@!$&'()*+,;=-._~")
        authority = f"[{host}]" if ":" in host else host
        writer.write(protocol.send(h11.Request(method="GET", target=path, headers=[
            ("Host", authority), ("User-Agent", "ADIX-Career/0.3"),
            ("Accept", "text/html,application/xhtml+xml"), ("Accept-Encoding", "identity"),
            ("Connection", "close"),
        ])))
        writer.write(protocol.send(h11.EndOfMessage()))
        await writer.drain()
        status, headers, content = None, {}, bytearray()
        while True:
            event = protocol.next_event()
            if event is h11.NEED_DATA:
                protocol.receive_data(await reader.read(65536))
            elif isinstance(event, h11.Response):
                status = event.status_code
                headers = {key.decode("ascii").lower(): value.decode("latin-1") for key, value in event.headers}
                if headers.get("content-encoding", "identity").lower() != "identity":
                    raise ValueError("Compressed responses are unsupported; request an uncompressed HTML page.")
                if int(headers.get("content-length", "0")) > MAX_HTML_BYTES:
                    raise ValueError("Career page exceeds the HTML size limit.")
                if status in {301, 302, 303, 307, 308}:
                    return status, headers, b""
            elif isinstance(event, h11.Data):
                content.extend(event.data)
                if len(content) > MAX_HTML_BYTES:
                    raise ValueError("Career page exceeds the HTML size limit.")
            elif isinstance(event, h11.EndOfMessage):
                return status, headers, bytes(content)
            elif isinstance(event, h11.ConnectionClosed):
                raise ValueError("Career page response was incomplete.")
    finally:
        writer.close()
        try:
            await asyncio.wait_for(writer.wait_closed(), 1)
        except (OSError, TimeoutError):
            pass


class _CareerHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ignored: list[str] = []
        self.title_depth = 0
        self.title: list[str] = []
        self.heading: list[str] | None = None
        self.heading_tag = ""
        self.headings: list[str] = []
        self.text: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript", "iframe", "svg", "nav", "footer"}:
            self.ignored.append(tag)
        if self.ignored:
            return
        if tag == "title":
            self.title_depth += 1
        if tag in {"h1", "h2", "h3"} or (tag == "a" and any(key == "href" and re.search("job|career", value or "", re.I) for key, value in attrs)):
            self.heading, self.heading_tag = [], tag
        if tag in {"p", "div", "li", "br", "h1", "h2", "h3"}:
            self.text.append("\n")

    def handle_endtag(self, tag):
        if self.ignored:
            if tag == self.ignored[-1]:
                self.ignored.pop()
            return
        if tag == "title":
            self.title_depth = max(0, self.title_depth - 1)
        if self.heading is not None and tag == self.heading_tag:
            heading = " ".join("".join(self.heading).split())
            if 3 < len(heading) < 100 and len(self.headings) < 30:
                self.headings.append(heading)
            self.heading = None

    def handle_data(self, data):
        if self.ignored:
            return
        if self.title_depth:
            self.title.append(data)
        else:
            self.text.append(data)
        if self.heading is not None:
            self.heading.append(data)


class BrowserAgent:
    """Compatibility adapter for safe static career-page content extraction."""

    @classmethod
    def is_safe_url(cls, url: str) -> bool:
        """Syntactic check only; extraction also validates DNS and pins sockets."""
        try:
            _target(url)
            return True
        except (ValueError, UnicodeError):
            return False

    @classmethod
    async def extract_page_content(cls, url: str, timeout_sec: int = 15) -> dict[str, Any]:
        try:
            if type(timeout_sec) not in (int, float) or not 0 < timeout_sec <= 30:
                raise ValueError("Career extraction timeout must be between zero and 30 seconds.")
            async with asyncio.timeout(timeout_sec):
                current_url = url
                for attempt in range(4):
                    status, headers, content = await _fetch(current_url)
                    if status in {301, 302, 303, 307, 308}:
                        location = headers.get("location")
                        if not location or attempt == 3:
                            raise ValueError("Career page exceeded the redirect limit or omitted its target.")
                        next_url = urljoin(current_url, location)
                        if urlsplit(current_url).scheme == "https" and urlsplit(next_url).scheme != "https":
                            raise ValueError("Career redirects cannot downgrade HTTPS.")
                        current_url = next_url
                        continue
                    if status is None or not 200 <= status < 300:
                        raise ValueError(f"Career page returned HTTP {status}.")
                    if headers.get("content-type", "").split(";", 1)[0].strip().lower() not in {"text/html", "application/xhtml+xml"}:
                        raise ValueError("Career extraction requires an HTML page.")
                    charset = re.search(r"charset\s*=\s*[\"']?([\w-]+)", headers.get("content-type", ""), re.I)
                    parser = _CareerHTML()
                    parser.feed(content.decode(charset.group(1) if charset else "utf-8", errors="replace"))
                    parser.close()
                    text = re.sub(r"[ \t]+", " ", "".join(parser.text))
                    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
                    if not text:
                        raise ValueError("No static career text found. Pages requiring JavaScript are unsupported.")
                    return {
                        "success": True, "url": current_url, "title": " ".join("".join(parser.title).split())[:500],
                        "status_code": status, "headings": parser.headings, "text_snippet": text[:6000],
                        "character_count": len(text), "extraction_mode": "static_html",
                    }
        except (OSError, ValueError, UnicodeError, LookupError, TimeoutError, h11.RemoteProtocolError) as exc:
            return {"success": False, "url": url, "error": f"Career extraction unavailable: {exc}"}
