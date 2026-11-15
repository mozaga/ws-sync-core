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


def fetch_greenhouse_jobs(board_token: str) -> list:
    """
    Fetches all open positions for a company board token on Greenhouse.
    Example: 'yoco', 'luno', 'stitch', 'canonical'
    """
    url = f"https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true"
    data = fetch_json(url)
    
    if not data or "jobs" not in data:
        # Fallback without content parameter if content=true is restricted
        data = fetch_json(f"https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs")
        if not data or "jobs" not in data:
            return []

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
            "id": generate_job_hash(board_token, title, url),
            "company": board_token.capitalize(),
            "title": title,
            "location": location_name,
            "url": url,
            "description": description,
            "published_at": parse_to_epoch(raw_updated),
            "source": f"greenhouse:{board_token}"
        }
        jobs.append(clean_job)

    return jobs
