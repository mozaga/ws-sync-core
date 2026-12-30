"""
SQLite Database manager for tracking seen jobs and preventing duplicate alerts.
"""

import sqlite3
import hashlib
import re
from datetime import datetime
from config import DB_PATH


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS seen_jobs (
            id TEXT PRIMARY KEY,
            company TEXT NOT NULL,
            title TEXT NOT NULL,
            location TEXT,
            url TEXT NOT NULL,
            source TEXT,
            match_score INTEGER,
            reason TEXT,
            notified INTEGER DEFAULT 0,
            discovered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()


COMPANY_ALIASES = {
    "foschini": "tfg",
    "tfg": "tfg",
    "first national bank": "fnb",
    "firstrand": "fnb",
    "rmb": "fnb",
    "rand merchant": "fnb",
    "pricewaterhousecoopers": "pwc",
    "takealot com": "takealot",
    "yum brands": "kfc",
}


def normalize_company_and_title(company: str, title: str) -> tuple[str, str]:
    """
    Normalizes company and title across job boards so the same job posted on
    LinkedIn, Indeed, PNet, CareerJunction, or Greenhouse is never sent twice.
    Example: 'TFG (The Foschini Group)' / 'The Foschini Group' / 'TFG' -> 'tfg'
             'BET SOFTWARE' / 'BETSoftware' -> matched via spaceless comparison
             'Senior Project Manager - (847)' / 'Senior Project Manager' -> matched
    """
    comp = (company or "").strip().lower()
    comp = re.sub(
        r"\b(?:the|pty|ltd|inc|llc|plc|corp|corporation|limited|group|holdings|bank|financial|services|careers|africa|sa|south africa)\b\.?",
        " ",
        comp,
    )
    comp = re.sub(r"[^a-z0-9]+", " ", comp).strip()
    for alias_key, canonical in COMPANY_ALIASES.items():
        if alias_key in comp.split() or alias_key in comp:
            comp = canonical
            break

    ttl = (title or "").strip().lower()
    # Strip board-specific reference codes, location tags, and work-mode suffixes before comparing
    ttl = re.sub(r"\b(?:ref\s*(?:no)?|job\s*number)\s*[:#-]?\s*[a-z0-9/-]+", " ", ttl)
    ttl = re.sub(r"\bmmh\d+[-_]\d+\b", " ", ttl)
    ttl = re.sub(r"\(\s*(?:\d+|jhb|johannesburg|sandton|pretoria|gauteng|south africa|onsite|hybrid|remote(?:[^)]*)?)\s*\)", " ", ttl)
    ttl = re.sub(r"[^a-z0-9]+", " ", ttl).strip()
    return comp, ttl


def are_same_job(comp_a: str, title_a: str, comp_b: str, title_b: str, b_notified: bool = False) -> bool:
    """
    Returns True if two job postings represent the same underlying role across different
    boards or slightly different company/title formatting (e.g. 'BET SOFTWARE' vs 'BETSoftware',
    'MACH10' vs 'MACH10 Automotive').
    """
    ca, ta = normalize_company_and_title(comp_a, title_a)
    cb, tb = normalize_company_and_title(comp_b, title_b)
    if not ta or not tb or ta != tb:
        return False

    ca_tight = ca.replace(" ", "")
    cb_tight = cb.replace(" ", "")
    comp_match = (
        (ca == cb)
        or (ca_tight == cb_tight and bool(ca_tight))
        or (bool(ca_tight) and bool(cb_tight) and (ca_tight in cb_tight or cb_tight in ca_tight))
    )
    specific_notified_title = b_notified and len(ta.split()) >= 4
    return comp_match or specific_notified_title


def generate_job_hash(company: str, title: str, url: str = "") -> str:
    """Generates a cross-platform deduplication ID based on normalized company + title."""
    norm_comp, norm_title = normalize_company_and_title(company, title)
    if norm_comp and norm_title:
        unique_str = f"{norm_comp.replace(' ', '')}::{norm_title}"
    else:
        unique_str = f"{company.strip().lower()}::{title.strip().lower()}::{url.strip()}"
    return hashlib.sha256(unique_str.encode("utf-8")).hexdigest()[:16]


def is_job_seen(job_id: str, company: str = "", title: str = "", db_path: str = None) -> bool:
    conn = sqlite3.connect(db_path) if db_path else get_db_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM seen_jobs WHERE id = ?", (job_id,))
    if cursor.fetchone() is not None:
        conn.close()
        return True

    # Secondary cross-board check against all previously seen/notified rows
    if company and title:
        cursor.execute("SELECT company, title, notified FROM seen_jobs")
        for row in cursor.fetchall():
            if are_same_job(company, title, row["company"], row["title"], b_notified=(row["notified"] == 1)):
                conn.close()
                return True

    conn.close()
    return False


def is_job_notified_in_db(job_id: str, company: str, title: str, db_path: str) -> bool:
    """Checks if a job (by ID or fuzzy company+title) is already marked notified=1 in a specific SQLite DB file."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM seen_jobs WHERE id = ? AND notified = 1", (job_id,))
    if cursor.fetchone() is not None:
        conn.close()
        return True

    if company and title:
        cursor.execute("SELECT company, title FROM seen_jobs WHERE notified = 1")
        for row in cursor.fetchall():
            if are_same_job(company, title, row["company"], row["title"], b_notified=True):
                conn.close()
                return True

    conn.close()
    return False


def record_job(job: dict) -> bool:
    """
    Inserts a newly discovered job. Returns True if successfully inserted,
    False if it was already in the database.
    """
    if is_job_seen(job["id"]):
        return False

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO seen_jobs (id, company, title, location, url, source, match_score, reason, notified, discovered_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        job["id"],
        job.get("company", "Unknown"),
        job.get("title", "Unknown"),
        job.get("location", "Not specified"),
        job.get("url", ""),
        job.get("source", "unknown"),
        job.get("match_score", 0),
        job.get("reason", ""),
        1 if job.get("notified") else 0,
        datetime.utcnow().isoformat()
    ))
    conn.commit()
    conn.close()
    return True


def mark_notified(job_id: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE seen_jobs SET notified = 1 WHERE id = ?", (job_id,))
    conn.commit()
    conn.close()


def get_unnotified_matches() -> list:
    """Retrieves all qualified matches that were buffered during office blackout hours."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM seen_jobs WHERE match_score >= 50 AND notified = 0 ORDER BY match_score DESC")
    rows = cursor.fetchall()
    jobs = []
    now_utc = datetime.utcnow()
    for r in rows:
        try:
            disc_dt = datetime.fromisoformat(r["discovered_at"])
            buffered_hours = max(3.5, (now_utc - disc_dt).total_seconds() / 3600.0 + 2.0)
        except Exception:
            buffered_hours = 6.0

        jobs.append({
            "id": r["id"],
            "company": r["company"],
            "title": r["title"],
            "location": r["location"],
            "url": r["url"],
            "source": r["source"],
            "match_score": r["match_score"],
            "hours_ago": buffered_hours,
            "reason": r["reason"],
            "talking_points": ["Queued during daytime office hours for privacy.", "Direct match for your analytics & strategy background."],
            "matched_strengths": ["In-House Opportunity", "Discreet Queue"]
        })
    conn.close()
    return jobs


def get_stats() -> dict:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM seen_jobs")
    total_seen = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM seen_jobs WHERE notified = 1")
    total_notified = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM seen_jobs WHERE match_score >= 70")
    high_match = cursor.fetchone()[0]
    
    conn.close()
    return {
        "total_seen": total_seen,
        "total_notified": total_notified,
        "high_match": high_match
    }
