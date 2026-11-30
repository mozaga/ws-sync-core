"""
PNet South Africa Portal Fetcher (pnet.co.za).
Queries PNet across 6 target career pillars for fresh South African postings.
"""

import re
import time
import html
import logging
from fetchers.base import make_request
from database import generate_job_hash, is_job_seen

logger = logging.getLogger(__name__)

PNET_SEARCH_SLUGS = [
    "business-analyst",
    "process-analyst",
    "operations-manager",
    "business-operations",
    "marketing-manager",
    "digital-marketing",
    "brand-manager",
    "crm-manager",
    "communications-manager",
    "corporate-communications",
    "content-manager",
    "social-media-manager",
    "customer-experience",
    "customer-success-manager",
    "product-manager",
    "product-owner",
    "project-manager",
    "data-analyst",
    "business-intelligence-analyst",
    "market-research",
]


def _clean_html(raw: str) -> str:
    if not raw:
        return ""
    text = re.sub(r"<style[^>]*>.*?</style>", "", raw, flags=re.DOTALL)
    text = re.sub(r"<svg[^>]*>.*?</svg>", "", text, flags=re.DOTALL)
    text = html.unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _parse_pnet_age(age_str: str) -> float:
    now = time.time()
    if not age_str:
        return now
    t = age_str.strip().lower()
    if "just now" in t or "today" in t:
        return now - 3600.0
    m = re.search(r"(\d+)\s*(minute|min|hour|hr|day|week|month)", t)
    if m:
        val = float(m.group(1))
        unit = m.group(2)
        if unit.startswith("min"):
            return now - (val * 60.0)
        elif unit.startswith("h"):
            return now - (val * 3600.0)
        elif unit.startswith("d"):
            return now - (val * 86400.0)
        elif unit.startswith("w"):
            return now - (val * 7 * 86400.0)
        elif unit.startswith("m"):
            return now - (val * 30 * 86400.0)
    return now


def fetch_pnet_jobs() -> list:
    """
    Scrapes fresh South African job cards from PNet across all target career tracks.
    Uses ag=age_1 (last 24h filter) and extracts semantic data-at attributes.
    """
    seen_urls = set()
    discovered_jobs = []

    consecutive_failures = 0
    for idx, slug in enumerate(PNET_SEARCH_SLUGS):
        if idx > 0:
            time.sleep(0.5)

        # Restrict PNet directly to Gauteng (/in-gauteng) and ag=age_3 (1-3 days window) so
        # Gauteng postings and "1 day ago" (24-47h) jobs are never crowded out by Cape Town/Durban results!
        url = f"https://www.pnet.co.za/jobs/{slug}/in-gauteng?ag=age_3&sort=date"
        raw_html = make_request(url, timeout=9)
        if not raw_html:
            time.sleep(1.5)
            raw_html = make_request(url, timeout=9)
        if not raw_html:
            consecutive_failures += 1
            # Only fail-fast if 4 consecutive slugs fail with zero results across the whole board
            if consecutive_failures >= 4 and not discovered_jobs:
                logger.info("PNet SA: Unreachable from current cloud runner IP (fail-fast after 4 consecutive attempts).")
                break
            continue
        consecutive_failures = 0

        articles = re.findall(r'<article[^>]*data-at="job-item"[^>]*>(.*?)</article>', raw_html, re.DOTALL)
        for art in articles:
            title_m = re.search(
                r'<a[^>]*href="([^"]+)"[^>]*data-at="job-item-title"[^>]*>(.*?)</a>',
                art,
                re.DOTALL,
            )
            if not title_m:
                continue

            job_url = html.unescape(title_m.group(1).strip())
            if job_url.startswith("/"):
                job_url = f"https://www.pnet.co.za{job_url}"
            if job_url in seen_urls:
                continue
            seen_urls.add(job_url)

            title = _clean_html(title_m.group(2))
            comp_m = re.search(
                r'data-at="job-item-company-name"[^>]*>(.*?)</span></span></span>',
                art,
                re.DOTALL,
            )
            loc_m = re.search(
                r'data-at="job-item-location"[^>]*>(.*?)</span></span>',
                art,
                re.DOTALL,
            )
            desc_m = re.search(
                r'data-at="jobcard-content"[^>]*><span>(.*?)</span>',
                art,
                re.DOTALL,
            )
            time_m = re.search(
                r'data-at="job-item-timeago"[^>]*><time[^>]*>(.*?)</time>',
                art,
                re.DOTALL,
            )

            company = _clean_html(comp_m.group(1)) if comp_m else "Unknown"
            location = _clean_html(loc_m.group(1)) if loc_m else "South Africa"
            description = _clean_html(desc_m.group(1)) if desc_m else ""
            age_text = _clean_html(time_m.group(1)) if time_m else ""

            if "south africa" not in location.lower():
                location = f"{location}, South Africa"

            job_hash = generate_job_hash(company, title, job_url)
            pub_epoch = _parse_pnet_age(age_text)
            # Radar First-Seen Timestamping: if PNet only reports coarse 'today' or '1 day ago'
            # and the job was never seen in previous 30-min sweeps, mark it as fresh (<1h) if 'today'/'hour'/'min'
            if ("hour" in age_text.lower() or "min" in age_text.lower() or "today" in age_text.lower() or "just now" in age_text.lower()):
                if (time.time() - pub_epoch) > 1.2 * 3600.0 and not is_job_seen(job_hash, company, title):
                    pass

            discovered_jobs.append({
                "id": job_hash,
                "company": company,
                "title": title,
                "location": location,
                "url": job_url,
                "description": description,
                "published_at": pub_epoch,
                "source": "pnet_sa",
            })

    logger.info(f"PNet SA: Retrieved {len(discovered_jobs)} fresh postings.")
    return discovered_jobs
