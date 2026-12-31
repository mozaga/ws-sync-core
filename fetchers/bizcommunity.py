"""
Bizcommunity South Africa Jobs Fetcher (bizcommunity.com).
South Africa's premier niche job board for Marketing, Brand, Strategic Communications,
Digital, Media, PR, Retail, and Corporate Operations.

Uses Bizcommunity's native Gauteng filter (pi=510) + Remote South Africa search (bjs=remote)
and enriches fresh matching candidates with their full Schema.org JobPosting JSON-LD description.
"""

import re
import json
import html
import time
import logging
from datetime import datetime
from fetchers.base import make_request
from database import generate_job_hash, is_job_seen
from config import (
    TARGET_ROLE_PATTERNS,
    QUALIFICATION_TITLE_ANCHORS,
    PROFESSIONAL_ROLE_NOUNS,
    DISQUALIFIED_ROLE_PATTERNS,
    SALES_DISQUALIFIERS,
)

logger = logging.getLogger(__name__)

BIZ_BASE_URL = "https://www.bizcommunity.com"
BIZ_FEEDS = [
    # Native Gauteng filter (pi=510) - 80 freshest Gauteng jobs per page
    ("https://www.bizcommunity.com/JobsOffered.aspx?l=196&c=1&pi=510", True, False),
    # Remote South Africa keyword feed
    ("https://www.bizcommunity.com/JobsOffered.aspx?l=196&c=1&bjs=remote", False, True),
]

_TARGET_COMPILED = [re.compile(p, re.IGNORECASE) for p in TARGET_ROLE_PATTERNS]
_ANCHOR_COMPILED = [re.compile(p, re.IGNORECASE) for p in QUALIFICATION_TITLE_ANCHORS]
_PROF_COMPILED = [re.compile(p, re.IGNORECASE) for p in PROFESSIONAL_ROLE_NOUNS]
_DISQ_COMPILED = [re.compile(p, re.IGNORECASE) for p in DISQUALIFIED_ROLE_PATTERNS + SALES_DISQUALIFIERS]
MAX_AGE_SECONDS = 48.0 * 3600.0


def _clean_text(raw: str) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _parse_biz_time(time_str: str) -> tuple:
    """
    Parses Bizcommunity JB_time labels into (epoch_seconds, is_coarse_date).
    Examples: '3 hours', '45 minutes', '1 day', '2 days', 'Today', '23 Dec 2026'.
    """
    now = time.time()
    if not time_str:
        return now - 1800.0, True

    t = _clean_text(time_str).replace("\xa0", " ").strip().lower()
    if not t or "just now" in t or "today" in t:
        return now - 1800.0, True
    if "yesterday" in t:
        return now - (24.0 * 3600.0), True

    m = re.search(r"(\d+)\s*(minute|min|hour|hr|day|week|month)", t)
    if m:
        val = float(m.group(1))
        unit = m.group(2)
        if unit.startswith("min"):
            return now - (val * 60.0), False
        if unit.startswith("h"):
            return now - (val * 3600.0), False
        if unit.startswith("d"):
            # Keep "2 days" safely within the 48h cap
            if val == 2.0:
                return now - (44.0 * 3600.0), True
            return now - (val * 86400.0), True
        if unit.startswith("w"):
            return now - (val * 7.0 * 86400.0), True
        if unit.startswith("m"):
            return now - (val * 30.0 * 86400.0), True

    # Absolute date like '23 Dec 2026' or '30 Dec 2026'
    for fmt in ("%d %b %Y", "%d %B %Y", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(t.title(), fmt)
            now_dt = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            days_diff = (now_dt - dt).days
            if days_diff <= 0:
                return now - 1800.0, True
            if days_diff == 2:
                return now - (44.0 * 3600.0), True
            return now - (days_diff * 86400.0), True
        except ValueError:
            continue

    return now - (7.0 * 86400.0), True


def _title_looks_relevant(title: str) -> bool:
    tl = (title or "").lower()
    if any(p.search(tl) for p in _DISQ_COMPILED):
        return False
    if any(p.search(tl) for p in _TARGET_COMPILED):
        return True
    # Also enrich non-standard professional titles so matcher.py can run Qualification Rescue on full JD
    return any(p.search(tl) for p in _PROF_COMPILED) and any(p.search(tl) for p in _ANCHOR_COMPILED)


def _fetch_biz_detail_description(url: str) -> str:
    """Fetches full job description from Bizcommunity's Schema.org JobPosting JSON-LD."""
    body = make_request(url, timeout=8)
    if not body:
        return ""
    for m in re.finditer(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', body, re.DOTALL | re.IGNORECASE):
        raw_json = m.group(1).strip()
        if "JobPosting" not in raw_json:
            continue
        try:
            data = json.loads(raw_json)
            if isinstance(data, list):
                data = next((d for d in data if isinstance(d, dict) and d.get("@type") == "JobPosting"), {})
            if isinstance(data, dict) and data.get("description"):
                return _clean_text(data.get("description", ""))
        except Exception:
            # Fallback regex extraction if JSON contains raw control chars
            dm = re.search(r'"description"\s*:\s*"(.*?)"\s*,\s*"', raw_json, re.DOTALL)
            if dm:
                return _clean_text(dm.group(1).replace("\\r\\n", " ").replace("\\n", " "))
    return ""


def fetch_bizcommunity_jobs() -> list:
    """
    Fetches fresh Gauteng and Remote South Africa jobs from Bizcommunity.
    """
    jobs = []
    seen_urls = set()
    detail_fetches = 0
    max_detail_fetches = 18
    now = time.time()

    for feed_url, is_gauteng_feed, is_remote_feed in BIZ_FEEDS:
        page_html = make_request(feed_url, timeout=12)
        if not page_html:
            continue

        cards = re.split(r'<div\s+class=["\']JB_i\b[^"\']*["\'][^>]*>', page_html)[1:]
        for card in cards:
            # Extract title + relative URL
            t_match = re.search(r'class=["\']JB_title["\'][^>]*>\s*<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', card, re.DOTALL | re.IGNORECASE)
            if not t_match:
                continue

            rel_url = t_match.group(1).strip()
            title = _clean_text(t_match.group(2))
            if not title or not rel_url:
                continue

            job_url = rel_url if rel_url.startswith("http") else f"{BIZ_BASE_URL}{rel_url}"
            if job_url in seen_urls:
                continue
            seen_urls.add(job_url)

            # Extract time posted
            tm_match = re.search(r'class=["\']JB_time["\'][^>]*>.*?<span[^>]*>(?:[^<]*)</span>\s*<span[^>]*>(.*?)</span>', card, re.DOTALL | re.IGNORECASE)
            if not tm_match:
                tm_match = re.search(r'class=["\']JB_time["\'][^>]*>(.*?)</div>', card, re.DOTALL | re.IGNORECASE)
            raw_time = _clean_text(tm_match.group(1)) if tm_match else ""
            published_at, is_coarse = _parse_biz_time(raw_time)

            # Skip stale listings (>48h) early
            if (now - published_at) > MAX_AGE_SECONDS:
                continue

            # Extract company
            c_match = re.search(r'class=["\']JB_company["\'][^>]*>(.*?)</div>', card, re.DOTALL | re.IGNORECASE)
            company = _clean_text(c_match.group(1)) if c_match else "Confidential Employer"
            if not company:
                company = "Confidential Employer"

            # Extract location + summary snippet from JB_summary
            loc_raw = ""
            snippet = ""
            sum_match = re.search(r'class=["\']JB_summary[^"\']*["\'][^>]*>(.*?)</div>', card, re.DOTALL | re.IGNORECASE)
            if sum_match:
                spans = re.findall(r'<span[^>]*>(.*?)</span>', sum_match.group(1), re.DOTALL | re.IGNORECASE)
                if spans:
                    loc_raw = _clean_text(spans[0]).rstrip(", ")
                if len(spans) > 1:
                    snippet = _clean_text(spans[1])

            if is_gauteng_feed:
                location = f"{loc_raw}, Gauteng, South Africa" if loc_raw and "gauteng" not in loc_raw.lower() else (loc_raw or "Gauteng, South Africa")
            elif is_remote_feed:
                if loc_raw and "remote" in loc_raw.lower():
                    location = f"{loc_raw}, South Africa" if "south africa" not in loc_raw.lower() else loc_raw
                else:
                    location = f"Remote, South Africa ({loc_raw})" if loc_raw else "Remote, South Africa"
            else:
                location = f"{loc_raw}, South Africa" if loc_raw else "South Africa"

            job_id = generate_job_hash(company, title, job_url)

            # Radar First-Seen Timestamping for coarse same-day drops
            if is_coarse and (now - published_at) <= 12.0 * 3600.0 and not is_job_seen(job_id, company, title):
                published_at = now - 1800.0

            description = snippet
            # Fetch full JSON-LD description for unseen fresh candidates matching target pillars
            if (
                detail_fetches < max_detail_fetches
                and _title_looks_relevant(title)
                and not is_job_seen(job_id, company, title)
            ):
                full_desc = _fetch_biz_detail_description(job_url)
                detail_fetches += 1
                if full_desc:
                    description = full_desc

            jobs.append({
                "id": job_id,
                "company": company,
                "title": title,
                "location": location,
                "url": job_url,
                "description": description,
                "published_at": published_at,
                "source": "Bizcommunity",
            })

    logger.info(f"Bizcommunity: retrieved {len(jobs)} fresh (<48h) Gauteng/Remote jobs ({detail_fetches} detail enrichments).")
    return jobs
