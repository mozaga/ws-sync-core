"""
LinkedIn South Africa Public Guest API Fetcher.
Queries LinkedIn's unauthenticated guest job search endpoint for fresh (<48h)
in-house roles across South Africa (Johannesburg, Cape Town, Durban, Pretoria, Remote SA).
"""

import re
import time
import html
import logging
import urllib.parse
from fetchers.base import make_request, parse_to_epoch
from database import generate_job_hash, is_job_seen
from config import (
    TARGET_ROLE_PATTERNS,
    PROFESSIONAL_ROLE_NOUNS,
    DISQUALIFIED_ROLE_PATTERNS,
    AGENCY_DISQUALIFIERS,
    SALES_DISQUALIFIERS,
)

logger = logging.getLogger(__name__)

# Focused search queries across all 6 target pillars (kept concise so LinkedIn's 10-card-per-query cap
# gives each career track its own dedicated 10 slots instead of crowding 4 tracks into 10 slots):
LINKEDIN_SA_SNIPER_QUERIES = [
    "Business Analyst OR Process Analyst OR Commercial Analyst",
    "Operations Manager OR Operations Specialist OR Business Operations",
    "Marketing Manager OR Brand Manager OR Digital Marketing",
    "CRM Manager OR Campaign Manager OR Growth Marketing",
    "Communications Manager OR Corporate Communications OR Content Manager",
    "Customer Experience OR Customer Success Manager OR Customer Journey",
    "Product Manager OR Product Owner OR Project Manager",
    "Data Analyst OR BI Analyst OR Market Research",
]

LINKEDIN_SA_DEEP_QUERIES = [
    "Business Analyst",
    "Process Analyst OR Business Process",
    "Commercial Analyst OR Strategy Analyst",
    "Operations Manager",
    "Operations Specialist OR Business Operations",
    "Marketing Manager",
    "Brand Manager",
    "Digital Marketing OR Performance Marketing",
    "CRM Manager OR Lifecycle Marketing",
    "Campaign Manager OR Marketing Specialist",
    "Communications Manager OR Communications Specialist",
    "Corporate Communications OR Public Relations",
    "Content Manager OR Social Media Manager",
    "Customer Experience OR CX Manager",
    "Customer Success Manager OR Client Success",
    "Product Manager",
    "Product Owner OR Product Analyst",
    "Project Manager OR Programme Manager",
    "Data Analyst OR BI Analyst",
    "Market Research OR Customer Insights",
]


def strip_html(html_text: str) -> str:
    if not html_text:
        return ""
    text = html.unescape(html_text)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def parse_relative_time(rel_text: str, iso_date: str = "") -> float:
    """Converts LinkedIn relative age ('3 hours ago', '25 minutes ago', '1 day ago') to epoch."""
    now = time.time()
    if rel_text:
        t = rel_text.strip().lower()
        m = re.search(r"(\d+)\s*(second|sec|minute|min|hour|hr|day|week|month)", t)
        if m:
            val = float(m.group(1))
            unit = m.group(2)
            if unit.startswith("sec"):
                return now - val
            elif unit.startswith("min"):
                return now - (val * 60.0)
            elif unit.startswith("h"):
                return now - (val * 3600.0)
            elif unit.startswith("d"):
                return now - (val * 86400.0)
            elif unit.startswith("w"):
                return now - (val * 7 * 86400.0)
            elif unit.startswith("m"):
                return now - (val * 30 * 86400.0)
    if iso_date:
        return parse_to_epoch(iso_date)
    return now


def _is_candidate_card(title: str, company: str) -> bool:
    """Fast pre-check on title and company before fetching full description HTML."""
    t_lower = title.strip().lower()
    c_lower = company.strip().lower()
    matches_title = any(re.search(pat, t_lower) for pat in TARGET_ROLE_PATTERNS)
    matches_prof_noun = any(re.search(pat, t_lower) for pat in PROFESSIONAL_ROLE_NOUNS)
    if not matches_title and not matches_prof_noun:
        return False
    if any(re.search(pat, t_lower) for pat in DISQUALIFIED_ROLE_PATTERNS):
        return False
    if any(re.search(pat, t_lower) for pat in SALES_DISQUALIFIERS):
        return False
    if any(ag in c_lower for ag in AGENCY_DISQUALIFIERS):
        return False
    return True


def fetch_linkedin_job_description(li_job_id: str) -> str:
    """Fetches the public job description text for a LinkedIn job posting ID with retry on rate limit."""
    url = f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{li_job_id}"
    for attempt in range(2):
        raw_html = make_request(url, timeout=8)
        if raw_html:
            m = re.search(r'<div class="show-more-less-html__markup[^>]*>(.*?)</div>', raw_html, re.DOTALL)
            if m:
                return strip_html(m.group(1))
            return strip_html(raw_html[:15000])
        if attempt == 0:
            time.sleep(2.5)
    return ""


def fetch_linkedin_sa_jobs() -> list:
    """
    Two-phase LinkedIn South Africa fetcher:
    Phase 1: Queries an Ultra-Fresh 6-Hour Window (f_TPR=r21600) first so brand-new postings
             (<1-6h old) are never buried on Page 2/3 behind yesterday's 30h-old high-click posts,
             followed by a 24-Hour Safety Net sweep (f_TPR=r86400) so no opportunity is missed.
    Phase 2: Enriches only unseen, pre-qualified candidate roles with full job descriptions.
    """
    seen_urns = set()
    raw_cards = []

    # Three time windows:
    # 1. r3600  (Last 60 Minutes) -> Sniper pass: catches brand-new drops (<1h) with zero competition from older posts
    # 2. r21600 (Last 6 Hours)    -> Forces LinkedIn's 10-card limit to return fresh (<6h) jobs immediately
    # 3. r86400 (Last 24 Hours)   -> Deep 20-query sweep across every individual role title so each track gets its own 10-card allocation
    search_passes = [
        ("r3600", LINKEDIN_SA_SNIPER_QUERIES),
        ("r21600", LINKEDIN_SA_SNIPER_QUERIES),
        ("r86400", LINKEDIN_SA_DEEP_QUERIES),
    ]

    req_count = 0
    for tpr_window, queries in search_passes:
        for query in queries:
            if req_count > 0:
                time.sleep(2.4)
            req_count += 1

            encoded_q = urllib.parse.quote(query)
            url = (
                f"https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
                f"?keywords={encoded_q}&location=Gauteng%2C%20South%20Africa&f_TPR={tpr_window}&sortBy=DD&start=0"
            )
            raw_html = make_request(url, timeout=10)
            if not raw_html:
                time.sleep(4.5)
                raw_html = make_request(url, timeout=10)
            if not raw_html:
                continue

            cards = re.findall(r"<li[^>]*>(.*?)</li>", raw_html, re.DOTALL)
            for card in cards:
                urn_m = re.search(r'data-entity-urn="urn:li:jobPosting:(\d+)"', card)
                if not urn_m:
                    continue
                li_id = urn_m.group(1)
                if li_id in seen_urns:
                    continue
                seen_urns.add(li_id)

                title_m = re.search(r'<h3 class="base-search-card__title">\s*(.*?)\s*</h3>', card, re.DOTALL)
                comp_m = re.search(
                    r'<h4 class="base-search-card__subtitle">\s*(?:<a[^>]*>)?\s*(.*?)\s*(?:</a>)?\s*</h4>',
                    card,
                    re.DOTALL,
                )
                loc_m = re.search(r'<span class="job-search-card__location">\s*(.*?)\s*</span>', card, re.DOTALL)
                link_m = re.search(r'href="(https://[a-z.]*linkedin\.com/jobs/view/[^"?]+)', card)
                time_m = re.search(r'<time[^>]*datetime="([^"]*)"[^>]*>\s*(.*?)\s*</time>', card, re.DOTALL)

                title = strip_html(title_m.group(1)) if title_m else ""
                company = strip_html(comp_m.group(1)) if comp_m else "Unknown"
                location = strip_html(loc_m.group(1)) if loc_m else "South Africa"
                job_url = link_m.group(1).strip() if link_m else f"https://za.linkedin.com/jobs/view/{li_id}"
                iso_date = time_m.group(1).strip() if time_m else ""
                rel_age = strip_html(time_m.group(2)) if time_m else ""

                if not title:
                    continue

                if "south africa" not in location.lower():
                    location = f"{location}, South Africa"

                raw_cards.append({
                    "li_id": li_id,
                    "id": generate_job_hash(company, title, job_url),
                    "company": company,
                    "title": title,
                    "location": location,
                    "url": job_url,
                    "published_at": parse_relative_time(rel_age, iso_date),
                    "source": "linkedin_sa",
                })

    # Phase 2: Enrich only unseen candidate cards with full job descriptions
    discovered_jobs = []
    for item in raw_cards:
        description = ""
        if not is_job_seen(item["id"], item["company"], item["title"]) and _is_candidate_card(item["title"], item["company"]):
            time.sleep(2.0)
            description = fetch_linkedin_job_description(item["li_id"])

        item["description"] = description
        discovered_jobs.append(item)

    logger.info(f"LinkedIn SA: Retrieved {len(discovered_jobs)} fresh (<48h) postings across all 7 career tracks.")
    return discovered_jobs
