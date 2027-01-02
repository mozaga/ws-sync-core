"""
Ashby HQ ATS Fetcher.
Pulls real-time job openings from Ashby public job board APIs.
"""

from fetchers.base import fetch_json, parse_to_epoch
from database import generate_job_hash


def fetch_ashby_jobs(board_name: str) -> list:
    """
    Fetches all open positions for a company board on Ashby.
    Example: 'posthog', 'linear', 'ramp', 'deel'
    """
    url = f"https://api.ashbyhq.com/posting-api/job-board/{board_name}"
    data = fetch_json(url)
    if not data or "jobs" not in data:
        return []

    SA_ASHBY_BOARDS = {"ozow"}
    jobs = []
    for item in data.get("jobs", []):
        if not item.get("isListed", True):
            continue

        title = item.get("title", "")
        job_url = item.get("jobUrl") or item.get("applyUrl", "")
        location = item.get("location", "Remote")
        if item.get("isRemote"):
            if board_name.lower() in SA_ASHBY_BOARDS:
                location = "Remote, South Africa"
            elif "remote" not in location.lower():
                location = f"{location} (Remote)"
        elif board_name.lower() in SA_ASHBY_BOARDS and "south africa" not in location.lower():
            location = f"{location}, South Africa"

        emp_type = item.get("employmentType", "")
        desc = item.get("descriptionPlain") or item.get("descriptionHtml", "")
        if emp_type:
            desc = f"Employment Type: {emp_type}. {desc}"

        published_at = parse_to_epoch(item.get("publishedAt"))

        jobs.append({
            "id": generate_job_hash(board_name, title, job_url),
            "company": board_name.capitalize(),
            "title": title,
            "location": location,
            "url": job_url,
            "description": desc,
            "published_at": published_at,
            "source": f"ashby:{board_name}",
        })

    return jobs
