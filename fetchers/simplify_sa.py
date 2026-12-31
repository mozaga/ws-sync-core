"""
Simplify.hr South Africa Direct Corporate ATS Aggregator (jobs.simplify.hr).
Polls South Africa's most widely used domestic corporate ATS (Pepkor, HomeChoice,
Virgin Active, Bestmed, Fidelity Services Group, VKB, The Unlimited, and 100+ SA employers).
Every vacancy links directly to the employer's own *.simplify.hr corporate career portal.
"""

import re
import html
import time
import logging
import urllib.parse
from datetime import datetime, timedelta
from fetchers.base import make_request
from database import generate_job_hash, is_job_seen
from config import (
    TARGET_ROLE_PATTERNS,
    QUALIFICATION_TITLE_ANCHORS,
    PROFESSIONAL_ROLE_NOUNS,
    DISQUALIFIED_ROLE_PATTERNS,
    SALES_DISQUALIFIERS,
    SA_LOCATION_KEYWORDS,
)

logger = logging.getLogger(__name__)

SIMPLIFY_LIST_URL = "https://jobs.simplify.hr/jobs/GetJobsList"
_TARGET_COMPILED = [re.compile(p, re.IGNORECASE) for p in TARGET_ROLE_PATTERNS]
_ANCHOR_COMPILED = [re.compile(p, re.IGNORECASE) for p in QUALIFICATION_TITLE_ANCHORS]
_PROF_COMPILED = [re.compile(p, re.IGNORECASE) for p in PROFESSIONAL_ROLE_NOUNS]
_DISQ_COMPILED = [re.compile(p, re.IGNORECASE) for p in DISQUALIFIED_ROLE_PATTERNS + SALES_DISQUALIFIERS]
MAX_AGE_SECONDS = 48.0 * 3600.0

_SIMPLIFY_QUERIES = [
    # All newest direct corporate ATS postings across SA (sorted newest-first)
    ("", 100, 1),
    ("", 100, 2),
    # Targeted Gauteng & Remote SA catch-up
    ("Gauteng", 50, 1),
    ("Remote", 30, 1),
]


def _clean_text(raw: str) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _parse_simplify_date(date_str: str) -> float:
    """
    Parses Simplify.hr 'Posted Date' strings into epoch seconds.
    Examples:
      - '10 hours ago'
      - '35 minutes ago'
      - '1 day ago'
      - '22 December 2026 08:43' (SAST UTC+2)
      - '30 December 2026'
    """
    now = time.time()
    if not date_str:
        return now - 1800.0

    t = _clean_text(date_str).strip()
    tl = t.lower()

    if "just now" in tl or "today" in tl:
        return now - 1800.0
    if "yesterday" in tl:
        return now - (24.0 * 3600.0)

    m = re.search(r"(\d+)\s*(minute|min|hour|hr|day|week|month)", tl)
    if m:
        val = float(m.group(1))
        unit = m.group(2)
        if unit.startswith("min"):
            return now - (val * 60.0)
        if unit.startswith("h"):
            return now - (val * 3600.0)
        if unit.startswith("d"):
            if val == 2.0:
                return now - (44.0 * 3600.0)
            return now - (val * 86400.0)
        if unit.startswith("w"):
            return now - (val * 7.0 * 86400.0)
        if unit.startswith("m"):
            return now - (val * 30.0 * 86400.0)

    # Absolute SAST timestamp: '22 December 2026 08:43'
    for fmt in ("%d %B %Y %H:%M", "%d %b %Y %H:%M", "%d %B %Y", "%d %b %Y"):
        try:
            dt = datetime.strptime(t, fmt)
            # Convert SAST (UTC+2) to UTC epoch
            utc_dt = dt - timedelta(hours=2)
            epoch = (utc_dt - datetime(1970, 1, 1)).total_seconds()
            return epoch
        except ValueError:
            continue

    return now - (7.0 * 86400.0)


def _location_is_gauteng_or_remote(loc: str) -> bool:
    ll = (loc or "").lower()
    if any(k in ll for k in ("remote", "work from home", "wfh", "virtual", "anywhere", "home based", "home-based")):
        return True
    return any(k in ll for k in SA_LOCATION_KEYWORDS)


def _title_looks_relevant(title: str) -> bool:
    tl = (title or "").lower()
    if any(p.search(tl) for p in _DISQ_COMPILED):
        return False
    if any(p.search(tl) for p in _TARGET_COMPILED):
        return True
    return any(p.search(tl) for p in _PROF_COMPILED) and any(p.search(tl) for p in _ANCHOR_COMPILED)


def _fetch_simplify_vacancy_detail(url: str) -> str:
    """Fetches full vacancy description from the employer's *.simplify.hr vacancy page."""
    body = make_request(url, timeout=8)
    if not body:
        return ""
    # Extract main job description section if present
    m = re.search(r'<div[^>]*id=["\'](?:job-description|vacancy-description|description)["\'][^>]*>(.*?)</div>\s*<div', body, re.DOTALL | re.IGNORECASE)
    if m:
        return _clean_text(m.group(1))[:6000]
    # Fallback: strip nav/scripts/styles and return body text
    cleaned = re.sub(r"<script[^>]*>.*?</script>", " ", body, flags=re.DOTALL | re.IGNORECASE)
    cleaned = re.sub(r"<style[^>]*>.*?</style>", " ", cleaned, flags=re.DOTALL | re.IGNORECASE)
    return _clean_text(cleaned)[:5000]


def fetch_simplify_sa_jobs() -> list:
    """
    Fetches fresh (<48h) Gauteng and Remote South Africa direct corporate ATS vacancies from Simplify.hr.
    """
    jobs = []
    seen_urls = set()
    detail_fetches = 0
    max_detail_fetches = 12
    now = time.time()

    for query, size, page in _SIMPLIFY_QUERIES:
        params = urllib.parse.urlencode({
            "company": "",
            "query": query,
            "Page": page,
            "size": size,
            "sort": "PostedDate",
        })
        url = f"{SIMPLIFY_LIST_URL}?{params}"
        page_html = make_request(url, timeout=12)
        if not page_html:
            continue

        cards = page_html.split('class="row job-heading-row"')[1:]
        if not cards:
            continue

        newest_on_page_stale = True
        for card in cards:
            # Extract title + direct employer ATS link
            t_match = re.search(r'<a[^>]*class=["\']job-title["\'][^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', card, re.DOTALL | re.IGNORECASE)
            if not t_match:
                continue

            job_url = t_match.group(1).strip()
            title = _clean_text(t_match.group(2))
            if not title or not job_url:
                continue
            if job_url in seen_urls:
                continue
            seen_urls.add(job_url)

            # Extract Posted Date
            d_match = re.search(r'Posted\s*Date\s*:\s*</span>\s*([^<]+)', card, re.IGNORECASE)
            raw_date = _clean_text(d_match.group(1)) if d_match else ""
            published_at = _parse_simplify_date(raw_date)

            if (now - published_at) > MAX_AGE_SECONDS:
                continue
            newest_on_page_stale = False

            # Extract job type (Permanent / Contract)
            jt_match = re.search(r'class=["\']job-type[^"\']*["\'][^>]*>(.*?)</span>\s*<span', card, re.DOTALL | re.IGNORECASE)
            job_type = _clean_text(jt_match.group(1)) if jt_match else ""

            # Extract location
            loc_match = re.search(r'class=["\']job-location[^"\']*["\'][^>]*>(.*?)</span>\s*</label>', card, re.DOTALL | re.IGNORECASE)
            loc_raw = _clean_text(loc_match.group(1)) if loc_match else ""
            if loc_raw and "south africa" not in loc_raw.lower():
                location = f"{loc_raw}, South Africa"
            else:
                location = loc_raw or ("Remote, South Africa" if query.lower() == "remote" else "South Africa")

            if not _location_is_gauteng_or_remote(location):
                continue

            # Extract company from logo alt or subdomain fallback
            c_match = re.search(r'alt=["\']([^"\']+)["\'][^>]*class=["\']img-thumbnail-company["\']|class=["\']img-thumbnail-company["\'][^>]*alt=["\']([^"\']+)["\']', card, re.IGNORECASE)
            company = _clean_text(c_match.group(1) or c_match.group(2)) if c_match else ""
            if not company:
                sub = re.search(r"https?://([^.]+)\.simplify\.hr", job_url, re.IGNORECASE)
                company = sub.group(1).replace("-", " ").title() if sub else "SA Corporate Employer"

            # Extract snippet + industry
            p_match = re.search(r'<div[^>]*class=["\']col-md-7[^"\']*["\'][^>]*>\s*<p>(.*?)</p>', card, re.DOTALL | re.IGNORECASE)
            snippet = _clean_text(p_match.group(1)) if p_match else ""
            ind_match = re.search(r'Company Primary Industry:\s*([^<]+)', card, re.IGNORECASE)
            industry = _clean_text(ind_match.group(1)) if ind_match else ""

            # Prefix non-permanent contract type into title so matcher's contract guard catches FTC/Contract cleanly
            if job_type and any(k in job_type.lower() for k in ("contract", "temp", "fixed term", "intern", "learnership")):
                if job_type.lower() not in title.lower():
                    title = f"{title} ({job_type})"

            job_id = generate_job_hash(company, title, job_url)
            description = f"{snippet} Industry: {industry}".strip() if industry else snippet

            # Fetch full employer ATS page for unseen fresh roles matching target pillars
            if (
                detail_fetches < max_detail_fetches
                and _title_looks_relevant(title)
                and not is_job_seen(job_id, company, title)
            ):
                full_desc = _fetch_simplify_vacancy_detail(job_url)
                detail_fetches += 1
                if full_desc:
                    description = f"{full_desc} {industry}".strip()

            jobs.append({
                "id": job_id,
                "company": company,
                "title": title,
                "location": location,
                "url": job_url,
                "description": description,
                "published_at": published_at,
                "source": "SimplifySA",
            })

        # If Page 1 of the global feed already went past 48h, no need to fetch Page 2
        if query == "" and page == 1 and newest_on_page_stale:
            break

    logger.info(f"Simplify.hr SA: retrieved {len(jobs)} fresh (<48h) Gauteng/Remote direct ATS jobs ({detail_fetches} detail enrichments).")
    return jobs
