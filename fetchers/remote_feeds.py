"""
Public Remote Aggregator Fetchers.
Pulls from zero-authentication API endpoints (Arbeitnow, RemoteOK, Himalayas).
"""

from fetchers.base import fetch_json, parse_to_epoch
from database import generate_job_hash
import re


def strip_html(html_text: str) -> str:
    if not html_text:
        return ""
    return re.sub(r'<[^>]+>', ' ', html_text)


def fetch_arbeitnow_jobs() -> list:
    """Fetches real-time jobs from Arbeitnow public API."""
    url = "https://www.arbeitnow.com/api/job-board-api"
    data = fetch_json(url)
    if not data or "data" not in data:
        return []

    jobs = []
    for item in data.get("data", []):
        company = item.get("company_name", "Unknown")
        title = item.get("title", "")
        url = item.get("url", "")
        location = item.get("location", "Remote")
        if item.get("remote"):
            location += " (Remote)"
        desc = strip_html(item.get("description", ""))

        jobs.append({
            "id": generate_job_hash(company, title, url),
            "company": company,
            "title": title,
            "location": location,
            "url": url,
            "description": desc,
            "published_at": parse_to_epoch(item.get("created_at")),
            "source": "arbeitnow"
        })
    return jobs


def fetch_remoteok_jobs() -> list:
    """Fetches real-time jobs from RemoteOK public API."""
    url = "https://remoteok.com/api"
    data = fetch_json(url)
    if not isinstance(data, list):
        return []

    jobs = []
    # RemoteOK index 0 is API terms of service metadata
    for item in data[1:]:
        if not isinstance(item, dict):
            continue
        company = item.get("company", "Unknown")
        title = item.get("position", "")
        url = item.get("url", "")
        location = item.get("location", "Remote Worldwide")
        desc = strip_html(item.get("description", ""))

        jobs.append({
            "id": generate_job_hash(company, title, url),
            "company": company,
            "title": title,
            "location": location,
            "url": url,
            "description": desc,
            "published_at": parse_to_epoch(item.get("epoch") or item.get("date")),
            "source": "remoteok"
        })
    return jobs


def fetch_remotive_jobs() -> list:
    """Fetches real-time jobs from Remotive public API with candidate locations."""
    url = "https://remotive.com/api/remote-jobs?limit=100"
    data = fetch_json(url)
    if not data or "jobs" not in data:
        return []

    jobs = []
    for item in data.get("jobs", []):
        company = item.get("company_name", "Unknown")
        title = item.get("title", "")
        url = item.get("url", "")
        req_location = item.get("candidate_required_location", "Worldwide")
        location = f"Remote ({req_location})"
        desc = strip_html(item.get("description", ""))

        jobs.append({
            "id": generate_job_hash(company, title, url),
            "company": company,
            "title": title,
            "location": location,
            "url": url,
            "description": desc,
            "published_at": parse_to_epoch(item.get("publication_date")),
            "source": "remotive"
        })
    return jobs


def fetch_jobicy_jobs() -> list:
    """Fetches real-time jobs from Jobicy public API."""
    url = "https://jobicy.com/api/v2/remote-jobs?count=50"
    data = fetch_json(url)
    if not data or "jobs" not in data:
        return []

    jobs = []
    for item in data.get("jobs", []):
        company = item.get("companyName", "Unknown")
        title = item.get("jobTitle", "")
        url = item.get("url", "")
        geo = item.get("jobGeo", "Anywhere")
        location = f"Remote ({geo})"
        desc = strip_html(item.get("jobDescription", ""))

        jobs.append({
            "id": generate_job_hash(company, title, url),
            "company": company,
            "title": title,
            "location": location,
            "url": url,
            "description": desc,
            "published_at": parse_to_epoch(item.get("pubDate")),
            "source": "jobicy"
        })
    return jobs
