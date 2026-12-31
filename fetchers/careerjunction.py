"""
CareerJunction South Africa Portal Fetcher (careerjunction.co.za).
Queries CareerJunction across 6 target career pillars for fresh South African postings.
"""

import re
import time
import html
import logging
import urllib.parse
from datetime import datetime
from fetchers.base import make_request
from database import generate_job_hash, is_job_seen

logger = logging.getLogger(__name__)

CJ_SEARCH_QUERIES = [
    "Business Analyst",
    "Process Analyst",
    "Business Operations",
    "Commercial Operations",
    "Marketing Manager",
    "Digital Marketing",
    "Brand Manager",
    "CRM Manager",
    "Communications Manager",
    "Corporate Communications",
    "Corporate Affairs",
    "Stakeholder Engagement",
    "Public Relations",
    "Content Manager",
    "Customer Experience",
    "Customer Success Manager",
    "Product Manager",
    "Product Owner",
    "Product Marketing",
    "Data Analyst",
    "Business Intelligence",
    "Market Research",
    "Strategic Communications",
]


def _clean_html(raw: str) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _parse_cj_date(date_text: str) -> float:
    """Converts CareerJunction 'Posted 20 Nov 2026' or 'Today' into epoch seconds."""
    now = time.time()
    if not date_text:
        return now
    t = date_text.replace("Posted", "").strip()
    t_lower = t.lower()
    if "today" in t_lower or "hour" in t_lower or "min" in t_lower:
        return now - 3600.0
    if "yesterday" in t_lower:
        return now - 24 * 3600.0

    try:
        dt = datetime.strptime(t, "%d %b %Y")
        today_dt = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        days_diff = (today_dt - dt).days
        if days_diff <= 0:
            return now - 6 * 3600.0
        elif days_diff == 1:
            return now - 20 * 3600.0
        elif days_diff == 2:
            return now - 44 * 3600.0
        return now - (days_diff * 24 * 3600.0)
    except Exception:
        return now


def fetch_careerjunction_jobs() -> list:
    """
    Scrapes fresh South African job cards from CareerJunction across all target career tracks.
    """
    seen_urls = set()
    discovered_jobs = []

    for idx, query in enumerate(CJ_SEARCH_QUERIES):
        if idx > 0:
            time.sleep(1.0)

        encoded_q = urllib.parse.quote_plus(query)
        # location=2747 restricts CareerJunction results strictly to Gauteng
        url = f"https://www.careerjunction.co.za/jobs/results?keywords={encoded_q}&location=2747&sort=Date"
        raw_html = make_request(url, timeout=12)
        if not raw_html:
            continue

        blocks = raw_html.split('<div class="job-result-title">')[1:]
        for block in blocks:
            card_slice = block[:3000]
            title_m = re.search(
                r'<h2>\s*<a[^>]*href="(/[^"]+-job-\d+\.aspx)"[^>]*>(.*?)</a>',
                card_slice,
                re.DOTALL,
            )
            if not title_m:
                continue

            rel_url = title_m.group(1).strip()
            job_url = f"https://www.careerjunction.co.za{rel_url}"
            if job_url in seen_urls:
                continue
            seen_urls.add(job_url)

            title = _clean_html(title_m.group(2))
            comp_m = re.search(r"<h3>\s*(?:<a[^>]*>)?(.*?)(?:</a>)?\s*</h3>", card_slice, re.DOTALL)
            pos_m = re.search(r'<li class="position">(.*?)</li>', card_slice, re.DOTALL)
            loc_m = re.search(r'<li class="location">\s*(?:<a[^>]*>)?(.*?)(?:</a>)?\s*</li>', card_slice, re.DOTALL)
            date_m = re.search(r'<li class="updated-time">(.*?)</li>', card_slice, re.DOTALL)

            company = _clean_html(comp_m.group(1)) if comp_m else "Unknown"
            pos_type = _clean_html(pos_m.group(1)) if pos_m else ""
            location = _clean_html(loc_m.group(1)) if loc_m else "South Africa"
            date_str = _clean_html(date_m.group(1)) if date_m else ""

            if "south africa" not in location.lower():
                location = f"{location}, South Africa"

            job_hash = generate_job_hash(company, title, job_url)
            pub_epoch = _parse_cj_date(date_str)
            # Radar First-Seen Timestamping: if dated Today and never seen in previous 30-min sweeps,
            # it dropped within the current 30-60 minute radar window
            if (time.time() - pub_epoch) <= 7 * 3600.0 and not is_job_seen(job_hash, company, title):
                pub_epoch = time.time() - (0.6 * 3600.0)

            discovered_jobs.append({
                "id": job_hash,
                "company": company,
                "title": title,
                "location": location,
                "url": job_url,
                "description": pos_type,
                "published_at": pub_epoch,
                "source": "careerjunction_sa",
            })

    logger.info(f"CareerJunction SA: Retrieved {len(discovered_jobs)} postings.")
    return discovered_jobs
