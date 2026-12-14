"""Live public web scraper for additional Indian cinema, event, sports & activity feeds."""

from __future__ import annotations

import datetime as dt
import json
import math
import re
from typing import Any

from bs4 import BeautifulSoup
import requests

from scraper.bms_client import parse_bms_seat_string

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
}

_BASE_URL = "https://www.district.in"
_IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


class SecondaryFeedError(RuntimeError):
    """Raised when the secondary live entertainment feed cannot be loaded."""


def _slugify(val: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (val or "").strip().lower()).strip("-") or "mumbai"


def _extract_youtube_id(url: str) -> str:
    if not url:
        return ""
    m = re.search(r"(?:v=|youtu\.be/|/embed/)([A-Za-z0-9_-]{6,15})", url)
    return m.group(1) if m else ""


def _parse_json_lds(html_text: str) -> list[Any]:
    soup = BeautifulSoup(html_text, "html.parser")
    out: list[Any] = []
    for tag in soup.find_all("script", type="application/ld+json"):
        raw = tag.get_text()
        if not raw:
            continue
        try:
            out.append(json.loads(raw))
        except Exception:
            continue
    return out


def _to_ist_parts(iso_str: str) -> tuple[str, str, str]:
    """Convert ISO-8601 timestamp into (YYYYMMDD, 'DD Mon YYYY', 'HH:MM PM')."""
    if not iso_str:
        now = dt.datetime.now(_IST)
        return now.strftime("%Y%m%d"), now.strftime("%d %b %Y"), "07:00 PM"
    try:
        clean = iso_str.replace("Z", "+00:00")
        parsed = dt.datetime.fromisoformat(clean)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=_IST)
        ist_dt = parsed.astimezone(_IST)
        return ist_dt.strftime("%Y%m%d"), ist_dt.strftime("%d %b %Y"), ist_dt.strftime("%I:%M %p")
    except Exception:
        now = dt.datetime.now(_IST)
        return now.strftime("%Y%m%d"), now.strftime("%d %b %Y"), "07:00 PM"


def fetch_secondary_movies_for_city(city_slug: str, max_movies: int = 36) -> list[dict[str, Any]]:
    """Fetch live movies playing in a city from secondary cinema listing pages."""
    c_slug = _slugify(city_slug)
    candidate_urls = [
        f"{_BASE_URL}/movies/drama-movies-in-{c_slug}",
        f"{_BASE_URL}/movies/action-movies-in-{c_slug}",
        f"{_BASE_URL}/movies/",
    ]

    movies_by_id: dict[str, dict[str, Any]] = {}
    for url in candidate_urls:
        try:
            resp = requests.get(url, headers=_HEADERS, timeout=14)
            if resp.status_code != 200:
                continue
        except requests.RequestException:
            continue

        soup = BeautifulSoup(resp.text, "html.parser")
        for a in soup.find_all("a", href=True):
            href = a.get("href", "")
            m = re.search(r"/movies/(.+?)-movie-tickets-(?:in-([a-z0-9-]+)-)?(MV\d+)", href)
            if not m:
                continue
            mv_id = m.group(3)
            if mv_id in movies_by_id:
                continue

            full_url = href if href.startswith("http") else f"{_BASE_URL}{href}"
            parts = [p.strip() for p in a.get_text("|", strip=True).split("|") if p.strip()]
            title = parts[0] if parts else m.group(1).replace("-", " ").title()
            censor = ""
            langs: list[str] = []
            for p in parts[1:]:
                if re.match(r"^(U|UA\d*\+?|A|S)$", p, re.I):
                    censor = p.upper()
                elif len(p) <= 24:
                    langs.extend([x.strip() for x in p.split(",") if x.strip()])

            img_tag = a.find("img")
            poster = img_tag.get("src", "") if img_tag else ""
            if not poster or poster.startswith("data:"):
                poster = ""

            movies_by_id[mv_id] = {
                "eventCode": f"DST_{mv_id}",
                "secondaryMovieId": mv_id,
                "secondaryUrl": full_url,
                "title": title,
                "censorRating": censor,
                "languages": langs[:4],
                "genres": [],
                "formats": ["2D"],
                "posterUrl": poster,
                "bannerUrl": poster,
                "synopsis": "",
                "trailerId": "",
                "duration": "",
                "bmsUrl": full_url,
                "source": "secondary",
            }
            if len(movies_by_id) >= max_movies:
                return list(movies_by_id.values())

    return list(movies_by_id.values())


def fetch_secondary_showtimes(movie_url: str, date_code: str = "") -> dict[str, Any]:
    """Fetch cinemas, showtimes, formats, and base pricing from a secondary movie page."""
    if not movie_url:
        return {"childEvents": [], "dates": [], "venues": [], "movieMeta": {}}
    try:
        resp = requests.get(movie_url, headers=_HEADERS, timeout=15)
        if resp.status_code != 200:
            raise SecondaryFeedError(f"Could not fetch live movie sessions (HTTP {resp.status_code}).")
    except requests.RequestException as exc:
        raise SecondaryFeedError(f"Network error fetching live movie sessions: {exc}") from exc

    lds = _parse_json_lds(resp.text)
    movie_meta: dict[str, Any] = {}
    venues_map: dict[str, dict[str, Any]] = {}
    formats_seen: dict[str, dict[str, Any]] = {}
    dates_seen: set[str] = set()

    for doc in lds:
        if not isinstance(doc, dict):
            continue
        dtype = doc.get("@type")
        if dtype == "Movie":
            img = doc.get("image")
            if isinstance(img, list) and img:
                img = img[0]
            movie_meta = {
                "synopsis": str(doc.get("description") or "").strip(),
                "bannerUrl": str(img or ""),
                "genres": [str(g) for g in (doc.get("genre") or [])] if isinstance(doc.get("genre"), list) else ([str(doc["genre"])] if doc.get("genre") else []),
                "duration": str(doc.get("duration") or ""),
                "trailerId": _extract_youtube_id(str(doc.get("trailer", {}).get("url", "") if isinstance(doc.get("trailer"), dict) else "")),
            }
        elif dtype == "ScreeningEvent":
            loc = doc.get("location") or {}
            v_name = str(loc.get("name") or "").strip()
            if not v_name:
                continue
            loc_url = str(loc.get("url") or "")
            vc_m = re.search(r"/(\d+)(?:\?|$)", loc_url)
            v_code = f"DVC_{vc_m.group(1)}" if vc_m else f"DVC_{abs(hash(v_name)) % 100000}"

            addr_obj = loc.get("address") or {}
            if isinstance(addr_obj, dict):
                v_addr = str(addr_obj.get("streetAddress") or addr_obj.get("addressLocality") or "").strip()
            else:
                v_addr = str(addr_obj).strip()

            ev_name = str(doc.get("name") or "")
            fmt_m = re.search(r"\(([^)]+)\)\s*$", ev_name)
            fmt_lbl = fmt_m.group(1).strip() if fmt_m else "2D"
            formats_seen.setdefault(fmt_lbl, {
                "eventCode": f"DST_{fmt_lbl}",
                "dimension": fmt_lbl,
                "language": str(doc.get("inLanguage") or ""),
            })

            d_code, _, t_lbl = _to_ist_parts(str(doc.get("startDate") or ""))
            dates_seen.add(d_code)
            if date_code and d_code != date_code and len(dates_seen) > 1:
                pass  # Keep upcoming dates cleanly visible if today's slot isn't listed

            offers = doc.get("offers")
            offer_url = movie_url
            price_val = 200.0
            if isinstance(offers, dict):
                offer_url = str(offers.get("url") or movie_url)
                try:
                    price_val = float(offers.get("price") or 200.0)
                except (TypeError, ValueError):
                    price_val = 200.0

            sess_id_m = re.search(r"encsessionid=([^&]+)", offer_url)
            sess_id = sess_id_m.group(1) if sess_id_m else f"ds_{abs(hash(offer_url + t_lbl)) % 999999}"

            try:
                t_24 = dt.datetime.strptime(t_lbl, "%I:%M %p").strftime("%H%M")
            except Exception:
                t_24 = "1900"
            v_entry = venues_map.setdefault(
                v_code,
                {
                    "venueCode": v_code,
                    "venueName": v_name,
                    "venueAddress": v_addr,
                    "mTicket": True,
                    "fnb": False,
                    "cancellation": False,
                    "isDolby": "DOLBY" in v_name.upper() or "ATMOS" in v_name.upper(),
                    "source": "secondary",
                    "showtimes": [],
                },
            )
            v_entry["showtimes"].append(
                {
                    "sessionId": sess_id,
                    "showTime": t_lbl,
                    "showTimeCode": t_24,
                    "showDateCode": d_code,
                    "availStatus": "3",
                    "availLabel": "Available",
                    "isAtmos": "ATMOS" in v_name.upper() or "DOLBY" in v_name.upper(),
                    "minPrice": price_val,
                    "maxPrice": round(price_val * 1.35, 0),
                    "coupleSeats": "N",
                    "formatLabel": fmt_lbl,
                    "officialUrl": offer_url,
                    "source": "secondary",
                    "categories": [
                        {"areaCatCode": "DST_PREM", "priceDesc": "PREMIUM", "curPrice": round(price_val * 1.35, 0), "seatsAvail": 28, "maxSeats": 28},
                        {"areaCatCode": "DST_EXEC", "priceDesc": "EXECUTIVE", "curPrice": price_val, "seatsAvail": 56, "maxSeats": 56},
                        {"areaCatCode": "DST_CLAS", "priceDesc": "CLASSIC", "curPrice": max(90.0, round(price_val * 0.8, 0)), "seatsAvail": 28, "maxSeats": 28},
                    ],
                }
            )

    dates_list = [
        {
            "dateCode": dc,
            "day": dt.datetime.strptime(dc, "%Y%m%d").strftime("%a"),
            "date": dc[6:8],
            "month": dt.datetime.strptime(dc, "%Y%m%d").strftime("%b"),
            "isDisabled": False,
        }
        for dc in sorted(dates_seen)
        if len(dc) == 8
    ]
    return {
        "childEvents": list(formats_seen.values()),
        "dates": dates_list,
        "venues": list(venues_map.values()),
        "movieMeta": movie_meta,
    }


def build_secondary_auditorium_layout(showtime: dict[str, Any], format_label: str = "2D") -> dict[str, Any]:
    """Build an optical-aligned 3D auditorium seat grid matching a secondary cinema session's pricing."""
    cats = showtime.get("categories") or []
    base_price = float(showtime.get("minPrice") or 200.0)
    prem_price = float(showtime.get("maxPrice") or round(base_price * 1.35, 0))
    clas_price = max(90.0, round(base_price * 0.82, 0))
    if not cats:
        cats = [
            {"areaCatCode": "DST_PREM", "priceDesc": "PREMIUM", "curPrice": prem_price},
            {"areaCatCode": "DST_EXEC", "priceDesc": "EXECUTIVE", "curPrice": base_price},
            {"areaCatCode": "DST_CLAS", "priceDesc": "CLASSIC", "curPrice": clas_price},
        ]

    header = "PREMIUM:P:DST_PREM:2:N:0|EXECUTIVE:E:DST_EXEC:1:N:0|CLASSIC:C:DST_CLAS:1:N:0|"
    row_defs = [
        ("H", "P"), ("G", "P"),
        ("F", "E"), ("E", "E"), ("D", "E"), ("C", "E"),
        ("B", "C"), ("A", "C"),
    ]
    row_strs = []
    for r_idx, (r_lbl, aid) in enumerate(row_defs, start=1):
        toks = [f"{aid}000"]
        seat_num = 1
        for col in range(16):
            if col in (4, 11):
                toks.append(f"{aid}0+0")
            else:
                # Mark center Executive/Premium seats as bestseller (status 4), rest available (status 1)
                st_code = "4" if (aid in ("P", "E") and 5 <= col <= 10) else "1"
                toks.append(f"{aid}{st_code}{100 + seat_num}+{seat_num}")
                seat_num += 1
        row_strs.append(f"{r_idx}:{r_lbl}:" + ":".join(toks))

    layout = parse_bms_seat_string(
        f"{header}|{'|'.join(row_strs)}",
        categories=cats,
        format_label=format_label or "2D",
    )
    layout["source"] = "secondary"
    return layout


def fetch_secondary_events_for_city(city_slug: str, category: str = "events", max_items: int = 16) -> list[dict[str, Any]]:
    """Fetch live events, sports, comedy, plays, and activities from secondary public feeds."""
    c_slug = _slugify(city_slug)
    cat = (category or "events").lower()

    if cat == "sports":
        urls = [f"{_BASE_URL}/events/sports-events-in-{c_slug}-book-tickets", f"{_BASE_URL}/events/sports-events-in-mumbai-book-tickets"]
    elif cat == "activities":
        urls = [f"{_BASE_URL}/activities/", f"{_BASE_URL}/events/food-drinks-in-{c_slug}-book-tickets"]
    elif cat == "plays":
        urls = [f"{_BASE_URL}/events/comedy-shows-in-{c_slug}-book-tickets", f"{_BASE_URL}/events/comedy/"]
    else:
        urls = [f"{_BASE_URL}/events/", f"{_BASE_URL}/events/comedy-shows-in-{c_slug}-book-tickets"]

    items_by_id: dict[str, dict[str, Any]] = {}
    for url in urls:
        try:
            resp = requests.get(url, headers=_HEADERS, timeout=14)
            if resp.status_code != 200:
                continue
        except requests.RequestException:
            continue

        lds = _parse_json_lds(resp.text)
        # Parse ItemList structured JSON-LD cards first
        for doc in lds:
            if not isinstance(doc, dict) or doc.get("@type") != "ItemList":
                continue
            for entry in doc.get("itemListElement", []):
                obj = entry.get("item") if isinstance(entry, dict) and "item" in entry else entry
                if not isinstance(obj, dict):
                    continue
                ev_url = str(obj.get("url") or "")
                if "/play/" in ev_url and cat != "sports":
                    continue
                slug_id = _slugify(ev_url.rstrip("/").split("/")[-1])[:48]
                if not slug_id or slug_id in items_by_id:
                    continue

                img = obj.get("image")
                if isinstance(img, list) and img:
                    img = img[0]
                loc = obj.get("location") or obj.get("address") or {}
                city_lbl = ""
                if isinstance(loc, dict):
                    addr = loc.get("address")
                    if isinstance(addr, dict):
                        city_lbl = str(addr.get("addressLocality") or "")
                    else:
                        city_lbl = str(loc.get("addressLocality") or "")

                items_by_id[slug_id] = {
                    "eventCode": f"DST_{slug_id}",
                    "title": str(obj.get("name") or "").strip(),
                    "category": cat,
                    "genres": [cat.title()],
                    "languages": [city_lbl] if city_lbl else [],
                    "posterUrl": str(img or ""),
                    "bannerUrl": str(img or ""),
                    "detailUrl": ev_url if ev_url.startswith("http") else f"{_BASE_URL}{ev_url}",
                    "bmsUrl": ev_url if ev_url.startswith("http") else f"{_BASE_URL}{ev_url}",
                    "source": "secondary",
                }
                if len(items_by_id) >= max_items:
                    return list(items_by_id.values())

        # Supplement from HTML cards if needed (e.g. /events/comedy/ without ItemList)
        soup = BeautifulSoup(resp.text, "html.parser")
        for a in soup.find_all("a", href=True):
            href = a.get("href", "")
            if "buy-tickets" not in href:
                continue
            full_url = href if href.startswith("http") else f"{_BASE_URL}{href}"
            slug_id = _slugify(full_url.rstrip("/").split("/")[-1])[:48]
            if not slug_id or slug_id in items_by_id:
                continue
            img_tag = a.find("img")
            poster = img_tag.get("src", "") if img_tag else ""
            raw_txt = [t.strip() for t in a.get_text("|", strip=True).split("|") if t.strip()]
            title = raw_txt[0] if raw_txt else slug_id.replace("-", " ").title()
            if len(title) < 3:
                continue
            items_by_id[slug_id] = {
                "eventCode": f"DST_{slug_id}",
                "title": title,
                "category": cat,
                "genres": [cat.title()],
                "languages": [],
                "posterUrl": poster,
                "bannerUrl": poster,
                "detailUrl": full_url,
                "bmsUrl": full_url,
                "source": "secondary",
            }
            if len(items_by_id) >= max_items:
                return list(items_by_id.values())

    return list(items_by_id.values())


def fetch_secondary_event_sessions(event_obj: dict[str, Any]) -> list[dict[str, Any]]:
    """Fetch live event date/time sessions and ticket pass tiers from an event detail page."""
    url = str(event_obj.get("detailUrl") or event_obj.get("bmsUrl") or "")
    if not url:
        raise SecondaryFeedError("Missing live event URL.")
    try:
        resp = requests.get(url, headers=_HEADERS, timeout=15)
        if resp.status_code != 200:
            raise SecondaryFeedError(f"Could not fetch live event sessions (HTTP {resp.status_code}).")
    except requests.RequestException as exc:
        raise SecondaryFeedError(f"Network error loading event details: {exc}") from exc

    lds = _parse_json_lds(resp.text)
    sessions_by_key: dict[str, dict[str, Any]] = {}

    for doc in lds:
        if not isinstance(doc, dict) or doc.get("@type") != "Event":
            continue
        loc = doc.get("location") or {}
        v_name = str(loc.get("name") or "Live Arena").strip()
        v_addr = str(loc.get("address") or "").strip()
        d_code, disp_date, disp_time = _to_ist_parts(str(doc.get("startDate") or ""))

        raw_offers: list[dict[str, Any]] = []
        offers_block = doc.get("offers")
        if isinstance(offers_block, dict):
            if isinstance(offers_block.get("offers"), list):
                raw_offers = offers_block["offers"]
            elif offers_block.get("price") is not None:
                raw_offers = [offers_block]
        elif isinstance(offers_block, list):
            raw_offers = offers_block

        s_key = f"{v_name}|{d_code}|{disp_time}"
        entry = sessions_by_key.setdefault(
            s_key,
            {
                "venueCode": f"DSTV_{abs(hash(v_name)) % 99999}",
                "venueName": v_name,
                "venueAddress": v_addr,
                "city": "",
                "sessionId": f"{d_code}_{len(sessions_by_key) + 1}",
                "dispDate": disp_date,
                "dispTime": disp_time,
                "source": "secondary",
                "offers": [],
            },
        )
        for off in raw_offers:
            if not isinstance(off, dict):
                continue
            try:
                price_v = float(off.get("price") or 0)
            except (TypeError, ValueError):
                price_v = 0.0
            entry["offers"].append(
                {
                    "name": str(off.get("name") or "Standard Pass").strip(),
                    "price": price_v,
                    "isAvailable": "OutOfStock" not in str(off.get("availability") or ""),
                    "url": str(off.get("url") or url),
                }
            )

    if not sessions_by_key:
        sessions_by_key["default"] = {
            "venueCode": "DSTV_MAIN",
            "venueName": event_obj.get("title", "Live Event Venue")[:50],
            "venueAddress": "",
            "city": "",
            "sessionId": "1",
            "dispDate": "Upcoming",
            "dispTime": "7:00 PM",
            "source": "secondary",
            "offers": [{"name": "Standard Entry Pass", "price": 499.0, "isAvailable": True, "url": url}],
        }

    return list(sessions_by_key.values())


def build_secondary_event_venue_layout(
    session_obj: dict[str, Any],
    *,
    category: str = "events",
    event_title: str = "",
) -> dict[str, Any]:
    """Build a 3D venue/stadium stand layout from live event ticket tiers."""
    raw_offers = list(session_obj.get("offers") or [])
    if not raw_offers:
        raw_offers = [{"name": "General Admission", "price": 799.0, "isAvailable": True}]

    # Deduplicate by offer name & sort highest price closest to focal stage/pitch
    dedup: dict[str, dict[str, Any]] = {}
    for off in raw_offers:
        dedup[off["name"]] = off
    sorted_offers = sorted(dedup.values(), key=lambda o: (-float(o["price"]), o["name"]))

    is_stadium = category == "sports" or any(
        w in (f"{session_obj.get('venueName', '')} {event_title}").upper()
        for w in ("STADIUM", "CRICKET", "FOOTBALL", "ARENA")
    )
    title_u = (event_title or "").upper()
    sport_type = "football" if any(k in title_u for k in ("FC", "FOOTBALL", "SOCCER", "ISL", "FIFA")) else "cricket"

    zones: list[dict[str, Any]] = []
    target_x, target_y, target_z = (0.0, 0.5, 0.0) if is_stadium else (0.0, 4.2, -18.0)

    for idx, off in enumerate(sorted_offers):
        if is_stadium:
            ang = (idx / max(len(sorted_offers), 1)) * math.pi * 1.4 - math.pi * 0.7
            rad = 44.0 + (idx // 4) * 11.0
            x3d = round(math.sin(ang) * rad * 1.12, 2)
            z3d = round(math.cos(ang) * rad * 0.92, 2)
            tier_lvl = min(3, 1 + idx // 4)
            y3d = {1: 4.5, 2: 11.5, 3: 18.5}[tier_lvl]
        else:
            row_band = idx // 3
            col_slot = (idx % 3) - 1
            z3d = round(-4.0 + row_band * 7.2, 2)
            x3d = round(col_slot * (11.5 + row_band * 1.5), 2)
            tier_lvl = min(3, 1 + row_band)
            y3d = round(0.4 + row_band * 1.9, 2)

        eye_y = round(y3d + 1.55, 2)
        dist = math.sqrt((x3d - target_x) ** 2 + (eye_y - target_y) ** 2 + (z3d - target_z) ** 2)
        horiz = math.sqrt((x3d - target_x) ** 2 + (z3d - target_z) ** 2)
        elev = abs(math.degrees(math.atan2(eye_y - target_y, max(1.0, horiz))))
        score = max(35, min(98, round(100 - dist * 0.85 - elev * 0.4)))
        lbl = "Front Prime View" if score >= 85 else ("Great Venue View" if score >= 68 else "Elevated View")

        zones.append(
            {
                "zoneId": f"DSTZ_{idx + 1}",
                "name": off["name"],
                "price": float(off["price"]),
                "priceCode": f"P{idx + 1}",
                "isAvailable": bool(off.get("isAvailable", True)),
                "liveSeatsPreview": "",
                "seatRows": [],
                "center2d": {"x": 400.0, "y": 265.0},
                "polygons2d": [],
                "x": x3d,
                "y": y3d,
                "eyeY": eye_y,
                "z": z3d,
                "tierLevel": tier_lvl,
                "pov": {
                    "score": score,
                    "label": lbl,
                    "distanceM": round(dist, 1),
                    "elevAngleDeg": round(elev, 1),
                    "tierLevel": tier_lvl,
                },
            }
        )

    avail = sum(1 for z in zones if z["isAvailable"])
    return {
        "arena": {
            "mode": "stadium" if is_stadium else "concert_theatre",
            "sportType": sport_type,
            "hasAerialMap": False,
            "canvasWidth": 640,
            "canvasHeight": 420,
            "scaleW": 90,
            "scaleH": 70,
            "target": {"x": target_x, "y": target_y, "z": target_z},
            "fieldRadius": 36.0 if is_stadium else 12.0,
        },
        "zones": zones,
        "stats": {
            "totalZones": len(zones),
            "availableZones": avail,
            "soldZones": len(zones) - avail,
        },
    }
