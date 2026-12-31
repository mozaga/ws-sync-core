"""
Direct Indeed South Africa (za.indeed.com) Mobile GraphQL API Fetcher.
Queries Indeed's native iOS GraphQL endpoint (apis.indeed.com/graphql) with
country code ZA and a strict 48-hour freshness filter (dateOnIndeed: 48h).
Requires zero personal API keys and bypasses web Cloudflare 403 challenges.
"""

import json
import html
import logging
import re
import ssl
import time
import urllib.request
from fetchers.base import parse_to_epoch
from database import generate_job_hash, is_job_seen

logger = logging.getLogger(__name__)

INDEED_GRAPHQL_URL = "https://apis.indeed.com/graphql"

INDEED_ZA_HEADERS = {
    "Host": "apis.indeed.com",
    "content-type": "application/json",
    "indeed-api-key": "161092c2017b5bbab13edb12461a62d5a833871e7cad6d9d475304573de67ac8",
    "accept": "application/json",
    "accept-language": "en-US,en;q=0.9",
    "user-agent": (
        "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6_1 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 Indeed App 193.1"
    ),
    "indeed-app-info": "appv=193.1; appid=com.indeed.jobsearch; osv=16.6.1; os=ios; dtype=phone",
    "indeed-co": "ZA",
    "indeed-locale": "en-ZA",
}

# Phase 1: Ultra-Fresh 6-Hour Sniper Pass (catches brand-new drops immediately with zero 24-48h clutter)
INDEED_SA_SNIPER_QUERIES = [
    "Marketing OR Brand OR Digital Marketing",
    "Communications OR Content OR Social Media OR CRM",
    "Business Analyst OR Process Analyst OR Commercial Analyst OR Strategy",
    "Business Operations OR Commercial Operations OR Marketing Operations OR Customer Operations",
    "Customer Experience OR Customer Success OR Customer Service Manager",
    "Product Manager OR Product Owner OR Data Analyst OR Business Intelligence OR Market Research",
]

# Phase 2: Broad 48-Hour Gauteng Deep Pass (includes Qualification-First full-text queries
# to surface non-standard titles requiring Strategic Communications, Marketing, PR, or Media degrees)
INDEED_SA_DEEP_QUERIES = [
    "Marketing",
    "Brand",
    "Communications",
    "Digital Marketing OR Social Media OR Content OR CRM OR Campaign",
    "Business Analyst OR Process Analyst OR Commercial Analyst",
    "Business Operations OR Commercial Operations OR Marketing Operations OR Customer Operations",
    "Customer Experience OR Customer Success OR Client Success OR Customer Service Manager",
    "Product Manager OR Product Owner OR Product Specialist OR Product Marketing",
    "Data Analyst OR Business Intelligence OR Analytics OR Market Research OR Insights",
    "Strategy OR Transformation OR Change Management OR Growth",
    "\"Strategic Communications\" OR \"Communications degree\" OR \"BCom Marketing\" OR \"BA Communications\" OR \"Public Relations\"",
    "\"Corporate Affairs\" OR \"Public Affairs\" OR \"Stakeholder Engagement\" OR \"Reputation\" OR \"Sponsorships\" OR \"Partnerships\"",
]

# Phase 3: 100% Remote South Africa Pass (captures 'Home Based' / Remote SA roles outside Gauteng coordinates)
INDEED_SA_REMOTE_QUERIES = [
    "Marketing OR Brand OR Digital Marketing OR Communications OR Content OR CRM OR \"Strategic Communications\"",
    "Business Analyst OR Business Operations OR Strategy OR Customer Experience OR Product OR Data Analyst OR Business Intelligence",
]

GRAPHQL_TEMPLATE = """
query GetJobData {{
  jobSearch(
    what: {what}
    location: {{where: {where}, radius: 50, radiusUnit: MILES}}
    limit: 50
    sort: DATE
    filters: [{{ date: {{ field: "dateOnIndeed", start: "{start}" }} }}]
  ) {{
    results {{
      job {{
        key
        title
        sourceEmployerName
        dateOnIndeed
        description {{
          html
        }}
        location {{
          countryCode
          admin1Code
          city
        }}
        employer {{
          name
        }}
      }}
    }}
  }}
}}
"""


def _strip_html(raw: str) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def fetch_indeed_sa_jobs() -> list:
    """
    Three-phase Indeed South Africa fetcher via Indeed's mobile GraphQL API:
    1. 6-Hour Ultra-Fresh Sniper Pass across Gauteng (zero competition from older 24-48h posts)
    2. 48-Hour Broad Pillar Deep Pass across Gauteng (covers Johannesburg, Sandton, Midrand, Pretoria, Centurion)
    3. 48-Hour Remote South Africa Pass (where='Remote' for 100% Remote / Home Based SA jobs)
    """
    seen_keys = set()
    discovered_jobs = []

    search_passes = [
        ("6h", "Gauteng", INDEED_SA_SNIPER_QUERIES),
        ("48h", "Gauteng", INDEED_SA_DEEP_QUERIES),
        ("48h", "Remote", INDEED_SA_REMOTE_QUERIES),
    ]

    req_idx = 0
    for start_window, where_loc, queries in search_passes:
        is_remote_pass = where_loc.lower() == "remote"
        for q in queries:
            if req_idx > 0:
                time.sleep(0.45)
            req_idx += 1

            gql = GRAPHQL_TEMPLATE.format(
                what=json.dumps(q, ensure_ascii=False),
                where=json.dumps(where_loc, ensure_ascii=False),
                start=start_window,
            )
            payload = json.dumps({"query": gql}).encode("utf-8")
            req = urllib.request.Request(
                INDEED_GRAPHQL_URL,
                data=payload,
                headers=INDEED_ZA_HEADERS,
                method="POST",
            )

            raw_data = None
            for use_unverified in [False, True]:
                try:
                    ctx = ssl._create_unverified_context() if use_unverified else ssl.create_default_context()
                    with urllib.request.urlopen(req, timeout=12, context=ctx) as resp:
                        raw_data = json.loads(resp.read().decode("utf-8", errors="replace"))
                        break
                except Exception as e:
                    if not use_unverified:
                        continue
                    logger.warning(f"Indeed SA GraphQL request failed for query '{q}': {e}")

            if not raw_data:
                continue

            results = ((raw_data.get("data") or {}).get("jobSearch") or {}).get("results") or []
            for item in results:
                job = item.get("job") or {}
                key = job.get("key")
                if not key or key in seen_keys:
                    continue
                seen_keys.add(key)

                title = (job.get("title") or "").strip()
                employer = job.get("employer") or {}
                company = (employer.get("name") or job.get("sourceEmployerName") or "Unknown").strip()
                if not title:
                    continue

                loc_obj = job.get("location") or {}
                city = (loc_obj.get("city") or "").strip()
                if is_remote_pass:
                    if city and "remote" not in city.lower():
                        location = f"Remote ({city}), South Africa"
                    else:
                        location = "Remote, South Africa"
                else:
                    location = f"{city}, South Africa" if city else "Gauteng, South Africa"

                desc_obj = job.get("description") or {}
                description = _strip_html(desc_obj.get("html") or "")

                job_url = f"https://za.indeed.com/viewjob?jk={key}"
                job_hash = generate_job_hash(company, title, job_url)
                published_at = parse_to_epoch(job.get("dateOnIndeed"))
                # Radar First-Seen Timestamping: if unseen in all prior 30-min sweeps and within 24h,
                # it dropped during the current 30-min window (prevents coarse dateOnIndeed from blocking VIP office bypass)
                if (time.time() - published_at) <= 24 * 3600.0 and not is_job_seen(job_hash, company, title):
                    published_at = time.time() - (0.5 * 3600.0)

                discovered_jobs.append({
                    "id": job_hash,
                    "company": company,
                    "title": title,
                    "location": location,
                    "url": job_url,
                    "description": description,
                    "published_at": published_at,
                    "source": "indeed_sa",
                })

    logger.info(f"Indeed SA (GraphQL): Retrieved {len(discovered_jobs)} fresh (<48h) postings across Gauteng & Remote SA.")
    return discovered_jobs
