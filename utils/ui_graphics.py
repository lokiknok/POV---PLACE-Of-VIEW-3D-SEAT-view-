"""Crisp inline SVG graphical vectors and image asset helpers for POV UI."""

from __future__ import annotations

import base64
from pathlib import Path

_ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"


def load_asset_data_uri(filename: str) -> str:
    """Return a base64 data URI for an image asset in assets/, or empty string if missing."""
    path = _ASSETS_DIR / filename
    if not path.is_file():
        return ""
    raw = path.read_bytes()
    ext = path.suffix.lower().lstrip(".") or "png"
    mime = "image/svg+xml" if ext == "svg" else f"image/{ext}"
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:{mime};base64,{b64}"


def svg_brand_logo(size: int = 44) -> str:
    """Vibrant multi-gradient 3D aperture + cinema lens logo graphic."""
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">'
        '<defs>'
        '<linearGradient id="povGradA" x1="0" y1="0" x2="48" y2="48" gradientUnits="userSpaceOnUse">'
        '<stop offset="0%" stop-color="#ff4d79"/>'
        '<stop offset="52%" stop-color="#8b5cf6"/>'
        '<stop offset="100%" stop-color="#06b6d4"/>'
        '</linearGradient>'
        '</defs>'
        '<rect x="2" y="2" width="44" height="44" rx="13" fill="url(#povGradA)"/>'
        '<path d="M12 24C15.5 18 20 15 24 15C28 15 32.5 18 36 24C32.5 30 28 33 24 33C20 33 15.5 30 12 24Z" '
        'stroke="#ffffff" stroke-width="2.4" stroke-linejoin="round" fill="rgba(7,9,23,0.32)"/>'
        '<circle cx="24" cy="24" r="4.5" fill="#67e8f9" stroke="#ffffff" stroke-width="1.8"/>'
        '<circle cx="25.5" cy="22.5" r="1.3" fill="#ffffff"/>'
        '</svg>'
    )


_ICON_PATHS: dict[str, tuple[str, str]] = {
    "cinema": (
        "#ff4d79",
        '<rect x="3" y="5" width="18" height="14" rx="2.5" stroke="{c}" stroke-width="2"/>'
        '<path d="M7 5V19M17 5V19M3 9.5H7M3 14.5H7M17 9.5H21M17 14.5H21M10 10L14.5 12L10 14V10Z" '
        'stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
    ),
    "stadium": (
        "#10b981",
        '<ellipse cx="12" cy="8.5" rx="9" ry="4" stroke="{c}" stroke-width="2"/>'
        '<path d="M3 8.5V15.5C3 17.7 7 19.5 12 19.5C17 19.5 21 17.7 21 15.5V8.5" stroke="{c}" stroke-width="2"/>'
        '<ellipse cx="12" cy="11" rx="4.5" ry="1.8" stroke="#67e8f9" stroke-width="1.5"/>',
    ),
    "concert": (
        "#c084fc",
        '<rect x="9" y="3" width="6" height="10" rx="3" stroke="{c}" stroke-width="2"/>'
        '<path d="M6 10.5A6 6 0 0 0 18 10.5M12 16.5V21M8.5 21H15.5" stroke="{c}" stroke-width="2" stroke-linecap="round"/>',
    ),
    "stage": (
        "#fbbf24",
        '<path d="M4 5H20V14C20 17 16.5 19.5 12 20C7.5 19.5 4 17 4 14V5Z" stroke="{c}" stroke-width="2" stroke-linejoin="round"/>'
        '<path d="M8.5 10.5H10M14 10.5H15.5M9.5 14.5C10.8 15.5 13.2 15.5 14.5 14.5" stroke="#fff" stroke-width="1.8" stroke-linecap="round"/>',
    ),
    "activity": (
        "#06b6d4",
        '<circle cx="12" cy="12" r="9" stroke="{c}" stroke-width="2"/>'
        '<polygon points="15.5,8.5 13.4,13.4 8.5,15.5 10.6,10.6" fill="{c}"/>',
    ),
    "eye": (
        "#67e8f9",
        '<path d="M2.5 12C5 7.5 8.5 5.5 12 5.5C15.5 5.5 19 7.5 21.5 12C19 16.5 15.5 18.5 12 18.5C8.5 18.5 5 16.5 2.5 12Z" stroke="{c}" stroke-width="2"/>'
        '<circle cx="12" cy="12" r="3" fill="{c}"/>',
    ),
    "ruler": (
        "#38bdf8",
        '<path d="M4 16L16 4L20 8L8 20L4 16Z" stroke="{c}" stroke-width="2" stroke-linejoin="round"/>'
        '<path d="M12.5 7.5L14.5 9.5M9.5 10.5L11.5 12.5M6.5 13.5L8.5 15.5" stroke="{c}" stroke-width="1.8" stroke-linecap="round"/>',
    ),
    "user": (
        "#bae6fd",
        '<circle cx="12" cy="8" r="3.5" stroke="{c}" stroke-width="2"/>'
        '<path d="M5 19.5C5.8 16 8.5 14.5 12 14.5C15.5 14.5 18.2 16 19 19.5" stroke="{c}" stroke-width="2" stroke-linecap="round"/>',
    ),
    "ticket": (
        "#fda4af",
        '<path d="M3 8.5A2 2 0 0 1 5 6.5H19A2 2 0 0 1 21 8.5V10.5A1.5 1.5 0 0 0 21 13.5V15.5A2 2 0 0 1 19 17.5H5A2 2 0 0 1 3 15.5V13.5A1.5 1.5 0 0 0 3 10.5V8.5Z" stroke="{c}" stroke-width="1.9"/>'
        '<path d="M9.5 7.5V16.5" stroke="{c}" stroke-width="1.6" stroke-dasharray="2 2"/>',
    ),
    "lock": (
        "#a78bfa",
        '<rect x="5" y="10" width="14" height="10" rx="2.5" stroke="{c}" stroke-width="2"/>'
        '<path d="M8.5 10V7.5A3.5 3.5 0 0 1 15.5 7.5V10" stroke="{c}" stroke-width="2"/>',
    ),
    "spark": (
        "#fde68a",
        '<path d="M12 2.5L14.2 8.8L20.5 11L14.2 13.2L12 19.5L9.8 13.2L3.5 11L9.8 8.8L12 2.5Z" fill="{c}"/>',
    ),
}


def svg_icon(name: str, size: int = 18, color: str | None = None) -> str:
    """Return an inline crisp graphical SVG vector icon."""
    default_col, body = _ICON_PATHS.get(name, _ICON_PATHS["spark"])
    col = color or default_col
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'style="display:inline-block;vertical-align:-3px;flex-shrink:0;" xmlns="http://www.w3.org/2000/svg">'
        f'{body.format(c=col)}</svg>'
    )


def svg_seat_quantity_graphic(count: int, mode: str = "cinema") -> str:
    """Render a graphical row of sculpted auditorium/stadium seats matching ticket count (1..10)."""
    n = max(1, min(10, int(count)))
    accent_a = "#10b981" if mode == "arena" else "#ff4d79"
    accent_b = "#06b6d4" if mode == "arena" else "#8b5cf6"
    chairs = []
    start_x = 170 - (n * 28) / 2.0
    for i in range(n):
        x = start_x + i * 28
        chairs.append(
            f'<g transform="translate({x:.1f}, 24)">'
            '<rect x="2" y="0" width="20" height="17" rx="4.5" fill="url(#seatGradA)" stroke="#ffffff" stroke-opacity="0.35" stroke-width="1"/>'
            '<rect x="1" y="15" width="22" height="8" rx="3" fill="url(#seatGradB)"/>'
            '<rect x="0" y="9" width="3" height="11" rx="1.5" fill="#cbd5e1" fill-opacity="0.75"/>'
            '<rect x="21" y="9" width="3" height="11" rx="1.5" fill="#cbd5e1" fill-opacity="0.75"/>'
            f'<text x="12" y="12" text-anchor="middle" fill="#ffffff" font-size="8.5" font-weight="800" font-family="Outfit,Plus Jakarta Sans,sans-serif">{i + 1}</text>'
            '</g>'
        )
    arc_color = "#34d399" if mode == "arena" else "#67e8f9"
    return (
        '<div style="display:flex;flex-direction:column;align-items:center;margin:8px 0 12px;">'
        '<svg width="340" height="72" viewBox="0 0 340 72" fill="none" xmlns="http://www.w3.org/2000/svg">'
        '<defs>'
        f'<linearGradient id="seatGradA" x1="0" y1="0" x2="20" y2="18"><stop offset="0%" stop-color="{accent_a}"/><stop offset="100%" stop-color="{accent_b}"/></linearGradient>'
        f'<linearGradient id="seatGradB" x1="0" y1="0" x2="22" y2="8"><stop offset="0%" stop-color="{accent_b}"/><stop offset="100%" stop-color="#38bdf8"/></linearGradient>'
        '</defs>'
        f'<path d="M55 12C115 4 225 4 285 12" stroke="{arc_color}" stroke-width="2.5" stroke-linecap="round" stroke-opacity="0.75"/>'
        f'{"".join(chairs)}'
        '</svg>'
        f'<div style="font-size:15px;font-weight:800;color:#ffffff;margin-top:2px;">{n} {"Ticket" if mode == "arena" else "Seat"}{"s" if n > 1 else ""} Selected</div>'
        '</div>'
    )
