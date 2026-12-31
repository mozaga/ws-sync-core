"""
Direct South African Enterprise Career Portal Fetcher.
Polls 40+ major South African & Gauteng-hub corporate ATS portals directly at the source
— BEFORE vacancies finish syndicating to LinkedIn, Indeed, or PNet.

Supported Enterprise ATS Protocols (100% Python stdlib, zero API keys, zero CAPTCHAs):
  1. SAP SuccessFactors RMK  (Nedbank, Discovery, Capitec, Telkom, EY, Sappi, Mondi, BHP, Nestle)
  2. Oracle Cloud HCM REST   (TFG, Mr Price Group, Hollywoodbets)
  3. SmartRecruiters API     (Standard Bank Group, OUTsurance, Kaelo, Experian, SGS, Bosch, NielsenIQ, Sodexo, Eurofins)
  4. Breezy HR JSON API      (Mukuru, Lula / Lulalend)
  5. Recruitee JSON API      (DVT)
  6. Workday CXS API         (FirstRand/FNB/RMB, Absa, Old Mutual, Sanlam/Santam/MiWay, Pick n Pay,
                              Tiger Brands, PwC, Salesforce, Relx/LexisNexis, Citi, HP, Unilever,
                              Mastercard, AB InBev/SAB, LSEG, Accenture, Novartis, Diageo)
"""

import re
import ssl
import json
import html
import time
import logging
import urllib.parse
import urllib.request
import urllib.error
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from fetchers.base import make_request, fetch_json, parse_to_epoch, DEFAULT_HEADERS
from database import generate_job_hash, is_job_seen
from config import (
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
MAX_AGE_SECONDS = 48.0 * 3600.0

# 1. Verified SAP SuccessFactors RMK Portals (Direct company-owned domains, sorted newest-first)
SF_RMK_PORTALS = [
    ("Nedbank", "https://jobs.nedbank.co.za", ""),
    ("Discovery", "https://careers.discovery.co.za", ""),
    ("Capitec Bank", "https://careers.capitecbank.co.za", ""),
    ("Telkom", "https://jobs.telkom.co.za", ""),
    ("EY South Africa", "https://careers.ey.com", "South Africa"),
    ("Sappi", "https://careers.sappi.com", "South Africa"),
    ("Mondi", "https://careers.mondigroup.com", "South Africa"),
    ("BHP", "https://careers.bhp.com", "South Africa"),
    ("Nestle", "https://jobdetails.nestle.com", "South Africa"),
]

# 2. Verified Oracle Cloud HCM Recruiting REST Portals (Sorted POSTING_DATES_DESC)
ORACLE_HCM_PORTALS = [
    ("TFG (The Foschini Group)", "fa-expc-saasfaprod1.fa.ocs.oraclecloud.com", "CX_1"),
    ("Mr Price Group", "fa-etyi-saasfaprod1.fa.ocs.oraclecloud.com", "CX_1"),
    ("Hollywoodbets", "iagjme.fa.ocs.oraclecloud.com", "CX_1001"),
]

# 3. Verified SmartRecruiters Public API Portals (country=za, exact ISO timestamps)
SMARTRECRUITERS_PORTALS = [
    ("Standard Bank Group", "StandardBankGroup"),
    ("OUTsurance", "OUTsurance"),
    ("Kaelo", "Kaelo"),
    ("Experian", "Experian"),
    ("SGS", "SGS"),
    ("Bosch", "BoschGroup"),
    ("NielsenIQ", "NielsenIQ"),
    ("Sodexo", "Sodexo"),
    ("Eurofins", "Eurofins"),
]

# 4. Verified Breezy HR Public JSON Portals
BREEZY_PORTALS = [
    ("Mukuru", "mukuru"),
    ("Lula (Lulalend)", "lulalend"),
]

# 5. Verified Recruitee Public JSON Portals
RECRUITEE_PORTALS = [
    ("DVT", "dvt"),
]

# 6. Verified Workday CXS Direct Corporate Portals (Interleaved across clusters to avoid burst 429s)
WORKDAY_PORTALS = [
    ("Tiger Brands", "tigerbrands.wd103.myworkdayjobs.com", "tigerbrands", "TigerBrands", ""),
    ("Salesforce", "salesforce.wd12.myworkdayjobs.com", "salesforce", "External_Career_Site", "South Africa"),
    ("FirstRand / FNB / RMB", "firstrand.wd3.myworkdayjobs.com", "firstrand", "FRB", ""),
    ("Citi", "citi.wd5.myworkdayjobs.com", "citi", "2", "South Africa"),
    ("Mastercard", "mastercard.wd1.myworkdayjobs.com", "mastercard", "CorporateCareers", "South Africa"),
    ("Absa", "absa.wd3.myworkdayjobs.com", "absa", "ABSAcareersite", "South Africa"),
    ("HP", "hp.wd5.myworkdayjobs.com", "hp", "ExternalCareerSite", "South Africa"),
    ("AB InBev / SAB", "abinbev.wd1.myworkdayjobs.com", "abinbev", "ABI", "South Africa"),
    ("Old Mutual", "oldmutual.wd3.myworkdayjobs.com", "oldmutual", "Old_Mutual_Careers", "South Africa"),
    ("Sanlam", "sanlam.wd3.myworkdayjobs.com", "sanlam", "Sanlam", ""),
    ("Pick n Pay", "picknpay.wd3.myworkdayjobs.com", "picknpay", "PNP_Careers", ""),
    ("PwC", "pwc.wd3.myworkdayjobs.com", "pwc", "Global_Experienced_Careers", "South Africa"),
    ("Relx / LexisNexis", "relx.wd3.myworkdayjobs.com", "relx", "relx", "South Africa"),
    ("Unilever", "unilever.wd3.myworkdayjobs.com", "unilever", "Unilever_Experienced_Professionals", "South Africa"),
    ("LSEG", "lseg.wd3.myworkdayjobs.com", "lseg", "Careers", "South Africa"),
    ("Accenture", "accenture.wd3.myworkdayjobs.com", "accenture", "AccentureCareers", "South Africa"),
    ("Novartis", "novartis.wd3.myworkdayjobs.com", "novartis", "Novartis_Careers", "South Africa"),
    ("Diageo", "diageo.wd3.myworkdayjobs.com", "diageo", "Diageo_Careers", "South Africa"),
]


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
    # Enrich non-standard professional titles so matcher.py can evaluate Qualification Rescue on full JD
    return any(p.search(tl) for p in _PROF_COMPILED) and any(p.search(tl) for p in _ANCHOR_COMPILED)


def _location_matches_sa_target(loc: str) -> bool:
    """Quick pre-filter for Gauteng / Remote SA / ambiguous multi-location corporate postings."""
    ll = (loc or "").lower().strip()
    if not ll:
        return True
    if any(k in ll for k in ("remote", "work from home", "wfh", "virtual", "hybrid", "locations", "multiple", "home based", "home-based")):
        return True
    if any(k in ll for k in SA_LOCATION_KEYWORDS):
        return True
    # Allow bare 'South Africa' or 'ZA' so matcher can evaluate full text
    if ll in ("south africa", "za", "south africa (za)", "gp, za", "gauteng, za"):
        return True
    return False


def _apply_radar_first_seen(published_at: float, is_coarse: bool, job_id: str, company: str, title: str) -> float:
    """
    If a corporate portal only reports a coarse date (e.g. 'Posted Today' or 'YYYY-MM-DD' matching today)
    and this is the first time our radar sees it, stamp it at 0.5h old for immediate VIP delivery.
    """
    now = time.time()
    if is_coarse and (now - published_at) <= 12.0 * 3600.0 and not is_job_seen(job_id, company, title):
        return now - 1800.0
    return published_at


def _parse_coarse_date(date_str: str) -> tuple:
    """
    Parses corporate ATS date labels into (epoch_seconds, is_coarse_date).
    Handles:
      - Workday: 'Posted Today', 'Posted Yesterday', 'Posted 2 Days Ago', 'Posted 30+ Days Ago'
      - SuccessFactors RMK: '30 Dec 2026', 'Dec 30, 2026', '2026-12-30'
      - Oracle HCM: '2026-12-30'
    """
    now = time.time()
    if not date_str:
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

    # Explicit calendar dates
    for fmt in ("%Y-%m-%d", "%d %b %Y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y", "%d/%m/%Y", "%m/%d/%Y"):
        try:
            dt = datetime.strptime(t, fmt)
            today_utc = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            days_diff = (today_utc - dt).days
            if days_diff <= 0:
                return now - 1800.0, True
            if days_diff == 2:
                return now - (44.0 * 3600.0), True
            return now - (days_diff * 86400.0), True
        except ValueError:
            continue

    # ISO timestamp fallback
    if "T" in t:
        return parse_to_epoch(t), False

    return now - (7.0 * 86400.0), True


# =====================================================================
# 1. SAP SUCCESSFACTORS RMK DRIVER
# =====================================================================
def _fetch_sf_rmk_portal(company: str, base_url: str, location_search: str) -> list:
    jobs = []
    now = time.time()
    q_loc = urllib.parse.quote(location_search) if location_search else ""
    url = f"{base_url}/search/?createNewAlert=false&q=&locationsearch={q_loc}&sortColumn=referencedate&sortDirection=desc"
    body = make_request(url, timeout=10)
    if not body:
        return jobs

    rows = re.findall(r'<tr[^>]*class=["\'][^"\']*data-row[^"\']*["\'][^>]*>(.*?)</tr>', body, re.DOTALL | re.IGNORECASE)
    detail_fetches = 0

    for row in rows:
        t_match = re.search(r'<a[^>]*href=["\']([^"\']+)["\'][^>]*class=["\']jobTitle-link["\'][^>]*>(.*?)</a>|<a[^>]*class=["\']jobTitle-link["\'][^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', row, re.DOTALL | re.IGNORECASE)
        if not t_match:
            continue
        rel_href = (t_match.group(1) or t_match.group(3) or "").strip()
        title = _clean_text(t_match.group(2) or t_match.group(4) or "")
        if not title or not rel_href:
            continue

        job_url = rel_href if rel_href.startswith("http") else f"{base_url}{rel_href}"

        # Extract date
        d_matches = re.findall(r'class=["\']jobDate["\'][^>]*>(.*?)</span>', row, re.DOTALL | re.IGNORECASE)
        raw_date = next((_clean_text(d) for d in d_matches if _clean_text(d)), "")
        published_at, is_coarse = _parse_coarse_date(raw_date)
        if (now - published_at) > MAX_AGE_SECONDS:
            continue

        # Extract location (RMK renders desktop + mobile spans; pick first non-empty)
        l_matches = re.findall(r'class=["\']jobLocation["\'][^>]*>(.*?)</span>', row, re.DOTALL | re.IGNORECASE)
        loc_raw = next((_clean_text(l) for l in l_matches if _clean_text(l)), "")
        if not loc_raw:
            # Many RMK URLs encode location cleanly in the slug e.g. /job/Sandton-1-Discovery-Place-...
            slug_m = re.search(r"/job/([^/]+)/", rel_href)
            if slug_m:
                loc_raw = slug_m.group(1).replace("-", " ")[:60]

        location = loc_raw if ("south africa" in loc_raw.lower() or "za" in loc_raw.lower()) else (f"{loc_raw}, South Africa" if loc_raw else "South Africa")
        if not _location_matches_sa_target(location):
            continue

        job_id = generate_job_hash(company, title, job_url)
        published_at = _apply_radar_first_seen(published_at, is_coarse, job_id, company, title)

        description = ""
        if detail_fetches < 5 and _title_looks_relevant(title) and not is_job_seen(job_id, company, title):
            detail_html = make_request(job_url, timeout=8)
            detail_fetches += 1
            if detail_html:
                dm = re.search(r'class=["\']jobdescription["\'][^>]*>(.*?)</div>\s*</div>', detail_html, re.DOTALL | re.IGNORECASE)
                description = _clean_text(dm.group(1) if dm else detail_html)[:5000]

        jobs.append({
            "id": job_id,
            "company": company,
            "title": title,
            "location": location,
            "url": job_url,
            "description": description,
            "published_at": published_at,
            "source": f"direct:{company}",
        })

    return jobs


# =====================================================================
# 2. ORACLE CLOUD HCM RECRUITING REST DRIVER
# =====================================================================
def _fetch_oracle_hcm_portal(company: str, host: str, site_number: str) -> list:
    jobs = []
    now = time.time()
    url = (
        f"https://{host}/hcmRestApi/resources/latest/recruitingCEJobRequisitions"
        f"?onlyData=true&expand=requisitionList.secondaryLocations"
        f"&finder=findReqs;siteNumber={site_number},sortBy=POSTING_DATES_DESC,limit=25,offset=0"
    )
    data = fetch_json(url, timeout=10)
    if not data or not data.get("items"):
        return jobs

    reqs = data["items"][0].get("requisitionList", [])
    detail_fetches = 0

    for req in reqs:
        title = (req.get("Title") or "").strip()
        req_id = str(req.get("Id") or "").strip()
        if not title or not req_id:
            continue

        posted_date = req.get("PostedDate") or ""
        published_at, is_coarse = _parse_coarse_date(posted_date)
        if (now - published_at) > MAX_AGE_SECONDS:
            continue

        primary_loc = (req.get("PrimaryLocation") or "").strip()
        sec_locs = [s.get("Name", "") for s in (req.get("secondaryLocations") or []) if isinstance(s, dict)]
        location = " / ".join([x for x in [primary_loc] + sec_locs[:2] if x]) or "South Africa"
        if not _location_matches_sa_target(location):
            continue

        job_url = f"https://{host}/hcmUI/CandidateExperience/en/sites/{site_number}/job/{req_id}"
        job_id = generate_job_hash(company, title, job_url)
        published_at = _apply_radar_first_seen(published_at, is_coarse, job_id, company, title)

        description = _clean_text(req.get("ShortDescriptionStr") or "")
        if detail_fetches < 5 and _title_looks_relevant(title) and not is_job_seen(job_id, company, title):
            det_url = (
                f"https://{host}/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails"
                f"?expand=all&onlyData=true&finder=ById;Id=%22{req_id}%22"
            )
            det = fetch_json(det_url, timeout=8)
            detail_fetches += 1
            if det and det.get("items"):
                d0 = det["items"][0]
                parts = [
                    d0.get("ExternalDescriptionStr") or "",
                    d0.get("ExternalResponsibilitiesStr") or "",
                    d0.get("ExternalQualificationsStr") or "",
                ]
                full_text = _clean_text(" ".join(parts))
                if full_text:
                    description = full_text[:5500]

        jobs.append({
            "id": job_id,
            "company": company,
            "title": title,
            "location": location,
            "url": job_url,
            "description": description,
            "published_at": published_at,
            "source": f"direct:{company}",
        })

    return jobs


# =====================================================================
# 3. SMARTRECRUITERS PUBLIC API DRIVER
# =====================================================================
def _fetch_smartrecruiters_portal(company: str, slug: str) -> list:
    jobs = []
    now = time.time()
    url = f"https://api.smartrecruiters.com/v1/companies/{slug}/postings?country=za&limit=50"
    data = fetch_json(url, timeout=9)
    if not data or not data.get("content"):
        return jobs

    detail_fetches = 0
    for item in data.get("content", []):
        title = (item.get("name") or "").strip()
        posting_id = str(item.get("id") or "").strip()
        if not title or not posting_id:
            continue

        released = item.get("releasedDate") or ""
        published_at = parse_to_epoch(released)
        if (now - published_at) > MAX_AGE_SECONDS:
            continue

        loc_obj = item.get("location") or {}
        city = (loc_obj.get("city") or "").strip()
        region = (loc_obj.get("region") or "").strip()
        is_remote = bool(loc_obj.get("remote"))
        loc_parts = [p for p in (city, region, "South Africa") if p]
        location = ", ".join(loc_parts)
        if is_remote:
            location = f"Remote, {location}"
        if not _location_matches_sa_target(location):
            continue

        job_url = f"https://jobs.smartrecruiters.com/{slug}/{posting_id}"
        job_id = generate_job_hash(company, title, job_url)

        description = ""
        if detail_fetches < 5 and _title_looks_relevant(title) and not is_job_seen(job_id, company, title):
            det = fetch_json(f"https://api.smartrecruiters.com/v1/companies/{slug}/postings/{posting_id}", timeout=8)
            detail_fetches += 1
            if det:
                sections = (det.get("jobAd") or {}).get("sections") or {}
                parts = [
                    (sections.get("jobDescription") or {}).get("text", ""),
                    (sections.get("qualifications") or {}).get("text", ""),
                    (sections.get("additionalInformation") or {}).get("text", ""),
                ]
                description = _clean_text(" ".join(parts))[:5500]

        jobs.append({
            "id": job_id,
            "company": company,
            "title": title,
            "location": location,
            "url": job_url,
            "description": description,
            "published_at": published_at,
            "source": f"direct:{company}",
        })

    return jobs


# =====================================================================
# 4. BREEZY HR PUBLIC JSON DRIVER
# =====================================================================
def _fetch_breezy_portal(company: str, slug: str) -> list:
    jobs = []
    now = time.time()
    data = fetch_json(f"https://{slug}.breezy.hr/json", timeout=8)
    if not isinstance(data, list):
        return jobs

    for item in data:
        title = (item.get("name") or "").strip()
        job_url = (item.get("url") or "").strip()
        if not title or not job_url:
            continue

        published_at = parse_to_epoch(item.get("published_date"))
        if (now - published_at) > MAX_AGE_SECONDS:
            continue

        loc_obj = item.get("location") or {}
        loc_name = (loc_obj.get("name") or "").strip()
        if loc_obj.get("is_remote"):
            location = f"Remote, {loc_name}" if loc_name else "Remote, South Africa"
        else:
            location = loc_name or "South Africa"
        if not _location_matches_sa_target(location):
            continue

        job_id = generate_job_hash(company, title, job_url)
        jobs.append({
            "id": job_id,
            "company": company,
            "title": title,
            "location": location,
            "url": job_url,
            "description": "",
            "published_at": published_at,
            "source": f"direct:{company}",
        })

    return jobs


# =====================================================================
# 5. RECRUITEE PUBLIC JSON DRIVER
# =====================================================================
def _fetch_recruitee_portal(company: str, slug: str) -> list:
    jobs = []
    now = time.time()
    data = fetch_json(f"https://{slug}.recruitee.com/api/offers/", timeout=8)
    if not data or not data.get("offers"):
        return jobs

    for item in data.get("offers", []):
        title = (item.get("title") or "").strip()
        job_url = (item.get("careers_url") or "").strip()
        if not title or not job_url:
            continue

        published_at = parse_to_epoch(item.get("published_at") or item.get("created_at"))
        if (now - published_at) > MAX_AGE_SECONDS:
            continue

        location = (item.get("location") or "").strip()
        if item.get("remote"):
            location = f"Remote, {location}" if location else "Remote, South Africa"
        if not _location_matches_sa_target(location):
            continue

        description = _clean_text(f"{item.get('description') or ''} {item.get('requirements') or ''}")[:5500]
        job_id = generate_job_hash(company, title, job_url)
        jobs.append({
            "id": job_id,
            "company": company,
            "title": title,
            "location": location,
            "url": job_url,
            "description": description,
            "published_at": published_at,
            "source": f"direct:{company}",
        })

    return jobs


# =====================================================================
# 6. WORKDAY CXS DIRECT CORPORATE PORTAL DRIVER (POLITELY PACED)
# =====================================================================
def _workday_post_json(url: str, host: str, site: str, payload: dict, timeout: int = 7):
    """Executes a Workday CXS POST request with Origin/Referer. Returns (data, status_code)."""
    headers = DEFAULT_HEADERS.copy()
    headers.update({
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Origin": f"https://{host}",
        "Referer": f"https://{host}/{site}",
    })
    data_bytes = json.dumps(payload).encode("utf-8")
    ctx = ssl._create_unverified_context()

    req = urllib.request.Request(url, data=data_bytes, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace")), 200
    except urllib.error.HTTPError as e:
        return None, e.code
    except Exception:
        return None, 0


def _fetch_all_workday_portals() -> list:
    """
    Polls all verified Workday CXS corporate portals sequentially with polite spacing
    across interleaved clusters (wd103/wd12/wd5/wd1/wd3) and per-cluster 429 circuit breaking
    so total runtime stays crisp (~10-15s) even if one Workday cluster temporarily throttles.
    """
    jobs = []
    now = time.time()
    ok_count = 0
    cluster_429_counts = {}

    for company, host, tenant, site, search_text in WORKDAY_PORTALS:
        cluster_m = re.search(r"\.(wd\d+)\.", host)
        cluster = cluster_m.group(1) if cluster_m else host
        if cluster_429_counts.get(cluster, 0) >= 2:
            continue

        cxs_url = f"https://{host}/wday/cxs/{tenant}/{site}/jobs"
        payload = {
            "appliedFacets": {},
            "limit": 20,
            "offset": 0,
            "searchText": search_text,
        }
        data, status = _workday_post_json(cxs_url, host, site, payload, timeout=7)
        if status == 429:
            cluster_429_counts[cluster] = cluster_429_counts.get(cluster, 0) + 1
            time.sleep(0.4)
            continue
        if not data or "jobPostings" not in data:
            time.sleep(0.3)
            continue

        cluster_429_counts[cluster] = 0
        ok_count += 1
        detail_fetches = 0

        for item in data.get("jobPostings", []):
            title = (item.get("title") or "").strip()
            ext_path = (item.get("externalPath") or "").strip()
            if not title or not ext_path:
                continue

            posted_on = item.get("postedOn") or ""
            published_at, is_coarse = _parse_coarse_date(posted_on)
            if (now - published_at) > MAX_AGE_SECONDS:
                continue

            loc_text = (item.get("locationsText") or "").strip()
            if not loc_text:
                loc_text = "South Africa"
            elif "south africa" not in loc_text.lower() and not any(k in loc_text.lower() for k in ("remote", "locations")):
                loc_text = f"{loc_text}, South Africa"

            if not _location_matches_sa_target(loc_text):
                continue

            job_url = f"https://{host}/{site}{ext_path}"
            job_id = generate_job_hash(company, title, job_url)
            published_at = _apply_radar_first_seen(published_at, is_coarse, job_id, company, title)

            description = ""
            if detail_fetches < 3 and _title_looks_relevant(title) and not is_job_seen(job_id, company, title):
                det_url = f"https://{host}/wday/cxs/{tenant}/{site}{ext_path}"
                det = fetch_json(det_url, headers={"Origin": f"https://{host}", "Referer": job_url}, timeout=7)
                detail_fetches += 1
                if det:
                    info = det.get("jobPostingInfo") or {}
                    description = _clean_text(info.get("jobDescription") or "")[:5500]
                    # Workday detail page often gives exact primary location when card says '2 Locations'
                    det_loc = (info.get("location") or "").strip()
                    if det_loc and ("locations" in loc_text.lower() or loc_text == "South Africa"):
                        loc_text = f"{det_loc}, South Africa" if "south africa" not in det_loc.lower() else det_loc

            jobs.append({
                "id": job_id,
                "company": company,
                "title": title,
                "location": loc_text,
                "url": job_url,
                "description": description,
                "published_at": published_at,
                "source": f"direct:{company}",
            })

        # Polite spacing between Workday tenants
        time.sleep(0.4)

    logger.info(f"SA Direct Workday: polled {ok_count}/{len(WORKDAY_PORTALS)} portals cleanly ({len(jobs)} fresh jobs).")
    return jobs


def fetch_sa_enterprise_jobs() -> list:
    """
    Master orchestrator for direct SA corporate career portal polling.
    Runs all non-Workday corporate ATS portals concurrently while polling Workday
    portals politely in parallel so total runtime stays ~15-20s.
    """
    all_jobs = []
    seen_ids = set()

    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = []

        # Launch politely paced Workday worker in parallel with all fast REST/RMK portals
        futures.append(executor.submit(_fetch_all_workday_portals))

        for company, base_url, loc_search in SF_RMK_PORTALS:
            futures.append(executor.submit(_fetch_sf_rmk_portal, company, base_url, loc_search))
        for company, host, site in ORACLE_HCM_PORTALS:
            futures.append(executor.submit(_fetch_oracle_hcm_portal, company, host, site))
        for company, slug in SMARTRECRUITERS_PORTALS:
            futures.append(executor.submit(_fetch_smartrecruiters_portal, company, slug))
        for company, slug in BREEZY_PORTALS:
            futures.append(executor.submit(_fetch_breezy_portal, company, slug))
        for company, slug in RECRUITEE_PORTALS:
            futures.append(executor.submit(_fetch_recruitee_portal, company, slug))

        for fut in as_completed(futures):
            try:
                res = fut.result()
                for job in res or []:
                    if job["id"] not in seen_ids:
                        seen_ids.add(job["id"])
                        all_jobs.append(job)
            except Exception as e:
                logger.warning(f"SA Enterprise portal worker error: {e}")

    total_portals = (
        len(SF_RMK_PORTALS)
        + len(ORACLE_HCM_PORTALS)
        + len(SMARTRECRUITERS_PORTALS)
        + len(BREEZY_PORTALS)
        + len(RECRUITEE_PORTALS)
        + len(WORKDAY_PORTALS)
    )
    logger.info(f"SA Direct Enterprise Portals ({total_portals} companies): retrieved {len(all_jobs)} fresh (<48h) Gauteng/Remote jobs.")
    return all_jobs
