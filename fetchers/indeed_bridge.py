"""
Indeed / Google Jobs Bridge & South Africa Corporate Aggregator (MyJobMag SA + JSearch API).
1. Always scrapes MyJobMag South Africa (zero API key required), which directly indexes
   South African corporate career portals (banks, insurers, telecoms, retailers, FMCG).
2. If RAPIDAPI_KEY is configured, also queries JSearch (Google for Jobs API) to pull
   direct Indeed South Africa (za.indeed.com) and Glassdoor listings without Cloudflare 403 blocks.
"""

import os
import re
import time
import html
import logging
import urllib.parse
from datetime import datetime
from fetchers.base import make_request, fetch_json, parse_to_epoch
from database import generate_job_hash

logger = logging.getLogger(__name__)

SA_CORPORATE_QUERIES = [
    "Business Analyst",
    "Operations Manager",
    "Marketing Manager",
    "Communications Manager",
    "Customer Experience",
    "Product Manager",
    "Data Analyst",
    "Brand Manager",
    "Strategic Communications",
]


def _clean_html(raw: str) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _parse_myjobmag_date(date_str: str) -> float:
    """Parses MyJobMag dates like '25 November' or '24 November' into epoch seconds."""
    now = time.time()
    if not date_str:
        return now
    t = date_str.strip()
    try:
        curr_year = datetime.utcnow().year
        dt = datetime.strptime(f"{t} {curr_year}", "%d %B %Y")
        today_dt = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        days_diff = (today_dt - dt).days
        if days_diff <= 0:
            return now - 4 * 3600.0
        elif days_diff == 1:
            return now - 20 * 3600.0
        elif days_diff == 2:
            return now - 44 * 3600.0
        return now - (days_diff * 24 * 3600.0)
    except Exception:
        return now


def fetch_myjobmag_sa_jobs() -> list:
    """
    Scrapes direct South African corporate career listings from MyJobMag SA (myjobmag.co.za).
    Zero API keys required; bypasses Cloudflare blocks while capturing corporate portals.
    """
    seen_urls = set()
    discovered_jobs = []

    for idx, query in enumerate(SA_CORPORATE_QUERIES):
        if idx > 0:
            time.sleep(0.8)

        encoded_q = urllib.parse.quote_plus(query)
        url = f"https://www.myjobmag.co.za/search/jobs?q={encoded_q}"
        raw_html = make_request(url, timeout=12)
        if not raw_html:
            continue

        blocks = raw_html.split('<li class="job-list-li">')[1:]
        for block in blocks:
            card_slice = block[:2500]
            t_m = re.search(r'<h2>\s*<a href="(/job/[^"]+)">(.*?)</a>\s*</h2>', card_slice, re.DOTALL)
            if not t_m:
                continue

            rel_url = t_m.group(1).strip()
            job_url = f"https://www.myjobmag.co.za{rel_url}"
            if job_url in seen_urls:
                continue
            seen_urls.add(job_url)

            full_heading = _clean_html(t_m.group(2))
            logo_alt_m = re.search(r'<img[^>]+alt="([^"]+)"', card_slice)

            if " at " in full_heading:
                parts = full_heading.rsplit(" at ", 1)
                title = parts[0].strip()
                company = parts[1].strip()
            else:
                title = full_heading
                company = _clean_html(logo_alt_m.group(1)).replace(" logo", "").strip() if logo_alt_m else "Unknown"

            desc_m = re.search(r'<li class="job-desc">\s*(.*?)\s*</li>', card_slice, re.DOTALL)
            date_m = re.search(r'<li id="job-date">\s*(.*?)\s*</li>', card_slice, re.DOTALL)

            description = _clean_html(desc_m.group(1)) if desc_m else ""
            date_text = _clean_html(date_m.group(1)) if date_m else ""

            discovered_jobs.append({
                "id": generate_job_hash(company, title, job_url),
                "company": company,
                "title": title,
                "location": "South Africa",
                "url": job_url,
                "description": description,
                "published_at": _parse_myjobmag_date(date_text),
                "source": "myjobmag_sa",
            })

    logger.info(f"MyJobMag SA: Retrieved {len(discovered_jobs)} direct corporate postings.")
    return discovered_jobs


def fetch_jsearch_indeed_jobs() -> list:
    """
    Optional Google for Jobs / Indeed SA bridge via RapidAPI JSearch.
    Activates automatically if RAPIDAPI_KEY is set in environment or GitHub Secrets.
    """
    api_key = os.getenv("RAPIDAPI_KEY", "").strip()
    if not api_key:
        return []

    headers = {
        "X-RapidAPI-Key": api_key,
        "X-RapidAPI-Host": "jsearch.p.rapidapi.com",
    }

    queries = [
        "Business Analyst OR Operations Manager OR Strategy in South Africa",
        "Marketing Manager OR Brand Manager OR Communications Manager in South Africa",
        "Customer Experience OR Customer Success Manager OR Product Manager in South Africa",
    ]

    seen_urls = set()
    jobs = []

    for q in queries:
        encoded_q = urllib.parse.quote(q)
        url = f"https://jsearch.p.rapidapi.com/search?query={encoded_q}&page=1&num_pages=1&date_posted=3days&country=za"
        data = fetch_json(url, headers=headers, timeout=12)
        if not data or "data" not in data:
            continue

        for item in data.get("data", []):
            title = item.get("job_title", "")
            company = item.get("employer_name", "Unknown")
            job_url = item.get("job_apply_link") or item.get("job_google_link", "")
            if not title or not job_url or job_url in seen_urls:
                continue
            seen_urls.add(job_url)

            city = item.get("job_city") or ""
            country = item.get("job_country") or "South Africa"
            location = f"{city}, {country}".strip(", ")
            if "south africa" not in location.lower() and "za" not in location.lower():
                location = f"{location}, South Africa"

            desc = item.get("job_description", "")
            pub_epoch = parse_to_epoch(item.get("job_posted_at_timestamp") or item.get("job_posted_at_datetime_utc"))

            jobs.append({
                "id": generate_job_hash(company, title, job_url),
                "company": company,
                "title": title,
                "location": location,
                "url": job_url,
                "description": desc,
                "published_at": pub_epoch,
                "source": "indeed_google_jobs",
            })

    logger.info(f"Indeed/Google Jobs Bridge: Retrieved {len(jobs)} postings.")
    return jobs
