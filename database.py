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


def normalize_company_and_title(company: str, title: str) -> tuple[str, str]:
    """
    Normalizes company and title across job boards so the same job posted on
    LinkedIn, PNet, CareerJunction, or Greenhouse is never sent twice.
    Example: 'Lesaka Technologies Inc.' -> 'lesaka technologies'
    """
    comp = (company or "").strip().lower()
    comp = re.sub(r"\b(?:pty|ltd|inc|llc|plc|corp|corporation|limited|group|holdings|sa|south africa)\b\.?", " ", comp)
    comp = re.sub(r"[^a-z0-9]+", " ", comp).strip()

    ttl = (title or "").strip().lower()
    ttl = re.sub(r"[^a-z0-9]+", " ", ttl).strip()
    return comp, ttl


def generate_job_hash(company: str, title: str, url: str = "") -> str:
    """Generates a cross-platform deduplication ID based on normalized company + title."""
    norm_comp, norm_title = normalize_company_and_title(company, title)
    if norm_comp and norm_title:
        unique_str = f"{norm_comp}::{norm_title}"
    else:
        unique_str = f"{company.strip().lower()}::{title.strip().lower()}::{url.strip()}"
    return hashlib.sha256(unique_str.encode("utf-8")).hexdigest()[:16]


def is_job_seen(job_id: str, company: str = "", title: str = "") -> bool:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM seen_jobs WHERE id = ?", (job_id,))
    if cursor.fetchone() is not None:
        conn.close()
        return True

    # Secondary check against existing rows from before cross-platform hash normalization
    if company and title:
        norm_c, norm_t = normalize_company_and_title(company, title)
        cursor.execute(
            "SELECT company, title FROM seen_jobs WHERE notified = 1"
        )
        for row in cursor.fetchall():
            rc, rt = normalize_company_and_title(row["company"], row["title"])
            if rc == norm_c and rt == norm_t:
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
    for r in rows:
        jobs.append({
            "id": r["id"],
            "company": r["company"],
            "title": r["title"],
            "location": r["location"],
            "url": r["url"],
            "source": r["source"],
            "match_score": r["match_score"],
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
