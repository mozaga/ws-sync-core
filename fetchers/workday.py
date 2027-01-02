"""
Dedicated Workday CXS ATS Fetcher (fetchers/workday.py).
First-class Workday ATS integration alongside Greenhouse, Lever, and Ashby.

Design engineered specifically for Workday's real-world API behavior:
  1. South Africa-native Workday portals (FirstRand/FNB/RMB, Absa, Old Mutual, Pick n Pay,
     Tiger Brands) use searchText="" so Workday returns TRUE chronological newest-first order
     (passing "South Africa" switches Workday to relevance sort and hides new postings behind
     30-day-old results!). Polled EVERY 30-minute sweep.
  2. Global-in-SA Workday hubs (Visa, Mastercard, Salesforce, NTT DATA, PwC, Relx/LexisNexis,
     Unilever, AB InBev/SAB, LSEG, Accenture, Citi, HP, Novartis, Diageo) alternate in two
     clean hourly halves (:00 and :30) with polite 4.2s spacing and 6s single retry on 429,
     eliminating Workday's global per-IP burst throttling while running completely in parallel
     with LinkedIn inside GitHub Actions.
  3. Enriches unseen fresh candidate titles (including non-standard qualification-rescue titles)
     via Workday's detail JSON endpoint to extract full descriptions and resolve multi-location cards.
"""

import re
import ssl
import json
import html
import time
import logging
import urllib.request
import urllib.error
from datetime import datetime
from fetchers.base import fetch_json, parse_to_epoch, DEFAULT_HEADERS
from database import generate_job_hash, is_job_seen
from config import (
    TARGET_BOARDS,
    TARGET_ROLE_PATTERNS,
    QUALIFICATION_TITLE_ANCHORS,
    PROFESSIONAL_ROLE_NOUNS,
    DISQUALIFIED_ROLE_PATTERNS,
    SALES_DISQUALIFIERS,
    SA_LOCATION_KEYWORDS,
)

logger = logging.getLogger(__name__)

_TARGET_COMPILED = [re.compile(p, re.IGNORECASE) for p in TARGET_ROLE_PATTERNS]
_ANCHOR_COMPILED = [re.compile(p, re.IGNORECASE) for p in QUALIFICATION_TITLE_ANCHORS]
_PROF_COMPILED = [re.compile(p, re.IGNORECASE) for p in PROFESSIONAL_ROLE_NOUNS]
_DISQ_COMPILED = [re.compile(p, re.IGNORECASE) for p in DISQUALIFIED_ROLE_PATTERNS + SALES_DISQUALIFIERS]


def _clean_text(raw: str) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)
    text = re.sub(r"<script[^>]*>.*?</script>", " ", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<style[^>]*>.*?</style>", " ", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _title_looks_relevant(title: str) -> bool:
    tl = (title or "").lower()
    if any(p.search(tl) for p in _DISQ_COMPILED):
        return False
    if any(p.search(tl) for p in _TARGET_COMPILED):
        return True
    return any(p.search(tl) for p in _PROF_COMPILED) and any(p.search(tl) for p in _ANCHOR_COMPILED)


def _location_matches_sa_target(loc: str) -> bool:
    ll = (loc or "").lower().strip()
    if not ll:
        return True
    if any(k in ll for k in ("remote", "work from home", "wfh", "virtual", "hybrid", "locations", "multiple", "home based", "home-based")):
        return True
    if any(k in ll for k in SA_LOCATION_KEYWORDS):
        return True
    if ll in ("south africa", "za", "south africa (za)", "gp, za", "gauteng, za"):
        return True
    return False


def parse_workday_posted_on(date_str: str) -> tuple:
    """
    Parses Workday CXS 'postedOn' labels into (epoch_seconds, is_coarse_date).
    Examples: 'Posted Today', 'Posted Yesterday', 'Posted 2 Days Ago', 'Posted 30+ Days Ago', None.
    """
    now = time.time()
    if not date_str:
        # Some Workday sites (e.g. FirstRand, Pick n Pay) omit postedOn on list cards;
        # treat as unseen fresh candidate so detail enrichment / first-seen tracking handles it.
        return now - 3600.0, True

    t = _clean_text(date_str).strip()
    tl = t.lower()

    if "today" in tl or "just now" in tl:
        return now - 1800.0, True
    if "yesterday" in tl:
        return now - (24.0 * 3600.0), True

    m = re.search(r"(\d+)\+?\s*(day|hour|hr|minute|min|week|month)", tl)
    if m:
        val = float(m.group(1))
        unit = m.group(2)
        if unit.startswith("min"):
            return now - (val * 60.0), False
        if unit.startswith("h"):
            return now - (val * 3600.0), False
        if unit.startswith("d"):
            if val == 2.0:
                return now - (44.0 * 3600.0), True
            return now - (val * 86400.0), True
        if unit.startswith("w"):
            return now - (val * 7.0 * 86400.0), True
        if unit.startswith("m"):
            return now - (val * 30.0 * 86400.0), True

    if "T" in t:
        return parse_to_epoch(t), False
    return now - (7.0 * 86400.0), True


def _workday_post_json(url: str, host: str, site: str, payload: dict, timeout: int = 9):
    """Executes a Workday CXS POST request with Origin/Referer and single gentle 429 retry."""
    headers = DEFAULT_HEADERS.copy()
    headers.update({
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Origin": f"https://{host}",
        "Referer": f"https://{host}/{site}",
    })
    data_bytes = json.dumps(payload).encode("utf-8")
    ctx = ssl._create_unverified_context()

    for attempt in range(2):
        req = urllib.request.Request(url, data=data_bytes, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                return json.loads(resp.read().decode("utf-8", errors="replace")), 200
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt == 0:
                time.sleep(6.0)
                continue
            return None, e.code
        except Exception:
            return None, 0
    return None, 0


def select_workday_batch(all_portals: list, utc_now: datetime = None) -> list:
    """
    Always polls Tier-1 SA-native Workday portals (every 30-min sweep), and splits
    Tier-2 global-in-SA Workday hubs cleanly across the :00 and :30 sweeps so every
    run stays well inside Workday's per-IP rate budget (~12 portals per sweep).
    """
    now_dt = utc_now or datetime.utcnow()
    tier1 = [p for p in all_portals if p.get("tier", 2) == 1]
    tier2 = [p for p in all_portals if p.get("tier", 2) != 1]

    half_idx = 0 if now_dt.minute < 30 else 1
    mid = (len(tier2) + 1) // 2
    tier2_slice = tier2[:mid] if half_idx == 0 else tier2[mid:]
    return tier1 + tier2_slice


def fetch_workday_jobs(poll_all: bool = False) -> list:
    """
    Polls verified South African & Gauteng-hub Workday CXS portals.
    Returns normalized job dicts compatible with run.py and matcher.py.
    """
    all_portals = TARGET_BOARDS.get("workday", [])
    if not all_portals:
        return []

    portals = all_portals if poll_all else select_workday_batch(all_portals)
    is_weekend_bridge = datetime.utcnow().weekday() in (6, 0)
    max_age_seconds = (72.0 if is_weekend_bridge else 48.0) * 3600.0

    jobs = []
    seen_ids = set()
    ok_count = 0
    throttled_count = 0
    now = time.time()

    for idx, portal in enumerate(portals):
        if idx > 0:
            time.sleep(4.2)

        company = portal["company"]
        host = portal["host"]
        tenant = portal["tenant"]
        site = portal["site"]
        search_text = portal.get("search_text", "")
        is_sa_native = portal.get("tier", 2) == 1

        cxs_url = f"https://{host}/wday/cxs/{tenant}/{site}/jobs"
        # Fetch Page 1 (and Page 2 for SA-native tenants if Page 1 is still fresh)
        max_pages = 2 if is_sa_native else 1
        portal_succeeded = False
        detail_fetches = 0

        for page_num in range(max_pages):
            if page_num > 0:
                time.sleep(3.5)

            payload = {
                "appliedFacets": {},
                "limit": 20,
                "offset": page_num * 20,
                "searchText": search_text,
            }
            data, status = _workday_post_json(cxs_url, host, site, payload, timeout=9)
            if status == 429:
                throttled_count += 1
                break
            if not data or "jobPostings" not in data:
                break

            portal_succeeded = True
            postings = data.get("jobPostings", [])
            if not postings:
                break

            fresh_on_page = 0
            for item in postings:
                title = (item.get("title") or "").strip()
                ext_path = (item.get("externalPath") or "").strip()
                if not title or not ext_path:
                    continue

                posted_on = item.get("postedOn") or ""
                published_at, is_coarse = parse_workday_posted_on(posted_on)
                if (now - published_at) > max_age_seconds:
                    continue
                fresh_on_page += 1

                loc_text = (item.get("locationsText") or "").strip()
                if not loc_text:
                    loc_text = "South Africa"
                elif "south africa" not in loc_text.lower() and not any(k in loc_text.lower() for k in ("remote", "locations")):
                    loc_text = f"{loc_text}, South Africa"

                if not _location_matches_sa_target(loc_text):
                    continue

                job_url = f"https://{host}/{site}{ext_path}"
                job_id = generate_job_hash(company, title, job_url)
                if job_id in seen_ids:
                    continue

                # Radar First-Seen Timestamping for unseen same-day Workday drops
                if is_coarse and (now - published_at) <= 12.0 * 3600.0 and not is_job_seen(job_id, company, title):
                    published_at = now - 1800.0

                description = ""
                if detail_fetches < 3 and _title_looks_relevant(title) and not is_job_seen(job_id, company, title):
                    time.sleep(1.5)
                    det_url = f"https://{host}/wday/cxs/{tenant}/{site}{ext_path}"
                    det = fetch_json(det_url, headers={"Origin": f"https://{host}", "Referer": job_url}, timeout=8)
                    detail_fetches += 1
                    if det:
                        info = det.get("jobPostingInfo") or {}
                        description = _clean_text(info.get("jobDescription") or "")[:5500]
                        det_loc = (info.get("location") or "").strip()
                        if det_loc and ("locations" in loc_text.lower() or loc_text == "South Africa"):
                            loc_text = f"{det_loc}, South Africa" if "south africa" not in det_loc.lower() else det_loc
                        # If list card omitted postedOn, verify true startDate from detail JSON when available
                        if not posted_on and info.get("startDate"):
                            start_epoch = parse_to_epoch(info.get("startDate"))
                            if (now - start_epoch) > max_age_seconds:
                                continue

                seen_ids.add(job_id)
                jobs.append({
                    "id": job_id,
                    "company": company,
                    "title": title,
                    "location": loc_text,
                    "url": job_url,
                    "description": description,
                    "published_at": published_at,
                    "source": f"workday:{company}",
                })

            # Only advance to Page 2 if the entire Page 1 was fresh (and total > 20)
            if fresh_on_page < len(postings) or data.get("total", 0) <= (page_num + 1) * 20:
                break

        if portal_succeeded:
            ok_count += 1

    logger.info(
        f"Workday ATS: polled {ok_count}/{len(portals)} portals cleanly "
        f"({throttled_count} rate-limited) -> {len(jobs)} fresh Gauteng/Remote jobs."
    )
    return jobs
