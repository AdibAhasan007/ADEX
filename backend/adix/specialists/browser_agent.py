"""ADIX Browser Agent (based on Playwright & browser-use principles)

Provides native, on-demand web automation and career page content extraction
without relying on paid third-party scraping APIs.
"""

from __future__ import annotations

import logging
import re
from typing import Any
from urllib.parse import urlparse

logger = logging.getLogger(__name__)


class BrowserAgent:
    """Headless web navigation and career content extraction engine."""

    @classmethod
    def is_safe_url(cls, url: str) -> bool:
        """Validate URL to ensure safe web browsing without loopback/local exploits."""
        try:
            parsed = urlparse(url.strip())
            if parsed.scheme not in ("http", "https"):
                return False
            host = (parsed.hostname or "").lower()
            if not host:
                return False
            # Prevent SSRF to internal services
            if host in ("localhost", "127.0.0.1", "0.0.0.0", "::1"):
                return False
            if host.startswith("192.168.") or host.startswith("10.") or host.endswith(".local"):
                return False
            return True
        except Exception:
            return False

    @classmethod
    async def extract_page_content(cls, url: str, timeout_sec: int = 15) -> dict[str, Any]:
        """Navigate to a target URL headlessly using Playwright and extract clean text and metadata."""
        if not cls.is_safe_url(url):
            return {
                "success": False,
                "url": url,
                "error": "Disallowed or invalid URL scheme/hostname for web automation.",
            }

        try:
            from playwright.async_api import async_playwright

            async with async_playwright() as p:
                browser = await p.chromium.launch(
                    headless=True,
                    args=["--disable-gpu", "--no-sandbox", "--disable-dev-shm-usage"],
                )
                context = await browser.new_context(
                    user_agent=(
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36 ADIX-Agent/0.3"
                    ),
                    viewport={"width": 1280, "height": 800},
                )
                page = await context.new_page()

                try:
                    response = await page.goto(url, wait_until="domcontentloaded", timeout=timeout_sec * 1000)
                    status_code = response.status if response else 200
                except Exception as nav_err:
                    await browser.close()
                    return {
                        "success": False,
                        "url": url,
                        "error": f"Navigation failed: {str(nav_err)}",
                    }

                title = await page.title()

                # Extract text while stripping script, style, and navigation noise
                text_content = await page.evaluate(
                    """() => {
                        const clone = document.body.cloneNode(true);
                        const removeSelectors = ['script', 'style', 'noscript', 'iframe', 'svg', 'nav', 'footer'];
                        removeSelectors.forEach(sel => {
                            const elements = clone.querySelectorAll(sel);
                            elements.forEach(el => el.remove());
                        });
                        return clone.innerText || '';
                    }"""
                )

                # Extract potential job titles or section headings
                headings = await page.evaluate(
                    """() => {
                        const heads = Array.from(document.querySelectorAll('h1, h2, h3, a[href*="job"], a[href*="career"]'));
                        return heads.map(h => h.innerText.trim()).filter(t => t.length > 3 && t.length < 100).slice(0, 30);
                    }"""
                )

                await browser.close()

                # Clean whitespace
                cleaned_text = re.sub(r"\n{3,}", "\n\n", text_content).strip()

                return {
                    "success": True,
                    "url": url,
                    "title": title,
                    "status_code": status_code,
                    "headings": headings,
                    "text_snippet": cleaned_text[:6000],  # Bounded to avoid prompt blowout
                    "character_count": len(cleaned_text),
                }

        except Exception as e:
            logger.exception("BrowserAgent extraction failed for %s", url)
            return {
                "success": False,
                "url": url,
                "error": f"Automation error: {str(e)}",
            }
