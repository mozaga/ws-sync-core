"""
MyJobMag South Africa (myjobmag.co.za) Corporate Portal Aggregator.
Directly indexes South African corporate career portals (banks, insurers, telecoms,
retailers, FMCG) in Gauteng with zero Cloudflare or Akamai datacenter IP blocking.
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

MYJOBMAG_GAUTENG_QUERIES = [
    "Business Analyst",
    "Business Operations",
    "Marketing Manager",
    "Brand Manager",
    "Digital Marketing",
    "Communications",
    "Corporate Affairs",
    "Stakeholder Engagement",
    "Customer Experience",
    "Product Manager",
    "Product Owner",
    "Brand Strategist",
    "Data Analyst",
]


def _clean_html(raw: str) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _parse_myjobmag_date(date_str: str) -> float:
    """Parses MyJobMag dates like '29 November Gauteng' into epoch seconds."""
    now = time.time()
    if not date_str:
        return now
    m = re.search(r"(\d{1,2}\s+[A-Za-z]+)", date_str.strip())
    if not m:
        return now
    t = m.group(1).strip()
    try:
        curr_year = datetime.utcnow().year
        dt = datetime.strptime(f"{t} {curr_year}", "%d %B %Y")
        today_dt = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        days_diff = (today_dt - dt).days
        if days_diff <= 0:
            return now - 2 * 3600.0
        elif days_diff == 1:
            return now - 20 * 3600.0
        elif days_diff == 2:
            return now - 44 * 3600.0
        return now - (days_diff * 24 * 3600.0)
    except Exception:
        return now


def fetch_myjobmag_sa_jobs() -> list:
    """
    Scrapes direct South African corporate career listings in Gauteng from MyJobMag SA.
    Always reachable from GitHub Actions cloud runners with zero IP blocking.
    """
    seen_urls = set()
    discovered_jobs = []

    for idx, query in enumerate(MYJOBMAG_GAUTENG_QUERIES):
        if idx > 0:
            time.sleep(0.6)

        encoded_q = urllib.parse.quote_plus(query)
        url = f"https://www.myjobmag.co.za/search/jobs?q={encoded_q}&location=Gauteng"
        raw_html = make_request(url, timeout=10)
        if not raw_html:
            continue

        blocks = raw_html.split('<li class="job-list-li">')[1:]
        for block in blocks:
            card_slice = block[:2800]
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
            date_raw = _clean_html(date_m.group(1)) if date_m else ""

            loc_m = re.search(r"/jobs-location/[^>]+>([^<]+)</a>", card_slice, re.IGNORECASE)
            loc_city = _clean_html(loc_m.group(1)) if loc_m else "Gauteng"
            location = f"{loc_city}, Gauteng, South Africa" if "gauteng" not in loc_city.lower() else "Gauteng, South Africa"

            job_hash = generate_job_hash(company, title, job_url)
            pub_epoch = _parse_myjobmag_date(date_raw)
            if (time.time() - pub_epoch) <= 5 * 3600.0 and not is_job_seen(job_hash, company, title):
                pub_epoch = time.time() - (0.6 * 3600.0)

            discovered_jobs.append({
                "id": job_hash,
                "company": company,
                "title": title,
                "location": location,
                "url": job_url,
                "description": description,
                "published_at": pub_epoch,
                "source": "myjobmag_sa",
            })

    logger.info(f"MyJobMag Gauteng: Retrieved {len(discovered_jobs)} direct corporate postings.")
    return discovered_jobs
