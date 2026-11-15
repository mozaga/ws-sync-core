"""
Lever ATS Fetcher.
Pulls real-time job openings from Lever public posting APIs.
"""

from fetchers.base import fetch_json, parse_to_epoch
from database import generate_job_hash


def fetch_lever_jobs(company: str) -> list:
    """
    Fetches all open positions for a company on Lever.
    Example: 'kraken', 'spotify', 'buffer'
    """
    url = f"https://api.lever.co/v0/postings/{company}?mode=json"
    data = fetch_json(url)

    if not isinstance(data, list):
        return []

    jobs = []
    for item in data:
        title = item.get("text", "")
        job_id = str(item.get("id", ""))
        url = item.get("hostedUrl", f"https://jobs.lever.co/{company}/{job_id}")
        
        categories = item.get("categories", {})
        location = categories.get("location", "Remote / Unspecified")
        commitment = categories.get("commitment", "Full-time")
        
        description = item.get("descriptionPlain", "")

        clean_job = {
            "id": generate_job_hash(company, title, url),
            "company": company.capitalize(),
            "title": title,
            "location": f"{location} ({commitment})",
            "url": url,
            "description": description,
            "published_at": parse_to_epoch(item.get("createdAt")),
            "source": f"lever:{company}"
        }
        jobs.append(clean_job)

    return jobs
