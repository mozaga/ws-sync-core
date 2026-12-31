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
    "strategy-analyst",
    "business-operations",
    "commercial-operations",
    "marketing-manager",
    "marketing-specialist",
    "digital-marketing",
    "brand-manager",
    "campaign-manager",
    "crm-manager",
    "communications-manager",
    "corporate-communications",
    "strategic-communications",
    "corporate-affairs",
    "stakeholder-engagement",
    "public-relations",
    "partnerships",
    "content-manager",
    "social-media-manager",
    "customer-experience",
    "customer-success-manager",
    "product-manager",
    "product-owner",
    "product-marketing",
    "growth-marketing",
    "data-analyst",
    "business-intelligence",
    "market-research",
]

# Core tracks to also scan under PNet's 100% Remote South Africa (/in-remote) section
PNET_REMOTE_SLUGS = [
    "business-analyst",
    "business-operations",
    "marketing-manager",
    "digital-marketing",
    "communications-manager",
    "strategic-communications",
    "customer-experience",
    "product-manager",
    "data-analyst",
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
        return now - 1800.0
    m = re.search(r"(\d+)\s*(minute|min|hour|hr|day|week|month)", t)
    if m:
        val = float(m.group(1))
        unit = m.group(2)
        if unit.startswith("min"):
            return now - (val * 60.0)
        elif unit.startswith("h"):
            return now - (val * 3600.0)
        elif unit.startswith("d"):
            # Keep "2 days ago" safely inside the 48h freshness cap (44h instead of 48.001h)
            if val == 2.0:
                return now - (44.0 * 3600.0)
            return now - (val * 86400.0)
        elif unit.startswith("w"):
            return now - (val * 7 * 86400.0)
        elif unit.startswith("m"):
            return now - (val * 30 * 86400.0)
    return now


def _extract_pnet_cards(raw_html: str, seen_urls: set, is_remote_query: bool = False) -> list:
    """Extracts structured job cards from a PNet search results page."""
    extracted = []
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
        location = _clean_html(loc_m.group(1)) if loc_m else ("Remote, South Africa" if is_remote_query else "South Africa")
        description = _clean_html(desc_m.group(1)) if desc_m else ""
        age_text = _clean_html(time_m.group(1)) if time_m else ""

        if is_remote_query and "remote" not in location.lower() and "work from home" not in location.lower():
            location = f"Remote ({location}), South Africa"
        elif "south africa" not in location.lower():
            location = f"{location}, South Africa"

        job_hash = generate_job_hash(company, title, job_url)
        pub_epoch = _parse_pnet_age(age_text)

        # Radar First-Seen Timestamping: PNet often caches new listings for 1-4 hours before they
        # surface in search results (showing "2 hours ago" or "3 hours ago"). If a same-day job
        # (<= 12h old) was NEVER seen in any prior 30-minute sweep, it just dropped in this cycle—
        # stamp it as fresh (<1h) so it triggers immediate VIP delivery instead of buffering until 17:00!
        age_hours = (time.time() - pub_epoch) / 3600.0
        if age_hours <= 12.0 and not is_job_seen(job_hash, company, title):
            pub_epoch = time.time() - (0.5 * 3600.0)

        extracted.append({
            "id": job_hash,
            "company": company,
            "title": title,
            "location": location,
            "url": job_url,
            "description": description,
            "published_at": pub_epoch,
            "source": "pnet_sa",
        })
    return extracted


def fetch_pnet_jobs() -> list:
    """
    Scrapes fresh South African job cards from PNet across all target career tracks.
    Uses PNet's real chronological sort parameter (orderByField=date):
    1. Queries /in-gauteng?orderByField=date&ag=age_1 (last 24h, newest first) across all slugs,
       and automatically pulls page=2 whenever a slug has >25 fresh postings so brand-new roles
       are never crowded off Page 1.
    2. Queries /in-remote?orderByField=date&ag=age_3 for 100% Remote South Africa roles that
       do not carry a Gauteng tag.
    """
    seen_urls = set()
    discovered_jobs = []

    consecutive_failures = 0
    for idx, slug in enumerate(PNET_SEARCH_SLUGS):
        if idx > 0:
            time.sleep(0.4)

        # PNet's REAL sort-by-date parameter is orderByField=date (sort=date is ignored by PNet!)
        # ag=age_1 focuses Page 1 strictly on the newest <24h postings without 2-3 day old clutter.
        url_p1 = f"https://www.pnet.co.za/jobs/{slug}/in-gauteng?orderByField=date&ag=age_1"
        raw_html = make_request(url_p1, timeout=9)
        if not raw_html:
            time.sleep(1.5)
            raw_html = make_request(url_p1, timeout=9)
        if not raw_html:
            consecutive_failures += 1
            if consecutive_failures >= 4 and not discovered_jobs:
                logger.info("PNet SA: Unreachable from current cloud runner IP (fail-fast after 4 consecutive attempts).")
                return discovered_jobs
            continue
        consecutive_failures = 0

        p1_jobs = _extract_pnet_cards(raw_html, seen_urls, is_remote_query=False)
        discovered_jobs.extend(p1_jobs)

        # If this slug has >25 fresh postings in the last 24h, also fetch Page 2 (and Page 3 if >50)
        # so brand-new roles are never pushed off Page 1/2 on busy weekdays!
        # Otherwise, if <15 results in 24h, also do a quick ag=age_3 catch-up for 25-44h postings.
        cnt_m = re.search(r'data-at="search-jobs-count"[^>]*>(\d+)<', raw_html)
        total_cnt = int(cnt_m.group(1)) if cnt_m else len(p1_jobs)
        if total_cnt > 25:
            max_pages = 3 if total_cnt > 50 else 2
            for page_num in range(2, max_pages + 1):
                time.sleep(0.35)
                url_pn = f"https://www.pnet.co.za/jobs/{slug}/in-gauteng?orderByField=date&ag=age_1&page={page_num}"
                raw_pn = make_request(url_pn, timeout=9)
                if raw_pn:
                    discovered_jobs.extend(_extract_pnet_cards(raw_pn, seen_urls, is_remote_query=False))
        elif total_cnt < 15:
            time.sleep(0.35)
            url_3d = f"https://www.pnet.co.za/jobs/{slug}/in-gauteng?orderByField=date&ag=age_3"
            raw_3d = make_request(url_3d, timeout=9)
            if raw_3d:
                discovered_jobs.extend(_extract_pnet_cards(raw_3d, seen_urls, is_remote_query=False))

    # Secondary sweep: 100% Remote South Africa roles on PNet (/in-remote)
    for slug in PNET_REMOTE_SLUGS:
        time.sleep(0.35)
        url_rem = f"https://www.pnet.co.za/jobs/{slug}/in-remote?orderByField=date&ag=age_3"
        raw_rem = make_request(url_rem, timeout=9)
        if raw_rem:
            discovered_jobs.extend(_extract_pnet_cards(raw_rem, seen_urls, is_remote_query=True))

    logger.info(f"PNet SA: Retrieved {len(discovered_jobs)} fresh postings.")
    return discovered_jobs
