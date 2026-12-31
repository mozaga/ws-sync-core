"""
LinkedIn Hiring Posts Tracker (via Public Google News RSS Index).
Safely monitors public LinkedIn feed posts (site:linkedin.com/posts) where hiring managers
or in-house teams announce roles directly in their feed — zero LinkedIn login required,
zero API keys, zero account risk.

Filters strictly for:
  - Freshness: <= 48h (72h on Sun/Mon weekend bridge) using exact RFC-2822 <pubDate>
  - Active employer hiring signals (rejects job-seeker pleas & closed posts)
  - Zero aggregator spam bots (rejects #myjobmagsouthafrica / generic "Vacant Jobs at..." blasts)
  - Extracts clean Role Title, Employer/Poster, and Gauteng / Remote SA location so matcher.py
    enforces all strict exclusions (IT, Project/PMO, Sales, Agency, Physical Ops, 6+ yrs, etc.).
"""

import re
import html
import time
import logging
import urllib.parse
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from fetchers.base import make_request
from database import generate_job_hash, is_job_seen
from config import (
    TARGET_ROLE_PATTERNS,
    QUALIFICATION_KEYWORDS,
    QUALIFICATION_TITLE_ANCHORS,
    PROFESSIONAL_ROLE_NOUNS,
    SA_LOCATION_KEYWORDS,
    NON_GAUTENG_SA_DISQUALIFIERS,
)

logger = logging.getLogger(__name__)

GNEWS_RSS_BASE = "https://news.google.com/rss/search"

# Focused queries targeting public South African & Gauteng hiring-manager LinkedIn posts
LINKEDIN_POST_QUERY_TEMPLATES = [
    'site:linkedin.com/posts "we\'re hiring" "South Africa"',
    'site:linkedin.com/posts "I\'m hiring" "South Africa"',
    'site:linkedin.com/posts "is hiring" "Johannesburg"',
    'site:linkedin.com/posts "is hiring" "Sandton"',
    'site:linkedin.com/posts "hiring" "Gauteng"',
    'site:linkedin.com/posts "hiring" "South Africa" "Marketing"',
    'site:linkedin.com/posts "hiring" "South Africa" "Communications"',
    'site:linkedin.com/posts "hiring" "South Africa" "Brand"',
    'site:linkedin.com/posts "hiring" "South Africa" "Business Analyst"',
    'site:linkedin.com/posts "hiring" "South Africa" "Customer Experience"',
    'site:linkedin.com/posts "hiring" "South Africa" "Product Manager"',
    'site:linkedin.com/posts "hiring" "South Africa" "Data Analyst"',
    'site:linkedin.com/posts "hiring" "Remote" "South Africa"',
]

_TARGET_COMPILED = [re.compile(p, re.IGNORECASE) for p in TARGET_ROLE_PATTERNS]
_QUAL_COMPILED = [re.compile(p, re.IGNORECASE) for p in QUALIFICATION_KEYWORDS]
_ANCHOR_COMPILED = [re.compile(p, re.IGNORECASE) for p in QUALIFICATION_TITLE_ANCHORS]
_PROF_COMPILED = [re.compile(p, re.IGNORECASE) for p in PROFESSIONAL_ROLE_NOUNS]

# Must contain an active hiring-manager / employer hiring phrase
_HIRING_INTENT_PATTERNS = [
    r"\bwe(?:'|’)?re\s+hiring\b",
    r"\bwe\s+are\s+hiring\b",
    r"\bi(?:'|’)?m\s+hiring\b",
    r"\bi\s+am\s+hiring\b",
    r"\bis\s+hiring\b",
    r"\bteam\s+is\s+hiring\b",
    r"\bnow\s+hiring\b",
    r"\blooking\s+to\s+hire\b",
    r"\bhiring\s+(?:a|an|for)\b",
    r"\bwe\s+are\s+looking\s+for\s+(?:a|an)\b",
    r"\bwe(?:'|’)?re\s+looking\s+for\s+(?:a|an)\b",
    r"\bi(?:'|’)?m\s+looking\s+for\s+(?:a|an)\b",
    r"\bjoin\s+our\s+team\b",
    r"\b(?:dm|message)\s+me\s+(?:your\s+cv|if\s+you|for\s+more)\b",
    r"\bsend\s+(?:your|me\s+your)\s+cv\b",
    r"\bopen\s+role\b",
    r"\brole\s+open\b",
    r"\bvacancy\s*[:\-–]\b",
    r"\bposition\s*[:\-–]\b",
    r"\bapply\s+now\b",
]
_HIRING_INTENT_COMPILED = [re.compile(p, re.IGNORECASE) for p in _HIRING_INTENT_PATTERNS]

# Reject job-seeker posts, closed roles, and spammy automated repost bots
_REJECT_POST_PATTERNS = [
    r"\bapplications?\s+closed\b",
    r"\bposition\s+(?:has\s+been\s+)?filled\b",
    r"\brole\s+(?:has\s+been\s+)?filled\b",
    r"\bno\s+longer\s+accepting\b",
    r"\bmyjobmag",
    r"#myjobmag",
    r"#latestjobs\b.*#jobopportunities\b",
    r"\b(?:vacant\s+jobs|current\s+vacancies|job\s+vacancies)\s+at\b",
    r"\bi(?:'|’)?m\s+(?:currently\s+)?looking\s+for\s+(?:a\s+new\s+role|an\s+opportunity|work|a\s+job)\b",
    r"\bseeking\s+(?:a\s+new\s+role|an\s+opportunity|employment)\b",
    r"\bopen\s+to\s+work\b",
    r"\bback\s+into\s+the\s+workforce\b",
    r"\bplease\s+share\s+my\s+cv\b",
    r"\bmy\s+(?:son|daughter|brother|sister|friend)\b.*\blooking\s+for\b",
    r"\byes\s+programme\b",
    r"\byouth\s+employment\s+service\b",
    r"\brecruitment\s+agency\b",
    r"\bour\s+client\s+is\s+(?:looking|hiring|seeking)\b",
]
_REJECT_POST_COMPILED = [re.compile(p, re.IGNORECASE) for p in _REJECT_POST_PATTERNS]


def _clean_text(raw: str) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)
    text = re.sub(r"<[^>]+>", " ", text)
    # Strip trailing ' - LinkedIn' or ' | LinkedIn' added by Google News RSS
    text = re.sub(r"\s*[-|–]\s*LinkedIn\s*$", "", text, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", text).strip()


def _parse_rss_pubdate(pub_str: str) -> float:
    if not pub_str:
        return 0.0
    try:
        return parsedate_to_datetime(pub_str.strip()).timestamp()
    except Exception:
        return 0.0


def _is_valid_hiring_post(text: str) -> bool:
    if not text or len(text) < 25:
        return False
    if any(p.search(text) for p in _REJECT_POST_COMPILED):
        return False
    return any(p.search(text) for p in _HIRING_INTENT_COMPILED)


def _extract_role_title(text: str) -> str:
    """
    Extracts a clean job title from a LinkedIn hiring post snippet so matcher.py
    can evaluate the actual role being hired rather than noisy social-post prose.
    """
    # 1. Explicit pattern: "hiring a/an <Role>" or "looking for a/an <Role>"
    m = re.search(
        r"(?:hiring|looking\s+for|seeking|recruiting)\s+(?:a|an)\s+(?:passionate\s+|driven\s+|experienced\s+|dynamic\s+|talented\s+)?([A-Za-z][A-Za-z0-9 &/\-–:]{3,65}?)(?=\s+(?:to\s+join|to\s+lead|to\s+drive|to\s+manage|to\s+support|based\s+in|in\s+Johannesburg|in\s+Sandton|in\s+Pretoria|in\s+Gauteng|in\s+South\s+Africa|who\s+|with\s+|for\s+our|at\s+)|[!.,\n|📣🚀🔍✨]|$)",
        text,
        re.IGNORECASE,
    )
    if m:
        cand = m.group(1).strip(" -–:|")
        if 1 <= len(cand.split()) <= 8:
            return cand

    # 2. Direct match against TARGET_ROLE_PATTERNS inside the post text
    for pat in _TARGET_COMPILED:
        tm = pat.search(text)
        if tm:
            return tm.group(0).strip().title()

    # 3. Fallback: qualification-based role phrase inside post (e.g. "Stakeholder Engagement Specialist")
    if any(q.search(text) for q in _QUAL_COMPILED):
        for prof in _PROF_COMPILED:
            pm = prof.search(text)
            if pm:
                # Grab up to 3 preceding title words before the role noun
                start = max(0, pm.start() - 45)
                chunk = text[start : pm.end()].strip()
                words = chunk.split()[-4:]
                return " ".join(words).strip(" -–:,.")

    return ""


def _extract_company_or_poster(text: str) -> str:
    """Extracts the hiring company name from the LinkedIn post when clearly stated."""
    patterns = [
        r"\b([A-Z][A-Za-z0-9&'.\-]+(?:\s+[A-Z][A-Za-z0-9&'.\-]+){0,3})\s+is\s+(?:currently\s+)?(?:hiring|looking\s+for|seeking)\b",
        r"\bjoin\s+(?:us\s+at|the\s+team\s+at|our\s+team\s+at)\s+([A-Z][A-Za-z0-9&'.\-]+(?:\s+[A-Z][A-Za-z0-9&'.\-]+){0,2})\b",
        r"\b(?:role|position|opportunity)\s+at\s+([A-Z][A-Za-z0-9&'.\-]+(?:\s+[A-Z][A-Za-z0-9&'.\-]+){0,2})\b",
    ]
    skip_words = {"we", "i", "our", "my", "this", "the", "a", "an", "team", "company", "someone"}
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            cand = m.group(1).strip()
            if cand.lower() not in skip_words and len(cand) >= 2:
                return f"{cand} (LinkedIn Post)"
    return "Hiring Manager (LinkedIn Post)"


def _extract_location(text: str, query_hint: str) -> str:
    tl = text.lower()
    # Check non-Gauteng cities first so Cape Town / Durban on-site posts are labeled accurately for matcher.py
    for non_gp in NON_GAUTENG_SA_DISQUALIFIERS:
        if re.search(r"\b" + re.escape(non_gp) + r"\b", tl) and "remote" not in tl:
            return f"{non_gp.title()}, South Africa"

    for gp_kw in SA_LOCATION_KEYWORDS:
        if len(gp_kw) >= 4 and re.search(r"\b" + re.escape(gp_kw) + r"\b", tl):
            if "remote" in tl:
                return f"Remote / {gp_kw.title()}, South Africa"
            return f"{gp_kw.title()}, Gauteng, South Africa"

    if "remote" in tl or "remote" in query_hint.lower():
        if "south africa" in tl or "south africa" in query_hint.lower():
            return "Remote, South Africa"
    if "johannesburg" in query_hint.lower():
        return "Johannesburg, Gauteng, South Africa"
    if "sandton" in query_hint.lower():
        return "Sandton, Gauteng, South Africa"
    if "gauteng" in query_hint.lower():
        return "Gauteng, South Africa"
    return "South Africa"


def _fetch_single_rss_query(query_template: str, after_date: str, max_age_seconds: float) -> list:
    full_query = f"{query_template} after:{after_date}"
    params = urllib.parse.urlencode({
        "q": full_query,
        "hl": "en-ZA",
        "gl": "ZA",
        "ceid": "ZA:en",
    })
    url = f"{GNEWS_RSS_BASE}?{params}"
    xml_body = make_request(url, timeout=10)
    if not xml_body:
        return []

    now = time.time()
    results = []
    items = re.findall(r"<item>(.*?)</item>", xml_body, re.DOTALL)

    for item in items:
        t_m = re.search(r"<title>(.*?)</title>", item, re.DOTALL)
        l_m = re.search(r"<link>(.*?)</link>", item, re.DOTALL)
        d_m = re.search(r"<pubDate>(.*?)</pubDate>", item, re.DOTALL)
        desc_m = re.search(r"<description>(.*?)</description>", item, re.DOTALL)

        if not t_m or not l_m or not d_m:
            continue

        published_at = _parse_rss_pubdate(d_m.group(1))
        if not published_at or (now - published_at) > max_age_seconds:
            continue

        post_headline = _clean_text(t_m.group(1))
        post_desc = _clean_text(desc_m.group(1)) if desc_m else ""
        post_text = f"{post_headline}. {post_desc}".strip() if post_desc and post_desc.lower() not in post_headline.lower() else post_headline
        post_url = html.unescape(l_m.group(1).strip())

        if not _is_valid_hiring_post(post_text):
            continue

        role_title = _extract_role_title(post_text)
        if not role_title:
            continue

        company = _extract_company_or_poster(post_text)
        location = _extract_location(post_text, query_template)
        job_id = generate_job_hash(company, role_title, post_url)

        # Keep Radar First-Seen freshness for brand-new unseen same-day hiring posts
        if (now - published_at) <= 12.0 * 3600.0 and not is_job_seen(job_id, company, role_title):
            published_at = now - 1800.0

        results.append({
            "id": job_id,
            "company": company,
            "title": role_title,
            "location": location,
            "url": post_url,
            "description": f"[LinkedIn Hiring Post] {post_text}",
            "published_at": published_at,
            "source": "linkedin_posts",
        })

    return results


def fetch_linkedin_posts_jobs() -> list:
    """
    Concurrently queries Google News RSS for fresh (<48h) public South African LinkedIn
    hiring posts from hiring managers and in-house teams.
    """
    is_weekend_bridge = datetime.utcnow().weekday() in (6, 0)
    max_age_hours = 72.0 if is_weekend_bridge else 48.0
    max_age_seconds = max_age_hours * 3600.0
    after_date = (datetime.utcnow() - timedelta(days=3 if is_weekend_bridge else 2)).strftime("%Y-%m-%d")

    all_posts = []
    seen_ids = set()

    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = [
            executor.submit(_fetch_single_rss_query, qt, after_date, max_age_seconds)
            for qt in LINKEDIN_POST_QUERY_TEMPLATES
        ]
        for fut in as_completed(futures):
            try:
                for item in fut.result() or []:
                    if item["id"] not in seen_ids:
                        seen_ids.add(item["id"])
                        all_posts.append(item)
            except Exception as e:
                logger.warning(f"LinkedIn Posts RSS worker error: {e}")

    logger.info(f"LinkedIn Hiring Posts (Free RSS): retrieved {len(all_posts)} fresh candidate hiring posts.")
    return all_posts
