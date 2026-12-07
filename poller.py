#!/usr/bin/env python3
"""
Ticket-booking watcher (BookMyShow -> Telegram).

Config-driven: edit config.json to watch another movie/theatre.
Alerts only on the False -> True transition (state kept in state.json).
"""

import json
import os
import re
import sys
import time
import urllib.parse
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = Path(os.environ.get("CONFIG_PATH", ROOT / "config.json"))
STATE_PATH = Path(os.environ.get("STATE_PATH", ROOT / "state.json"))

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en-US;q=0.9,en;q=0.8",
}


def load_json(path, default=None):
    if not path.exists():
        return default
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)


def load_config():
    cfg = load_json(CONFIG_PATH, default={}) or {}

    env_map = {
        "TARGET_URL": "target_url",
        "THEATRE": "theatre",
        "MOVIE": "movie",
        "REQUESTED_DATE": "requested_date",
        "TELEGRAM_BOT_TOKEN": "telegram_bot_token",
        "TELEGRAM_CHAT_ID": "telegram_chat_id",
    }
    for env_key, cfg_key in env_map.items():
        if os.environ.get(env_key):
            cfg[cfg_key] = os.environ[env_key]

    if os.environ.get("HEADERS_JSON"):
        cfg["headers"] = json.loads(os.environ["HEADERS_JSON"])

    if cfg.get("url_template") and cfg.get("requested_date"):
        cfg["target_url"] = cfg["url_template"].format(date=cfg["requested_date"])

    detector = cfg.get("detector")
    required = ["telegram_bot_token", "telegram_chat_id"]

    if detector == "venue_any_date":
        required.append("url_template")
    else:
        required.append("target_url")

    if detector in ("bms_date", "venue_date"):
        required.append("requested_date")

    if detector not in ("bms_date", "venue_date", "venue_any_date"):
        required.append("theatre")

    if detector in ("venue_date", "venue_any_date"):
        if not (cfg.get("venue_code") or cfg.get("venue_codes")):
            sys.exit(f"{detector} requires 'venue_code' or 'venue_codes'")

    missing = [k for k in required if not cfg.get(k)]
    if missing:
        sys.exit(f"Missing required config: {', '.join(missing)}")
    return cfg


def send_telegram(token, chat_id, text):
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    resp = requests.post(
        url,
        json={"chat_id": chat_id, "text": text, "disable_web_page_preview": False},
        timeout=30,
    )
    resp.raise_for_status()


def fetch(cfg):
    """Fetch cfg['target_url'] via ScraperAPI (India IP) or PROXY_URL, else direct."""
    headers = dict(DEFAULT_HEADERS)
    headers.update(cfg.get("headers", {}))

    scraper_key = os.environ.get("SCRAPERAPI_KEY")
    if scraper_key:
        api_url = "https://api.scraperapi.com/?" + urllib.parse.urlencode(
            {"api_key": scraper_key, "country_code": "in", "url": cfg["target_url"]}
        )
        resp = requests.get(api_url, timeout=90)
        resp.raise_for_status()
        return resp.text

    proxy = os.environ.get("PROXY_URL")
    proxies = {"http": proxy, "https": proxy} if proxy else None
    resp = requests.get(
        cfg["target_url"], headers=headers, timeout=30, proxies=proxies
    )
    resp.raise_for_status()
    return resp.text


def is_available_bms_date(page_text, cfg):
    requested = cfg["requested_date"]
    floor = cfg.get("min_references", 10)
    tokens = re.findall(r"20\d{6}", page_text)
    if not tokens:
        return False
    counts = Counter(tokens)
    top_date, _ = counts.most_common(1)[0]
    return top_date == requested and counts.get(requested, 0) >= floor


def is_available_venue_date(page_text, cfg):
    date = cfg["requested_date"]
    codes = cfg.get("venue_codes") or [cfg["venue_code"]]
    return any("/{}/{}".format(code, date) in page_text for code in codes)


def generate_booking_dates(cfg):
    """
    Dates to check (India time). Starts at cfg['start_date'] (YYYYMMDD) when it
    is later than today, otherwise today. Covers 'days_ahead' consecutive days.
    """
    days = int(cfg.get("days_ahead", 1))
    if not 1 <= days <= 31:
        raise ValueError("days_ahead must be between 1 and 31")
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    start = today
    if cfg.get("start_date"):
        configured = datetime.strptime(str(cfg["start_date"]), "%Y%m%d").date()
        start = max(today, configured)
    return [(start + timedelta(days=i)).strftime("%Y%m%d") for i in range(days)]


VENUE_CARD = re.compile(r'"type"\s*:\s*"venue-card"')


def is_available_venue_any_date(page_text, cfg):
    """
    True when the movie's showtimes page contains a venue-card for the target
    venue that holds at least one showtime card.

    Real page structure (taken from a live page):
      {"type":"venue-card","additionalData":{"venueCode":"ALUC",...}, ...
         ... "showtime_card_viewed" ... "id":"ALUC"}, {"type":"venue-card", ...
    Cookie values, header links and favourite-venue entries are ignored
    because they are not inside a venue-card that contains showtime cards.
    """
    codes = cfg.get("venue_codes") or [cfg["venue_code"]]

    for code in codes:
        start = re.compile(
            r'"type"\s*:\s*"venue-card"\s*,\s*"additionalData"\s*:\s*\{\s*'
            r'"venueCode"\s*:\s*"' + re.escape(code) + r'"'
        )
        for m in start.finditer(page_text):
            nxt = VENUE_CARD.search(page_text, m.end())
            segment = page_text[m.end(): nxt.start() if nxt else len(page_text)]
            if "showtime_card_viewed" in segment:
                return True

    return False


def is_available_generic(page_text, cfg):
    haystack = re.sub(r"\s+", " ", page_text).lower()
    theatre = re.sub(r"\s+", " ", cfg["theatre"]).lower().strip()
    if theatre not in haystack:
        return False
    movie = cfg.get("movie")
    if movie and re.sub(r"\s+", " ", movie).lower().strip() not in haystack:
        return False
    open_signals = cfg.get(
        "open_signals",
        ["book tickets", "book now", '"showtimes"', "showtime", "select seats"],
    )
    closed_signals = cfg.get("closed_signals", ["notify me", "coming soon"])
    has_open = any(s.lower() in haystack for s in open_signals)
    only_closed = any(s.lower() in haystack for s in closed_signals) and not has_open
    return has_open and not only_closed


def is_available(page_text, cfg):
    detector = cfg.get("detector")
    if detector == "venue_any_date":
        return is_available_venue_any_date(page_text, cfg)
    if detector == "venue_date":
        return is_available_venue_date(page_text, cfg)
    if detector == "bms_date":
        return is_available_bms_date(page_text, cfg)
    return is_available_generic(page_text, cfg)


def build_message(cfg, matched_dates):
    detector = cfg.get("detector")
    venue = cfg.get("venue_label") or cfg.get("venue_code") or ""

    if detector == "venue_any_date":
        link = cfg["url_template"].format(date=matched_dates[0])
        return (
            "🎬 Tickets look OPEN!\n\n"
            f"{cfg.get('movie', 'Movie')}\n"
            f"Theatre: {venue}\n\n"
            f"Check and book:\n{link}"
        )

    if detector in ("bms_date", "venue_date"):
        rd = cfg["requested_date"]
        pretty = f"{rd[6:8]}-{rd[4:6]}-{rd[0:4]}"
        return (
            "🎬 Booking just OPENED!\n\n"
            f"{cfg.get('movie', 'Movie')}\n"
            f"Theatre: {venue}\n"
            f"Date: {pretty}\n\n"
            f"Book here: {cfg['target_url']}"
        )

    return (
        "🎬 Booking is OPEN!\n\n"
        f"{cfg.get('movie', 'Movie')}\n"
        f"Theatre: {cfg['theatre']}\n\n"
        f"Book here: {cfg['target_url']}"
    )


def main():
    cfg = load_config()
    state = load_json(STATE_PATH, default={"available": False}) or {"available": False}

    label = f"{cfg.get('movie', 'movie')} @ {cfg.get('venue_label') or cfg.get('theatre') or 'target'}"
    available = False
    matched_dates = []
    failed = 0

    if cfg.get("detector") == "venue_any_date":
        for date in generate_booking_dates(cfg):
            date_cfg = dict(cfg)
            date_cfg["target_url"] = cfg["url_template"].format(date=date)
            try:
                page = fetch(date_cfg)
            except requests.RequestException as exc:
                failed += 1
                print(f"Fetch failed for {date}: {type(exc).__name__}")
                continue
            if is_available(page, date_cfg):
                matched_dates.append(date)
                break  # one confirmed date is enough; saves requests

        if failed and not matched_dates:
            print("Incomplete scan; state not updated")
            return 1
        available = bool(matched_dates)
    else:
        try:
            page = fetch(cfg)
        except requests.RequestException as exc:
            print(f"[{label}] fetch failed: {type(exc).__name__}")
            return 1
        available = is_available(page, cfg)

    print(f"[{label}] available={available} (was {state.get('available')})")

    if available and not state.get("available"):
        send_telegram(
            cfg["telegram_bot_token"],
            cfg["telegram_chat_id"],
            build_message(cfg, matched_dates),
        )
        print(f"[{label}] notification sent")

    if available != state.get("available"):
        state["available"] = available
        state["checked_at"] = int(time.time())
        save_json(STATE_PATH, state)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
