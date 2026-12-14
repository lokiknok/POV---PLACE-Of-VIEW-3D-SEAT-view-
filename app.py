"""POV — Place of Views

Real-Time Cinema, Stadium & Live Event Ticket Booking with 3D Seat Perspective.
"""

from __future__ import annotations

import concurrent.futures
import datetime as dt
import io
from pathlib import Path
import re
import uuid
from typing import Any

import qrcode
import streamlit as st

from components.arena_3d import render_pov_arena
from components.theater_3d import render_pov_theater
from db.mysql_client import (
    AuthValidationError,
    DatabaseError,
    authenticate_customer,
    get_customer_bookings,
    register_customer,
    save_booking,
    update_customer_profile,
)
from scraper.bms_client import (
    BookMyShowScraperError,
    fetch_image_as_data_uri,
    fetch_movies_for_city,
    fetch_regions,
    fetch_seat_layout,
    fetch_showtimes,
    fetch_trailer_candidates,
    fetch_trailer_youtube_id,
)
from scraper.bms_events import (
    EventScraperError,
    fetch_event_venue_layout,
    fetch_events_for_city,
)
from scraper.district_client import (
    SecondaryFeedError,
    build_secondary_auditorium_layout,
    build_secondary_event_venue_layout,
    fetch_secondary_event_sessions,
    fetch_secondary_events_for_city,
    fetch_secondary_movies_for_city,
    fetch_secondary_showtimes,
)
from utils.ui_graphics import (
    load_asset_data_uri,
    svg_brand_logo,
    svg_icon,
    svg_seat_quantity_graphic,
)

_LOGO_ICON_PATH = Path(__file__).resolve().parent / "assets" / "pov_logo_mark.png"
st.set_page_config(
    page_title="POV · Place of Views — 3D Seat Perspective & Live Booking",
    page_icon=str(_LOGO_ICON_PATH) if _LOGO_ICON_PATH.is_file() else ":material/visibility:",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------------------------------------------------------------------------
# Aurora Spectrum Colorful Theme & UX Styling
# ---------------------------------------------------------------------------
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@500;600;700;800&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap');

:root {
  --bg-deep: #070917;
  --card-bg: rgba(17, 21, 40, 0.88);
  --font-display: 'Outfit', 'Plus Jakarta Sans', sans-serif;
  --font-body: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
  --font-mono: 'JetBrains Mono', ui-monospace, SFMono-Regular, monospace;
  --accent-coral: #ff4d79;
  --accent-violet: #8b5cf6;
  --accent-cyan: #06b6d4;
  --accent-emerald: #10b981;
  --accent-amber: #f59e0b;
}

html, body, [data-testid="stAppViewContainer"],
[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li,
input, textarea, select,
.stButton > button,
.stFormSubmitButton > button,
.stDownloadButton > button,
.stLinkButton > a {
  color: #f4f6ff;
  font-family: var(--font-body) !important;
}
[data-testid="stAppViewContainer"] {
  background-color: #070917;
  background-image:
    radial-gradient(ellipse 75% 45% at 12% -5%, rgba(255, 77, 121, 0.20), transparent 65%),
    radial-gradient(ellipse 65% 40% at 88% 8%, rgba(6, 182, 212, 0.18), transparent 60%),
    radial-gradient(ellipse 55% 40% at 50% 45%, rgba(139, 92, 246, 0.10), transparent 70%);
}
h1, h2, h3, h4,
.pov-logo-title, .cat-hero-title, .movie-title, .venue-name, .ticket-pass h2 {
  font-family: var(--font-display) !important;
  letter-spacing: -0.02em;
}
.pov-score-pill, .pov-metric-val, .summary-total, .cat-hero-count, .movie-censor-badge {
  font-family: var(--font-display) !important;
  font-variant-numeric: tabular-nums;
}
code, pre, [data-testid="stMarkdownContainer"] code {
  font-family: var(--font-mono) !important;
}
[data-testid="stHeader"] {
  background: transparent !important;
  height: 2.2rem !important;
}
.block-container {
  padding-top: 2.8rem !important;
  padding-bottom: 3.5rem !important;
  padding-left: 2rem !important;
  padding-right: 2rem !important;
  max-width: 1420px;
}
[data-testid="stHorizontalBlock"] {
  align-items: flex-start;
}
[data-testid="stVerticalBlockBorderWrapper"] {
  background: linear-gradient(145deg, rgba(20, 24, 48, 0.92), rgba(12, 15, 31, 0.96));
  border: 1px solid rgba(139, 92, 246, 0.22) !important;
  border-radius: 18px !important;
  box-shadow: 0 12px 34px rgba(0, 0, 0, 0.35);
}
div[data-baseweb="select"] > div {
  min-height: 42px !important;
  border-radius: 12px !important;
  background-color: rgba(18, 22, 44, 0.92) !important;
  border: 1px solid rgba(56, 189, 248, 0.24) !important;
  transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
}
div[data-baseweb="select"] > div:hover {
  border-color: rgba(255, 77, 121, 0.55) !important;
}
div[data-testid="stTextInput"] input {
  min-height: 42px !important;
  border-radius: 12px !important;
  background-color: rgba(18, 22, 44, 0.92) !important;
  border: 1px solid rgba(139, 92, 246, 0.24) !important;
  transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
}
div[data-testid="stTextInput"] input:focus {
  border-color: #06b6d4 !important;
  box-shadow: 0 0 0 2px rgba(6, 182, 212, 0.25) !important;
}

/* Vibrant Brand Bar */
.pov-brand-bar {
  position: relative;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 15px 22px;
  background: linear-gradient(125deg, rgba(26, 22, 56, 0.90), rgba(14, 24, 48, 0.92), rgba(28, 18, 46, 0.90));
  backdrop-filter: blur(18px);
  border: 1px solid rgba(167, 139, 250, 0.28);
  border-radius: 18px;
  box-shadow: 0 14px 40px rgba(6, 10, 30, 0.55), inset 0 1px 0 rgba(255,255,255,0.10);
  margin-bottom: 16px;
}
.pov-logo {
  display: flex;
  align-items: center;
  gap: 13px;
}
.pov-logo-icon {
  width: 44px;
  height: 44px;
  border-radius: 13px;
  background: linear-gradient(135deg, #ff4d79 0%, #8b5cf6 52%, #06b6d4 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 21px;
  box-shadow: 0 8px 24px rgba(139, 92, 246, 0.45);
}
.pov-logo-text {
  display: flex;
  flex-direction: column;
}
.pov-logo-title {
  font-size: 20px;
  font-weight: 800;
  letter-spacing: -0.4px;
  background: linear-gradient(90deg, #ffffff 0%, #e0e7ff 55%, #67e8f9 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  line-height: 1.15;
}
.pov-logo-sub {
  font-size: 12px;
  color: #a5b4fc;
  font-weight: 500;
}
.live-pill {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 6px 14px;
  border-radius: 999px;
  background: linear-gradient(135deg, rgba(16, 185, 129, 0.16), rgba(6, 182, 212, 0.16));
  border: 1px solid rgba(52, 211, 153, 0.42);
  color: #a7f3d0;
  font-size: 12px;
  font-weight: 700;
}
.live-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #34d399;
  box-shadow: 0 0 10px #10b981;
}

/* Category Hero Spotlight Banner */
.cat-hero-banner {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 16px 22px;
  border-radius: 16px;
  margin-bottom: 14px;
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.28);
}
.cat-hero-title {
  font-size: 18px;
  font-weight: 800;
  color: #ffffff;
  margin-bottom: 2px;
}
.cat-hero-sub {
  font-size: 12.5px;
  color: rgba(255, 255, 255, 0.86);
}
.cat-hero-count {
  padding: 7px 14px;
  border-radius: 999px;
  background: rgba(7, 9, 23, 0.45);
  border: 1px solid rgba(255, 255, 255, 0.25);
  font-size: 12.5px;
  font-weight: 700;
  color: #ffffff;
}

/* Colorful Cards */
.movie-card {
  background: linear-gradient(175deg, rgba(23, 27, 52, 0.95) 0%, rgba(12, 15, 31, 0.98) 100%);
  border: 1px solid rgba(148, 163, 184, 0.16);
  border-top: 2px solid var(--card-accent-a, #ff4d79);
  border-radius: 18px;
  overflow: hidden;
  transition: transform 0.26s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.26s ease, box-shadow 0.26s ease;
  margin-bottom: 10px;
  box-shadow: 0 10px 28px rgba(0, 0, 0, 0.36);
}
.movie-card:hover {
  transform: translateY(-5px);
  border-color: var(--card-accent-b, #8b5cf6);
  box-shadow: 0 18px 42px var(--card-glow, rgba(255, 77, 121, 0.24));
}
.movie-img-wrap {
  position: relative;
  overflow: hidden;
  aspect-ratio: 16 / 9;
  background: linear-gradient(135deg, #171c3a, #24193d);
}
.movie-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
  transition: transform 0.42s cubic-bezier(0.22, 1, 0.36, 1);
}
.movie-card:hover .movie-img {
  transform: scale(1.06);
}
.movie-scrim {
  position: absolute;
  inset: 0;
  background: linear-gradient(180deg, rgba(0,0,0,0.05) 35%, rgba(11,14,30,0.94) 100%);
  pointer-events: none;
}
.movie-censor-badge {
  position: absolute;
  top: 10px;
  right: 10px;
  padding: 4px 10px;
  border-radius: 999px;
  background: linear-gradient(135deg, rgba(15, 23, 42, 0.85), rgba(30, 41, 59, 0.85));
  backdrop-filter: blur(8px);
  border: 1px solid rgba(255,255,255,0.22);
  font-size: 10.5px;
  font-weight: 800;
  color: #f8fafc;
}
.movie-kind-badge {
  position: absolute;
  top: 10px;
  left: 10px;
  padding: 3px 9px;
  border-radius: 999px;
  background: linear-gradient(135deg, var(--card-accent-a, #ff4d79), var(--card-accent-b, #8b5cf6));
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.4px;
  color: #ffffff;
  box-shadow: 0 4px 12px rgba(0,0,0,0.35);
}
.movie-body {
  padding: 13px 15px 15px;
}
.movie-title {
  font-size: 15.5px;
  font-weight: 800;
  color: #ffffff;
  margin-bottom: 4px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.movie-meta {
  font-size: 12px;
  color: #a5b4fc;
  height: 20px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.tag-row {
  display: flex;
  flex-wrap: nowrap;
  overflow: hidden;
  gap: 6px;
  margin-top: 9px;
  height: 25px;
  align-items: center;
}
.mini-tag {
  font-size: 10.5px;
  font-weight: 700;
  padding: 3px 9px;
  border-radius: 999px;
  background: rgba(56, 189, 248, 0.14);
  border: 1px solid rgba(56, 189, 248, 0.25);
  color: #bae6fd;
}
.mini-tag:nth-child(2) {
  background: rgba(168, 85, 247, 0.16);
  border-color: rgba(168, 85, 247, 0.3);
  color: #e9d5ff;
}
.mini-tag:nth-child(3) {
  background: rgba(245, 158, 11, 0.15);
  border-color: rgba(245, 158, 11, 0.3);
  color: #fde68a;
}

/* Detail & Hero Cards */
.hero-detail-card {
  background: linear-gradient(135deg, rgba(24, 28, 56, 0.92), rgba(14, 18, 38, 0.95));
  border: 1px solid rgba(139, 92, 246, 0.25);
  border-radius: 18px;
  padding: 18px 22px;
  margin-bottom: 14px;
  box-shadow: 0 14px 36px rgba(0, 0, 0, 0.35);
}

/* Venue Card */
.venue-box {
  background: linear-gradient(135deg, rgba(21, 26, 50, 0.94), rgba(12, 16, 32, 0.96));
  border: 1px solid rgba(139, 92, 246, 0.20);
  border-left: 4px solid #06b6d4;
  border-radius: 16px;
  padding: 15px 19px;
  margin-bottom: 10px;
  box-shadow: 0 8px 26px rgba(0, 0, 0, 0.30);
}
.venue-name {
  font-size: 16px;
  font-weight: 800;
  color: #ffffff;
}
.venue-addr {
  font-size: 12px;
  color: #94a3b8;
  margin-top: 3px;
}
.venue-badges {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 9px;
}
.v-badge {
  font-size: 11px;
  font-weight: 700;
  padding: 3px 10px;
  border-radius: 999px;
  background: linear-gradient(135deg, rgba(6, 182, 212, 0.18), rgba(59, 130, 246, 0.18));
  color: #7dd3fc;
  border: 1px solid rgba(56, 189, 248, 0.32);
}

/* Optical POV Inspector Card */
.pov-inspector-card {
  background: linear-gradient(155deg, rgba(24, 28, 58, 0.95), rgba(13, 17, 36, 0.98));
  border: 1px solid rgba(56, 189, 248, 0.28);
  border-radius: 16px;
  padding: 15px 16px;
  margin-bottom: 12px;
  box-shadow: 0 12px 30px rgba(0,0,0,0.35);
}
.pov-score-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding-bottom: 10px;
  margin-bottom: 10px;
  border-bottom: 1px solid rgba(255,255,255,0.1);
}
.pov-score-pill {
  padding: 5px 12px;
  border-radius: 999px;
  font-size: 13px;
  font-weight: 800;
  color: #ffffff;
}
.pov-metric-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}
.pov-metric-tile {
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 10px;
  padding: 7px 10px;
}
.pov-metric-lbl {
  font-size: 10px;
  color: #94a3b8;
  font-weight: 700;
  text-transform: uppercase;
}
.pov-metric-val {
  font-size: 13.5px;
  font-weight: 800;
  color: #f8fafc;
}

/* Booking Summary Card */
.summary-card {
  background: linear-gradient(155deg, rgba(20, 24, 48, 0.95), rgba(12, 15, 31, 0.98));
  border: 1px solid rgba(168, 85, 247, 0.30);
  border-top: 3px solid #ec4899;
  border-radius: 16px;
  padding: 16px 18px;
  box-shadow: 0 12px 30px rgba(0, 0, 0, 0.34);
}
.summary-row {
  display: flex;
  justify-content: space-between;
  font-size: 13px;
  color: #cbd5e1;
  padding: 5px 0;
}
.summary-total {
  display: flex;
  justify-content: space-between;
  font-size: 16.5px;
  font-weight: 800;
  color: #ffffff;
  border-top: 1px dashed rgba(255, 255, 255, 0.18);
  padding-top: 10px;
  margin-top: 8px;
}

/* Holographic E-Ticket Pass */
.ticket-pass {
  background: linear-gradient(135deg, #1b1742 0%, #101936 52%, #1d1436 100%);
  border: 1.5px solid rgba(56, 189, 248, 0.5);
  border-top: 4px solid #ff4d79;
  border-radius: 22px;
  padding: 28px;
  box-shadow: 0 24px 60px rgba(139, 92, 246, 0.25), 0 12px 32px rgba(0, 0, 0, 0.6);
}

/* Auth Aurora Showcase */
.auth-hero {
  background: linear-gradient(135deg, rgba(255, 77, 121, 0.22) 0%, rgba(139, 92, 246, 0.22) 55%, rgba(6, 182, 212, 0.20) 100%);
  border: 1px solid rgba(167, 139, 250, 0.35);
  border-radius: 20px;
  padding: 24px 24px;
  margin-bottom: 16px;
  box-shadow: 0 18px 44px rgba(0, 0, 0, 0.38);
}
.auth-feature-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  margin-top: 16px;
}
.auth-feat-box {
  background: rgba(11, 14, 32, 0.72);
  border: 1px solid rgba(255,255,255,0.12);
  border-radius: 13px;
  padding: 12px 13px;
}

/* Vibrant Gradient Buttons */
.stButton > button[kind="primary"],
.stFormSubmitButton > button[kind="primary"] {
  background: linear-gradient(135deg, #ff4d79 0%, #8b5cf6 100%) !important;
  border: none !important;
  color: #ffffff !important;
  font-weight: 800 !important;
  border-radius: 11px !important;
  box-shadow: 0 8px 22px rgba(255, 77, 121, 0.32) !important;
  transition: transform 0.18s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.18s ease !important;
}
.stButton > button[kind="primary"]:hover,
.stFormSubmitButton > button[kind="primary"]:hover {
  transform: translateY(-2px);
  box-shadow: 0 12px 28px rgba(139, 92, 246, 0.45) !important;
}
.stButton > button {
  border-radius: 11px !important;
  font-weight: 700 !important;
  border-color: rgba(148, 163, 184, 0.22) !important;
  background-color: rgba(20, 25, 48, 0.85) !important;
  transition: transform 0.16s ease, border-color 0.16s ease, background-color 0.16s ease !important;
}
.stButton > button:hover {
  border-color: rgba(56, 189, 248, 0.65) !important;
  transform: translateY(-1px);
}
[data-testid="stImage"] img {
  border-radius: 14px !important;
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.42);
}
.studio-info-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  padding: 8px 14px;
  background: linear-gradient(135deg, rgba(20, 25, 52, 0.92), rgba(12, 16, 34, 0.95));
  border: 1px solid rgba(139, 92, 246, 0.25);
  border-radius: 12px;
  font-size: 13px;
}
.studio-chip {
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 700;
  background: rgba(16, 185, 129, 0.16);
  border: 1px solid rgba(52, 211, 153, 0.4);
  color: #6ee7b7;
}
.avail-strip {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 9px 14px;
  margin: 6px 0 12px;
  border-radius: 12px;
  background: rgba(16, 20, 42, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.16);
  font-size: 12px;
  color: #cbd5e1;
}
.avail-dot-row {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  align-items: center;
}
.adot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  margin-right: 5px;
}
::-webkit-scrollbar { width: 8px; height: 8px; }
::-webkit-scrollbar-track { background: #070917; }
::-webkit-scrollbar-thumb { background: rgba(139, 92, 246, 0.35); border-radius: 999px; }
::-webkit-scrollbar-thumb:hover { background: rgba(255, 77, 121, 0.55); }
</style>
""",
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Cached Multi-Source Live Box Office & Event Fetchers
# ---------------------------------------------------------------------------
def _norm_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (title or "").lower())


@st.cache_data(ttl=3600, show_spinner=False)
def cached_regions() -> list[dict[str, str]]:
    return fetch_regions()


@st.cache_data(ttl=300, show_spinner=False)
def cached_movies(city_slug: str) -> list[dict[str, Any]]:
    primary: list[dict[str, Any]] = []
    secondary: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f_p = pool.submit(fetch_movies_for_city, city_slug, 20)
        f_s = pool.submit(fetch_secondary_movies_for_city, city_slug, 24)
        try:
            primary = f_p.result()
        except Exception:
            primary = []
        try:
            secondary = f_s.result()
        except Exception:
            secondary = []

    merged: list[dict[str, Any]] = []
    by_norm: dict[str, dict[str, Any]] = {}
    for mv in primary:
        nk = _norm_title(mv.get("title", ""))
        if nk:
            by_norm[nk] = mv
        merged.append(mv)

    for mv in secondary:
        nk = _norm_title(mv.get("title", ""))
        if nk and nk in by_norm:
            existing = by_norm[nk]
            existing["secondaryUrl"] = mv.get("secondaryUrl", "")
            existing["secondaryMovieId"] = mv.get("secondaryMovieId", "")
            if not existing.get("posterUrl") and mv.get("posterUrl"):
                existing["posterUrl"] = mv["posterUrl"]
            if not existing.get("bannerUrl") and mv.get("bannerUrl"):
                existing["bannerUrl"] = mv["bannerUrl"]
            langs = list(existing.get("languages") or [])
            for lg in mv.get("languages") or []:
                if lg and lg not in langs:
                    langs.append(lg)
            existing["languages"] = langs
        else:
            merged.append(mv)
    return merged


@st.cache_data(ttl=120, show_spinner=False)
def cached_showtimes(
    event_code: str,
    region_code: str,
    date_code: str,
    secondary_url: str = "",
) -> dict[str, Any]:
    if str(event_code).startswith("DST_"):
        return fetch_secondary_showtimes(secondary_url, date_code=date_code)

    primary_data: dict[str, Any] = {}
    try:
        primary_data = fetch_showtimes(event_code, region_code, date_code)
    except Exception:
        if not secondary_url:
            raise
        return fetch_secondary_showtimes(secondary_url, date_code=date_code)

    if secondary_url:
        try:
            sec_data = fetch_secondary_showtimes(secondary_url, date_code=date_code)
            existing_v = {_norm_title(v.get("venueName", "")) for v in primary_data.get("venues", [])}
            for sv in sec_data.get("venues", []):
                vk = _norm_title(sv.get("venueName", ""))
                if vk and vk not in existing_v:
                    existing_v.add(vk)
                    primary_data.setdefault("venues", []).append(sv)
        except Exception:
            pass
    return primary_data


@st.cache_data(ttl=45, show_spinner=False)
def cached_seat_layout(
    venue_code: str,
    session_id: str,
    categories_tuple: tuple[tuple[str, float, str], ...],
    couple_seats: str,
    format_label: str,
    min_price: float = 200.0,
    max_price: float = 270.0,
) -> dict[str, Any]:
    cats = [
        {"areaCatCode": a, "curPrice": p, "priceDesc": d}
        for a, p, d in categories_tuple
    ]
    if str(venue_code).startswith("DVC_"):
        return build_secondary_auditorium_layout(
            {"minPrice": min_price, "maxPrice": max_price, "categories": cats},
            format_label=format_label,
        )
    return fetch_seat_layout(
        venue_code=venue_code,
        session_id=session_id,
        categories=cats,
        couple_seats=couple_seats,
        format_label=format_label,
    )


@st.cache_data(ttl=600, show_spinner=False)
def cached_banner_uri(url: str) -> str:
    return fetch_image_as_data_uri(url)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_trailer_id(movie_title: str) -> str:
    return fetch_trailer_youtube_id(movie_title)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_trailer_candidates(movie_title: str, primary_id: str = "") -> list[str]:
    return fetch_trailer_candidates(movie_title, primary_id=primary_id)


@st.cache_data(ttl=300, show_spinner=False)
def cached_events(city_slug: str, category: str) -> list[dict[str, Any]]:
    primary: list[dict[str, Any]] = []
    secondary: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f_p = pool.submit(fetch_events_for_city, city_slug, category, 16) if category != "activities" else None
        f_s = pool.submit(fetch_secondary_events_for_city, city_slug, category, 16)
        if f_p is not None:
            try:
                primary = f_p.result()
            except Exception:
                primary = []
        try:
            secondary = f_s.result()
        except Exception:
            secondary = []

    merged: list[dict[str, Any]] = []
    seen: set[str] = set()
    for ev in primary + secondary:
        nk = _norm_title(ev.get("title", ""))
        if nk and nk in seen:
            continue
        if nk:
            seen.add(nk)
        merged.append(ev)
    return merged


@st.cache_data(ttl=180, show_spinner=False)
def cached_secondary_event_sessions(event_code: str, detail_url: str, title: str) -> list[dict[str, Any]]:
    return fetch_secondary_event_sessions({"eventCode": event_code, "detailUrl": detail_url, "title": title})


@st.cache_data(ttl=60, show_spinner=False)
def cached_event_layout(
    event_code: str,
    venue_code: str,
    session_id: str,
    category: str,
    event_title: str = "",
    offers_json: str = "",
    venue_name: str = "",
) -> dict[str, Any]:
    if str(event_code).startswith("DST_"):
        import json as _json
        offers = _json.loads(offers_json) if offers_json else []
        return build_secondary_event_venue_layout(
            {"venueCode": venue_code, "venueName": venue_name, "sessionId": session_id, "offers": offers},
            category=category,
            event_title=event_title,
        )
    return fetch_event_venue_layout(
        event_code=event_code,
        venue_code=venue_code,
        session_id=session_id,
        category=category,
        event_title=event_title,
    )


# ---------------------------------------------------------------------------
# Session State Defaults
# ---------------------------------------------------------------------------
def _init_state():
    defaults = {
        "page": "auth",  # auth | account | movies | showtimes | seat_pov | event_sessions | arena_pov | ticket
        "browse_category": "movies",  # movies | sports | events | plays
        "customer": None,
        "post_login_page": "movies",
        "auth_notice": None,
        "city_code": "COIM",
        "city_name": "Coimbatore",
        "city_slug": "coimbatore",
        "selected_movie": None,
        "active_event_code": None,
        "active_format_label": "2D",
        "active_language": "",
        "active_date_code": dt.datetime.now().strftime("%Y%m%d"),
        "selected_venue": None,
        "selected_showtime": None,
        "max_tickets": 2,
        "seat_qty_confirmed_sig": None,
        "selected_seats": [],
        "active_seat_key": None,
        "python_sync_version": 0,
        "selected_event": None,
        "selected_event_session": None,
        "selected_zone_id": None,
        "selected_arena_seats": [],
        "active_arena_seat": "",
        "arena_qty": 2,
        "arena_qty_confirmed_sig": None,
        "arena_sync_version": 0,
        "booking_confirmation": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


_init_state()


def _go(page: str):
    st.session_state.page = page
    st.rerun()


def _find_seat_by_key(layout: dict[str, Any], key: str | None) -> dict[str, Any] | None:
    if not key:
        return None
    for r in layout.get("rows", []):
        for c in r.get("cells", []):
            if c.get("kind") == "seat" and c.get("seatKey") == key:
                return c
    return None


def _time_bucket(show_time_code: str) -> str:
    try:
        hhmm = int(show_time_code)
    except Exception:
        return "Evening"
    if hhmm < 1200:
        return "Morning"
    if hhmm < 1600:
        return "Afternoon"
    if hhmm < 1900:
        return "Evening"
    return "Night"


def _make_qr_png(text: str) -> bytes:
    img = qrcode.make(text)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _pov_score_grad(score: int) -> str:
    if score >= 85:
        return "linear-gradient(135deg, #10b981, #06b6d4)"
    if score >= 70:
        return "linear-gradient(135deg, #06b6d4, #3b82f6)"
    if score >= 55:
        return "linear-gradient(135deg, #f59e0b, #f97316)"
    return "linear-gradient(135deg, #f43f5e, #ec4899)"


def _render_pov_card(title: str, subtitle: str, pov: dict[str, Any], metrics: list[tuple[str, str]]):
    score = int(pov.get("score", 0) or 0)
    lbl = pov.get("label", "Venue View")
    grad = _pov_score_grad(score)
    tiles = "".join(
        f'<div class="pov-metric-tile"><div class="pov-metric-lbl">{k}</div><div class="pov-metric-val">{v}</div></div>'
        for k, v in metrics
    )
    st.markdown(
        f"""
<div class="pov-inspector-card">
<div class="pov-score-banner">
<div>
<div style="font-size:14.5px;font-weight:800;color:#ffffff;">{title}</div>
<div style="font-size:11.5px;color:#93c5fd;">{subtitle}</div>
</div>
<div class="pov-score-pill" style="background:{grad};">{score}/100 · {lbl}</div>
</div>
<div class="pov-metric-grid">{tiles}</div>
</div>
""",
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Header & City Selector
# ---------------------------------------------------------------------------
try:
    regions = cached_regions()
except Exception as exc:
    regions = [
        {"code": "COIM", "name": "Coimbatore", "slug": "coimbatore", "state": "Tamil Nadu", "isTop": True},
        {"code": "CHEN", "name": "Chennai", "slug": "chennai", "state": "Tamil Nadu", "isTop": True},
        {"code": "BANG", "name": "Bengaluru", "slug": "bengaluru", "state": "Karnataka", "isTop": True},
        {"code": "MUMBAI", "name": "Mumbai", "slug": "mumbai", "state": "Maharashtra", "isTop": True},
        {"code": "HYD", "name": "Hyderabad", "slug": "hyderabad", "state": "Telangana", "isTop": True},
        {"code": "NCR", "name": "Delhi-NCR", "slug": "national-capital-region-ncr", "state": "Delhi", "isTop": True},
    ]
    st.warning(f"Using default city list (live regions fetch issue: {exc})")

# Put Coimbatore & major TopCities first for snappy selection
priority_codes = ["COIM", "CHEN", "BANG", "MUMBAI", "HYD", "NCR", "KOCH", "PUNE", "KOLK"]
priority_map = {c: i for i, c in enumerate(priority_codes)}
sorted_regions = sorted(
    regions,
    key=lambda r: (
        0 if r["code"] in priority_map else (1 if r.get("isTop") else 2),
        priority_map.get(r["code"], 999),
        r["name"],
    ),
)

@st.cache_data(ttl=3600, show_spinner=False)
def cached_asset_uri(filename: str) -> str:
    return load_asset_data_uri(filename)


customer = st.session_state.customer
user_badge_html = (
    f'<span class="live-pill" style="background:rgba(56,189,248,0.12);border-color:rgba(56,189,248,0.35);color:#bae6fd;">'
    f'{svg_icon("user", 14, "#7dd3fc")} {customer["full_name"]}</span>'
    if customer
    else ""
)

logo_mark_uri = cached_asset_uri("pov_logo_mark.png")
logo_html = (
    f'<img src="{logo_mark_uri}" alt="POV Logo" style="width:48px;height:48px;border-radius:13px;object-fit:cover;border:1px solid rgba(56,189,248,0.42);box-shadow:0 8px 22px rgba(6,182,212,0.28);flex-shrink:0;" />'
    if logo_mark_uri
    else f'<div class="pov-logo-icon" style="background:transparent;box-shadow:none;">{svg_brand_logo(44)}</div>'
)

st.markdown(
    f"""
<div class="pov-brand-bar">
<div class="pov-logo">
{logo_html}
<div class="pov-logo-text">
<div class="pov-logo-title">POV · Place of Views</div>
<div class="pov-logo-sub">Real-Time Multi-Source Ticketing · Exact 3D Seat Perspective &amp; Optical Scoring</div>
</div>
</div>
<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
{user_badge_html}
<div class="live-pill"><span class="live-dot"></span>Live Box Office · {st.session_state.city_name}</div>
</div>
</div>
""",
    unsafe_allow_html=True,
)

def _switch_city(region: dict[str, str], next_page: str | None = "movies"):
    st.session_state.city_code = region["code"]
    st.session_state.city_name = region["name"]
    st.session_state.city_slug = region["slug"]
    st.session_state.selected_movie = None
    st.session_state.selected_venue = None
    st.session_state.selected_showtime = None
    st.session_state.selected_seats = []
    st.session_state.active_seat_key = None
    if next_page:
        st.session_state.page = next_page
        st.rerun()


nav_col1, nav_col2, nav_col4, nav_col5 = st.columns([2.5, 4.4, 1.15, 1.45], gap="small")

with nav_col1:
    with st.popover(f"{st.session_state.city_name} · Change Location", icon=":material/location_on:", width="stretch"):
        st.markdown("**Popular Cities**")
        popular_codes = [
            "COIM", "CHEN", "BANG", "MUMBAI", "HYD", "NCR",
            "KOCH", "PUNE", "KOLK", "MADU", "SALM", "TRIC",
        ]
        region_by_code = {r["code"]: r for r in sorted_regions}
        pop_list = [region_by_code[c] for c in popular_codes if c in region_by_code]
        pop_cols = st.columns(3)
        for p_idx, p_reg in enumerate(pop_list):
            with pop_cols[p_idx % 3]:
                if st.button(
                    p_reg["name"],
                    key=f"pop_city_{p_reg['code']}",
                    type="primary" if p_reg["code"] == st.session_state.city_code else "secondary",
                    width="stretch",
                ):
                    _switch_city(p_reg)

        st.divider()
        st.markdown("**Search All Cities**")
        city_options = [f"{r['name']} ({r['code']})" for r in sorted_regions]
        cur_label = f"{st.session_state.city_name} ({st.session_state.city_code})"
        cur_idx = city_options.index(cur_label) if cur_label in city_options else 0
        chosen_city = st.selectbox(
            "Select any city",
            options=city_options,
            index=cur_idx,
            key="city_selector",
        )
        chosen_region = sorted_regions[city_options.index(chosen_city)]
        if chosen_region["code"] != st.session_state.city_code:
            _switch_city(chosen_region)

with nav_col2:
    is_event_mode = st.session_state.browse_category != "movies" or st.session_state.page in ("event_sessions", "arena_pov")
    b1, b2, b3, b4 = st.columns(4)
    with b1:
        if st.button(
            "Explore",
            icon=":material/explore:",
            width="stretch",
            type="primary" if st.session_state.page == "movies" else "secondary",
        ):
            _go("movies")
    with b2:
        has_step2 = (st.session_state.selected_event is not None) if is_event_mode else (st.session_state.selected_movie is not None)
        if st.button(
            "Venues",
            icon=":material/theaters:",
            width="stretch",
            disabled=not has_step2,
            type="primary" if st.session_state.page in ("showtimes", "event_sessions") else "secondary",
        ):
            _go("event_sessions" if is_event_mode else "showtimes")
    with b3:
        has_step3 = (st.session_state.selected_event_session is not None) if is_event_mode else (st.session_state.selected_showtime is not None)
        if st.button(
            "3D POV",
            icon=":material/view_in_ar:",
            width="stretch",
            disabled=not has_step3,
            type="primary" if st.session_state.page in ("seat_pov", "arena_pov") else "secondary",
        ):
            _go("arena_pov" if is_event_mode else "seat_pov")
    with b4:
        if st.button(
            "E-Ticket",
            icon=":material/confirmation_number:",
            width="stretch",
            disabled=st.session_state.booking_confirmation is None,
            type="primary" if st.session_state.page == "ticket" else "secondary",
        ):
            _go("ticket")

with nav_col4:
    if st.button("Sync", icon=":material/refresh:", width="stretch", help="Refresh live box office & event listings now"):
        st.cache_data.clear()
        st.rerun()

with nav_col5:
    if customer:
        first_name = customer["full_name"].split()[0]
        if st.button(
            first_name,
            icon=":material/person:",
            width="stretch",
            type="primary" if st.session_state.page == "account" else "secondary",
            help="Profile & Saved Bookings",
        ):
            _go("account")
    else:
        if st.button(
            "Sign In",
            icon=":material/person:",
            width="stretch",
            type="primary" if st.session_state.page == "auth" else "secondary",
            help="Sign in or Create Account",
        ):
            st.session_state.post_login_page = "movies" if st.session_state.page == "auth" else st.session_state.page
            _go("auth")


# ===========================================================================
# PAGE 0: CUSTOMER LOGIN & REGISTRATION (MySQL)
# ===========================================================================
if st.session_state.page == "auth":
    hero_col, card_col = st.columns([1.25, 1.35], gap="large")

    with hero_col:
        hero_art_uri = cached_asset_uri("hero_pov.png")
        hero_img_block = (
            f'<img src="{hero_art_uri}" alt="3D Cinema and Stadium POV" style="width:100%;aspect-ratio:16/9;object-fit:cover;border-radius:14px;border:1px solid rgba(255,255,255,0.16);margin-bottom:14px;box-shadow:0 12px 30px rgba(0,0,0,0.45);" />'
            if hero_art_uri
            else ""
        )
        st.markdown(
            f"""
<div class="auth-hero">
{hero_img_block}
<div style="display:inline-flex;align-items:center;gap:6px;padding:4px 12px;border-radius:999px;background:rgba(255,255,255,0.14);font-size:11px;font-weight:800;letter-spacing:1px;color:#fde68a;margin-bottom:10px;">{svg_icon("spark", 13, "#fde68a")} INTERACTIVE 3D TICKETING</div>
<h1 style="margin:0 0 8px;font-size:28px;font-weight:800;line-height:1.18;color:#ffffff;">See Every Seat View Before You Book</h1>
<p style="margin:0;font-size:13.5px;color:#e2e8f0;line-height:1.55;">Explore live movies, daylight stadium matches, concerts, plays, and city parks — inspect exact 3D eye-level sightlines &amp; optical scores before locking your seats.</p>
<div class="auth-feature-grid">
<div class="auth-feat-box">
<div style="margin-bottom:5px;">{svg_icon("cinema", 22, "#fda4af")}</div>
<div style="font-size:13px;font-weight:800;color:#fda4af;">3D Cinema Seat POV</div>
<div style="font-size:11.5px;color:#cbd5e1;">Real theater row alignment &amp; clear-view rays</div>
</div>
<div class="auth-feat-box">
<div style="margin-bottom:5px;">{svg_icon("stadium", 22, "#6ee7b7")}</div>
<div style="font-size:13px;font-weight:800;color:#6ee7b7;">Stadium Bowls</div>
<div style="font-size:11.5px;color:#cbd5e1;">Click stands &amp; individual terrace chairs in 3D</div>
</div>
<div class="auth-feat-box">
<div style="margin-bottom:5px;">{svg_icon("concert", 22, "#d8b4fe")}</div>
<div style="font-size:13px;font-weight:800;color:#d8b4fe;">Concerts &amp; Comedy</div>
<div style="font-size:11.5px;color:#cbd5e1;">Stage perspective from VIP sofas to fanpits</div>
</div>
<div class="auth-feat-box">
<div style="margin-bottom:5px;">{svg_icon("ruler", 22, "#67e8f9")}</div>
<div style="font-size:13px;font-weight:800;color:#67e8f9;">Optical Score 0–100</div>
<div style="font-size:11.5px;color:#cbd5e1;">Angle, neck tilt, distance &amp; screen fill</div>
</div>
</div>
</div>
""",
            unsafe_allow_html=True,
        )
        if st.button("Explore Live Movies & Events as Guest →", icon=":material/explore:", type="primary", width="stretch"):
            st.session_state.auth_notice = None
            _go("movies")

    with card_col:
        if st.session_state.auth_notice:
            st.info(st.session_state.auth_notice)

        with st.container(border=True):
            full_logo_uri = cached_asset_uri("pov_logo_full.png")
            if full_logo_uri:
                st.markdown(
                    f'<div style="display:flex;align-items:center;gap:12px;margin-bottom:8px;">'
                    f'<img src="{full_logo_uri}" alt="POV Place of Views" style="height:64px;width:auto;border-radius:12px;border:1px solid rgba(56,189,248,0.3);padding:4px 8px;background:#0d111d;" />'
                    f'<div><div style="font-size:18px;font-weight:800;color:#fff;">Sign In or Join POV</div>'
                    f'<div style="font-size:12px;color:#94a3b8;">Save your booking passes &amp; preferred city</div></div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
            else:
                st.markdown("### Sign In or Join POV")
            tab_login, tab_signup = st.tabs(["Sign In", "Create Account (Sign Up)"])

            with tab_login:
                with st.form("login_form"):
                    login_ident = st.text_input("Email or Mobile Number", placeholder="e.g. arun@example.com or 9876543210")
                    login_pw = st.text_input("Password", type="password", placeholder="Enter your password")
                    login_sub = st.form_submit_button("Sign In →", type="primary", width="stretch")

                if login_sub:
                    try:
                        cust = authenticate_customer(identifier=login_ident, password=login_pw)
                        st.session_state.customer = cust
                        st.session_state.auth_notice = None
                        if not st.session_state.selected_showtime:
                            pref = cust.get("preferred_city", "").lower()
                            match_reg = next((r for r in sorted_regions if r["name"].lower() == pref), None)
                            if match_reg and match_reg["code"] != st.session_state.city_code:
                                _switch_city(match_reg, next_page=None)
                        target = st.session_state.post_login_page or "movies"
                        if target == "auth":
                            target = "movies"
                        _go(target)
                    except (AuthValidationError, DatabaseError) as exc:
                        st.error(str(exc))

            with tab_signup:
                with st.form("signup_form"):
                    reg_name = st.text_input("Full Name", placeholder="e.g. Arun Kumar")
                    reg_email = st.text_input("Email Address", placeholder="e.g. arun@example.com")
                    reg_phone = st.text_input("Mobile Number", placeholder="e.g. 9876543210")
                    city_names = [r["name"] for r in sorted_regions[:80]]
                    def_idx = city_names.index(st.session_state.city_name) if st.session_state.city_name in city_names else 0
                    reg_city = st.selectbox("Preferred City", options=city_names, index=def_idx)
                    pw1, pw2 = st.columns(2)
                    with pw1:
                        reg_pw = st.text_input("Password (min 6 chars)", type="password")
                    with pw2:
                        reg_pw2 = st.text_input("Confirm Password", type="password")
                    reg_sub = st.form_submit_button("Create Account →", type="primary", width="stretch")

                if reg_sub:
                    if reg_pw != reg_pw2:
                        st.error("Passwords do not match.")
                    else:
                        try:
                            cust = register_customer(
                                full_name=reg_name,
                                email=reg_email,
                                phone=reg_phone,
                                password=reg_pw,
                                preferred_city=reg_city,
                            )
                            st.session_state.customer = cust
                            st.session_state.auth_notice = None
                            match_reg = next((r for r in sorted_regions if r["name"].lower() == reg_city.lower()), None)
                            if match_reg and not st.session_state.selected_showtime:
                                _switch_city(match_reg, next_page=None)
                            target = st.session_state.post_login_page or "movies"
                            if target == "auth":
                                target = "movies"
                            _go(target)
                        except (AuthValidationError, DatabaseError) as exc:
                            st.error(str(exc))

            st.caption("Free guest browsing supported anytime — sign in when saving your QR pass.")


# ===========================================================================
# PAGE 0B: CUSTOMER PROFILE & SAVED BOOKINGS (MySQL)
# ===========================================================================
elif st.session_state.page == "account":
    cust = st.session_state.customer
    if not cust:
        _go("auth")

    p_col1, p_col2 = st.columns([1.3, 2.2], gap="large")
    with p_col1:
        st.markdown("### Customer Profile")
        st.caption(f"Account ID: `#{cust['id']}` · Email: `{cust['email']}`")
        with st.form("profile_update_form"):
            upd_name = st.text_input("Full Name", value=cust["full_name"])
            upd_phone = st.text_input("Mobile Number", value=cust["phone"])
            city_names = [r["name"] for r in sorted_regions[:80]]
            pref_idx = city_names.index(cust["preferred_city"]) if cust.get("preferred_city") in city_names else 0
            upd_city = st.selectbox("Preferred City", options=city_names, index=pref_idx)
            save_prof = st.form_submit_button("Save Changes", type="primary", width="stretch")

        if save_prof:
            try:
                updated = update_customer_profile(
                    customer_id=cust["id"],
                    full_name=upd_name,
                    phone=upd_phone,
                    preferred_city=upd_city,
                )
                st.session_state.customer = updated
                st.success("Profile updated!")
                st.rerun()
            except (AuthValidationError, DatabaseError) as exc:
                st.error(str(exc))

        if st.button("Sign Out", width="stretch"):
            st.session_state.customer = None
            st.session_state.page = "auth"
            st.rerun()

    with p_col2:
        st.markdown("### My Saved Booking Passes")
        try:
            history = get_customer_bookings(cust["id"])
        except DatabaseError as exc:
            st.error(f"Could not load bookings: {exc}")
            history = []

        if not history:
            st.info("No saved bookings yet. Pick a movie, choose your seat in 3D POV, and confirm a pass!")
            if st.button("Explore Movies →", type="primary"):
                _go("movies")
        else:
            for bk in history:
                st.markdown(
                    f"""
<div class="venue-box">
  <div style="display:flex;justify-content:space-between;align-items:center;">
    <div class="venue-name">{bk['movieTitle']} <span style="font-size:12px;color:#9aa0b8;">({bk['language']} · {bk['formatLabel']})</span></div>
    <span class="v-badge">{bk['bookingId']}</span>
  </div>
  <div class="venue-addr">{bk['venueName']} · {bk['cityName']}</div>
  <div style="margin-top:8px;font-size:13px;color:#d2d6e6;">
    <strong>Showtime:</strong> {bk['showTime']} ({bk['showDate']}) &nbsp;|&nbsp;
    <strong>Seats:</strong> <span style="color:#4ade80;font-weight:700;">{bk['seatsLabel']}</span> &nbsp;|&nbsp;
    <strong>Avg POV:</strong> {bk['avgPovScore']}/100 &nbsp;|&nbsp;
    <strong>Total:</strong> ₹{bk['grandTotal']:.2f}
  </div>
</div>
""",
                    unsafe_allow_html=True,
                )


# ===========================================================================
# PAGE 1: LIVE MOVIES, STADIUMS & EVENTS DISCOVERY
# ===========================================================================
elif st.session_state.page == "movies":
    cat_cols = st.columns(5, gap="small")
    cat_defs = [
        ("movies", "Movies", ":material/movie:"),
        ("sports", "Sports & Stadiums", ":material/stadium:"),
        ("events", "Concerts & Events", ":material/music_note:"),
        ("plays", "Plays & Comedy", ":material/theater_comedy:"),
        ("activities", "Activities & Parks", ":material/attractions:"),
    ]
    for ci, (ckey, clbl, cicon) in enumerate(cat_defs):
        with cat_cols[ci]:
            if st.button(
                clbl,
                icon=cicon,
                key=f"bcat_{ckey}",
                type="primary" if st.session_state.browse_category == ckey else "secondary",
                width="stretch",
            ):
                st.session_state.browse_category = ckey
                st.rerun()

    st.write("")
    cur_cat = st.session_state.browse_category
    cat_titles = {k: lbl for k, lbl, _ in cat_defs}
    fallback_art = cached_asset_uri("venue_fallback.png")

    _CAT_THEMES = {
        "movies": ("#ff4d79", "#f59e0b", "rgba(255, 77, 121, 0.25)", "linear-gradient(120deg, rgba(255,77,121,0.32), rgba(139,92,246,0.30))", "Now Showing in Cinemas", "Pick any movie to compare Dolby/IMAX showtimes & preview exact 3D theater seats", "CINEMA", "cinema"),
        "sports": ("#10b981", "#06b6d4", "rgba(16, 185, 129, 0.25)", "linear-gradient(120deg, rgba(16,185,129,0.32), rgba(6,182,212,0.30))", "Live Stadium Matches & Bowls", "Fly inside open stadiums in daylight 3D, click any stand & test row sightlines", "ARENA", "stadium"),
        "events": ("#a855f7", "#ec4899", "rgba(168, 85, 247, 0.25)", "linear-gradient(120deg, rgba(168,85,247,0.34), rgba(236,72,153,0.30))", "Live Concerts & Festivals", "Inspect front-to-back stage views across fanpits, VIP decks & standing zones", "CONCERT", "concert"),
        "plays": ("#f59e0b", "#ef4444", "rgba(245, 158, 11, 0.25)", "linear-gradient(120deg, rgba(245,158,11,0.32), rgba(239,68,68,0.28))", "Theatre Plays & Standup Comedy", "Check stage clarity & acoustic distance before choosing auditorium seats", "STAGE", "stage"),
        "activities": ("#06b6d4", "#3b82f6", "rgba(6, 182, 212, 0.25)", "linear-gradient(120deg, rgba(6,182,212,0.34), rgba(59,130,246,0.30))", "City Activities, Parks & Fests", "Discover theme parks, carnivals, adventure arenas & live pass options", "EXPERIENCE", "activity"),
    }
    ca, cb, cglow, cbanner_bg, c_head, c_sub, c_badge_txt, c_svg_name = _CAT_THEMES.get(cur_cat, _CAT_THEMES["movies"])

    if cur_cat != "movies":
        cat_title = cat_titles.get(cur_cat, "Events")
        with st.spinner(f"Fetching live {cat_title} in {st.session_state.city_name}..."):
            try:
                ev_list = cached_events(st.session_state.city_slug, cur_cat)
            except Exception as exc:
                st.error(f"Could not load {cat_title} for {st.session_state.city_name}: {exc}")
                ev_list = []

        if not ev_list:
            st.info(f"No live {cat_title} listed in {st.session_state.city_name} right now. Try switching city above (e.g. Mumbai or Bengaluru) or clicking Sync.")
            st.stop()

        st.markdown(
            f"""
<div class="cat-hero-banner" style="background:{cbanner_bg};border:1px solid {ca}66;">
<div style="display:flex;align-items:center;gap:12px;">
{svg_icon(c_svg_name, 26, "#ffffff")}
<div>
<div class="cat-hero-title">{c_head} · {st.session_state.city_name}</div>
<div class="cat-hero-sub">{c_sub}</div>
</div>
</div>
<div class="cat-hero-count">{svg_icon("spark", 14, "#fde68a")} {len(ev_list)} Live {cat_title}</div>
</div>
""",
            unsafe_allow_html=True,
        )

        ev_search = st.text_input("Search events or stadiums", placeholder=f"Search {cat_title}, stadium, venue...", label_visibility="collapsed")
        filtered_ev = [
            e for e in ev_list
            if not ev_search or ev_search.lower() in f"{e['title']} {' '.join(e.get('genres', []))} {' '.join(v.get('venueName','') for v in e.get('venues', []))}".lower()
        ]

        for row_start in range(0, len(filtered_ev), 4):
            ecols = st.columns(4, gap="medium")
            for ci, ev in enumerate(filtered_ev[row_start : row_start + 4]):
                with ecols[ci]:
                    img_url = ev.get("bannerUrl") or fallback_art
                    venue_txt = ev["venues"][0]["venueName"] if ev.get("venues") else "Multiple Venues"
                    genres = " · ".join((ev.get("genres") or [cur_cat.title()])[:2])
                    date_txt = ev.get("goLiveDate") or ""
                    price_txt = f"₹{ev['minPrice']}+" if ev.get("minPrice") else ""
                    tags_html = "".join(
                        f'<span class="mini-tag">{t}</span>'
                        for t in [genres, date_txt, price_txt]
                        if t
                    )
                    kind_pill = f'<span class="movie-kind-badge" style="--card-accent-a:{ca};--card-accent-b:{cb};">{svg_icon(c_svg_name, 11, "#ffffff")} {c_badge_txt}</span>'
                    price_pill = f'<span class="movie-censor-badge">{price_txt}</span>' if price_txt else ""
                    img_tag = (
                        f'<div class="movie-img-wrap"><img class="movie-img" src="{img_url}" alt="{ev["title"]}" /><div class="movie-scrim"></div>{kind_pill}{price_pill}</div>'
                        if img_url
                        else f'<div class="movie-img-wrap" style="display:flex;align-items:center;justify-content:center;">{svg_icon(c_svg_name, 42, cb)}{kind_pill}{price_pill}</div>'
                    )
                    st.markdown(
                        f"""
<div class="movie-card" style="--card-accent-a:{ca};--card-accent-b:{cb};--card-glow:{cglow};">
{img_tag}
<div class="movie-body">
<div class="movie-title" title="{ev['title']}">{ev['title']}</div>
<div class="movie-meta" title="{venue_txt}">{venue_txt}</div>
<div class="tag-row">{tags_html}</div>
</div>
</div>
""",
                        unsafe_allow_html=True,
                    )
                    if st.button("Venues & 3D POV →", key=f"ev_{ev['eventCode']}", type="primary", width="stretch"):
                        st.session_state.selected_event = ev
                        st.session_state.selected_event_session = None
                        st.session_state.selected_zone_id = None
                        st.session_state.arena_qty_confirmed_sig = None
                        _go("event_sessions")
        st.stop()

    with st.spinner(f"Fetching live movies in {st.session_state.city_name}..."):
        try:
            movies = cached_movies(st.session_state.city_slug)
        except Exception as exc:
            st.error(f"Could not fetch live movies for {st.session_state.city_name}: {exc}")
            movies = []

    if not movies:
        st.info("No active movies found for this city right now. Try selecting another city above or clicking Live Sync.")
        st.stop()

    st.markdown(
        f"""
<div class="cat-hero-banner" style="background:{cbanner_bg};border:1px solid {ca}66;">
<div style="display:flex;align-items:center;gap:12px;">
{svg_icon(c_svg_name, 26, "#ffffff")}
<div>
<div class="cat-hero-title">{c_head} · {st.session_state.city_name}</div>
<div class="cat-hero-sub">{c_sub}</div>
</div>
</div>
<div class="cat-hero-count">{svg_icon("cinema", 14, "#fde68a")} {len(movies)} Live Movies</div>
</div>
""",
        unsafe_allow_html=True,
    )

    f1, f2, f3 = st.columns([2.5, 1.5, 1.5])
    with f1:
        search_q = st.text_input("Search movies", placeholder="Search movie title, genre, language...", label_visibility="collapsed")
    all_langs = sorted({l for m in movies for l in (m.get("languages") or []) if l})
    all_genres = sorted({g for m in movies for g in (m.get("genres") or []) if g})
    with f2:
        sel_lang = st.selectbox("Language", ["All Languages"] + all_langs, label_visibility="collapsed")
    with f3:
        sel_genre = st.selectbox("Genre", ["All Genres"] + all_genres, label_visibility="collapsed")

    filtered_movies = []
    for m in movies:
        if search_q:
            hay = f"{m['title']} {' '.join(m.get('genres', []))} {' '.join(m.get('languages', []))}".lower()
            if search_q.lower() not in hay:
                continue
        if sel_lang != "All Languages" and sel_lang not in (m.get("languages") or []):
            continue
        if sel_genre != "All Genres" and sel_genre not in (m.get("genres") or []):
            continue
        filtered_movies.append(m)

    st.caption(f"Showing **{len(filtered_movies)}** live releases in **{st.session_state.city_name}**")

    for row_start in range(0, len(filtered_movies), 4):
        cols = st.columns(4, gap="medium")
        for col_idx, mv in enumerate(filtered_movies[row_start : row_start + 4]):
            with cols[col_idx]:
                img_url = mv.get("bannerUrl") or mv.get("posterUrl") or fallback_art
                langs = ", ".join(mv.get("languages") or ["Regional"])
                genres = " · ".join((mv.get("genres") or [])[:3])
                dur = mv.get("duration") or ""
                censor = mv.get("censor") or mv.get("censorRating") or ""
                tags_html = "".join(
                    f'<span class="mini-tag">{t}</span>'
                    for t in [censor, dur, langs]
                    if t
                )
                kind_pill = f'<span class="movie-kind-badge" style="--card-accent-a:{ca};--card-accent-b:{cb};">{svg_icon(c_svg_name, 11, "#ffffff")} {c_badge_txt}</span>'
                censor_pill = (
                    f'<span class="movie-censor-badge">{censor}</span>'
                    if censor
                    else ""
                )
                img_tag = (
                    f'<div class="movie-img-wrap"><img class="movie-img" src="{img_url}" alt="{mv["title"]}" /><div class="movie-scrim"></div>{kind_pill}{censor_pill}</div>'
                    if img_url
                    else f'<div class="movie-img-wrap" style="display:flex;align-items:center;justify-content:center;">{svg_icon("cinema", 42, cb)}{kind_pill}{censor_pill}</div>'
                )
                st.markdown(
                    f"""
<div class="movie-card" style="--card-accent-a:{ca};--card-accent-b:{cb};--card-glow:{cglow};">
{img_tag}
<div class="movie-body">
<div class="movie-title" title="{mv['title']}">{mv['title']}</div>
<div class="movie-meta">{genres or 'Now Showing Live'}</div>
<div class="tag-row">{tags_html}</div>
</div>
</div>
""",
                    unsafe_allow_html=True,
                )
                if st.button("Book & 3D POV →", key=f"mv_{mv['eventCode']}", type="primary", width="stretch"):
                    st.session_state.selected_movie = mv
                    st.session_state.active_event_code = mv["eventCode"]
                    st.session_state.active_date_code = dt.datetime.now().strftime("%Y%m%d")
                    st.session_state.selected_venue = None
                    st.session_state.selected_showtime = None
                    st.session_state.selected_seats = []
                    st.session_state.active_seat_key = None
                    _go("showtimes")


# ===========================================================================
# PAGE 2: REAL-TIME SHOWTIMES & ALL CINEMA OPTIONS
# ===========================================================================
elif st.session_state.page == "showtimes":
    mv = st.session_state.selected_movie
    if not mv:
        _go("movies")

    ev_code = st.session_state.active_event_code or mv["eventCode"]
    date_code = st.session_state.active_date_code

    with st.spinner(f"Fetching real-time showtimes for {mv['title']} in {st.session_state.city_name}..."):
        try:
            st_data = cached_showtimes(
                ev_code,
                st.session_state.city_code,
                date_code,
                secondary_url=mv.get("secondaryUrl", ""),
            )
        except Exception as exc:
            st.error(f"Failed to fetch live showtimes: {exc}")
            st.stop()

    # Keep active date synced when feed advances to first available release date
    actual_date = st_data.get("activeDateCode") or date_code
    st.session_state.active_date_code = actual_date
    sec_meta = st_data.get("movieMeta") or {}
    if sec_meta:
        for mk in ("synopsis", "genres", "duration", "trailerId", "bannerUrl"):
            if not mv.get(mk) and sec_meta.get(mk):
                mv[mk] = sec_meta[mk]
        if sec_meta.get("synopsis") and not mv.get("description"):
            mv["description"] = sec_meta["synopsis"]
    if not mv.get("trailerId") and mv.get("title"):
        mv["trailerId"] = cached_trailer_id(mv["title"])

    # Movie Hero Detail Card
    with st.container(border=True):
        h1, h2 = st.columns([1.3, 3.7], gap="large")
        with h1:
            hero_img = mv.get("bannerUrl") or mv.get("posterUrl") or cached_asset_uri("venue_fallback.png")
            if hero_img:
                st.image(hero_img, width="stretch")
        with h2:
            hero_tags = [
                mv.get("censor") or mv.get("censorRating"),
                mv.get("duration"),
                *(mv.get("genres") or [])[:3],
                ", ".join(mv.get("languages") or []),
            ]
            tags_pills = "".join(f'<span class="mini-tag">{t}</span>' for t in hero_tags if t)
            desc_txt = (mv.get("description") or "").strip()
            desc_html = f'<div style="color:#cbd5e1;font-size:13.5px;line-height:1.55;margin-top:10px;">{desc_txt}</div>' if desc_txt else ""
            st.markdown(
                f"""
<h2 style="margin:0 0 8px;font-size:24px;font-weight:800;color:#ffffff;">{mv['title']}</h2>
<div class="tag-row" style="height:auto;flex-wrap:wrap;margin-top:0;">{tags_pills}</div>
{desc_html}
""",
                unsafe_allow_html=True,
            )
            st.write("")
            tcol1, tcol2, _ = st.columns([1.2, 1.4, 1.4], gap="small")
            with tcol1:
                if mv.get("trailerId"):
                    with st.popover("Watch Trailer", icon=":material/play_circle:", width="stretch"):
                        st.video(f"https://www.youtube.com/watch?v={mv['trailerId']}")
            with tcol2:
                if mv.get("bmsUrl") or mv.get("secondaryUrl"):
                    st.link_button("Official Listing", mv.get("bmsUrl") or mv.get("secondaryUrl"), icon=":material/open_in_new:", width="stretch")

    st.write("")

    # Format & Language Selector (ChildEvents: 2D, 3D, IMAX 3D, Tamil, English, etc.)
    child_events = st_data.get("childEvents") or []
    if child_events:
        st.markdown("**Format & Language**")
        ce_cols = st.columns(5, gap="small")
        for i, ce in enumerate(child_events[:5]):
            lbl = f"{ce['language']} · {ce['dimension']}"
            is_cur = ce["eventCode"] == ev_code
            if is_cur:
                st.session_state.active_format_label = ce["dimension"]
                st.session_state.active_language = ce["language"]
            with ce_cols[i]:
                if st.button(
                    lbl,
                    key=f"ce_{ce['eventCode']}",
                    type="primary" if is_cur else "secondary",
                    width="stretch",
                ):
                    st.session_state.active_event_code = ce["eventCode"]
                    st.session_state.active_format_label = ce["dimension"]
                    st.session_state.active_language = ce["language"]
                    st.rerun()

    # Date Selector Strip
    dates = [d for d in (st_data.get("dates") or []) if not d.get("isDisabled")]
    if dates:
        st.markdown("**Select Show Date**")
        d_cols = st.columns(7, gap="small")
        for i, d in enumerate(dates[:7]):
            d_label = f"{d['day'][:3].upper()} {d['date']} {d['month'][:3]}"
            is_cur_d = d["dateCode"] == actual_date
            with d_cols[i]:
                if st.button(
                    d_label,
                    key=f"dt_{d['dateCode']}",
                    type="primary" if is_cur_d else "secondary",
                    width="stretch",
                ):
                    st.session_state.active_date_code = d["dateCode"]
                    st.rerun()

    # Showtime Filters
    fc1, fc2, fc3, fc4 = st.columns([2.2, 1.4, 1.4, 1.4])
    with fc1:
        venue_search = st.text_input("Filter theater", placeholder="Search cinema or mall name...", label_visibility="collapsed")
    with fc2:
        period_filter = st.selectbox(
            "Show Time",
            ["All Times", "Morning", "Afternoon", "Evening", "Night"],
            label_visibility="collapsed",
        )
    with fc3:
        price_filter = st.selectbox(
            "Price Range",
            ["All Prices", "Under ₹150", "₹150 – ₹250", "Above ₹250"],
            label_visibility="collapsed",
        )
    with fc4:
        only_atmos = st.checkbox("Dolby Atmos / M-Ticket", value=False)

    venues = st_data.get("venues") or []
    if not venues:
        st.warning("No live showtimes open on this date/format yet. Try another date or format above.")
        st.stop()

    st.markdown(
        """
<div class="avail-strip">
<span style="font-weight:700;color:#e2e8f0;">Select any open showtime below to preview exact 3D cinema seat POV</span>
<div class="avail-dot-row">
<span><i class="adot" style="background:#10b981;"></i>Open</span>
<span><i class="adot" style="background:#f59e0b;"></i>Fast Filling</span>
<span><i class="adot" style="background:#f97316;"></i>Few Left</span>
<span><i class="adot" style="background:#ef4444;"></i>Sold</span>
</div>
</div>
""",
        unsafe_allow_html=True,
    )

    shown_venues = 0
    for v in venues:
        if venue_search and venue_search.lower() not in f"{v['venueName']} {v['venueAddress']}".lower():
            continue
        if only_atmos and not (v["mTicket"] or any(s["isAtmos"] for s in v["showtimes"])):
            continue

        # Filter showtimes inside venue
        v_shows = []
        for sh in v["showtimes"]:
            if period_filter != "All Times" and _time_bucket(sh["showTimeCode"]) != period_filter:
                continue
            p_min, p_max = sh["minPrice"], sh["maxPrice"]
            if price_filter == "Under ₹150" and p_min > 150:
                continue
            if price_filter == "₹150 – ₹250" and (p_max < 150 or p_min > 250):
                continue
            if price_filter == "Above ₹250" and p_max <= 250:
                continue
            v_shows.append(sh)

        if not v_shows:
            continue

        shown_venues += 1
        badges = []
        if v.get("mTicket"):
            badges.append("M-Ticket")
        if v.get("fnb"):
            badges.append("Food & Beverage")
        if v.get("cancellation"):
            badges.append("Cancellation")
        if any(s["isAtmos"] for s in v_shows):
            badges.append("Dolby Atmos")
        badges_html = "".join(f'<span class="v-badge">{b}</span>' for b in badges)

        with st.container(border=True):
            v_info_col, v_shows_col = st.columns([2.2, 3.8], gap="large")
            with v_info_col:
                st.markdown(
                    f"""
<div style="padding:2px 0;">
  <div class="venue-name">{v['venueName']}</div>
  <div class="venue-addr">{v.get('venueAddress', '')}</div>
  <div class="venue-badges">{badges_html}</div>
</div>
""",
                    unsafe_allow_html=True,
                )

            with v_shows_col:
                for row_start in range(0, len(v_shows), 4):
                    row_cols = st.columns(4, gap="small")
                    for col_i, sh in enumerate(v_shows[row_start : row_start + 4]):
                        tier_txt = " | ".join(
                            f"{c['priceDesc']} ₹{int(c['curPrice'])} ({c['seatsAvail']}/{c['maxSeats']})"
                            for c in sh["categories"]
                        )
                        sub_tag = f" · {sh['subtitle']}" if sh.get("subtitle") else ""
                        atmos_tag = " · ATMOS" if sh.get("isAtmos") else ""
                        sold_out = sh["availStatus"] in ("1", "5")
                        status_txt = (
                            "Sold" if sold_out
                            else ("Fast" if sh["availStatus"] == "2"
                                  else ("Few" if sh["availStatus"] == "4" else "Open"))
                        )
                        p_min, p_max = int(sh["minPrice"]), int(sh["maxPrice"])
                        price_txt = f"₹{p_min}" if p_min == p_max else f"₹{p_min}–₹{p_max}"
                        btn_label = f"{sh['showTime']}{sub_tag}\n{status_txt} · {price_txt}"
                        with row_cols[col_i]:
                            if st.button(
                                btn_label,
                                key=f"sh_{v['venueCode']}_{sh['sessionId']}",
                                help=f"{sh['availLabel']} · {tier_txt}{atmos_tag}",
                                disabled=sold_out,
                                width="stretch",
                            ):
                                st.session_state.selected_venue = v
                                st.session_state.selected_showtime = sh
                                st.session_state.selected_seats = []
                                st.session_state.active_seat_key = None
                                st.session_state.seat_qty_confirmed_sig = None
                                st.session_state.python_sync_version += 1
                                _go("seat_pov")

    if shown_venues == 0:
        st.info("No showtimes match your current filters. Clear filters above to see all theaters.")


# ===========================================================================
# PAGE 3: 3D POV CINEMA + LIVE SEAT SELECTION
# ===========================================================================
elif st.session_state.page == "seat_pov":
    mv = st.session_state.selected_movie
    venue = st.session_state.selected_venue
    sh = st.session_state.selected_showtime
    if not (mv and venue and sh):
        _go("movies")

    cats_tuple = tuple(
        (c["areaCatCode"], float(c["curPrice"]), c["priceDesc"])
        for c in sh.get("categories", [])
    )

    try:
        with st.spinner("Loading live seat layout & building 3D auditorium..."):
            layout = cached_seat_layout(
                venue_code=venue["venueCode"],
                session_id=sh["sessionId"],
                categories_tuple=cats_tuple,
                couple_seats=sh.get("coupleSeats", "N"),
                format_label=st.session_state.active_format_label,
                min_price=float(sh.get("minPrice") or 200.0),
                max_price=float(sh.get("maxPrice") or 270.0),
            )
    except (BookMyShowScraperError, SecondaryFeedError) as exc:
        st.error(f"Live Layout Notice: {exc}")
        if st.button("← Choose Another Showtime"):
            _go("showtimes")
        st.stop()
    except Exception as exc:
        st.error(f"Failed to fetch live seat layout: {exc}")
        if st.button("← Back to Showtimes"):
            _go("showtimes")
        st.stop()

    layout_sig = f"{venue['venueCode']}_{sh['sessionId']}"

    # Seat-count step before picking seats on the map
    if st.session_state.seat_qty_confirmed_sig != layout_sig:
        sp_l, qty_card, sp_r = st.columns([1.0, 2.4, 1.0])
        with qty_card:
            with st.container(border=True):
                st.markdown("### How Many Seats?")
                st.caption(
                    f"**{mv['title']}** ({st.session_state.active_language} {st.session_state.active_format_label}) · "
                    f"{venue['venueName']} · **{sh['showTime']}**"
                )

                cur_q = int(st.session_state.max_tickets or 2)
                st.markdown(svg_seat_quantity_graphic(cur_q, mode="cinema"), unsafe_allow_html=True)

                q_cols_1 = st.columns(5, gap="small")
                for n in range(1, 6):
                    with q_cols_1[n - 1]:
                        if st.button(
                            f"{n}",
                            key=f"pick_qty_{n}",
                            type="primary" if cur_q == n else "secondary",
                            width="stretch",
                        ):
                            st.session_state.max_tickets = n
                            st.rerun()

                q_cols_2 = st.columns(5, gap="small")
                for n in range(6, 11):
                    with q_cols_2[n - 6]:
                        if st.button(
                            f"{n}",
                            key=f"pick_qty_{n}",
                            type="primary" if cur_q == n else "secondary",
                            width="stretch",
                        ):
                            st.session_state.max_tickets = n
                            st.rerun()

                st.divider()
                if sh.get("categories"):
                    cat_cols = st.columns(min(len(sh["categories"]), 4), gap="small")
                    for ci, cat in enumerate(sh["categories"][:4]):
                        with cat_cols[ci]:
                            st.markdown(
                                f"<div style='text-align:center;padding:6px;background:rgba(255,255,255,0.04);border-radius:10px;'>"
                                f"<div style='font-size:11px;color:#9aa0b8;font-weight:700;'>{cat['priceDesc']}</div>"
                                f"<div style='font-size:14px;font-weight:800;color:#fff;'>₹{cat['curPrice']:.0f}</div>"
                                f"<div style='font-size:11px;color:#4ade80;'>{cat['seatsAvail']} left</div>"
                                f"</div>",
                                unsafe_allow_html=True,
                            )
                    st.write("")

                act_l, act_r = st.columns([1.2, 2.2], gap="small")
                with act_l:
                    if st.button("← Showtimes", width="stretch"):
                        _go("showtimes")
                with act_r:
                    if st.button(
                        f"Select {cur_q} Seat{'s' if cur_q > 1 else ''} →",
                        type="primary",
                        width="stretch",
                    ):
                        st.session_state.seat_qty_confirmed_sig = layout_sig
                        st.session_state.selected_seats = []
                        st.session_state.active_seat_key = None
                        st.session_state.python_sync_version += 1
                        st.rerun()
        st.stop()

    # Top Studio Header Bar
    top1, top2, top3, top4 = st.columns([1.2, 4.0, 1.5, 1.3])
    with top1:
        if st.button("Showtimes", icon=":material/arrow_back:", width="stretch"):
            _go("showtimes")
    with top2:
        fmt = st.session_state.active_format_label
        lang = st.session_state.active_language
        st.markdown(
            f"""
<div class="studio-info-bar">
<strong style="color:#fff;">{mv['title']}</strong>
<span style="color:#94a3b8;">({lang} {fmt}) · {venue['venueName']} · <strong style="color:#bae6fd;">{sh['showTime']}</strong></span>
<span class="studio-chip">{layout['stats']['availableSeats']}/{layout['stats']['totalSeats']} open</span>
</div>
""",
            unsafe_allow_html=True,
        )
    with top3:
        if st.button(
            f"{st.session_state.max_tickets} Seat{'s' if st.session_state.max_tickets > 1 else ''} (Change)",
            icon=":material/event_seat:",
            width="stretch",
        ):
            st.session_state.seat_qty_confirmed_sig = None
            st.session_state.selected_seats = []
            st.session_state.active_seat_key = None
            st.session_state.python_sync_version += 1
            st.rerun()
    with top4:
        if st.button("Clear Seats", icon=":material/backspace:", width="stretch"):
            st.session_state.selected_seats = []
            st.session_state.active_seat_key = None
            st.session_state.python_sync_version += 1
            st.rerun()

    # Prepare banner data URI & ensure playable trailer candidates so Three.js loads artwork/trailer reliably
    banner_uri = cached_banner_uri(mv.get("bannerUrl") or mv.get("posterUrl") or "")
    trailer_candidates = cached_trailer_candidates(mv.get("title", ""), mv.get("trailerId", ""))
    trailer_id = trailer_candidates[0] if trailer_candidates else (mv.get("trailerId") or "")
    if trailer_id and not mv.get("trailerId"):
        mv["trailerId"] = trailer_id
    comp_key = f"pov_theater_{layout_sig}"

    def _apply_js_selection(sel):
        if not isinstance(sel, dict):
            return
        if sel.get("syncVersion") != st.session_state.python_sync_version:
            return
        js_seats = sel.get("selectedSeats")
        js_active = sel.get("activeSeatKey")
        if isinstance(js_seats, list):
            st.session_state.selected_seats = js_seats
            st.session_state.active_seat_key = (
                js_active if js_active in js_seats else (js_seats[0] if js_seats else None)
            )

    def _on_js_selection_change():
        raw = st.session_state.get(comp_key)
        _apply_js_selection(raw.get("selection") if isinstance(raw, dict) else None)

    main_col, side_col = st.columns([3.3, 1.25], gap="medium")

    with main_col:
        comp_result = render_pov_theater(
            key=comp_key,
            layout=layout,
            movie={
                "title": mv["title"],
                "trailerId": trailer_id,
                "trailerCandidates": trailer_candidates,
                "formatLabel": st.session_state.active_format_label,
                "language": st.session_state.active_language,
            },
            showtime=sh,
            banner_data_uri=banner_uri,
            selected_seats=st.session_state.selected_seats,
            active_seat_key=st.session_state.active_seat_key,
            max_tickets=st.session_state.max_tickets,
            layout_signature=layout_sig,
            python_sync_version=st.session_state.python_sync_version,
            on_selection_change=_on_js_selection_change,
        )

    _apply_js_selection(comp_result.get("selection") if comp_result else None)

    with side_col:
        selected_objs = [
            s
            for s in (_find_seat_by_key(layout, k) for k in st.session_state.selected_seats)
            if s is not None
        ]
        target_q = int(st.session_state.max_tickets)
        st.markdown(f"### POV & Booking ({len(selected_objs)}/{target_q})")

        if selected_objs:
            if st.session_state.active_seat_key not in st.session_state.selected_seats:
                st.session_state.active_seat_key = selected_objs[0]["seatKey"]

            if len(selected_objs) > 1:
                st.caption("Switch 3D POV among your selected seats:")
                for p_start in range(0, len(selected_objs), 3):
                    p_cols = st.columns(3, gap="small")
                    for p_i, s_obj in enumerate(selected_objs[p_start : p_start + 3]):
                        is_act = s_obj["seatKey"] == st.session_state.active_seat_key
                        with p_cols[p_i]:
                            if st.button(
                                f"POV · {s_obj['label']}" if is_act else s_obj["label"],
                                key=f"pov_sw_{s_obj['seatKey']}",
                                type="primary" if is_act else "secondary",
                                width="stretch",
                            ):
                                st.session_state.active_seat_key = s_obj["seatKey"]
                                st.session_state.python_sync_version += 1
                                st.rerun()

            active_seat = _find_seat_by_key(layout, st.session_state.active_seat_key)
            if active_seat:
                pov = active_seat.get("pov", {})
                _render_pov_card(
                    title=f"{svg_icon('eye', 16, '#67e8f9')} Seat {active_seat['label']}",
                    subtitle=active_seat.get("areaName", "Standard"),
                    pov=pov,
                    metrics=[
                        ("Distance", f"{pov.get('distanceM', 0)} m"),
                        ("Off-Axis", f"{pov.get('horizAngleDeg', 0)}°"),
                        ("Neck Tilt", f"{pov.get('vertTiltDeg', 0):+.1f}°"),
                        ("Screen Fill", f"{pov.get('screenFillPct', 0)}%"),
                    ],
                )

        if not selected_objs:
            st.info(
                f"Click any green seat on the map or 3D hall to select **{target_q} seat{'s' if target_q > 1 else ''}**."
            )
        else:
            if len(selected_objs) < target_q:
                rem = target_q - len(selected_objs)
                st.warning(f"Selected {len(selected_objs)} of {target_q} seats. Pick **{rem}** more.")

            base_total = sum(float(s.get("price", 0)) for s in selected_objs)
            conv_fee = round(base_total * 0.118, 2)
            gst = round(conv_fee * 0.18, 2)
            grand_total = round(base_total + conv_fee + gst, 2)

            seat_lines = "".join(
                f'<div class="summary-row"><span><strong>{s["label"]}</strong> ({s["areaName"]}) · POV {s["pov"]["score"]}</span><span>₹{s["price"]:.2f}</span></div>'
                for s in selected_objs
            )
            st.markdown(
                f"""
<div class="summary-card">
{seat_lines}
<div class="summary-row" style="border-top:1px solid rgba(255,255,255,0.08);margin-top:6px;padding-top:8px;">
<span>Ticket Subtotal ({len(selected_objs)})</span><span>₹{base_total:.2f}</span>
</div>
<div class="summary-row"><span>Convenience Fee</span><span>₹{conv_fee:.2f}</span></div>
<div class="summary-row"><span>Integrated GST (18%)</span><span>₹{gst:.2f}</span></div>
<div class="summary-total"><span>Total Payable</span><span>₹{grand_total:.2f}</span></div>
</div>
""",
                unsafe_allow_html=True,
            )

            st.write("")
            if st.button(
                "Confirm POV Booking Pass →",
                type="primary",
                disabled=len(selected_objs) < target_q,
                width="stretch",
            ):
                booking_id = f"POV-{uuid.uuid4().hex[:8].upper()}"
                conf_data = {
                    "bookingId": booking_id,
                    "movie": mv,
                    "venue": venue,
                    "showtime": sh,
                    "dateCode": st.session_state.active_date_code,
                    "formatLabel": st.session_state.active_format_label,
                    "language": st.session_state.active_language,
                    "seats": selected_objs,
                    "baseTotal": base_total,
                    "convFee": conv_fee,
                    "gst": gst,
                    "grandTotal": grand_total,
                    "bookedAt": dt.datetime.now().strftime("%d %b %Y, %I:%M %p"),
                    "savedToDb": False,
                }
                if not st.session_state.customer:
                    st.session_state.post_login_page = "seat_pov"
                    st.session_state.auth_notice = (
                        "Please sign in or create an account to confirm and save your booking pass."
                    )
                    _go("auth")
                else:
                    try:
                        save_booking(
                            customer_id=st.session_state.customer["id"],
                            booking=conf_data,
                            city_name=st.session_state.city_name,
                        )
                        conf_data["savedToDb"] = True
                        conf_data["customer"] = st.session_state.customer
                    except DatabaseError as exc:
                        st.error(f"Could not save booking: {exc}")
                        st.stop()
                    st.session_state.booking_confirmation = conf_data
                    _go("ticket")

            official_seat_url = sh.get("officialUrl") or (
                f"https://in.bookmyshow.com/movies/{st.session_state.city_slug}"
                f"/seat-layout/{sh.get('eventCode', mv['eventCode'])}/{venue['venueCode']}/{sh['sessionId']}/{sh.get('showDateCode', '')}"
            )
            st.link_button("Complete Official Booking ↗", official_seat_url, width="stretch")
            st.caption(
                "Live seats & pricing are synced from official ticketing feeds. "
                "Final payment checkout completes on the official partner portal."
            )


# ===========================================================================
# PAGE 2B: STADIUM, CONCERT & PLAY VENUE / SESSION PICKER
# ===========================================================================
elif st.session_state.page == "event_sessions":
    ev = st.session_state.selected_event
    if not ev:
        _go("movies")

    with st.container(border=True):
        h1, h2 = st.columns([1.3, 3.7], gap="large")
        with h1:
            ev_img = ev.get("bannerUrl") or cached_asset_uri("venue_fallback.png")
            if ev_img:
                st.image(ev_img, width="stretch")
        with h2:
            ev_pills = "".join(
                f'<span class="mini-tag">{t}</span>'
                for t in [*(ev.get("genres") or [])[:3], ev.get("goLiveDate", "")]
                if t
            )
            ev_desc = (ev.get("description") or "").strip()
            ev_desc_short = ev_desc[:420] + ("..." if len(ev_desc) > 420 else "")
            ev_desc_html = f'<div style="color:#cbd5e1;font-size:13.5px;line-height:1.55;margin-top:10px;">{ev_desc_short}</div>' if ev_desc_short else ""
            st.markdown(
                f"""
<h2 style="margin:0 0 8px;font-size:24px;font-weight:800;color:#ffffff;">{ev['title']}</h2>
<div class="tag-row" style="height:auto;flex-wrap:wrap;margin-top:0;">{ev_pills}</div>
{ev_desc_html}
""",
                unsafe_allow_html=True,
            )
            st.write("")
            t1, t2, _ = st.columns([1.2, 1.4, 1.4], gap="small")
            with t1:
                if ev.get("trailerId"):
                    with st.popover("Watch Preview", icon=":material/play_circle:", width="stretch"):
                        st.video(f"https://www.youtube.com/watch?v={ev['trailerId']}")
            with t2:
                if ev.get("bmsUrl") or ev.get("detailUrl"):
                    st.link_button("Official Listing", ev.get("bmsUrl") or ev.get("detailUrl"), icon=":material/open_in_new:", width="stretch")

    st.write("")
    sessions = ev.get("sessions") or []
    if not sessions and ev.get("source") == "secondary":
        try:
            with st.spinner("Fetching live event sessions & ticket passes..."):
                sessions = cached_secondary_event_sessions(
                    ev["eventCode"],
                    ev.get("detailUrl") or ev.get("bmsUrl", ""),
                    ev["title"],
                )
        except Exception:
            sessions = []

    if not sessions:
        st.warning("No live booking sessions published for this event yet.")
        if st.button("← Back to Explore"):
            _go("movies")
        st.stop()

    st.markdown("### Select Venue & Date / Session")
    by_venue: dict[str, list[dict[str, Any]]] = {}
    for s in sessions:
        by_venue.setdefault(s["venueCode"] or s["venueName"], []).append(s)

    for vkey, v_sessions in by_venue.items():
        first_s = v_sessions[0]
        with st.container(border=True):
            v_l, v_r = st.columns([2.2, 3.8], gap="large")
            with v_l:
                st.markdown(
                    f"""
<div style="padding:2px 0;">
<div class="venue-name">{first_s['venueName']}</div>
<div class="venue-addr">{first_s.get('venueAddress') or first_s.get('city', '')}</div>
<div class="venue-badges"><span class="v-badge">{svg_icon("ticket", 12, "#7dd3fc")} {len(v_sessions)} Session{'s' if len(v_sessions)>1 else ''}</span></div>
</div>
""",
                    unsafe_allow_html=True,
                )
            with v_r:
                for rs in range(0, len(v_sessions), 4):
                    scols = st.columns(4, gap="small")
                    for ci, sess in enumerate(v_sessions[rs : rs + 4]):
                        lbl = f"{sess['dispDate']}\n{sess['dispTime']}"
                        with scols[ci]:
                            if st.button(
                                lbl,
                                key=f"ev_sess_{sess['venueCode']}_{sess['sessionId']}",
                                width="stretch",
                            ):
                                st.session_state.selected_event_session = sess
                                st.session_state.selected_zone_id = None
                                st.session_state.selected_arena_seats = []
                                st.session_state.active_arena_seat = ""
                                st.session_state.arena_qty_confirmed_sig = None
                                st.session_state.arena_sync_version += 1
                                _go("arena_pov")


# ===========================================================================
# PAGE 3B: 3D STADIUM / EVENT VENUE POV & ZONE SELECTION
# ===========================================================================
elif st.session_state.page == "arena_pov":
    ev = st.session_state.selected_event
    sess = st.session_state.selected_event_session
    if not (ev and sess):
        _go("movies")

    ev_cat = ev.get("category") or st.session_state.browse_category or "events"
    layout_sig = f"arena_{ev['eventCode']}_{sess['venueCode']}_{sess['sessionId']}"

    try:
        import json as _json
        with st.spinner("Loading live stands, aerial map & 3D arena..."):
            arena_layout = cached_event_layout(
                event_code=ev["eventCode"],
                venue_code=sess["venueCode"],
                session_id=sess["sessionId"],
                category=ev_cat,
                event_title=ev["title"],
                offers_json=_json.dumps(sess.get("offers", []), sort_keys=True),
                venue_name=sess.get("venueName", ""),
            )
    except (EventScraperError, SecondaryFeedError) as exc:
        st.error(f"Live Venue Notice: {exc}")
        if st.button("← Back to Venues"):
            _go("event_sessions")
        st.stop()
    except Exception as exc:
        st.error(f"Could not load venue layout: {exc}")
        if st.button("← Back to Venues"):
            _go("event_sessions")
        st.stop()

    # Ticket-count step before picking stand/zone
    if st.session_state.arena_qty_confirmed_sig != layout_sig:
        sp_l, qty_card, sp_r = st.columns([1.0, 2.4, 1.0])
        with qty_card:
            with st.container(border=True):
                st.markdown("### How Many Passes / Seats?")
                st.caption(
                    f"**{ev['title']}** · {sess['venueName']} · **{sess['dispDate']} {sess['dispTime']}**"
                )
                cur_q = int(st.session_state.arena_qty or 2)
                st.markdown(svg_seat_quantity_graphic(cur_q, mode="arena"), unsafe_allow_html=True)
                q1 = st.columns(5, gap="small")
                for n in range(1, 6):
                    with q1[n - 1]:
                        if st.button(f"{n}", key=f"aqty_{n}", type="primary" if cur_q == n else "secondary", width="stretch"):
                            st.session_state.arena_qty = n
                            st.rerun()
                q2 = st.columns(5, gap="small")
                for n in range(6, 11):
                    with q2[n - 6]:
                        if st.button(f"{n}", key=f"aqty_{n}", type="primary" if cur_q == n else "secondary", width="stretch"):
                            st.session_state.arena_qty = n
                            st.rerun()

                st.divider()
                st.caption(
                    f"Live status: **{arena_layout['stats']['availableZones']}** of "
                    f"**{arena_layout['stats']['totalZones']}** stands/zones currently open."
                )
                al, ar = st.columns([1.2, 2.2], gap="small")
                with al:
                    if st.button("← Venues", width="stretch"):
                        _go("event_sessions")
                with ar:
                    if st.button(f"Choose Stand / Zone ({cur_q}) →", type="primary", width="stretch"):
                        st.session_state.arena_qty_confirmed_sig = layout_sig
                        st.session_state.selected_zone_id = None
                        st.session_state.selected_arena_seats = []
                        st.session_state.active_arena_seat = ""
                        st.session_state.arena_sync_version += 1
                        st.rerun()
        st.stop()

    # Top Studio Header
    t1, t2, t3, t4 = st.columns([1.2, 4.0, 1.5, 1.3])
    with t1:
        if st.button("Venues", icon=":material/arrow_back:", width="stretch"):
            _go("event_sessions")
    with t2:
        st.markdown(
            f"""
<div class="studio-info-bar">
<strong style="color:#fff;">{ev['title']}</strong>
<span style="color:#94a3b8;">{sess['venueName']} · <strong style="color:#bae6fd;">{sess['dispDate']} {sess['dispTime']}</strong></span>
<span class="studio-chip">{arena_layout['stats']['availableZones']}/{arena_layout['stats']['totalZones']} zones open</span>
</div>
""",
            unsafe_allow_html=True,
        )
    with t3:
        if st.button(f"{st.session_state.arena_qty} Ticket{'s' if st.session_state.arena_qty > 1 else ''} (Change)", icon=":material/confirmation_number:", width="stretch"):
            st.session_state.arena_qty_confirmed_sig = None
            st.session_state.selected_zone_id = None
            st.session_state.selected_arena_seats = []
            st.session_state.active_arena_seat = ""
            st.session_state.arena_sync_version += 1
            st.rerun()
    with t4:
        if st.button("Clear Stand", icon=":material/backspace:", width="stretch"):
            st.session_state.selected_zone_id = None
            st.session_state.selected_arena_seats = []
            st.session_state.active_arena_seat = ""
            st.session_state.arena_sync_version += 1
            st.rerun()

    banner_uri = cached_banner_uri(ev.get("bannerUrl") or "")
    arena_comp_key = f"pov_arena_{layout_sig}"

    def _apply_arena_sel(sel):
        if not isinstance(sel, dict):
            return
        if sel.get("syncVersion") != st.session_state.arena_sync_version:
            return
        zid = sel.get("selectedZoneId")
        if zid:
            st.session_state.selected_zone_id = zid
            seats_list = sel.get("selectedSeats")
            if isinstance(seats_list, list):
                st.session_state.selected_arena_seats = [str(s) for s in seats_list]
            active_lbl = sel.get("activeSeatLabel")
            st.session_state.active_arena_seat = str(active_lbl) if active_lbl else ""

    def _on_arena_change():
        raw = st.session_state.get(arena_comp_key)
        _apply_arena_sel(raw.get("selection") if isinstance(raw, dict) else None)

    m_col, s_col = st.columns([3.3, 1.25], gap="medium")
    with m_col:
        arena_res = render_pov_arena(
            key=arena_comp_key,
            layout=arena_layout,
            event={
                "title": ev["title"],
                "trailerId": ev.get("trailerId", ""),
            },
            banner_data_uri=banner_uri,
            selected_zone_id=st.session_state.selected_zone_id,
            layout_signature=layout_sig,
            qty=int(st.session_state.arena_qty),
            python_sync_version=st.session_state.arena_sync_version,
            on_selection_change=_on_arena_change,
        )

    _apply_arena_sel(arena_res.get("selection") if arena_res else None)

    zones_by_id = {z["zoneId"]: z for z in arena_layout.get("zones", [])}
    sel_zone = zones_by_id.get(st.session_state.selected_zone_id)

    with s_col:
        qty = int(st.session_state.arena_qty)
        chosen_seats = list(st.session_state.selected_arena_seats or [])
        active_seat = st.session_state.active_arena_seat or (chosen_seats[0] if chosen_seats else "")
        has_seat_rows = bool(sel_zone and sel_zone.get("seatRows"))
        count_label = f"{len(chosen_seats)}/{qty}" if has_seat_rows else f"{qty}x"
        st.markdown(f"### Stand POV & Booking ({count_label})")
        if not sel_zone:
            st.info("Click any green stand/zone on the aerial map or list to inspect its 3D POV and pick individual seats.")
        else:
            pov = sel_zone.get("pov", {})
            sub_txt = f"Active: {active_seat}" if active_seat else f"Tier {pov.get('tierLevel', 1)} Zone"
            if chosen_seats:
                sub_txt = f"Active: {active_seat} · Chosen: {', '.join(chosen_seats)}"
            _render_pov_card(
                title=f"{svg_icon('stadium', 16, '#6ee7b7')} {sel_zone['name']}",
                subtitle=sub_txt,
                pov=pov,
                metrics=[
                    ("Distance", f"{pov.get('distanceM', 0)} m"),
                    ("View Angle", f"{pov.get('elevAngleDeg', 0)}°"),
                    ("Deck Tier", f"Tier {pov.get('tierLevel', 1)}"),
                    ("Pass Rate", f"₹{int(float(sel_zone['price']))}"),
                ],
            )
            if has_seat_rows and not chosen_seats:
                st.caption("Tip: Click any green 3D chair or row pill inside the stand to switch exact seat POV.")
            elif sel_zone.get("liveSeatsPreview"):
                st.caption(f"Live open seats: `{sel_zone['liveSeatsPreview']}`")

            effective_qty = len(chosen_seats) if chosen_seats else qty
            base_total = round(float(sel_zone["price"]) * effective_qty, 2)
            conv_fee = round(base_total * 0.10, 2)
            gst = round(conv_fee * 0.18, 2)
            grand_total = round(base_total + conv_fee + gst, 2)

            summary_item_lbl = (
                f"{sel_zone['name']} ({', '.join(chosen_seats)})"
                if chosen_seats
                else f"{sel_zone['name']} × {effective_qty}"
            )
            st.markdown(
                f"""
<div class="summary-card">
<div class="summary-row"><span><strong>{summary_item_lbl}</strong></span><span>₹{base_total:.2f}</span></div>
<div class="summary-row"><span>Booking Fee</span><span>₹{conv_fee:.2f}</span></div>
<div class="summary-row"><span>GST (18%)</span><span>₹{gst:.2f}</span></div>
<div class="summary-total"><span>Total Payable</span><span>₹{grand_total:.2f}</span></div>
</div>
""",
                unsafe_allow_html=True,
            )
            st.write("")
            if st.button("Confirm POV Booking Pass →", type="primary", width="stretch", key="arena_confirm_btn"):
                booking_id = f"POV-{uuid.uuid4().hex[:8].upper()}"
                if chosen_seats:
                    seat_objs = [
                        {
                            "label": f"{sel_zone['name']} · {s_lbl}",
                            "pov": pov,
                            "price": sel_zone["price"],
                            "areaName": sel_zone["name"],
                        }
                        for s_lbl in chosen_seats
                    ]
                else:
                    seat_objs = [
                        {"label": f"{sel_zone['name']} #{i+1}", "pov": pov, "price": sel_zone["price"], "areaName": sel_zone["name"]}
                        for i in range(effective_qty)
                    ]
                conf_data = {
                    "bookingId": booking_id,
                    "returnPage": "arena_pov",
                    "movie": {"title": ev["title"], "eventCode": ev["eventCode"]},
                    "venue": {"venueName": sess["venueName"], "venueCode": sess["venueCode"]},
                    "showtime": {"sessionId": sess["sessionId"], "showTime": sess["dispTime"]},
                    "dateCode": sess["dispDate"],
                    "formatLabel": ev_cat.upper(),
                    "language": ", ".join(ev.get("genres") or ["LIVE"])[:30],
                    "seats": seat_objs,
                    "baseTotal": base_total,
                    "convFee": conv_fee,
                    "gst": gst,
                    "grandTotal": grand_total,
                    "bookedAt": dt.datetime.now().strftime("%d %b %Y, %I:%M %p"),
                    "savedToDb": False,
                }
                if not st.session_state.customer:
                    st.session_state.post_login_page = "arena_pov"
                    st.session_state.auth_notice = "Please sign in or create an account to confirm and save your booking pass."
                    _go("auth")
                else:
                    try:
                        save_booking(
                            customer_id=st.session_state.customer["id"],
                            booking=conf_data,
                            city_name=sess.get("city") or st.session_state.city_name,
                        )
                        conf_data["savedToDb"] = True
                        conf_data["customer"] = st.session_state.customer
                    except DatabaseError as exc:
                        st.error(f"Could not save booking: {exc}")
                        st.stop()
                    st.session_state.booking_confirmation = conf_data
                    _go("ticket")

            st.link_button("Complete Official Booking ↗", ev.get("detailUrl") or ev.get("bmsUrl", "#"), width="stretch")


# ===========================================================================
# PAGE 4: POV E-TICKET PASS
# ===========================================================================
elif st.session_state.page == "ticket":
    conf = st.session_state.booking_confirmation
    if not conf:
        _go("movies")

    cust_info = conf.get("customer") or st.session_state.customer
    cust_line = (
        f" · Booked by {cust_info['full_name']} ({cust_info['email']})"
        if conf.get("savedToDb") and cust_info
        else ""
    )
    st.success(f"POV Reservation Pass Generated!{cust_line}")

    c1, c2 = st.columns([2.2, 1.2], gap="large")
    seat_labels = ", ".join(s["label"] for s in conf["seats"])
    avg_pov = round(sum(s["pov"]["score"] for s in conf["seats"]) / max(len(conf["seats"]), 1))

    cust_block = (
        f'<div><div style="font-size:11px;color:#7e849c;">CUSTOMER</div><div style="font-size:14px;font-weight:700;">{cust_info["full_name"]} · {cust_info["phone"]}</div></div>'
        if cust_info
        else ""
    )

    logo_ticket_badge = (
        f'<img src="{cached_asset_uri("pov_logo_mark.png")}" alt="POV" style="width:28px;height:28px;border-radius:7px;object-fit:cover;border:1px solid rgba(56,189,248,0.4);" />'
        if cached_asset_uri("pov_logo_mark.png")
        else svg_icon("spark", 12, "#fde68a")
    )
    with c1:
        st.markdown(
            f"""
<div class="ticket-pass">
<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
<span style="display:inline-flex;align-items:center;gap:8px;font-size:11.5px;font-weight:800;letter-spacing:1.3px;padding:4px 12px 4px 6px;border-radius:999px;background:linear-gradient(135deg,#0f172a,#312e81);border:1px solid rgba(56,189,248,0.4);color:#e0f2fe;">{logo_ticket_badge} POV · RESERVATION PASS</span>
<span style="font-size:12px;font-weight:700;color:#67e8f9;">{conf['bookingId']}</span>
</div>
<h2 style="margin:6px 0 4px;color:#fff;font-weight:800;">{conf['movie']['title']}</h2>
<div style="color:#c4b5fd;font-size:13.5px;margin-bottom:18px;">{conf['language']} · {conf['formatLabel']} · {conf['venue']['venueName']}</div>
<div style="display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:18px;">
<div class="pov-metric-tile"><div class="pov-metric-lbl">SHOWTIME</div><div class="pov-metric-val">{conf['showtime']['showTime']} ({conf['dateCode']})</div></div>
<div class="pov-metric-tile"><div class="pov-metric-lbl">BOOKING ID</div><div class="pov-metric-val">{conf['bookingId']}</div></div>
<div class="pov-metric-tile"><div class="pov-metric-lbl">SEATS / PASSES</div><div style="font-size:15px;font-weight:800;color:#34d399;">{seat_labels}</div></div>
<div class="pov-metric-tile"><div class="pov-metric-lbl">AVG POV OPTICAL SCORE</div><div style="font-size:15px;font-weight:800;color:#38bdf8;">{avg_pov} / 100</div></div>
{cust_block}
</div>
<div style="border-top:1.5px dashed rgba(167,139,250,0.35);padding-top:14px;display:flex;justify-content:space-between;font-size:16px;font-weight:800;color:#fff;">
<span>Total Amount (incl. fees &amp; GST)</span>
<span style="color:#fde68a;">₹{conf['grandTotal']:.2f}</span>
</div>
</div>
""",
            unsafe_allow_html=True,
        )

        st.write("")
        b1, b2 = st.columns(2)
        with b1:
            if st.button("← Adjust Seats in 3D POV", width="stretch"):
                _go(conf.get("returnPage", "seat_pov"))
        with b2:
            if st.button("Book Another", type="primary", width="stretch"):
                _go("movies")

    with c2:
        qr_payload = (
            f"POV|{conf['bookingId']}|{conf['movie']['title']}|"
            f"{conf['venue']['venueCode']}|{conf['showtime']['sessionId']}|{seat_labels}"
        )
        qr_png = _make_qr_png(qr_payload)
        st.image(qr_png, caption=f"Pass ID: {conf['bookingId']}", width=240)
        st.download_button(
            "Download QR Pass (PNG)",
            data=qr_png,
            file_name=f"{conf['bookingId']}.png",
            mime="image/png",
            width="stretch",
        )
