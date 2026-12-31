"""
Greenhouse ATS Fetcher.
Pulls real-time job openings from Greenhouse public board APIs.
"""

from fetchers.base import fetch_json, parse_to_epoch
from database import generate_job_hash
import re


def strip_html(html_text: str) -> str:
    if not html_text:
        return ""
    return re.sub(r'<[^>]+>', ' ', html_text)


BOARD_DISPLAY_NAMES = {
    "takealotcom": "Takealot",
    "takealotgroup": "Takealot",
    "entersekt": "Entersekt",
    "luno": "Luno",
    "offerzen": "OfferZen",
    "remotecom": "Remote",
    "gitlab": "GitLab",
    "godaddy": "GoDaddy",
    "canonical": "Canonical",
    "elastic": "Elastic",
    "binance": "Binance",
    "wikimedia": "Wikimedia Foundation",
}


def fetch_greenhouse_jobs(board_token: str) -> list:
    """
    Fetches all open positions for a company board token on Greenhouse.
    Example: 'canonical', 'gitlab', 'elastic', 'takealotcom'
    """
    url = f"https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true"
    data = fetch_json(url)
    
    if not data or "jobs" not in data:
        return []

    company_name = BOARD_DISPLAY_NAMES.get(board_token.lower(), board_token.capitalize())
    jobs = []
    for item in data.get("jobs", []):
        title = item.get("title", "")
        job_id = str(item.get("id", ""))
        url = item.get("absolute_url", f"https://boards.greenhouse.io/{board_token}/jobs/{job_id}")
        location_obj = item.get("location", {})
        location_name = location_obj.get("name", "Remote / Unspecified")
        raw_content = item.get("content", "")
        description = strip_html(raw_content)
        raw_updated = item.get("updated_at") or item.get("created_at")

        clean_job = {
            "id": generate_job_hash(company_name, title, url),
            "company": company_name,
            "title": title,
            "location": location_name,
            "url": url,
            "description": description,
            "published_at": parse_to_epoch(raw_updated),
            "source": f"greenhouse:{board_token}"
        }
        jobs.append(clean_job)

    return jobs
