"""ADIX Diagram Designer (inspired by cathrynlavery/diagram-design)

Generates clean, modern, editorial-grade SVG architectural diagrams and
flowcharts with zero external dependencies (no Mermaid or cloud renderers needed).
"""

from __future__ import annotations

import html
from typing import Any


class DiagramDesigner:
    """Zero-dependency SVG architectural diagram generator."""

    @classmethod
    def generate_architecture_svg(
        cls,
        title: str,
        components: list[dict[str, Any]],
        connections: list[dict[str, Any]] | None = None,
        theme: str = "dark",
        width: int = 900,
        height: int = 560,
    ) -> str:
        """Generate high-fidelity SVG architecture diagram."""
        safe_title = html.escape(title)

        is_dark = theme.lower() == "dark"
        bg_color = "#090d16" if is_dark else "#f8fafc"
        card_bg = "#111827" if is_dark else "#ffffff"
        border_color = "rgba(0, 240, 255, 0.25)" if is_dark else "rgba(14, 165, 233, 0.3)"
        text_primary = "#f1f5f9" if is_dark else "#0f172a"
        text_muted = "#94a3b8" if is_dark else "#64748b"
        accent_cyan = "#00f0ff"
        accent_blue = "#38bdf8"
        accent_purple = "#c084fc"

        svg_parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            f'width="100%" height="100%" style="font-family: system-ui, -apple-system, sans-serif; background: {bg_color}; border-radius: 12px;">',
            "  <defs>",
            '    <pattern id="diag-grid" width="30" height="30" patternUnits="userSpaceOnUse">',
            f'      <circle cx="2" cy="2" r="1" fill="{border_color}" opacity="0.4" />',
            "    </pattern>",
            '    <linearGradient id="neon-cyan" x1="0%" y1="0%" x2="100%" y2="100%">',
            f'      <stop offset="0%" stop-color="{accent_cyan}" />',
            f'      <stop offset="100%" stop-color="{accent_blue}" />',
            "    </linearGradient>",
            '    <marker id="arrow" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">',
            f'      <path d="M 0 1 L 8 5 L 0 9 z" fill="{accent_cyan}" />',
            "    </marker>",
            '    <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">',
            '      <feGaussianBlur stdDeviation="3" result="blur" />',
            '      <feComposite in="SourceGraphic" in2="blur" operator="over" />',
            "    </filter>",
            "  </defs>",
            f'  <rect width="{width}" height="{height}" fill="{bg_color}" />',
            f'  <rect width="{width}" height="{height}" fill="url(#diag-grid)" />',
            # Header
            f'  <text x="36" y="44" font-size="20" font-weight="700" fill="{text_primary}">{safe_title}</text>',
            f'  <text x="36" y="66" font-size="12" font-weight="500" fill="{accent_cyan}" letter-spacing="1.5">ADIX SYSTEM ARCHITECTURE</text>',
            f'  <line x1="36" y1="80" x2="{width - 36}" y2="80" stroke="{border_color}" stroke-width="1" />',
        ]

        # Draw components (default auto-layout in 3-column grid if x/y omitted)
        coords_map = {}
        col_width = (width - 120) // 3
        card_w = col_width - 24
        card_h = 100

        for idx, comp in enumerate(components):
            c_id = comp.get("id", f"c_{idx}")
            c_name = html.escape(comp.get("name", f"Component {idx + 1}"))
            c_type = html.escape(comp.get("type", "SERVICE").upper())
            c_desc = html.escape(comp.get("desc", ""))

            row = idx // 3
            col = idx % 3
            cx = comp.get("x", 48 + col * col_width)
            cy = comp.get("y", 108 + row * 140)
            coords_map[c_id] = (cx + card_w // 2, cy + card_h // 2, cx, cy, card_w, card_h)

            svg_parts.extend([
                f'  <g id="{c_id}">',
                f'    <rect x="{cx}" y="{cy}" width="{card_w}" height="{card_h}" rx="8" '
                f'      fill="{card_bg}" stroke="{border_color}" stroke-width="1.5" />',
                f'    <rect x="{cx}" y="{cy}" width="4" height="{card_h}" rx="2" fill="{accent_cyan}" />',
                # Badge
                f'    <rect x="{cx + card_w - 75}" y="{cy + 10}" width="65" height="18" rx="4" fill="rgba(0, 240, 255, 0.12)" />',
                f'    <text x="{cx + card_w - 42}" y="{cy + 22}" font-size="9" font-weight="700" fill="{accent_cyan}" text-anchor="middle">{c_type}</text>',
                # Title & Desc
                f'    <text x="{cx + 18}" y="{cy + 34}" font-size="14" font-weight="600" fill="{text_primary}">{c_name}</text>',
                f'    <text x="{cx + 18}" y="{cy + 56}" font-size="11" font-weight="400" fill="{text_muted}">{c_desc[:32]}</text>',
                f'    <text x="{cx + 18}" y="{cy + 74}" font-size="11" font-weight="400" fill="{text_muted}">{c_desc[32:64]}</text>',
                "  </g>",
            ])

        # Draw connecting arrows
        if connections:
            for conn in connections:
                from_id = conn.get("from")
                to_id = conn.get("to")
                label = html.escape(conn.get("label", ""))

                if from_id in coords_map and to_id in coords_map:
                    f_cx, f_cy, _, _, _, _ = coords_map[from_id]
                    t_cx, t_cy, _, _, _, _ = coords_map[to_id]

                    mid_x = (f_cx + t_cx) // 2
                    mid_y = (f_cy + t_cy) // 2

                    svg_parts.append(
                        f'  <path d="M {f_cx} {f_cy} Q {mid_x} {f_cy} {t_cx} {t_cy}" '
                        f'    fill="none" stroke="{accent_purple}" stroke-width="2" '
                        f'    stroke-dasharray="4,4" marker-end="url(#arrow)" opacity="0.85" />'
                    )
                    if label:
                        svg_parts.extend([
                            f'  <rect x="{mid_x - 30}" y="{mid_y - 10}" width="60" height="16" rx="3" fill="{card_bg}" stroke="{border_color}" stroke-width="1" />',
                            f'  <text x="{mid_x}" y="{mid_y + 2}" font-size="9" font-weight="600" fill="{accent_purple}" text-anchor="middle">{label}</text>',
                        ])

        svg_parts.append("</svg>")
        return "\n".join(svg_parts)
