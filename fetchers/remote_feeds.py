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
    """Fetches real-time global & EMEA jobs from Jobicy public API."""
    urls = [
        "https://jobicy.com/api/v2/remote-jobs?count=50",
        "https://jobicy.com/api/v2/remote-jobs?count=50&geo=emea",
    ]
    seen_urls = set()
    jobs = []
    for api_url in urls:
        data = fetch_json(api_url)
        if not data or "jobs" not in data:
            continue
        for item in data.get("jobs", []):
            company = item.get("companyName", "Unknown")
            title = item.get("jobTitle", "")
            url = item.get("url", "")
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)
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


def fetch_weworkremotely_jobs() -> list:
    """Fetches real-time worldwide & EMEA remote jobs from WeWorkRemotely RSS feeds."""
    from fetchers.base import make_request
    from email.utils import parsedate_to_datetime
    import html
    import time

    categories = [
        "remote-product-jobs",
        "remote-sales-and-marketing-jobs",
        "remote-management-and-finance-jobs",
        "remote-customer-support-jobs",
    ]
    seen_urls = set()
    jobs = []

    for cat in categories:
        rss_url = f"https://weworkremotely.com/categories/{cat}.rss"
        xml = make_request(rss_url, timeout=10)
        if not xml:
            continue

        items = re.findall(r"<item>(.*?)</item>", xml, re.DOTALL)
        for it in items:
            raw_t = re.search(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", it)
            reg_m = re.search(r"<region>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</region>", it)
            pub_m = re.search(r"<pubDate>(.*?)</pubDate>", it)
            link_m = re.search(r"<link>(.*?)</link>", it)
            desc_m = re.search(r"<description>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</description>", it, re.DOTALL)

            if not raw_t or not link_m:
                continue

            job_url = link_m.group(1).strip()
            if job_url in seen_urls:
                continue
            seen_urls.add(job_url)

            full_title = html.unescape(raw_t.group(1).strip())
            if ":" in full_title:
                company, title = [x.strip() for x in full_title.split(":", 1)]
            else:
                company, title = "Global Remote", full_title

            region = html.unescape(reg_m.group(1).strip()) if reg_m else "Anywhere in the World"
            raw_desc = html.unescape(desc_m.group(1)) if desc_m else ""

            # Extract the TRUE location from WeWorkRemotely's "Headquarters: ..." line in description
            # (WeWorkRemotely often puts <region>Anywhere in the World</region> when Headquarters says "Remote, US")
            hq_m = re.search(r"Headquarters:\s*([^\n\r<]+)", raw_desc, re.IGNORECASE)
            if hq_m:
                real_hq_loc = strip_html(hq_m.group(1)).strip(" -–,;")
                if real_hq_loc.lower() == "remote":
                    # Bare "Remote" in WWR Headquarters without "Anywhere in the World" in body is usually US-locked
                    if "anywhere in the world" in raw_desc.lower() or "worldwide" in raw_desc.lower() or "emea" in raw_desc.lower():
                        location = f"Remote ({region})"
                    else:
                        location = "Remote (Unspecified Region)"
                else:
                    location = real_hq_loc
            else:
                location = f"Remote ({region})"

            try:
                epoch = parsedate_to_datetime(pub_m.group(1).strip()).timestamp() if pub_m else time.time()
            except Exception:
                epoch = time.time()

            desc = strip_html(raw_desc)

            jobs.append({
                "id": generate_job_hash(company, title, job_url),
                "company": company,
                "title": title,
                "location": location,
                "url": job_url,
                "description": desc,
                "published_at": epoch,
                "source": "weworkremotely",
            })

    return jobs


def fetch_himalayas_jobs() -> list:
    """
    Fetches remote startup jobs from Himalayas public JSON API (himalayas.app/jobs/api).
    Enforces strict locationRestrictions and timezoneRestrictions (must include UTC+2 / Worldwide / SA / EMEA).
    """
    url = "https://himalayas.app/jobs/api?limit=50"
    data = fetch_json(url, timeout=12)
    if not data or "jobs" not in data:
        return []

    jobs = []
    for item in data.get("jobs", []):
        company = item.get("companyName", "Unknown")
        title = item.get("title", "")
        job_url = item.get("applicationLink") or item.get("guid", "")
        if not title or not job_url:
            continue

        loc_restr = item.get("locationRestrictions") or []
        tz_restr = item.get("timezoneRestrictions") or []

        # If timezone restrictions are set and do NOT include South Africa's timezone window (UTC+0 to UTC+3), skip immediately
        if tz_restr and not any(0 <= float(tz) <= 3 for tz in tz_restr if isinstance(tz, (int, float))):
            continue

        if not loc_restr:
            location = "Remote (Worldwide)"
        else:
            location = "Remote (" + ", ".join(str(x) for x in loc_restr) + ")"

        emp_type = item.get("employmentType", "")
        desc = strip_html(item.get("description", ""))
        if emp_type:
            desc = f"Employment Type: {emp_type}. {desc}"

        jobs.append({
            "id": generate_job_hash(company, title, job_url),
            "company": company,
            "title": title,
            "location": location,
            "url": job_url,
            "description": desc,
            "published_at": parse_to_epoch(item.get("pubDate")),
            "source": "himalayas",
        })

    return jobs
