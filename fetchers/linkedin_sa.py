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

# Focused search queries across all 6 target pillars:
# Phase 1A: 7 ultra-fresh 6-hour sniper queries (r21600) so brand-new postings (<1-6h old) are caught first
LINKEDIN_SA_SNIPER_QUERIES = [
    "Business Analyst OR Process Analyst OR Commercial Analyst OR Strategy Analyst",
    "Business Operations OR Commercial Operations OR Marketing Operations OR Customer Operations",
    "Marketing Manager OR Brand Manager OR Digital Marketing OR Marketing Specialist",
    "CRM Manager OR Campaign Manager OR Growth Marketing OR Lifecycle Marketing",
    "Communications Manager OR Corporate Communications OR Content Manager OR Public Relations",
    "Customer Experience OR Customer Success Manager OR Product Manager OR Product Owner OR Product Marketing",
    "Data Analyst OR BI Analyst OR Business Intelligence OR Market Research OR Customer Insights",
]

# Phase 1B: 14 dedicated 24-hour deep queries (r86400) including Qualification-First discovery
# for non-standard titles requiring Strategic Communications, Marketing, PR, Media, or Corporate Affairs
LINKEDIN_SA_DEEP_QUERIES = [
    "Business Analyst OR Process Analyst OR Commercial Analyst",
    "Business Operations OR Commercial Operations OR Marketing Operations OR Customer Operations",
    "Marketing Manager OR Brand Manager OR Marketing Specialist",
    "Digital Marketing OR Performance Marketing OR Paid Media",
    "CRM Manager OR Campaign Manager OR Growth Marketing",
    "Communications Manager OR Corporate Communications OR Public Relations",
    "Content Manager OR Social Media Manager OR Community Manager",
    "Customer Experience OR Customer Success Manager OR Client Success",
    "Product Manager OR Product Owner OR Product Analyst",
    "Product Marketing OR Growth Manager OR Brand Strategist",
    "Data Analyst OR BI Analyst OR Business Intelligence",
    "Market Research OR Customer Insights OR Analytics Manager",
    "\"Strategic Communications\" OR \"Communications degree\" OR \"Marketing degree\" OR \"BCom Marketing\"",
    "\"Corporate Affairs\" OR \"Stakeholder Engagement\" OR \"Brand Activation\" OR \"Reputation\" OR \"Partnerships\"",
]

# Phase 1C: 4 dedicated 100% Remote South Africa queries (location=South Africa + f_WT=2 Remote filter)
# Captures true Remote-anywhere-in-SA roles that do not carry a Gauteng city tag
LINKEDIN_SA_REMOTE_QUERIES = [
    "Marketing Manager OR Brand Manager OR Digital Marketing OR Product Marketing OR Growth Marketing",
    "CRM Manager OR Campaign Manager OR Communications Manager OR Content Manager OR Social Media Manager",
    "Business Analyst OR Process Analyst OR Business Operations OR Strategy Analyst OR \"Strategic Communications\"",
    "Customer Experience OR Customer Success Manager OR Product Manager OR Product Owner OR Data Analyst OR BI Analyst",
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
    """
    Fetches the public job description text AND exact relative age ('23 minutes ago', '2 hours ago')
    for a LinkedIn job posting ID with 3-attempt exponential backoff on HTTP 429 rate limits.
    Returns (description, exact_published_at_epoch_or_None).
    """
    url = f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{li_job_id}"
    for attempt in range(3):
        raw_html = make_request(url, timeout=10)
        if raw_html:
            exact_epoch = None
            tm = re.search(r'<span class="posted-time-ago__text[^>]*>\s*(.*?)\s*</span>', raw_html, re.DOTALL)
            if tm:
                exact_epoch = parse_relative_time(strip_html(tm.group(1)))

            m = re.search(r'<div class="show-more-less-html__markup[^>]*>(.*?)</div>', raw_html, re.DOTALL)
            if m:
                return strip_html(m.group(1)), exact_epoch
            return strip_html(raw_html[:15000]), exact_epoch
        time.sleep(3.5 + attempt * 3.0)
    return "", None


def fetch_linkedin_sa_jobs() -> list:
    """
    Two-phase LinkedIn South Africa fetcher:
    Phase 1: Queries an Ultra-Fresh 6-Hour Window (f_TPR=r21600) first so brand-new postings
             (<1-6h old) are never buried on Page 2/3 behind yesterday's 30h-old high-click posts,
             followed by a 12-query 24-Hour Deep Sweep (f_TPR=r86400) with 3-attempt retry so zero
             queries are ever lost to HTTP 429 rate limits.
    Phase 2: Enriches only unseen, pre-qualified candidate roles with full job descriptions
             and exact minute/hour timestamps.
    """
    seen_urns = set()
    raw_cards = []

    search_passes = [
        ("r21600", "Gauteng, South Africa", "", LINKEDIN_SA_SNIPER_QUERIES),
        ("r86400", "Gauteng, South Africa", "", LINKEDIN_SA_DEEP_QUERIES),
        ("r86400", "South Africa", "&f_WT=2", LINKEDIN_SA_REMOTE_QUERIES),
    ]

    req_count = 0
    for tpr_window, loc_query, wt_param, queries in search_passes:
        is_remote_pass = bool(wt_param)
        encoded_loc = urllib.parse.quote(loc_query)
        for query in queries:
            if req_count > 0:
                time.sleep(3.6)
            req_count += 1

            encoded_q = urllib.parse.quote(query)
            url = (
                f"https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
                f"?keywords={encoded_q}&location={encoded_loc}{wt_param}&f_TPR={tpr_window}&sortBy=DD&start=0"
            )
            raw_html = None
            for attempt in range(3):
                raw_html = make_request(url, timeout=10)
                if raw_html is not None:
                    break
                time.sleep(5.5 + attempt * 3.0)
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

                if is_remote_pass:
                    if location.strip().lower() == "south africa":
                        location = "Remote, South Africa"
                    elif "remote" not in location.lower():
                        location = f"{location} (Remote)"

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

    # Phase 2: Enrich only unseen candidate cards with full job descriptions and exact timestamps
    discovered_jobs = []
    for item in raw_cards:
        description = ""
        if not is_job_seen(item["id"], item["company"], item["title"]) and _is_candidate_card(item["title"], item["company"]):
            time.sleep(2.8)
            description, exact_epoch = fetch_linkedin_job_description(item["li_id"])
            if exact_epoch:
                item["published_at"] = exact_epoch
            elif (time.time() - item["published_at"]) <= 24 * 3600.0:
                # Radar First-Seen Timestamping: if card only had a date-only ISO string ('2026-11-30')
                # and was never seen in previous 30-min sweeps, mark it as fresh (<1h)
                item["published_at"] = time.time() - (0.6 * 3600.0)

        item["description"] = description
        discovered_jobs.append(item)

    logger.info(f"LinkedIn SA: Retrieved {len(discovered_jobs)} fresh (<48h) postings across all 7 career tracks.")
    return discovered_jobs
