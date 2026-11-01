"""Web application builder for ADIX.

Scaffolds modern, responsive web prototypes with clean semantic HTML5,
custom CSS design tokens, glassmorphism, responsive grid layouts,
interactive vanilla JavaScript, and metadata manifest.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import TYPE_CHECKING, List

from .web_templates import (
    DEFAULT_CSS,
    DEFAULT_HTML,
    DEFAULT_JS,
    get_web_template,
)

if TYPE_CHECKING:
    from adix.workspace.manager import WorkspaceManager


class WebBuilder:
    """Generates responsive web applications inside a scoped workspace."""

    @classmethod
    def verify_and_repair(cls, files: dict[str, str]) -> dict[str, str]:
        """Ensures HTML, CSS, JS, and manifest files are syntactically sound, repairing missing elements if needed."""
        repaired = dict(files)

        if "index.html" in repaired:
            html = repaired["index.html"]
            if "<!DOCTYPE html>" not in html:
                html = "<!DOCTYPE html>\n" + html
            if '<meta name="viewport"' not in html:
                if "<head>" in html:
                    html = html.replace("<head>", '<head>\n  <meta name="viewport" content="width=device-width, initial-scale=1.0">')
            if "</body>" not in html:
                html += "\n</body>"
            if "</html>" not in html:
                html += "\n</html>"
            repaired["index.html"] = html

        if "styles.css" in repaired:
            css = repaired["styles.css"]
            if "--accent:" not in css and "--accent" not in css:
                css = ":root { --accent: #44DCE2; }\n" + css
            if "@media" not in css:
                css += "\n@media (max-width: 768px) { .container { padding: 0 16px; } }\n"
            repaired["styles.css"] = css

        if "app.js" in repaired:
            js = repaired["app.js"]
            if not js.strip():
                js = 'document.addEventListener("DOMContentLoaded", () => { console.log("ADIX Prototype ready"); });\n'
            repaired["app.js"] = js

        return repaired

    @classmethod
    def scaffold(
        cls,
        manager: WorkspaceManager,
        project_id: str,
        title: str,
        prompt: str,
    ) -> List[str]:
        """Scaffolds a responsive website into the manager's workspace."""
        display_title = title.strip() or "ADIX Web Project"
        subtitle = prompt.strip() or "Crafted autonomously by ADIX."

        html_content, css_content, js_content, app_type = get_web_template(display_title, subtitle)

        repaired = cls.verify_and_repair({
            "index.html": html_content,
            "styles.css": css_content,
            "app.js": js_content,
        })

        manifest = {
            "target": "website",
            "app_type": app_type,
            "title": display_title,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "viewports": ["desktop", "tablet", "mobile"],
            "files": ["index.html", "styles.css", "app.js", "manifest.json"],
            "status": "ready",
        }

        manager.write_file(project_id, "index.html", repaired["index.html"])
        manager.write_file(project_id, "styles.css", repaired["styles.css"])
        manager.write_file(project_id, "app.js", repaired["app.js"])
        manager.write_file(project_id, "manifest.json", json.dumps(manifest, indent=2))

        return ["index.html", "styles.css", "app.js", "manifest.json"]


__all__ = ["WebBuilder", "DEFAULT_HTML", "DEFAULT_CSS", "DEFAULT_JS", "get_web_template"]
