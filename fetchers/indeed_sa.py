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

INDEED_SA_QUERIES = [
    'Business Analyst OR "Process Analyst" OR "Commercial Analyst" OR "Business Process"',
    '"Operations Manager" OR "Operations Specialist" OR "Business Operations" OR "Strategy Analyst"',
    '"Marketing Manager" OR "Brand Manager" OR "Marketing Specialist" OR "Marketing Coordinator"',
    '"Digital Marketing" OR "Performance Marketing" OR "Growth Marketing" OR "Paid Media"',
    '"CRM Manager" OR "Campaign Manager" OR "Lifecycle Marketing" OR "Loyalty Manager"',
    '"Communications Manager" OR "Communications Specialist" OR "Corporate Communications" OR "Public Relations"',
    '"Content Strategist" OR "Content Manager" OR "Social Media Manager" OR "Community Manager"',
    '"Customer Experience" OR "Customer Success Manager" OR "Customer Journey" OR "Client Success"',
    '"Product Manager" OR "Product Owner" OR "Product Analyst" OR "Product Specialist"',
    '"Project Manager" OR "Program Manager" OR "Programme Manager" OR "Service Delivery Manager"',
    '"Data Analyst" OR "BI Analyst" OR "Business Intelligence" OR "Customer Insights" OR "Market Research"',
    '"Strategic Communications" OR "Marketing Degree" OR "Customer Service Manager" OR "Change Management"',
]

GRAPHQL_TEMPLATE = """
query GetJobData {{
  jobSearch(
    what: {what}
    location: {{where: "Johannesburg, Gauteng", radius: 50, radiusUnit: MILES}}
    limit: 35
    sort: DATE
    filters: [{{ date: {{ field: "dateOnIndeed", start: "48h" }} }}]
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
    Fetches fresh (<48h) South African job listings directly from Indeed ZA's mobile GraphQL API.
    """
    seen_keys = set()
    discovered_jobs = []

    for idx, q in enumerate(INDEED_SA_QUERIES):
        if idx > 0:
            time.sleep(0.8)

        gql = GRAPHQL_TEMPLATE.format(what=json.dumps(q, ensure_ascii=False))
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
            location = f"{city}, South Africa" if city else "South Africa"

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

    logger.info(f"Indeed SA (GraphQL): Retrieved {len(discovered_jobs)} fresh (<48h) postings.")
    return discovered_jobs
